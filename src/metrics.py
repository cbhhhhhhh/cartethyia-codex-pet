"""On-demand, local-only analytics. Stores counters, not prompts, tool names or arguments."""

from contextlib import closing
from datetime import datetime, date, timedelta
from pathlib import Path
import hashlib
import json
import math
import os
import re
import sqlite3
import sys
import time

from characters import support
from pricing import estimate
from state import VALID_ID

METRICS = "metrics-070"
COLUMNS = "at,app,provider,model,tid,turn,root,role,input,output,hit,writeCache,reasoning,tokens,usd,code,duration,first,requests"
KEYS = (
    "input_tokens",
    "output_tokens",
    "cached_input_tokens",
    "reasoning_output_tokens",
    "total_tokens",
)


def clean(x, default=""):
    if (
        not isinstance(x, str)
        or not x.strip()
        or re.search(r"(?i)sk-|bearer|://|@|/users/|[\x00-\x1f]", x)
    ):
        return default
    return x[:72]


def number(n):
    return n if type(n) is int and 0 <= n < 10**15 else None


def dollars(n):
    try:
        v = float(n)
        return v if 0 <= v < 10**10 and math.isfinite(v) else None
    except (ValueError, TypeError, OverflowError):
        return None


def uid(s):
    return s.lower() if isinstance(s, str) and VALID_ID.fullmatch(s) else ""


def record_attempts(route, model, attempts):
    """Keep each outbound attempt, including HTTP fallback and invalid replies."""
    finish = time.monotonic()
    offset = time.time() - finish
    for i, info in enumerate(attempts):
        end = attempts[i + 1]["start"] if i + 1 < len(attempts) else finish
        elapsed = max(0, int(1000 * (end - info["start"])))
        pet_call(route, info.get("model") or model, info, elapsed, at=offset + info["start"])


def pet_call(route, model, info, elapsed, at=None):
    """Single append per generation attempt. Never called for ordinary Codex turns."""
    if sys.platform != "darwin":
        return
    info = info or {}
    row = dict(
        at=at if at is not None else time.time(),
        tier=clean(info.get("tier")),
        model=clean(model, "default"),
        provider="API" if route == "api" else "Codex",
        tokens=number(info.get("total_tokens")),
        duration=number(elapsed),
        code=number(info.get("status")),
        first=number(info.get("first")),
        **{k: number(info.get(k)) for k in KEYS},
    )
    root = support() / METRICS
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    file = root / ("companion-" + date.fromtimestamp(row["at"]).isoformat() + ".jsonl")
    with os.fdopen(
        os.open(file, os.O_CREAT | os.O_APPEND | os.O_WRONLY | os.O_NOFOLLOW, 0o600), "ab"
    ) as f:
        f.write(json.dumps(row, separators=(",", ":")).encode() + b"\n")


def records(f, state):
    # Bound pathological lines (e.g. image attachments). Skip the whole record.
    while True:
        line = f.readline(2097152)
        if not line:
            return
        if state.get("skip", 0) > 0:
            while line and not line.endswith(b"\n"):
                line = f.readline(262144)
            if not line:
                return
            state["skip"] -= 1
            continue
        if not line.endswith(b"\n"):
            while line and not line.endswith(b"\n"):
                line = f.readline(262144)
            if not line:
                return
            continue
        if not any(
            marker in line
            for marker in (b'"token_count"', b'"turn_context"', b'"task_started"', b'"session_meta"')
        ):
            continue
        try:
            msg = json.loads(line)
            p = msg["payload"]
            if isinstance(p, dict):
                yield msg["type"], p, msg["timestamp"]
        except (TypeError, KeyError, ValueError):
            continue


def read_codex(f, state):
    """Count only a changed cumulative counter. A missing interval is never one API request."""
    for kind, p, ts in records(f, state):
        try:
            if kind == "session_meta":
                tid = uid(p.get("id") or p.get("session_id"))
                if not tid or state.get("tid"):
                    continue
                if (
                    p.get("thread_source") == "cartethyia_companion"
                    or (support() / "pet-threads" / tid).exists()
                ):
                    state["ignore"] = True
                sub = p.get("source")
                state["skip"] = number(p.get("subagent_history_start_ordinal")) or 0
                child = bool(
                    sub == "subagent"
                    or (isinstance(sub, dict) and "subagent" in sub)
                    or p.get("parent_thread_id")
                    or p.get("thread_source") == "subagent"
                )
                role = "child" if child else ("root" if isinstance(sub, str) and sub else "unknown")
                state.update(
                    tid=tid,
                    role=role,
                    provider=clean(p.get("model_provider"), "Codex"),
                    born=p.get("timestamp") or ts,
                )
                continue
            if state.get("ignore") or not state.get("tid"):
                continue
            if kind == "turn_context" or (kind == "event_msg" and p.get("type") == "task_started"):
                turn = uid(p.get("turn_id"))
                if turn and turn != state.get("turn"):
                    state.update(turn=turn, root="", model="", tier="")
                a = p.get("turn_attribution") or {}
                parent = uid(
                    a.get("root_turn_id") or p.get("root_turn_id") or a.get("parent_turn_id")
                )
                if parent:
                    state["root"] = parent
                if kind == "turn_context":
                    state["model"] = clean(p.get("model"))
                    state["tier"] = clean(p.get("service_tier"))
                continue
            if kind != "event_msg" or p.get("type") != "token_count":
                continue
            at = datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp()
            if at < datetime.fromisoformat(state["born"].replace("Z", "+00:00")).timestamp() - 1:
                continue
            info = p.get("info") or {}
            total = info.get("total_token_usage") or {}
            last = info.get("last_token_usage") or {}
            new = {k: number(total.get(k)) for k in KEYS}
            if new["total_tokens"] is None:
                continue
            old = state.get("prev")
            if old and new["total_tokens"] == old["total_tokens"]:
                continue
            state["prev"] = new
            sample = {k: number(last.get(k)) for k in KEYS}
            # A request must have a per-request sample. Do not invent one from a multi-call delta.
            if not sample["total_tokens"]:
                state["gap"] = True
                continue
            if (
                old
                and new["total_tokens"] > old["total_tokens"]
                and new["total_tokens"] - old["total_tokens"] != sample["total_tokens"]
            ):
                state["gap"] = True
            model = clean(info.get("model")) or state.get("model") or "—"
            tier = clean(info.get("service_tier")) or state.get("tier")
            i, o, h, r, t = (sample[k] for k in KEYS)
            if i is not None and h is not None and h > i:
                h = None
            cost = estimate(model, tier, sample, sample, at)
            turn = uid(p.get("turn_id")) or state.get("turn", "")
            owner = turn if state["role"] == "root" else state.get("root", "")
            yield (
                at,
                "Codex",
                state["provider"],
                model,
                state["tid"],
                turn,
                owner,
                state["role"],
                i,
                o,
                h,
                0,
                r,
                t,
                cost,
                None,
                None,
                None,
                1,
            )
        except (TypeError, KeyError, ValueError, OverflowError, AttributeError, OSError):
            continue


def sync(db, home, minimum):
    db.executescript("""
      CREATE TABLE IF NOT EXISTS cursors(file PRIMARY KEY,dev,ino,bytes,mtime,state);
      CREATE TABLE IF NOT EXISTS events(file,at,app,provider,model,tid,turn,root,role,input,output,hit,writeCache,reasoning,tokens,usd,code,duration,first,requests);
      CREATE INDEX IF NOT EXISTS events_time ON events(at);
      CREATE INDEX IF NOT EXISTS events_file ON events(file);
    """)
    known = set()
    issues = 0
    for area in ("sessions", "archived_sessions"):
        base = home / area
        if not base.is_dir() or base.is_symlink():
            continue
        for p in base.rglob("rollout-*.jsonl"):
            if p.is_symlink():
                continue
            try:
                stat = p.stat()
                if stat.st_mtime < minimum:
                    continue
                key = hashlib.sha256(str(p).encode()).hexdigest()
                known.add(key)
                old = db.execute(
                    "select dev,ino,bytes,mtime,state from cursors where file=?", (key,)
                ).fetchone()
                state = {}
                position = 0
                if old and tuple(old[0:2]) == (stat.st_dev, stat.st_ino) and old[2] <= stat.st_size:
                    if old[2:4] == (stat.st_size, stat.st_mtime_ns):
                        issues += int('"gap": true' in old[4])
                        continue
                    if old[2] < stat.st_size:
                        state = json.loads(old[4])
                        position = old[2]
                with p.open("rb") as f, db:
                    if not position:
                        db.execute("delete from events where file=?", (key,))
                    # Never commit a partial last line.
                    f.seek(position)
                    db.executemany(
                        "insert into events values(" + ",".join("?" * 20) + ")",
                        ((key, *r) for r in read_codex(f, state)),
                    )
                    end = f.tell()
                    if end:
                        f.seek(-1, 1)
                        if f.read(1) != b"\n":
                            f.seek(max(0, end - 2097152))
                            start = f.tell()
                            end = start + f.read().rfind(b"\n") + 1
                    db.execute(
                        "insert or replace into cursors values(?,?,?,?,?,?)",
                        (key, stat.st_dev, stat.st_ino, end, stat.st_mtime_ns, json.dumps(state)),
                    )
                    issues += int(bool(state.get("gap")))
            except (OSError, ValueError, sqlite3.Error):
                issues += 1
    with db:
        for (key,) in db.execute("select file from cursors").fetchall():
            if key not in known:
                db.execute("delete from cursors where file=?", (key,))
                db.execute("delete from events where file=?", (key,))
    return issues


def local(start, end):
    root = support() / METRICS
    root.mkdir(exist_ok=True, parents=True, mode=0o700)
    home = Path(os.environ.get("CODEX_HOME", Path.home() / ".codex"))
    with closing(sqlite3.connect(root / "usage-v1.sqlite", timeout=12)) as db:
        issues = sync(db, home, min(start, time.time() - 92 * 86400))
        # While Codex archives a session both paths may be present. Prefer the
        # most complete file for a thread, retaining equal-sized calls in the file.
        query = (
            """WITH variants AS (
            SELECT tid, file, ROW_NUMBER() OVER (
                PARTITION BY tid ORDER BY MAX(at) DESC, COUNT(*) DESC, file
            ) AS rank FROM events WHERE at>=? AND at<? GROUP BY tid,file
        ) SELECT """
            + COLUMNS
            + """ FROM events JOIN variants USING(tid,file)
            WHERE rank=1 AND at>=? AND at<? ORDER BY at DESC"""
        )
        rows = list(db.execute(query, (start, end, start, end)))
    for path in root.glob("companion-*.jsonl"):
        if path.is_symlink():
            continue
        with path.open("rb") as f:
            for line in f:
                try:
                    v = json.loads(line)
                    if not start <= v["at"] < end:
                        continue
                    i, o, h, r, _ = (number(v.get(k)) for k in KEYS)
                    model = clean(v["model"])
                    counts = dict(zip(KEYS, (i, o, h, r, number(v.get("tokens")))))
                    cost = None
                    if v["provider"] == "Codex":
                        cost = estimate(model, clean(v.get("tier")), counts, counts, v["at"])
                    rows.append(
                        (
                            v["at"],
                            "Pet Plus",
                            clean(v["provider"]),
                            model,
                            "",
                            "",
                            "",
                            "pet",
                            i,
                            o,
                            h,
                            0,
                            r,
                            number(v.get("tokens")),
                            cost,
                            number(v.get("code")),
                            number(v.get("duration")),
                            number(v.get("first")),
                            1,
                        )
                    )
                except (TypeError, KeyError, ValueError, AttributeError):
                    issues += 1
    return rows, issues


def blank():
    return dict(
        requests=0,
        priced=0,
        usd=0.0,
        tokens=0,
        input=0,
        output=0,
        hit=0,
        writeCache=0,
        reasoning=0,
        reported=0,
        cacheBase=0,
        reasoningKnown=0,
        creationKnown=0,
        inputKnown=0,
        outputKnown=0,
        hitKnown=0,
        cacheInput=0,
        uncached=0,
        uncachedKnown=0,
        sub=0,
    )


def add(g, r):
    n = r["requests"]
    g["requests"] += n
    if r["role"] == "child":
        g["sub"] += n
    if r["usd"] is not None:
        g["usd"] += r["usd"]
        g["priced"] += n
    for k, flag in [
        ("tokens", "reported"),
        ("input", "inputKnown"),
        ("output", "outputKnown"),
        ("hit", "hitKnown"),
        ("writeCache", "creationKnown"),
        ("reasoning", "reasoningKnown"),
    ]:
        if r[k] is not None:
            g[k] += r[k]
            g[flag] += n
    if r["input"] is not None and r["hit"] is not None and r["hit"] <= r["input"]:
        g["cacheBase"] += r["input"]
        g["cacheInput"] += r["hit"]
        g["uncached"] += max(0, r["input"] - r["hit"] - (r["writeCache"] or 0))
        g["uncachedKnown"] += n


def detail(r):
    g = blank()
    add(g, r)
    g.update(
        at=r["at"],
        app=r["app"],
        provider=r["provider"],
        model=r["model"],
        code=r["code"],
        duration=r["duration"],
        first=r["first"],
        task=r["task"],
        role=r["role"],
    )
    return g


def receipt(ledger, tid, turn):
    root = ledger.turns.get(tid + "/" + turn)
    if not root or root["role"] != "root" or root["status"] not in ("已结束", "失败"):
        return None
    group = [item for item in ledger.turns.values() if ledger.belongs(item, root)]
    counts = sum(r["samples"] for r in group)
    if not counts:
        return None

    def field(k):
        return (
            None
            if any(k in r.get("unreported", ()) for r in group)
            else sum(r["counts"][k] for r in group)
        )

    complete = all(not r["partial"] and r["samples"] for r in group)
    i = field("input_tokens")
    h = field("cached_input_tokens")
    cost = (
        sum(r.get("apiUsd", 0) for r in group)
        if complete and sum(r.get("priced", 0) for r in group) == counts
        else None
    )
    return dict(
        task=tid + "/" + turn,
        tokens=field("total_tokens"),
        output=field("output_tokens"),
        fresh=i - h if i is not None and h is not None and i >= h else None,
        hit=h,
        cost=cost,
        partial=not complete,
    )


def custom_prices(options):
    from characters import put, read

    file = support() / METRICS / "local-prices.json"
    try:
        prices = read(file)
    except (OSError, ValueError):
        prices = {}
    if not isinstance(prices, dict):
        prices = {}
    new = options.get("price")
    if new and isinstance(new, dict):
        provider = clean(options.get("provider"))
        model = clean(options.get("model"))
        if not provider or not model:
            raise ValueError()
        key = provider + " / " + model
        if new.get("remove"):
            prices.pop(key, None)
        else:
            rates = [dollars(new.get(k)) for k in ("input", "hit", "output")]
            if None in rates or max(rates) > 1000000:
                raise ValueError()
            prices[key] = rates
        put(file, prices)
    return prices


def report(records, issues, options, start, end, prices=None):
    dates = {}
    day = date.fromtimestamp(start)
    while day <= date.fromtimestamp(end - 1):
        dates[day.isoformat()] = blank()
        day += timedelta(days=1)
    totals = blank()
    sets = {key: set() for key in ("app", "provider", "model", "code")}
    view = options.get("view", "requests")
    startRow = max(0, int(options.get("page", 0))) * 40
    groups = {}
    details = []
    entries = 0
    roots = {x[5]: x[4] for x in records if x[7] == "root" and x[5]}
    for raw in sorted(records, key=lambda x: x[0], reverse=True):
        r = dict(zip(COLUMNS.split(","), raw))
        r["task"] = ""
        if r["role"] == "root" and r["turn"]:
            r["task"] = r["tid"] + "/" + r["turn"]
        elif r["role"] == "child" and r["root"] in roots:
            r["task"] = roots[r["root"]] + "/" + r["root"]
        if options.get("task") and r["task"] != options["task"]:
            continue
        exclude = False
        for key, s in sets.items():
            val = str(r[key]) if r[key] is not None else "—"
            s.add(val)
            if options.get(key) and options[key] != val:
                exclude = True
        if exclude:
            continue
        if prices:
            rate = prices.get(r["provider"] + " / " + r["model"])
            if rate and None not in (r["input"], r["hit"], r["output"]) and r["input"] >= r["hit"]:
                r["usd"] = (
                    (r["input"] - r["hit"]) * rate[0] + r["hit"] * rate[1] + r["output"] * rate[2]
                ) / 1e6
        add(totals, r)
        add(dates[date.fromtimestamp(r["at"]).isoformat()], r)
        if view == "requests":
            if startRow <= entries < startRow + 40:
                details.append(detail(r))
            entries += 1
        else:
            name = r.get(view) or "—"
            if view == "day":
                name = date.fromtimestamp(r["at"]).isoformat()
            group = groups.get(name)
            if not group:
                group = groups[name] = dict(
                    blank(), key=name, at=r["at"], task=name if view == "task" and r["task"] else ""
                )
            add(group, r)
    if view != "requests":
        entries = len(groups)
        details = sorted(
            groups.values(),
            key=lambda g: g["at"] if view in ("task", "day") else g["tokens"],
            reverse=True,
        )[startRow : startRow + 40]
    return dict(
        custom=(prices or {}).get(options.get("provider", "") + " / " + options.get("model", "")),
        summary=totals,
        options={k: sorted(s) for k, s in sets.items()},
        entries=entries,
        issues=issues,
        rows=details,
        daily=[dict(g, key=k) for k, g in dates.items()],
        asOf=time.time(),
    )


def snapshot(o):
    start = datetime.fromisoformat(o["from"]).timestamp()
    end = (datetime.fromisoformat(o["to"]) + timedelta(days=1)).timestamp()
    if not 0 < end - start < 94 * 86400:
        raise ValueError("range")
    rows, issues = local(start, end)
    return report(rows, issues, o, start, end, custom_prices(o))


if __name__ == "__main__":
    os.umask(0o077)
    os.nice(8)
    try:
        print(json.dumps(snapshot(json.loads(sys.argv[1])), allow_nan=False, separators=(",", ":")))
    except (OSError, sqlite3.Error, TypeError, KeyError, ValueError, OverflowError, AttributeError):
        print('{"error":"unavailable"}')
        raise SystemExit(1)
