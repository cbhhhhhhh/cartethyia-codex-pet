"""Executed only on an opted-in host via python3 -I -B -. No service or persistent files."""

from pathlib import Path
from datetime import datetime, timedelta, timezone
import json
import os
import time
import re


def one(path, stamp):
    with path.open("rb") as f:
        first = json.loads(f.readline(2097152))
        meta = first["payload"]
        uid = meta.get("id", "")
        if (
            first.get("type") != "session_meta"
            or not isinstance(meta.get("source"), str)
            or not meta["source"]
        ):
            return
        if not re.fullmatch("[a-fA-F0-9-]{36}", uid):
            return
        if (
            meta.get("parent_thread_id")
            or meta.get("thread_source") in ("subagent", "cartethyia_companion")
            or meta.get("source") == "subagent"
        ):
            return
        if (Path.home() / "Library/Application Support/CodexPetPlus/pet-threads" / uid).is_file():
            return
        f.seek(0, 2)
        if f.tell() > 524288:
            f.seek(-524288, 2)
            f.readline()
        else:
            f.seek(0)
        tid = ""
        latest = None
        calls = set()
        closed = set()
        for line in f:
            try:
                e = json.loads(line)
                p = e.get("payload", {})
                ts = datetime.fromisoformat(e["timestamp"].replace("Z", "+00:00")).timestamp()
                if ts < stamp - 86400 or ts > stamp + 15:
                    continue
                typ = p.get("type")
                if e["type"] == "turn_context" or typ == "task_started":
                    tid = p.get("turn_id", "")
                    calls.clear()
                if e["type"] == "event_msg" and typ in (
                    "task_started",
                    "task_complete",
                    "turn_aborted",
                    "error",
                ):
                    state = {
                        "task_started": "thinking",
                        "task_complete": "error" if p.get("error") else "ended",
                        "turn_aborted": "aborted",
                        "error": "error",
                    }[typ]
                    if typ != "task_started":
                        closed.add(p.get("turn_id") or tid)
                elif e["type"] == "response_item" and typ in (
                    "function_call",
                    "custom_tool_call",
                    "function_call_output",
                    "custom_tool_call_output",
                ):
                    message = p.get("internal_chat_message_metadata_passthrough") or {}
                    if message.get("turn_id"):
                        tid = message["turn_id"]
                    if tid in closed:
                        continue
                    if typ.endswith("_output"):
                        calls.discard(p.get("call_id"))
                    else:
                        calls.add(p.get("call_id"))
                    state = "working" if calls else "thinking"
                    if p.get("name") == "request_user_input":
                        state = "question"
                else:
                    continue
                turn = p.get("turn_id") or tid
                if re.fullmatch("[a-fA-F0-9-]{36}", turn) and (not latest or ts >= latest[-1]):
                    latest = [uid, turn, state, ts]
            except (ValueError, TypeError, AttributeError, KeyError):
                continue
        return latest


def main():
    base = Path(os.getenv("CODEX_HOME", str(Path.home() / ".codex"))) / "sessions"
    now = time.time()
    if not base.is_dir():
        raise SystemExit(2)
    candidates = []
    for offset in (-1, 0, 1):
        d = datetime.now(timezone.utc) + timedelta(days=offset)
        for f in (base / d.strftime("%Y/%m/%d")).glob("rollout-*.jsonl"):
            try:
                if f.is_symlink():
                    continue
                m = f.stat().st_mtime
                if m > now - 86400:
                    candidates.append((m, f))
            except OSError:
                pass
    # Older conversations keep the rollout in the directory of the first message.
    # Use the bounded local index for recent activity in those threads.
    index = base.parent / "session_index.jsonl"
    if index.is_file() and not index.is_symlink():
        with index.open("rb") as stream:
            if stream.seek(0, 2) > 131072:
                stream.seek(-131072, 2)
                stream.readline()
            else:
                stream.seek(0)
            recent = stream.readlines()[-28:]
        existing = {f for _, f in candidates}
        for raw in recent:
            try:
                uid = json.loads(raw).get("id", "")
                if not re.fullmatch("[a-fA-F0-9-]{36}", uid):
                    continue
                d = datetime.fromtimestamp(int(uid[:8] + uid[9:13], 16) / 1000, timezone.utc)
                for offset in (-1, 0, 1):
                    folder = base / (d + timedelta(days=offset)).strftime("%Y/%m/%d")
                    for f in folder.glob("rollout-*-" + uid + ".jsonl"):
                        if f in existing or f.is_symlink():
                            continue
                        existing.add(f)
                        if f.stat().st_mtime > now - 86400:
                            candidates.append((f.stat().st_mtime, f))
            except (ValueError, OverflowError, TypeError, AttributeError, OSError):
                pass
    results = []
    for _, f in sorted(candidates, reverse=True)[:24]:
        try:
            r = one(f, now)
            if r:
                results.append(r)
        except (OSError, ValueError, TypeError, KeyError, AttributeError):
            pass
    print(json.dumps({"schema": 1, "rows": results}))


if __name__ == "__main__":
    main()
