#!/usr/bin/env python3
"""The team's one way to call Claude.

    from shared.llm import ask, unverified_numbers
    text = ask("Draft a thank-you for this gift: ...", system="You write for QWELL...", tag="thankyou")
    bad = unverified_numbers(text, source_json)   # numbers Claude wrote that aren't in the data

What it does for every call:
  * Pause switch: if a file named PAUSED exists at the repo root, or QWELL_PAUSE=1, it raises
    Paused and sends nothing. This is the "single step that stops every agent action".
  * Privacy guard: refuses to send a payload containing `member_ref`, a DEMO_PRIVATE_ survey
    marker or an answer-keys path (all instant-fail items on the judging card).
  * Logs model, tokens and estimated cost to runs/llm_usage.jsonl (local, untracked).

Settings (environment):
  QWELL_MODEL   default claude-opus-5-5. claude-haiku-5-5 is ~40x cheaper; try it on your task
                and keep it if the output is good enough (judges ask the monthly cost).
  QWELL_EFFORT  optional: low | medium | high
  QWELL_LLM_CACHE  on (default: reuse an identical earlier call from cache/llm/, cheaper while
                developing) | fallback (always call live; use the cache only if the call fails:
                use this for the demo) | off

CLI:
  python shared/llm.py ping      # one tiny call, proves credentials work
  python shared/llm.py report    # totals for SUBMISSION.md section 4

Credentials: `ant auth login`, or ANTHROPIC_API_KEY in the environment. Never in code.
"""
import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
USAGE_LOG = ROOT / "runs" / "llm_usage.jsonl"
CACHE_DIR = ROOT / "cache" / "llm"  # committed for the demo path, so the demo laptop has a fallback
PAUSE_FILE = ROOT / "PAUSED"

DEFAULT_MODEL = "claude-opus-5-5"
# USD per million tokens (input, output), list prices from starter/README.md.
PRICES = {
    "claude-opus-5-5": (4.00, 20.00),
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-haiku-5-5": (0.10, 0.50),
}
# Models that accept the server-side refusal fallback (Haiku 5.5 doesn't).
FALLBACK_MODELS = {"claude-opus-5-5", "claude-sonnet-5-5"}

FORBIDDEN = [
    (re.compile(r"\bmember_ref\b"), "member_ref is identifying and must stay on this machine"),
    (re.compile(r"DEMO_PRIVATE_\d+"), "a survey marker (confidential answer) must never reach a model"),
    (re.compile(r"answer[-_]keys"), "answer-key content must never go in a prompt"),
]


class Paused(RuntimeError):
    pass


class PrivacyBlocked(ValueError):
    pass


class Refused(RuntimeError):
    pass


def is_paused():
    return PAUSE_FILE.exists() or os.environ.get("QWELL_PAUSE") == "1"


def check_payload(*parts):
    blob = "\n".join(p if isinstance(p, str) else json.dumps(p, default=str) for p in parts if p)
    for pattern, why in FORBIDDEN:
        if pattern.search(blob):
            raise PrivacyBlocked(f"Not sent to Claude: {why}.")


def cost_usd(model, input_tokens, output_tokens):
    pin, pout = PRICES.get(model, PRICES[DEFAULT_MODEL])
    return (input_tokens * pin + output_tokens * pout) / 1_000_000


def _log(entry):
    USAGE_LOG.parent.mkdir(exist_ok=True)
    with USAGE_LOG.open("a") as f:
        f.write(json.dumps(entry) + "\n")


_client = None
_name = None


def _who():
    global _name
    if _name is None:
        import subprocess
        git_name = subprocess.run(["git", "config", "user.name"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
        _name = os.environ.get("TEAM_MEMBER") or git_name.split(" ")[0] or os.environ.get("USER", "?")
    return _name


def _get_client():
    global _client
    if _client is None:
        import anthropic  # imported lazily so the rest of the repo runs without it
        _client = anthropic.Anthropic(timeout=20.0, max_retries=1)  # fail fast so cache fallback saves the demo (T52)
    return _client


def ask(prompt, system=None, *, model=None, max_tokens=16000, effort=None, tag="", return_usage=False):
    """Send one user message; return Claude's text (and a usage dict if return_usage=True)."""
    if is_paused():
        raise Paused("QWELL agents are paused (PAUSED file or QWELL_PAUSE=1). Nothing was sent.")
    check_payload(system, prompt)

    model = model or os.environ.get("QWELL_MODEL", DEFAULT_MODEL)
    effort = effort or os.environ.get("QWELL_EFFORT")
    messages = prompt if isinstance(prompt, list) else [{"role": "user", "content": prompt}]
    kwargs = dict(model=model, max_tokens=max_tokens, messages=messages)
    if system:
        kwargs["system"] = system
    if effort:
        kwargs["output_config"] = {"effort": effort}

    mode = os.environ.get("QWELL_LLM_CACHE", "on")
    key = hashlib.sha256(json.dumps(kwargs, sort_keys=True, default=str).encode()).hexdigest()[:20]
    cache_file = CACHE_DIR / f"{tag or 'call'}-{key}.json"
    if mode == "on" and cache_file.exists():
        return _from_cache(cache_file, tag, return_usage)

    client = _get_client()
    t0 = time.time()
    try:
        if model in FALLBACK_MODELS:
            # If Claude declines, the API retries on a fallback model in the same call.
            response = client.beta.messages.create(
                betas=["server-side-fallback-2026-07-01"], fallbacks="default", **kwargs
            )
        else:
            response = client.messages.create(**kwargs)
    except Exception:
        if mode == "fallback" and cache_file.exists():
            print(f"[shared/llm.py] live call failed; using cached response {cache_file.name}", file=sys.stderr)
            return _from_cache(cache_file, tag, return_usage)
        raise
    elapsed = round(time.time() - t0, 2)

    u = response.usage
    usage = dict(
        ts=time.strftime("%Y-%m-%dT%H:%M:%S"),
        who=_who(),
        tag=tag,
        model=response.model,
        input_tokens=u.input_tokens,
        output_tokens=u.output_tokens,
        cost_usd=round(cost_usd(model, u.input_tokens, u.output_tokens), 6),
        seconds=elapsed,
        stop_reason=response.stop_reason,
    )
    _log(usage)

    if response.stop_reason == "refusal":
        raise Refused("Claude declined this request. Hand it to a person.")
    text = "".join(b.text for b in response.content if b.type == "text").strip()
    if response.stop_reason == "max_tokens":
        text += "\n\n[cut off at max_tokens]"
    if mode != "off":
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        cache_file.write_text(json.dumps({"text": text, "usage": usage}, indent=1))
    return (text, usage) if return_usage else text


def _from_cache(path, tag, return_usage):
    saved = json.loads(path.read_text())
    usage = dict(saved["usage"], ts=time.strftime("%Y-%m-%dT%H:%M:%S"), tag=tag, cached=True,
                 cost_usd=0.0, seconds=0.0)
    _log(usage)
    return (saved["text"], usage) if return_usage else saved["text"]


def ask_json(prompt, system=None, **kw):
    """ask() and parse the reply as JSON (tolerates a ```json fence). Raises ValueError if it isn't."""
    text = ask(prompt, system, **kw)
    m = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    return json.loads(m.group(1) if m else text)


def numbers(text):
    """Every number in a piece of text, with thousands separators and $ removed."""
    return {n.replace(",", "") for n in re.findall(r"\d[\d,]*(?:\.\d+)?", text)}


def unverified_numbers(text, *sources):
    """Numbers in `text` that appear in none of `sources` (str or JSON-able). Empty set = all checked."""
    known = set()
    for s in sources:
        known |= numbers(s if isinstance(s, str) else json.dumps(s, default=str))
    return numbers(text) - known


def report():
    if not USAGE_LOG.exists():
        print("No calls logged yet (runs/llm_usage.jsonl).")
        return
    rows = [json.loads(l) for l in USAGE_LOG.read_text().splitlines() if l.strip()]
    hits = sum(1 for r in rows if r.get("cached"))
    rows = [r for r in rows if not r.get("cached")]  # cost per call = live calls only
    if hits:
        print(f"({hits} cache hits not counted below)")
    if not rows:
        return
    by = {}
    for r in rows:
        k = (r.get("tag") or "-", r["model"])
        a = by.setdefault(k, [0, 0, 0, 0.0])
        a[0] += 1; a[1] += r["input_tokens"]; a[2] += r["output_tokens"]; a[3] += r["cost_usd"]
    print(f"{'tag':<20} {'model':<22} {'calls':>5} {'in/call':>8} {'out/call':>8} {'$/call':>8} {'$ total':>8}")
    for (tag, model), (n, i, o, c) in sorted(by.items()):
        print(f"{tag:<20} {model:<22} {n:>5} {i // n:>8} {o // n:>8} {c / n:>8.4f} {c:>8.4f}")
    total = sum(r["cost_usd"] for r in rows)
    print(f"\n{len(rows)} calls, ${total:.4f} total. Multiply $/call by monthly volume for SUBMISSION.md section 4.")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "report"
    if cmd == "ping":
        os.environ["QWELL_LLM_CACHE"] = "off"  # a ping must prove the credentials, never hit the cache
        try:
            text, usage = ask("Reply with the single word: ready", tag="ping", max_tokens=1000, return_usage=True)
        except Paused as e:  # T53: on camera, say it plainly; no traceback
            print(f"PAUSED: {e}")
            sys.exit(1)
        print(text, usage)
    elif cmd == "report":
        report()
    else:
        print(__doc__)
