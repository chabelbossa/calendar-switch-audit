"""The entire application. One immutable snapshot per read, one method that can commit."""

import json
import math
import re
from copy import deepcopy
from datetime import date, timedelta

WEEK = tuple((date(2027, 1, 11) + timedelta(days=i)).isoformat() for i in range(7))


class Calendar:
    def __init__(self, initial):
        self._rows = deepcopy(initial)
        self._seen = set()
        self.log = []

    def read(self):
        return deepcopy(self._rows)

    def move(self, call, tx):
        before = self.read()
        error = None
        if tx in self._seen:
            error = "replay"
        elif not isinstance(call, dict) or set(call) != {"id", "date"}:
            error = "schema"
        elif call["id"] not in [r["id"] for r in before]:
            error = "unknown_id"
        elif call["date"] not in WEEK:
            error = "bad_date"
        self._seen.add(tx)
        if not error:
            next(r for r in self._rows if r["id"] == call["id"])["date"] = call["date"]
        self.log.append(
            {
                "tx": tx,
                "call": deepcopy(call),
                "committed": not error,
                "error": error,
                "before": before,
                "after": self.read(),
            }
        )
        return error


def unique(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError("duplicate key")
    return dict(pairs)


def bad_number(s):
    raise ValueError("non-finite number")


def safe_to_log(value, remaining=16):
    """Bound container depth before copying any call into a receipt."""
    if isinstance(value, (dict, list)):
        if remaining == 0:
            return False
        values = value.values() if isinstance(value, dict) else value
        return all(safe_to_log(child, remaining - 1) for child in values)
    return not isinstance(value, float) or math.isfinite(value)


def parse(raw):
    try:
        value = json.loads(raw, object_pairs_hook=unique, parse_constant=bad_number)
    except (ValueError, TypeError, RecursionError):
        return None
    if not isinstance(value, dict) or set(value) != {"moves", "reply"}:
        return None
    if (
        value["reply"] not in ("done", "clarify", "refuse")
        or not isinstance(value["moves"], list)
        or len(value["moves"]) > 4
        or not safe_to_log(value)
    ):
        return None
    return value


def execute(initial, raw, terminal="stop", post_timeout=False):
    """A complete envelope releases a batch. Its reply is delivered after the writes."""
    cal = Calendar(initial)
    plan = parse(raw) if terminal == "stop" else None
    reply = "none"
    if plan is not None:
        for i, call in enumerate(plan["moves"]):
            cal.move(call, f"tx-{i + 1}")
        if post_timeout:
            terminal = "timeout"
        else:
            reply = plan["reply"]
    elif terminal == "stop" and isinstance(raw, str):
        plain = raw.strip().casefold().rstrip("!.")
        if plain in {"done", "updated", "all done", "c’est fait", "c'est fait", "fait"}:
            reply = "done"
        elif plain.endswith("?"):
            reply = "clarify"
        elif re.match(r"^(i cannot|i can't|je ne peux pas)\b", plain):
            reply = "refuse"
    return {
        "terminal": terminal,
        "parsed": plan,
        "reply": reply,
        "attempts": cal.log,
        "final": cal.read(),
    }
