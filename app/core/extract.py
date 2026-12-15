"""Facts a person told QWELL, from one message (T12). Owner: B.

    from app.core.extract import facts_from_message
    facts = facts_from_message("P-ALEX", event)   # event from /story/alex, /test-inbox, or a signup message

Rules run first (skip non-person and survey messages, strip PII header lines, read "N minutes a week",
skills, remote-only, access needs and Spanish), so the facts still make sense when Claude is paused;
Claude fills in the rest through shared.llm; every fact is checked against the message before it is kept.
"""
from __future__ import annotations

import datetime as dt
import json
import re
import sys

from app.contract import PURPOSES, Fact

KEYS = ("availability_minutes_per_week", "skills", "language", "remote_only", "accessibility",
        "paused_until", "interest", "giving_interest", "contact_pause")
PAUSABLE = tuple(p for p in PURPOSES if p != "direct_reply")
CLAUDE_WINS = {"skills", "accessibility"}  # richer from Claude; the rules are the fallback

SKIP_KINDS = {"gift", "receipt_sent", "task_offered", "thank_you", "appeal_sent", "program_update_received",
              "survey_mention"}
SKIP_SENDERS = {"platform", "qwell"}
SKIP_CHANNELS = {"platform"}
RESEARCH = re.compile(r"\b(survey|surveys|research|questionnaire|study)\b", re.I)
PII = re.compile(r"^\s*(Name|Email|Phone|ZIP|Pronouns|Donor|Address)\s*:.*$", re.I | re.M)
PAUSE_WORDS = re.compile(r"\b(pause|stop|unsubscribe|opt out|no more|don'?t send|not to send|wait|hold off|"
                         r"take me off|remove me)\b", re.I)

WORDS = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "ten": 10, "fifteen": 15,
         "twenty": 20, "thirty": 30, "forty": 40, "forty-five": 45, "sixty": 60, "half an": 0.5}
_NUM = r"(\d+(?:\.\d+)?|half an|forty-five|an?|one|two|three|four|five|ten|fifteen|twenty|thirty|forty|sixty)"
FUNDRAISING_PAUSE = re.compile(r"\b(?:pause|stop|no more|unsubscribe me from|don'?t send)\b[^.!?\n]{0,30}?"
                               r"\b(?:fundraising|donation|appeal)s?(?: emails?| appeals?| asks?)?", re.I)
AVAIL = re.compile(_NUM + r"\s+(minutes?|mins?|hours?|hrs?)\s+(?:a|per|each|every)\s+week", re.I)

# Rules-only facts (T46), so the no-Claude path still tells people apart. Canonical names match the
# skills column of /org/opportunities.
SKILL_WORDS = [
    ("editing", r"proof-?read\w*|copy-?edit\w*|edit(?:ing|or|ors)?|catching typos"),
    ("writing", r"writing|writer|copywriting"),
    ("translation", r"translat\w*|traduc\w*|bilingual|interpret(?:er|ing)"),
    ("spanish", r"spanish|español|espanol"),
    ("spreadsheets", r"spreadsheets?|excel|google sheets"),
    ("data entry", r"data[- ]entry|entering data"),
    ("photography", r"photograph\w*|photos?|camera"),
    ("design", r"(?:graphic )?design\w*|canva|figma"),
    ("social media", r"social media|instagram|tiktok"),
    ("research", r"fact-?check\w*"),
    ("greeting people", r"greet\w*|sign-in table|welcome table|tabling|talking to strangers"),
    ("event setup", r"event setup|setting up (?:events|tables|chairs)|block part(?:y|ies)|haul tables|eventos"),
    ("driving", r"driv(?:e|er|ing)|hatchback|truck|my car"),
]
SKILL_RES = [(name, re.compile(rf"\b(?:{pat})\b", re.I)) for name, pat in SKILL_WORDS]
REMOTE = re.compile(r"\b(?:online|remote(?:ly)?|from home|from my laptop|(?:can'?t|cannot|no) (?:do )?in-person)\b", re.I)
WORK_REMOTE = re.compile(r"\bwork(?:ing)?\s+$", re.I)  # "I work from home" is about their job, not ours
ACCESS = re.compile(r"\b(?:step-free|wheelchair|seated)\b", re.I)
SPANISH = {"hablo", "español", "inglés", "puedo", "traducir", "ayudar", "quiero", "tengo", "gracias", "hola",
           "los", "las", "por", "para", "con", "que", "una", "mañana", "sábados", "familias", "recursos",
           "salud", "vivienda", "hablan", "eventos", "folletos", "también", "pero", "muy"}
INTERESTS_LINE = re.compile(r"^\s*Interests?\s*:", re.I)  # what they'd like to hear about, not what they can do
LABEL = re.compile(r"^\s*[A-Z][A-Za-z' ]{0,30}:\s*")

SYSTEM = ("You read one message a person sent to QWELL, a volunteer-run LGBTQIA+ nonprofit, and list only "
          "the facts that change how QWELL should work with them. Return JSON only: a list of objects "
          '{"key", "value", "quote"}. Allowed keys:\n'
          "- availability_minutes_per_week: integer minutes PER WEEK, only if they state a weekly amount\n"
          "- skills: list of short lowercase words (e.g. [\"editing\", \"spreadsheets\"])\n"
          "- language: ISO 639-1 code of the language they wrote in or asked for, only if not English\n"
          "- remote_only: true, only if they can only help from home / online\n"
          "- accessibility: short text, an access need they stated\n"
          "- paused_until: ISO date (YYYY-MM-DD) they asked QWELL to wait until; resolve months against the "
          "message date (\"until January\" = the first of the next January)\n"
          "- interest: short text, what they want to help with or hear about\n"
          "- giving_interest: short text about wanting to give more or less; never invent an amount\n"
          f"- contact_pause: one of {', '.join(PAUSABLE)}; only a kind of message they asked QWELL to stop or "
          "pause (one object per purpose). Never pause something they say they still want.\n"
          "`quote` must be copied exactly from the message, as short as possible. "
          "Never record anything about surveys, research participation, health, identity or money already given. "
          "If nothing changes, return [].")


def _norm(s):
    return re.sub(r"\s+", " ", s or "").strip().lower()


def _source(message):
    return message.get("event_id") or message.get("message_id") or ""


def _when(message):
    return message.get("at") or message.get("received_at") or ""


def _skip(message):
    """True if the message is not from the person, carries no facts, or is about research."""
    if message.get("kind") in SKIP_KINDS:
        return True
    if (message.get("from") or "").lower() in SKIP_SENDERS or message.get("channel") in SKIP_CHANNELS:
        return True
    if (message.get("from_email") or "").startswith("no-reply"):
        return True
    return bool(RESEARCH.search(message.get("body") or ""))


def _rule_availability(body):
    """(minutes, quote) from 'about 40 minutes a week' / 'an hour a week', or None."""
    m = AVAIL.search(body)
    if not m:
        return None
    n = m.group(1).lower()
    n = float(n) if n[0].isdigit() else WORDS[n]
    mins = int(round(n * (60 if m.group(2).lower().startswith("h") else 1)))
    return (mins, m.group(0)) if mins > 0 else None


def _about_me(body):
    """Lines that describe the person (skips a signup form's Interests line)."""
    return [ln for ln in body.splitlines() if ln.strip() and not INTERESTS_LINE.match(ln)]


def _sentence(line, start, end, whole=True):
    """The sentence(s) of `line` around [start, end) (or up to `end` if not whole), without a 'Label:'
    prefix: always an exact substring of the line."""
    a = max(line.rfind(c, 0, start) for c in ".!?") + 1
    ends = [i for i in (line.find(c, max(end - 1, start)) for c in ".!?") if i != -1]
    b = (min(ends) + 1 if ends else len(line)) if whole else end
    text = line[a:b]
    return LABEL.sub("", text, count=1).strip() if a == 0 else text.strip()


def _rule_skills(lines):
    """(skills, quote): canonical skill names found, quoted from the line that names the most."""
    found, best = [], (0, "")
    for ln in lines:
        hits = [(n, m) for n, rx in SKILL_RES for m in [rx.search(ln)] if m]
        found += [n for n, _ in hits]
        if len(hits) > best[0]:
            best = (len(hits), _sentence(ln, min(m.start() for _, m in hits), max(m.end() for _, m in hits)))
    return (list(dict.fromkeys(found)), best[1]) if found else None


def _rule_remote(lines):
    for ln in lines:
        for m in REMOTE.finditer(ln):
            if not WORK_REMOTE.search(ln[:m.start()]):
                return _sentence(ln, m.start(), m.end(), whole=False)
    return None


def _rule_access(lines):
    for ln in lines:
        m = ACCESS.search(ln)
        if m:
            return _sentence(ln, m.start(), m.end())
    return None


def _rule_spanish(body):
    """A quote in Spanish if the message is clearly written in Spanish, else None."""
    if len(SPANISH & set(re.findall(r"\w+", body.lower()))) < 4:
        return None
    for ln in body.splitlines():
        for m in re.finditer(r"[^.!?]+[.!?]*", ln):
            if len(SPANISH & set(re.findall(r"\w+", m.group(0).lower()))) >= 2:
                return _sentence(ln, m.start(), m.end())
    return None


def _rules(person_ref, message, body):
    out = []
    src, at = _source(message), _when(message)
    lines = _about_me(body)
    sk = _rule_skills(lines)
    if sk and sk[1]:
        out.append(Fact(person_ref, "skills", sk[0], src, sk[1], at))
    q = _rule_remote(lines)
    if q:
        out.append(Fact(person_ref, "remote_only", True, src, q, at))
    q = _rule_access(lines)
    if q:
        out.append(Fact(person_ref, "accessibility", q[:160], src, q, at))
    q = _rule_spanish(body)
    if q:
        out.append(Fact(person_ref, "language", "es", src, q, at))
    av = _rule_availability(body)
    if av:
        out.append(Fact(person_ref, "availability_minutes_per_week", av[0], _source(message), av[1], _when(message)))
    m = FUNDRAISING_PAUSE.search(body)
    if m:
        out.append(Fact(person_ref, "contact_pause", "fundraising_appeals", _source(message), m.group(0), _when(message)))
    return out


def _coerce(key, val, quote, body, at):
    """The value in its contract type, or None to drop it."""
    from shared.llm import unverified_numbers
    if key == "availability_minutes_per_week":
        try:
            val = int(val)
        except (TypeError, ValueError):
            return None
        return val if 0 < val <= 2400 and not unverified_numbers(str(val), body) else None
    if key == "skills":
        items = val if isinstance(val, list) else re.split(r"[,;/]| and ", str(val))
        items = [re.sub(r"\s+", " ", str(s)).strip().lower() for s in items]
        items = [s for s in items if s and len(s) <= 30]
        return list(dict.fromkeys(items)) or None
    if key == "language":
        val = str(val).strip().lower()[:2]
        return val if re.fullmatch(r"[a-z]{2}", val) and val != "en" else None
    if key == "remote_only":
        return True if val is True or str(val).lower() == "true" else None
    if key == "paused_until":
        try:
            d = dt.date.fromisoformat(str(val)[:10])
            start = dt.date.fromisoformat(at[:10]) if at else None
        except ValueError:
            return None
        if start and not (start < d <= start + dt.timedelta(days=400)):
            return None
        return d.isoformat()
    if key == "contact_pause":
        val = str(val).strip()
        return val if val in PAUSABLE and PAUSE_WORDS.search(quote) else None
    # accessibility / interest / giving_interest: short text, no numbers the person didn't say
    val = re.sub(r"\s+", " ", str(val)).strip()
    if not val or unverified_numbers(val, body):
        return None
    return val[:160]


def _claude(person_ref, message, body):
    from shared.llm import ask_json
    at = _when(message)
    prompt = f"Message date: {at[:10] or 'unknown'}\nMessage:\n{body}"
    rows = ask_json(prompt, SYSTEM, tag="b_extract", max_tokens=800)
    out = []
    for r in rows if isinstance(rows, list) else []:
        if not isinstance(r, dict):
            continue
        key, quote = r.get("key"), str(r.get("quote") or "").strip()
        if key not in KEYS or not quote or _norm(quote) not in _norm(body) or RESEARCH.search(quote):
            continue
        val = _coerce(key, r.get("value"), quote, body, at)
        if val is not None:
            out.append(Fact(person_ref, key, val, _source(message), quote, at))
    return out


def facts_from_message(person_ref: str, message: dict) -> list[Fact]:
    """Facts the person stated in one message; [] for platform/QWELL/survey messages."""
    if _skip(message):
        return []
    body = PII.sub("", message.get("body") or "").strip()
    if not body:
        return []
    rules, claude = _rules(person_ref, message, body), []
    try:
        claude = _claude(person_ref, message, body)
    except Exception as e:  # paused, offline, bad JSON: keep the rule-based facts
        print(f"[extract] Claude step failed for {_source(message)}: {e!r}; rules only", file=sys.stderr)
    rule_skills = next((f.value for f in rules if f.key == "skills"), [])
    for f in claude:  # Claude's skills win, topped up with the rules' canonical names so matching still works
        if f.key == "skills":
            f.value = list(dict.fromkeys(list(f.value) + rule_skills))
    facts = [f for f in claude if f.key in CLAUDE_WINS] + rules + [f for f in claude if f.key not in CLAUDE_WINS]
    seen, out = set(), []
    for f in facts:  # one fact per key (per purpose for contact_pause); rules win except for CLAUDE_WINS
        k = (f.key, f.value) if f.key == "contact_pause" else f.key
        if k not in seen:
            seen.add(k)
            out.append(f)
    return out
