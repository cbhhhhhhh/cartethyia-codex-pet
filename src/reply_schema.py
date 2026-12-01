"""Structured replies shared by both remote providers."""
import json

ACTIONS = ["idle", "waving", "jumping", "waiting", "review", "running", "failed"]
EMOTIONS = ["calm", "happy", "curious", "sad", "focused"]
SCHEMA = {
    "type": "object",
    "properties": {
        "text": {"type": "string"},
        "emotion": {"type": "string", "enum": EMOTIONS},
        "action": {"type": "string", "enum": ACTIONS},
    },
    "required": ["text", "emotion", "action"],
    "additionalProperties": False,
}


def partial_text(raw):
    # Only publish complete decoded string characters, including escaped newlines.
    import re

    m = re.search(r'"text"\s*:\s*"', raw)
    if not m:
        return ""
    s = raw[m.end() - 1 :]
    try:
        return json.JSONDecoder().raw_decode(s)[0]
    except ValueError:
        for drop in range(min(7, len(s))):
            try:
                return json.loads((s[:-drop] if drop else s) + '"')
            except ValueError:
                pass
    return ""
