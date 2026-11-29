"""Offline API-equivalent estimate for an observed text token sample, in USD."""
import json
from datetime import datetime, timezone
from pathlib import Path

RATES = json.loads(Path(__file__).with_name("api-prices.json").read_text())["rates"]


def estimate(model, tier, delta, last, stamp):
    service = {"priority": "fast", "default": "standard", "auto": "standard"}.get(tier, tier or "standard")
    if service == "ultrafast" and model in RATES["ultrafast promotion"]:
        # Published promotion ends at midnight in California, March 1 (PST).
        cutoff = datetime(2027, 3, 1, 8, tzinfo=timezone.utc).timestamp()
        service = "ultrafast promotion" if stamp < cutoff else "ultrafast list"
    rates = RATES.get(service, {}).get(model)
    if not rates or not last:
        return None
    # The context band applies to one request. A gap may span several prices.
    if any(delta.get(k) != last.get(k) for k in ("input_tokens","output_tokens","cached_input_tokens")):
        return None
    i, o, c = (delta.get(k) for k in ("input_tokens", "output_tokens", "cached_input_tokens"))
    if None in (i, o, c) or not 0 <= c <= i:
        return None
    offset = 5 if len(rates) == 10 and i > 272000 else 0
    a,b,h = rates[offset:offset+3]
    if a is None or b is None or c and h is None:
        return None
    return ((i-c)*a + o*b + c*(h or 0))/1_000_000
