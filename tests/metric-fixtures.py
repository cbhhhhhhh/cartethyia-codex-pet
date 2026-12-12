"""Synthetic release screenshots. No actual user identifiers or billing data."""

from datetime import datetime, timedelta
import json
import os
from pathlib import Path
from uuid import UUID

home = Path(os.environ["CODEX_HOME"])
assert "cp43." in str(home) or "demo-070" in str(home)
path = home / "sessions" / "examples" / "rollout-demo.jsonl"
path.parent.mkdir(parents=True, exist_ok=True)
base = (datetime.now() - timedelta(days=6)).replace(hour=0, minute=0, second=0, microsecond=0)
total = {}
with path.open("w") as f:

    def line(d, kind, **payload):
        f.write(
            json.dumps(
                dict(timestamp=d.isoformat(), type=kind, payload=payload), separators=(",", ":")
            )
            + "\n"
        )

    line(
        base,
        "session_meta",
        id=str(UUID(int=888)),
        source="cli",
        model_provider="openai",
        timestamp=base.isoformat(),
    )
    for n, count in enumerate([7, 12, 8, 16, 19, 5, 24]):
        day = base + timedelta(days=n)
        for i in range(count):
            now = day + timedelta(seconds=i * 6)
            line(
                now,
                "turn_context",
                turn_id=str(UUID(int=10000 + n * 100 + i // 3)),
                model="gpt-5.4" if i % 4 else "gpt-5.5",
            )
            k = 15000 + 37 * i
            v = dict(
                input_tokens=k,
                output_tokens=128 + i * 3,
                cached_input_tokens=11520,
                reasoning_output_tokens=84,
                total_tokens=k + 128 + i * 3,
            )
            for key, val in v.items():
                total[key] = total.get(key, 0) + val
            line(
                now,
                "event_msg",
                type="token_count",
                info=dict(total_token_usage=total, last_token_usage=v),
            )
