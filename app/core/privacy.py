"""Keep research and survey participation out of relationship records (owner B).

    screen(text) -> (is_research: bool, how: str)   rules first; borderline text goes to the judge
    participation(text) -> bool                     the local rule alone (no model)
    redact(text) -> str                             what the judge is allowed to see

Clear participation ("I filled out the GREATER survey") is caught locally. Text that only mentions
research or a study in passing ("Research and fact-checking" as a skill) goes to an anonymized
judge: personal details are removed locally and only the sentences with the trigger word are sent.
If the judge is unsure, paused or unreachable, the text is treated as research (fail closed).
"""
from __future__ import annotations

import re

# Clear participation: never needs a model.
PARTICIPATION = re.compile(
    r"\b(surveys?|questionnaires?|wellbeing study|well-being study|focus group|"
    r"research (study|studies|participant|participation|panel|interview)|"
    r"(took|take|taking|filled|fill|filling|completed|complete|answered|answer|did|joined|join|signed up for)"
    r"\b[^.!?\n]{0,30}\b(part in )?(the |a |your |that )?(research|study|studies)\b)", re.I)
# Mentions that could go either way.
MENTION = re.compile(r"\b(research|researching|study|studies)\b", re.I)

_PII_LINE = re.compile(r"^\s*(Name|Email|Phone|ZIP|Pronouns|Donor|Address)\s*:.*$", re.I | re.M)
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")
_PHONE = re.compile(r"\+?\d[\d\s().-]{7,}\d")
_URL = re.compile(r"https?://\S+|www\.\S+", re.I)
_ZIP = re.compile(r"\b\d{5}(-\d{4})?\b")
_ID = re.compile(r"\b(SU|P|V|D|AX|MSG)-[A-Z0-9-]+\b")
_SENT = re.compile(r"[^.!?\n]+[.!?]?")

JUDGE_SYSTEM = (
    "You check one or two anonymized sentences a person wrote to a volunteer-run nonprofit. Decide whether "
    "the writer is talking about their own participation in a survey, research study or questionnaire "
    "(taking part, their answers, or how they felt answering), or only mentions research in another way "
    "(offering research as a skill, an interest, their job, reading about research). "
    'Return JSON only: {"label": "participation" | "other" | "unsure"}. If in doubt, answer "unsure".')


def participation(text):
    return bool(PARTICIPATION.search(text or ""))


def redact(text):
    t = _PII_LINE.sub("", text or "")
    for pat, tag in ((_EMAIL, "[email]"), (_URL, "[link]"), (_PHONE, "[phone]"), (_ZIP, "[zip]"), (_ID, "[id]")):
        t = pat.sub(tag, t)
    sentences = [s.strip() for s in _SENT.findall(t) if MENTION.search(s)]
    return " ".join(sentences)[:400]


def judge(snippet):
    """'participation' | 'other' | 'unsure' for an already-redacted snippet."""
    from app.core.llmjson import ask_json
    out = ask_json(f"Sentences:\n{snippet}", JUDGE_SYSTEM, tag="b_privacy_judge", max_tokens=200)
    label = str(out.get("label", "")).lower() if isinstance(out, dict) else ""
    return label if label in ("participation", "other", "unsure") else "unsure"


def screen(text):
    if participation(text):
        return True, "rule: survey or research participation"
    if not MENTION.search(text or ""):
        return False, "no research mention"
    snippet = redact(text)
    if not snippet:
        return True, "judge skipped: nothing left after redaction (held back to be safe)"
    try:
        label = judge(snippet)
    except Exception as e:  # paused, offline, bad reply: fail closed
        return True, f"judge unavailable ({type(e).__name__}); held back to be safe"
    if label == "other":
        return False, "judge: research mentioned as a skill or interest, not participation"
    return True, f"judge: {label}; held back to be safe"
