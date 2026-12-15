"""Tolerant JSON from Claude for app/core (owner B).

    ask_json(prompt, system, tag=..., max_tokens=...) -> list | dict   raises ValueError if still not JSON
    parse(text) -> list | dict

Accepts a ```json fence, prose before or after the JSON, or JSON followed by notes. If the first
reply still isn't JSON (often cut off at max_tokens), asks once more for the JSON alone with more room.
"""
from __future__ import annotations

import json
import re

_FENCE = re.compile(r"```(?:json)?\s*(.*?)```", re.S)
_DEC = json.JSONDecoder()


def parse(text):
    text = (text or "").strip()
    m = _FENCE.search(text)
    for candidate in ([m.group(1).strip()] if m else []) + [text]:
        try:
            return json.loads(candidate)
        except ValueError:
            pass
    for i, ch in enumerate(text):  # first decodable [ or { anywhere in the reply
        if ch in "[{":
            try:
                return _DEC.raw_decode(text, i)[0]
            except ValueError:
                continue
    raise ValueError(f"no JSON in reply: {text[:80]!r}")


def ask_json(prompt, system=None, *, tag="", max_tokens=800):
    from shared.llm import ask
    try:
        return parse(ask(prompt, system, tag=tag, max_tokens=max_tokens))
    except ValueError:
        again = prompt + "\n\nReply with the JSON only: no other text, no code fence."
        return parse(ask(again, system, tag=tag, max_tokens=max_tokens * 2))
