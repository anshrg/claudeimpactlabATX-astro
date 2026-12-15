"""Pick one first task that fits a person (T13, owner B).

    offer_for(person, opportunities) -> Offer | None   pure: never posts, safe to call repeatedly
    options_for(person, opportunities) -> list[dict]   [Option A "start now", Option B "uses your skills"]
    ask_line(offer) -> str                             closing line: "Reply 1 or 2 ..." or "Reply yes ..."
    record(offer, person) -> (ok, reason)              POST /org/assignments (nothing is sent)

How we match (team decision, ochase10): effort before skill. Option A is the smallest-effort task
the person can do now; Option B is the best use of their skills, offered only when it's different.
Open-door tasks go to anyone; skilled tasks only to people who mentioned the skill.

Set QWELL_MATCH_LLM=0 to skip Claude and use the template reason (faster for big batches).
"""
from __future__ import annotations

import datetime as dt
import os
import re
import sys
from dataclasses import asdict

from app.contract import Offer, Person
from shared import mock

AVAIL, SKILLS = "availability_minutes_per_week", "skills"
NO_SKILL = {"none needed", "none", ""}

# The team's call on what needs skill. A task is open-door when all its skills are here,
# unless it's listed in SKILLED_TASKS; OPEN_DOOR_TASKS opens a task whatever its skill column says.
OPEN_DOOR_SKILLS = {"none needed", "greeting people", "event setup", "data entry", "spreadsheets"}
OPEN_DOOR_TASKS = {"OPP-103", "OPP-306",            # check a few listings against a checklist
                   "OPP-201", "OPP-203", "OPP-504"}  # read a page and flag anything unclear
SKILLED_TASKS = {"OPP-108",                          # grant text: careful proofreading
                 "OPP-501", "OPP-502"}               # health and housing info people rely on
RUSHED_DAYS = 2  # a task due within this many days isn't a calm first task

SYSTEM = ("You write for QWELL, an Austin LGBTQIA+ nonprofit. Voice: warm, plain, direct, talking to one "
          "person as \"you\". Write ONE sentence (under 45 words) saying why this volunteer task fits them. "
          "Quote their own words exactly, in double quotes, and say when they told us using the date label "
          "given (for example: You told us on Nov 24 ...). Use no number that isn't in the input. "
          "No greeting, no sign-off, no emoji. Reply with the sentence only.")


# ------------------------------------------------------------------ helpers

def _fd(f):
    return f if isinstance(f, dict) else asdict(f)


def _latest(p: Person, key):
    for f in reversed(p.facts or []):
        f = _fd(f)
        if f.get("key") == key:
            return f
    return None


def _clock_date():
    return dt.datetime.fromisoformat(mock.get("/clock")["now"]).date()


def _date(s):
    try:
        return dt.date.fromisoformat(str(s)[:10])
    except ValueError:
        return None


def _label(iso):
    d = _date(iso)
    return f"{d:%b} {d.day}" if d else ""


def _skills(value):
    if not value:
        return set()
    if isinstance(value, str):
        value = re.split(r"[;,/]| and ", value)
    return {str(s).strip().lower() for s in value if str(s).strip()}


def _overlap(mine, theirs):
    """Count opportunity skills the person has (loose match: 'edit' ~ 'editing')."""
    return sum(1 for t in theirs if any(t in m or m in t for m in mine))


def _truthy(v):
    return bool(v) and str(v).strip().lower() not in ("false", "no", "none", "0")


def is_paused(p: Person, today: dt.date) -> bool:
    """True if the person asked us to hold volunteer asks as of `today`."""
    until = _date(p.current("paused_until") or "")
    if until and until > today:
        return True
    pause = p.current("contact_pause")
    return pause == "volunteer_asks" or (isinstance(pause, list) and "volunteer_asks" in pause)


# ------------------------------------------------------------------ choose

def open_door(o) -> bool:
    if o["opp_id"] in SKILLED_TASKS:
        return False
    if o["opp_id"] in OPEN_DOOR_TASKS:
        return True
    return _skills(o.get("skills")) <= OPEN_DOOR_SKILLS


def _remote(o):
    return o.get("remote_ok") in (True, "True", "true", 1)


def _eligible(p: Person, opps, today):
    """(opportunity, skill overlap) for every open task this person may take right now."""
    mins = p.current(AVAIL)
    mins = int(mins) if mins not in (None, "") else None
    must_remote = _truthy(p.current("remote_only")) or _truthy(p.current("accessibility"))
    mine = _skills(p.current(SKILLS))
    out = []
    for o in opps:
        if o.get("status", "open") != "open":
            continue
        due = _date(o.get("due") or "")
        if due and due < today:
            continue
        if mins is not None and int(o.get("minutes_needed") or 0) > mins:
            continue
        if must_remote and not _remote(o):
            continue
        hit = _overlap(mine, _skills(o.get("skills")) - NO_SKILL)
        if not open_door(o) and not hit:
            continue  # skilled work only for people who told us they have the skill
        out.append((o, hit))
    return out


def _start_now_key(o, hit, today):
    """Option A: least effort, doable now (from home, any time), not rushed; skill only breaks ties."""
    due = _date(o.get("due") or "") or dt.date.max
    rushed = (due - today).days < RUSHED_DAYS
    return (not _remote(o), int(o.get("minutes_needed") or 0), rushed, due, -hit, o["opp_id"])


def _skill_key(o, hit, today):
    """Option B: most skill overlap, then least effort, then soonest due."""
    due = _date(o.get("due") or "") or dt.date.max
    return (-hit, open_door(o), int(o.get("minutes_needed") or 0), due, o["opp_id"])


def _candidates(p: Person, opps, today):
    """Eligible tasks, Option A ranking first (kept for callers that want a ranked list)."""
    return [o for o, h in sorted(_eligible(p, opps, today), key=lambda x: _start_now_key(*x, today))]


# ------------------------------------------------------------------ reason

def _template(p, o, said, skill):
    where = "from home" if o.get("remote_ok") in (True, "True", "true", 1) else o.get("schedule", "")
    task = f"{o['title'][0].lower()}{o['title'][1:]} takes about {o['minutes_needed']} minutes, {where}".rstrip(", ")
    if said and skill and skill["source_id"] != said["source_id"]:
        return (f'You told us on {_label(said["at"])} "{said["quote"]}", and on {_label(skill["at"])} '
                f'that you\'d like "{skill["quote"]}", so this fits: {task}.')
    f = said or skill
    if f:
        extra = f' and "{skill["quote"]}"' if skill and skill is not f else ""
        return f'You told us on {_label(f["at"])} "{f["quote"]}"{extra}, so this fits: {task}.'
    return f"This is a gentle first task: {task}."


def _reason(p, o, said, skill):
    fallback = _template(p, o, said, skill)
    quotes = [f for f in (said, skill) if f]
    if not quotes or os.environ.get("QWELL_MATCH_LLM", "1") == "0":
        return fallback
    told = "\n".join(f'- on {_label(f["at"])}: "{f["quote"]}"' for f in quotes)
    remote = "yes, from home" if o.get("remote_ok") in (True, "True", "true", 1) else f"no: {o.get('schedule', '')}"
    prompt = (f"What they told us:\n{told}\n\nThe task: {o['title']}\nAbout {o['minutes_needed']} minutes. "
              f"Remote: {remote}. Skills: {o.get('skills', '')}.\n\nWrite the sentence.")
    try:
        from shared.llm import ask, unverified_numbers
        text = ask(prompt, SYSTEM, max_tokens=800, tag="b_match_reason").strip().strip('"').strip()
        text = re.sub(r"\s*\[cut off at max_tokens\]$", "", text)
        labels = [_label(f["at"]) for f in quotes]
        if (unverified_numbers(text, o, quotes, " ".join(labels)) or "\n" in text or len(text) > 400
                or not any(lb in text for lb in labels) or "cut off" in text):
            return fallback
        return text
    except Exception as e:  # paused, offline, refused: the template still cites their words
        print(f"[match] reason from template ({type(e).__name__})", file=sys.stderr)
        return fallback


# ------------------------------------------------------------------ public

def options_for(person: Person, opportunities: list[dict]) -> list[dict]:
    """Up to two choices: A = start now (least effort), B = uses your skills (only if different)."""
    today = _clock_date()
    if is_paused(person, today):
        return []
    elig = _eligible(person, opportunities or [], today)
    if not elig:
        return []
    a, a_hit = min(elig, key=lambda x: _start_now_key(*x, today))
    opts = [{"kind": "start_now", "opp": a, "hit": a_hit}]
    skilled = [(o, h) for o, h in elig if h and o["opp_id"] != a["opp_id"]]
    if skilled:
        b, b_hit = min(skilled, key=lambda x: _skill_key(*x, today))
        if b_hit > a_hit or not open_door(b):
            opts.append({"kind": "uses_skills", "opp": b, "hit": b_hit})
    return opts


def _option_b_line(o, skill_fact):
    where = "from home" if _remote(o) else (o.get("schedule") or "in person")
    task = f"{o['title'][0].lower()}{o['title'][1:]}, about {o['minutes_needed']} minutes, {where}"
    if skill_fact:
        return f'Or, if you\'d rather wait for something that uses what you told us ("{skill_fact["quote"]}"): {task}.'
    return f"Or, if you'd rather do something closer to your skills: {task}."


def offer_for(person: Person, opportunities: list[dict]) -> Offer | None:
    """Option A as the offer; when there's a real skill match too, the reason lists both as 1) and 2)."""
    opts = options_for(person, opportunities)
    if not opts:
        return None
    today = _clock_date()
    o = opts[0]["opp"]
    said, skill = _latest(person, AVAIL), _latest(person, SKILLS)
    reason = _reason(person, o, said, skill)
    if len(opts) > 1:
        reason = f"1) {reason} 2) {_option_b_line(opts[1]['opp'], skill)}"
    due = _date(o.get("due") or "") or dt.date.max
    follow = min(due, today + dt.timedelta(days=7))
    return Offer(person.person_ref, o["opp_id"], o["title"], int(o["minutes_needed"]), reason, follow.isoformat())


def ask_line(offer: Offer) -> str:
    if offer and " 2) " in (offer.reason or ""):
        return "Reply 1 or 2 and we'll send that one over."
    return "Would you like it? Reply yes and we'll send it over."


def assignment_ref(person: Person) -> str:
    ids = person.ids or {}
    return ids.get("signup") or ids.get("volunteer") or person.person_ref


def record(offer: Offer, person: Person) -> tuple[bool, str]:
    """Record the offer with POST /org/assignments. 409 (paused, withdrawn, already assigned) -> (False, why)."""
    code, res = mock.post("/org/assignments", {"person_ref": assignment_ref(person), "opp_id": offer.opp_id,
                                               "note": offer.reason[:500]}, allow_error=True)
    if code == 201:
        return True, res.get("assignment", {}).get("assignment_id", "recorded")
    why = res.get("error", f"http {code}")
    return False, f"{why}: {res['detail']}" if res.get("detail") else why
