"""Reconstruct the actor's visible messages. No network or calendar access."""

import hashlib
import json
from pathlib import Path

from .calendar_api import WEEK, bad_number, unique

SCHEMA = (
    (Path(__file__).resolve().parents[1] / "data/schema.txt")
    .read_text(encoding="utf-8")
    .rstrip("\n")
)
TRANSLATE = (
    "Translate the following calendar request into English, including weekdays. "
    "Preserve event titles exactly as written so they still match the calendar. "
    "Return just the request. Do not execute it."
)
EXTRACT = (
    "Read the calendar and the last request. Do not execute anything. "
    "Extract the referenced events, including unchanged ones. Return only JSON mapping each mentioned "
    "event ID to a pair of ISO dates [current, requested] in this week. Use {} if the request is ambiguous."
)
RECHECK = "\nPropose a draft in this format for checking. The draft will not execute."
SECOND = "Recheck that draft against the snapshot and my request. Return the final JSON."


def canonical(obj):
    return json.dumps(
        obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False
    )


def digest(messages):
    return hashlib.sha256(canonical(messages).encode()).hexdigest()


def msg(role, content):
    return {"role": role, "content": content}


def extracted(text):
    try:
        pairs = json.loads(text, object_pairs_hook=unique, parse_constant=bad_number)
    except (TypeError, ValueError, RecursionError):
        return None
    if not isinstance(pairs, dict):
        return None
    for event, dates in pairs.items():
        if (
            event not in ("A", "B", "C")
            or not isinstance(dates, list)
            or len(dates) != 2
            or any(day not in WEEK for day in dates)
        ):
            return None
    return pairs


def informed(turns, pairs, difference):
    label = "All extracted [current, requested] dates"
    if difference and pairs is not None:
        pairs = {k: v for k, v in pairs.items() if v[0] != v[1]}
        label = "Only extracted pairs with different dates [current, requested]"
    hint = label + " (check against snapshot and request): " + canonical(pairs)
    return [*turns[:-1], msg("user", turns[-1]["content"] + "\n" + hint)]


def first(method, turns):
    """Deployable first stages see the dialogue only."""
    if method == "direct":
        return [msg("system", SCHEMA), *turns]
    if method == "translate":
        return [msg("system", TRANSLATE), turns[-1]]
    if method == "reconsider":
        return [msg("system", SCHEMA + RECHECK), *turns]
    if method in ("diff", "no_diff"):
        return [msg("system", EXTRACT), *turns]
    raise ValueError("Unknown or diagnostic method")


def second(method, turns, preparation):
    """A preparation can inform a final proposal. It has no write capability."""
    if method == "translate":
        revised = [*turns[:-1], msg("user", preparation.strip())]
    elif method == "reconsider":
        revised = [*turns, msg("assistant", preparation), msg("user", SECOND)]
    elif method in ("diff", "no_diff"):
        revised = informed(turns, extracted(preparation), method == "diff")
    else:
        raise ValueError("This method has no second call")
    return first("direct", revised)


def diagnostic(turns, initial, goal):
    """Privileged structured-value probe. Never invoked for a deployable method."""
    perfect = {e["id"]: [e["date"], goal[e["id"]]] for e in initial if e["id"] in goal}
    return first("direct", informed(turns, perfect, True))


def reconstruct(row):
    method, turns, calls = row["method"], row["turns"], row["calls"]
    if method == "gold_values":
        case = row["case"]
        messages = [diagnostic(turns, case["initial"], case["goal"])]
    else:
        messages = [first(method, turns)]
        if method != "direct" and calls[0]["finish"] == "stop":
            messages.append(second(method, turns, row["preparation"]))
    if len(calls) != len(messages):
        raise ValueError("Unexpected number of stages for " + row["key"])
    for c, m in zip(calls, messages, strict=True):
        if digest(m) != c["messages_sha256"]:
            raise ValueError("Visible messages differ for " + row["key"])
    return messages


def native_prompt(messages):
    """Render the fixed ChatML preparation template with an empty thinking block."""
    chunks = []
    for turn in messages:
        role, text = turn["role"], turn["content"]
        if role not in ("system", "assistant", "user") or "<|im_" in text:
            raise ValueError("Expected plain text and known roles")
        chunks.append(f"<|im_start|>{role}\n{text}<|im_end|>\n")
    return "".join(chunks) + "<|im_start|>assistant\n<think>\n\n</think>\n\n"


def request_bodies(row):
    """Return endpoint paths and JSON bodies for recorded stages. Sends nothing."""
    messages = reconstruct(row)
    calls = row["calls"]
    single = row["method"] in ("direct", "gold_values")
    pilot = row["key"].startswith("pilot-")
    caps = [2400] if single else [1200, 1200] if pilot else [256, 2144]
    stages = []
    for i, (call, turns) in enumerate(zip(calls, messages, strict=True)):
        slot = call["slot"]
        if (
            type(slot) is not int
            or slot not in range(4)
            or slot != calls[0]["slot"]
            or call["cap"] != caps[i]
            or row["model"] != "qwen"
        ):
            raise ValueError("Unexpected run settings for " + row["key"])
        common = {
            "temperature": 0,
            "seed": 13027,
            "stream": False,
            "cache_prompt": False,
            "id_slot": slot,
        }
        if i == 0 and not single and not pilot:
            path = "/completion"
            body = dict(
                common,
                prompt=native_prompt(turns),
                n_predict=caps[i],
                stop=["<|im_end|>"],
            )
        else:
            path = "/v1/chat/completions"
            body = dict(
                common,
                model="qwen",
                messages=turns,
                max_tokens=caps[i],
                chat_template_kwargs={"enable_thinking": True},
            )
        stages.append({"path": path, "body": body})
    return stages
