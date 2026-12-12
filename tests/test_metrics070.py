from datetime import date, datetime, timedelta
from pathlib import Path
import os
import json
import tempfile
import unittest
from unittest.mock import patch
from uuid import uuid4
import metrics as m
from usage import Ledger


class LocalMetrics(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        base = Path(self.tmp.name)
        self.codex = base / "codex"
        self.home = base / "data"
        env = patch.dict(os.environ, CODEX_HOME=str(self.codex), PET_PLUS_HOME=str(self.home))
        env.start()
        self.addCleanup(env.stop)
        self.file = self.codex / "sessions/2026/demo/rollout-local.jsonl"
        self.file.parent.mkdir(parents=True)
        self.tid, self.turn, self.child, self.sub = [str(uuid4()) for i in range(4)]
        now = datetime.now()
        self.before = now - timedelta(days=1)
        self.at = self.before
        self.q = {"from": self.before.date().isoformat(), "to": now.date().isoformat()}
        self.line("session_meta", source="cli", id=self.tid, model_provider="sample")
        self.line("turn_context", model="unknown", turn_id=self.turn)

    def line(self, kind, **fields):
        event = dict(timestamp=self.at.isoformat(), type=kind, payload=fields)
        with self.file.open("a") as f:
            f.write(json.dumps(event, separators=(",", ":")) + "\n")

    def sample(self, total, known=True):
        values = dict(
            input_tokens=1000, output_tokens=100, total_tokens=1100, reasoning_output_tokens=25
        )
        if known:
            values["cached_input_tokens"] = 900
        self.line(
            "event_msg",
            type="token_count",
            info=dict(
                last_token_usage=values, total_token_usage={k: v * total for k, v in values.items()}
            ),
        )
        return values

    def test_days_incremental_duplicate_compaction(self):
        self.line("response_item", type="message", text="DO-NOT-STORE")
        self.sample(1)
        self.sample(1)
        self.assertEqual(m.snapshot(self.q)["summary"]["requests"], 1)
        self.at = datetime.now()
        self.sample(2)
        self.sample(1)
        r = m.snapshot(self.q)
        self.assertEqual([d["requests"] for d in r["daily"]], [1, 2])
        self.assertEqual(r["summary"]["tokens"], 3300)
        self.assertEqual(r["summary"]["uncached"], 300)
        self.assertEqual(r["summary"]["cacheInput"], 2700)
        self.assertEqual(r["summary"]["priced"], 0)
        self.assertEqual(m.snapshot(self.q)["summary"], r["summary"])
        db = self.home / m.METRICS / "usage-v1.sqlite"
        self.assertNotIn(b"DO-NOT-STORE", db.read_bytes())
        self.file.unlink()
        self.assertEqual(m.snapshot(self.q)["summary"]["requests"], 0)

    def test_partial_and_rates(self):
        self.sample(1, False)
        self.sample(2)
        r = m.snapshot(
            dict(self.q, provider="sample", model="unknown", price=dict(input=5, hit=1, output=10))
        )
        self.assertEqual(r["summary"]["cacheBase"], 1000)
        self.assertAlmostEqual(r["summary"]["usd"], 0.0024)
        self.assertEqual(r["summary"]["priced"], 1)
        self.assertEqual(m.snapshot(dict(self.q, model="other"))["entries"], 0)
        self.assertEqual(m.snapshot(dict(self.q, view="day"))["entries"], 1)
        self.assertEqual(m.snapshot(dict(self.q, view="provider"))["entries"], 1)

    def test_child_is_not_root_or_double_counted(self):
        self.sample(1)
        self.file = self.file.with_name("rollout-child.jsonl")
        self.line(
            "session_meta",
            source={"subagent": {"thread_spawn": {"parent_thread_id": self.tid}}},
            id=self.child,
        )
        self.line("turn_context", turn_id=self.sub, root_turn_id=self.turn, model="gpt-5.5")
        self.sample(1)
        self.line("turn_context", turn_id=str(uuid4()), model="other")
        self.sample(2)
        r = m.snapshot(dict(self.q, task=self.tid + "/" + self.turn))
        self.assertEqual((r["summary"]["requests"], r["summary"]["sub"]), (2, 1))
        self.assertEqual(m.snapshot(self.q)["summary"]["requests"], 3)
        self.assertEqual(m.snapshot(dict(self.q, view="model"))["entries"], 3)
        self.assertEqual(m.snapshot(dict(self.q, view="task"))["entries"], 2)

    def test_skip_inherited_prefix_even_across_append(self):
        self.sample(1)
        self.file = self.file.with_name("rollout-other.jsonl")
        self.line("session_meta", source="subagent", id=self.child, subagent_history_start_ordinal=3)
        self.line("turn_context", turn_id=self.turn)
        self.line("response_item", type="message", text="COPY")
        self.assertEqual(m.snapshot(self.q)["summary"]["requests"], 1)
        self.sample(1)
        self.line("turn_context", turn_id=self.sub, root_turn_id=self.turn)
        self.sample(1)
        r = m.snapshot(dict(self.q, task=self.tid + "/" + self.turn))
        self.assertEqual((r["summary"]["requests"], r["summary"]["sub"]), (2, 1))
        self.assertEqual(m.snapshot(dict(self.q, task=self.child + "/" + self.sub))["entries"], 0)

    def test_archive_copy_and_partial_tail(self):
        self.sample(1)
        dest = self.codex / "archived_sessions" / self.file.name
        dest.parent.mkdir(parents=True)
        dest.write_bytes(self.file.read_bytes())
        self.assertEqual(m.snapshot(self.q)["summary"]["requests"], 1)
        self.sample(2)
        data = self.file.read_bytes()
        self.file.write_bytes(data[:-1])
        self.assertEqual(m.snapshot(self.q)["summary"]["requests"], 1)
        self.file.write_bytes(data)
        self.assertEqual(m.snapshot(self.q)["summary"]["requests"], 2)

    def test_no_unearned_finish(self):
        l = Ledger(self.home)
        e = dict(thread=self.tid, turn=self.turn, role="root")
        sub = dict(
            thread=self.child,
            turn=self.sub,
            role="child",
            parent_thread=self.tid,
            root_turn=self.turn,
        )
        a = self.sample(1)
        for row in e, sub:
            l.observe(dict(row, kind="start"))
            l.observe(dict(row, kind="usage", total=a, last=a))
        l.observe(dict(sub, kind="end"))
        self.assertIsNone(m.receipt(l, self.tid, self.turn))
        self.assertIsNone(m.receipt(l, self.child, self.sub))
        l.observe(dict(e, kind="end"))
        ticket = m.receipt(l, self.tid, self.turn)
        self.assertEqual(
            (ticket["tokens"], ticket["fresh"], ticket["output"], ticket["hit"]),
            (2200, 200, 200, 1800),
        )

    def test_pet_separate_and_redacted(self):
        self.sample(1)
        marker = self.home / "pet-threads" / self.tid
        marker.parent.mkdir(parents=True)
        marker.touch()
        with patch.object(m.sys, "platform", "darwin"):
            m.pet_call(
                "api",
                "fixture",
                {
                    "total_tokens": 100,
                    "status": 200,
                    "input_tokens": 70,
                    "output_tokens": 30,
                    "cached_input_tokens": 40,
                    "text": "PRIVATE",
                },
                300,
            )
            m.pet_call("codex", "sample", None, 120)
        r = m.snapshot(self.q)
        self.assertEqual((r["summary"]["requests"], r["summary"]["reported"]), (2, 1))
        self.assertEqual(m.snapshot(dict(self.q, code="200"))["summary"]["tokens"], 100)
        self.assertNotIn("PRIVATE", json.dumps(r))
        self.assertEqual(r["options"]["app"], ["Pet Plus"])

    def test_failed_http_and_fallback_are_separate_without_counting_preflight(self):
        import io
        import threading
        from unittest.mock import Mock
        from providers import api_chat

        failed = io.BytesIO(b"stream_options")
        failed.status = 422
        ok = io.BytesIO(
            b'data: {"choices":[{"delta":{"content":"{\\"text\\":\\"Hi\\"}"}}]}\n'
            b'data: {"usage":{"total_tokens":7}}\n'
            b"data: [DONE]\n"
        )
        ok.status = 200
        ok.fp = None
        conn = Mock()
        conn.getresponse.side_effect = [failed, ok]
        attempts = []
        with (
            patch("providers.endpoint", return_value=(conn, "/v1", {})),
            patch.object(m.sys, "platform", "darwin"),
        ):
            args = ({}, "example", [], threading.Event(), lambda x: None)
            with self.assertRaises(ValueError):
                api_chat({}, "", *args[2:], observations=attempts)
            self.assertFalse(attempts)
            answer = api_chat(*args, observations=attempts)
            self.assertEqual(answer["usageTokens"], 7)
            m.record_attempts("api", "example", attempts)
        result = m.snapshot(dict(self.q, app="Pet Plus"))
        self.assertEqual(result["summary"]["requests"], 2)
        self.assertEqual(result["summary"]["reported"], 1)
        self.assertEqual(result["summary"]["tokens"], 7)
        self.assertEqual(result["options"]["code"], ["200", "422"])
        self.assertFalse(result["summary"]["priced"])

    def test_default_companion_model_uses_actual_name_and_unknown_prices_stay_unknown(self):
        import time

        sample = dict(
            start=time.monotonic() - 0.01,
            model="gpt-5.4",
            input_tokens=1000,
            output_tokens=20,
            total_tokens=1020,
            cached_input_tokens=800,
        )
        with patch.object(m.sys, "platform", "darwin"):
            m.record_attempts("codex", "", [sample])
            m.record_attempts("api", "gpt-5.4", [sample])
        result = m.snapshot(dict(self.q, app="Pet Plus"))
        self.assertEqual(result["options"]["model"], ["gpt-5.4"])
        self.assertEqual(result["summary"]["requests"], 2)
        self.assertEqual(result["summary"]["priced"], 1)
        self.assertGreater(result["summary"]["usd"], 0)
        self.assertNotIn("start", next((self.home / m.METRICS).glob("*.jsonl")).read_text())
