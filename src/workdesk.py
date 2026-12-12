"""In-memory projection of the canonical reducer. No conversation content on disk."""

from collections import OrderedDict
from pathlib import Path
import json
import re
import subprocess as sp
import threading
import time
from state import VALID_ID

REMOTE = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,62}")
RANK = {
    "approval": 0,
    "question": 1,
    "error": 2,
    "working": 3,
    "thinking": 4,
    "review": 5,
    "ended": 6,
    "success": 6,
    "aborted": 7,
    "stale": 8,
    "offline": 9,
}
ROOT_ONLY = {"approval", "question", "working", "thinking", "review"}


def identity(host, tid, turn):
    return host + "/" + tid + "/" + turn


def completed_goal(result, start):
    if not isinstance(result, dict) or result.get("status") not in ("complete", "completed"):
        return False
    stamp = result.get("updatedAt")
    return (
        type(stamp) in (int, float)
        and (stamp / 1000 if stamp > 100_000_000_000 else stamp) >= start - 1
    )


class Board:
    def __init__(self):
        self.rows = OrderedDict()
        self.children = {}
        self.questions = {}
        self.last = {}
        self.seen = set()
        self.remote = {}
        self.changed = True
        self.revision = None

    def finish(self, key, end, now, verified=False):
        if key in self.last:
            return
        r = self.rows.pop(key, None)
        if not r:
            return
        code = {
            "error": "error",
            "abort": "aborted",
            "timeout": "stale",
            "end": "success" if verified else "ended",
        }.get(end)
        if not code:
            return
        self.last[key] = {**r, "state": code, "at": now, "children": 0, "tool": "", "progress": ""}
        self.seen.discard(r["id"])
        self.questions.pop(key, None)
        while len(self.last) > 48:
            first = next(iter(self.last))
            self.seen.discard(self.last.pop(first)["id"])
        self.changed = True

    def child(self, e, now):
        k = e["thread"], e["turn"]
        self.rows.pop(k, None)
        self.last.pop(k, None)
        self.questions.pop(k, None)
        if e["kind"] in ("abort", "end", "error", "stop-attempt"):
            self.children.pop(k, None)
        elif e["kind"] in ("start", "tool", "result", "plan", "approval", "review"):
            self.children[k] = (
                e.get("parent_thread"),
                e.get("root_turn") or e.get("parent_turn"),
                now + 120,
            )
        self.changed = True

    def observe(self, e, reducer, now):
        key = e["thread"], e["turn"]
        turn = reducer.turns.get(key)
        if e.get("role") != "root" or e.get("v") != 1:
            return
        if e["kind"] in ("end", "error", "abort"):
            self.finish(key, e["kind"], time.time(), e.get("verified", False))
            return
        if e["kind"] == "interim":
            self.rows.pop(key, None)
            self.questions.pop(key, None)
            self.changed = True
            return
        if not turn or turn.terminal or e.get("role") != "root" or key in self.last:
            return
        if e.get("isQuestion"):
            self.questions[key] = e.get("call") or e.get("tool")
        if e["kind"] == "result" and (e.get("call") or e.get("tool")) == self.questions.get(key):
            self.questions.pop(key, None)
        if key not in self.rows:
            for old in list(self.rows):
                if old[0] == key[0]:
                    self.finish(old, "timeout", time.time())
            self.rows[key] = dict(
                id=identity("", *key),
                host="",
                thread=key[0],
                turn=key[1],
                state="thinking",
                started=time.time() - max(0, now - (turn.started or now)),
                at=time.time(),
                children=0,
                tool="",
                progress="",
                task="",
            )
        self.changed = True

    def render(self, reducer, now):
        for child, (_, _, until) in list(self.children.items()):
            if until < now:
                self.children.pop(child, None)
                self.changed = True
        for key, row in list(self.rows.items()):
            t = reducer.turns.get(key)
            if not t or t.terminal:
                self.finish(key, "timeout", time.time())
                continue
            status = t.state
            if status == "waiting-for-approval":
                status = "question" if key in self.questions else "approval"
            if row["state"] != status:
                self.seen.discard(row["id"])
                row["at"] = time.time()
            # A late event from a previous root must not count against its successor.
            children = sum(
                1
                for parent, root, _ in self.children.values()
                if root == key[1] or (not root and parent == key[0])
            )
            row.update(
                state=status,
                children=children,
                tool=next(reversed(t.tools.values()), "")[:56],
                progress=str(t.progress)[:80],
                task=str(t.task)[:100],
            )
        rows = list(self.rows.values()) + list(self.last.values())
        for host in self.remote:
            rows += self.remote[host]
        self.seen.intersection_update(r["id"] for r in rows)
        rows.sort(key=lambda r: (RANK.get(r["state"], 10), -r["at"]))
        data = [
            {
                **r,
                "unread": r["id"] not in self.seen
                and r["state"] in ("approval", "question", "error", "success", "ended"),
            }
            for r in rows[:128]
        ]
        revision = json.dumps(data, sort_keys=True)
        self.changed = False
        if self.revision != revision:
            self.revision = revision
            return data
        return None

    def acknowledge(self, ids):
        self.seen.update(x for x in ids if isinstance(x, str))
        self.changed = True

    def accept(self, host, result, at):
        old = {r["id"]: r for r in self.remote.get(host, [])}
        out = []
        for x in result or []:
            try:
                thread, turn, state, stamp = x
                if not (
                    VALID_ID.fullmatch(thread)
                    and VALID_ID.fullmatch(turn)
                    and state in RANK
                    and type(stamp) in (int, float)
                    and at - 86400 <= stamp <= at + 15
                ):
                    continue
                if at - stamp > 120 and state in ROOT_ONLY:
                    state = "stale"
                key = identity(host, thread, turn)
                prev = old.get(key)
                if prev and prev["at"] > stamp:
                    out.append(prev)
                    continue
                if prev and prev["state"] != state:
                    self.seen.discard(key)
                out.append(
                    dict(
                        host=host,
                        id=key,
                        thread=thread,
                        turn=turn,
                        state=state,
                        started=0,
                        at=stamp,
                        children=0,
                        tool="",
                        progress="",
                        task="",
                    )
                )
            except (ValueError, TypeError):
                pass
        if not out:
            state = "offline" if result is None else "empty"
            if old.get(host + "/", {}).get("state") == state:
                return
            out = [
                dict(
                    host=host,
                    id=host + "/",
                    thread="",
                    turn="",
                    state=state,
                    started=0,
                    at=at,
                    children=0,
                    tool="",
                    progress="",
                    task="",
                )
            ]
        self.remote[host] = list({r["id"]: r for r in out}.values())
        self.changed = True


class Connections:
    def __init__(self):
        self.next = {}
        self.generation = {}
        self.running = set()

    def tick(self, names, board, jobs, now):
        authorized = set(
            x
            for x in (names if isinstance(names, list) else [])[:6]
            if isinstance(x, str) and REMOTE.fullmatch(x)
        )
        for h in set(self.next) - authorized:
            self.next.pop(h)
            self.generation[h] = self.generation.get(h, 0) + 1
            board.remote.pop(h, None)
            board.changed = True
        for h in authorized:
            if now < self.next.get(h, 0) or h in self.running:
                continue
            self.next[h] = now + 30
            self.running.add(h)

            def poll(host, generation):
                result = None
                try:
                    script = Path(__file__).with_name("remote_snapshot.py").read_bytes()
                    cmd = [
                        "/usr/bin/ssh",
                        "-T",
                        "-o",
                        "BatchMode=yes",
                        "-o",
                        "ClearAllForwardings=yes",
                        "-o",
                        "ForwardAgent=no",
                        "-o",
                        "ForwardX11=no",
                        "-o",
                        "StrictHostKeyChecking=yes",
                        "-o",
                        "ConnectTimeout=6",
                        "-o",
                        "ControlPath=none",
                        host,
                        "python3 -I -B -",
                    ]
                    p = sp.run(cmd, input=script, timeout=13, stdout=sp.PIPE, stderr=sp.DEVNULL)
                    if not p.returncode and len(p.stdout) < 32768:
                        d = json.loads(p.stdout)
                        if d.get("schema") == 1 and isinstance(d.get("rows"), list):
                            result = d["rows"][:24]
                except (OSError, sp.SubprocessError, ValueError, TypeError, AttributeError):
                    pass
                jobs.put((0, "remote", (host, generation, result)))

            threading.Thread(target=poll, args=(h, self.generation.get(h, 0)), daemon=True).start()

    def finish(self, board, data):
        h, generation, result = data
        self.running.discard(h)
        if h in self.next and generation == self.generation.get(h, 0):
            board.accept(h, result, time.time())
