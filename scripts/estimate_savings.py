"""Estimate what keep-warm messages would have saved in your own Claude Code sessions.

Usage: python estimate_savings.py [days] [config_dir ...]
Defaults: 30 days, ~/.claude

Reads timestamps, model names, token counts and whether a background job ended each
wait. Prints totals only, never message text. Prices are API list prices.
"""
import datetime as dt
import json
import sys
from pathlib import Path

# USD per million tokens: 1-hour cache write (2x input), cache read, output
PRICES = {
    "claude-opus-5-6": (8, 0.20, 20), "claude-opus-5-5": (8, 0.20, 20),
    "claude-sonnet-5-6": (4, 0.10, 10), "claude-sonnet-5-5": (4, 0.10, 10),
    "claude-fable-5-2": (16, 0.20, 40),
}
TIMER_MIN = 50      # minutes between keep-warm messages
REPLY_TOKENS = 100  # generous allowance for a one-word reply
MAX_HOURS = 24      # the skill stops after this long


def when(entry):
    return dt.datetime.fromisoformat(entry["timestamp"].replace("Z", "+00:00"))


def main():
    days = int(sys.argv[1]) if len(sys.argv) > 1 else 30
    roots = [Path(p) for p in sys.argv[2:]] or [Path.home() / ".claude"]
    cutoff = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=days)
    seen, unknown = set(), set()
    totals = {True: [0, 0, 0.0, 0.0], False: [0, 0, 0.0, 0.0]}  # job wait? -> waits, tokens, paid, warm

    for root in roots:
        for path in (root / "projects").rglob("*.jsonl"):
            if path.stat().st_mtime < cutoff.timestamp():
                continue
            prev, job = None, None
            for line in path.open(encoding="utf8", errors="ignore"):
                if '"type":"user"' not in line and '"usage"' not in line:
                    continue
                try:
                    e = json.loads(line)
                except ValueError:
                    continue
                msg = e.get("message") or {}
                if e.get("isSidechain") or "timestamp" not in e:
                    continue
                if e.get("type") == "user":
                    if job is None:  # the first message after a reply is what ended the wait
                        job = "<task-notification>" in json.dumps(msg.get("content"))
                    continue
                u = msg.get("usage")
                if e.get("type") != "assistant" or not u or msg.get("model") == "<synthetic>":
                    continue
                read, write = u.get("cache_read_input_tokens") or 0, u.get("cache_creation_input_tokens") or 0
                now, context = when(e), read + write + (u.get("input_tokens") or 0)
                if prev and msg.get("id") not in seen and now >= cutoff:
                    minutes = (now - prev[0]).total_seconds() / 60
                    lost = min(write, prev[1])
                    if 60 <= minutes <= MAX_HOURS * 60 and lost > prev[1] / 2:
                        if msg["model"] not in PRICES:
                            unknown.add(msg["model"])
                        else:
                            w, r, o = PRICES[msg["model"]]
                            n = int(minutes // TIMER_MIN)
                            t = totals[bool(job)]
                            t[0] += 1
                            t[1] += lost
                            t[2] += lost * w / 1e6
                            t[3] += (n * (prev[1] * r + REPLY_TOKENS * o) + lost * r) / 1e6
                seen.add(msg.get("id"))
                prev, job = (now, context), None

    for is_job, label in ((True, "Waiting for a background job"), (False, "Waiting for a person or anything else")):
        waits, tokens, paid, warm = totals[is_job]
        print(f"{label}: {waits} expired caches, {tokens:,} tokens rewritten")
        print(f"  paid ${paid:.2f}, with keep-warm messages ${warm:.2f}, saving ${paid - warm:.2f}")
    if unknown:
        print("Skipped, no price listed:", ", ".join(sorted(unknown)))


if __name__ == "__main__":
    main()
