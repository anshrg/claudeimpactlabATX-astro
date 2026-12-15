"""Keep each person's plan in step with what they told us (T14, owner B).

    replan(person, new_facts, done_opps=(), current=None) -> dict   offer / changed / before / after / cause / retire
    follow_ups_due(as_of_iso, offers=None) -> list[Offer]           check-ins due by that date
    follow_up_message(person, offer, completed, as_of_iso) -> dict  purpose / subject / body / why / related_id / next_offer

Content only: nothing here posts, queues or sends. The caller makes the Draft (and the opt-out footer).
"""
from __future__ import annotations

import datetime as dt
from dataclasses import asdict, replace

from app import contract
from app.contract import Offer, Person
from app.core import match
from shared import mock

AVAIL = match.AVAIL
TRIGGERS = (AVAIL, "skills", "remote_only", "accessibility", "paused_until")
LIVE = ("proposed", "offered")


def _fd(f):
    return f if isinstance(f, dict) else asdict(f)


def _with_facts(p: Person, new_facts) -> Person:
    """The person with any new facts not yet in memory added, in time order."""
    have = [_fd(f) for f in p.facts or []]
    seen = {(f.get("source_id"), f.get("key")) for f in have}
    extra = [f for f in map(_fd, new_facts) if (f.get("source_id"), f.get("key")) not in seen]
    return replace(p, facts=sorted(have + extra, key=lambda f: f.get("at") or ""))


def _before_value(p: Person, key, new_ids):
    """The value of `key` before the facts with source ids in `new_ids`."""
    old = [f for f in map(_fd, p.facts) if f["key"] == key and f.get("source_id") not in new_ids]
    return old[-1]["value"] if old else None


def _mins(v):
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def _ask(v):
    return f"up to {v} min/week" if _mins(v) is not None else "time not known"


def _task(o):
    return f"{o.title} ({o.minutes} min)" if o else "no task"


def replan(person: Person, new_facts, done_opps=(), current: Offer | None = None) -> dict:
    """Decide whether the offer changes after new facts. Re-offers only when time/skills changed,
    the current offer no longer fits, or there is no live offer."""
    p = _with_facts(person, new_facts)
    new = [_fd(f) for f in new_facts]
    new_ids = {f.get("source_id") for f in new}
    today = match._clock_date()
    current = current if current and current.status in LIVE else None

    moved = {}
    for f in new:
        k = f["key"]
        if k in TRIGGERS and f["value"] != _before_value(p, k, new_ids):
            moved[k] = f
    cause = next((moved[k] for k in TRIGGERS if k in moved), None)

    mins = _mins(p.current(AVAIL))
    paused = match.is_paused(p, today)
    too_big = bool(current and mins is not None and current.minutes > mins)
    prev_mins = _before_value(p, AVAIL, new_ids)
    before = _ask(prev_mins) if AVAIL in moved else _task(current)
    out = {"offer": None, "changed": False, "before": before, "after": before, "cause": cause, "retire": None}

    if paused or too_big:
        out["retire"] = replace(current, status="declined") if current else None
    elif current and not moved:
        return out  # current offer still fits and nothing relevant changed (e.g. AX-19 repeats 15 min)
    elif current and AVAIL in moved and set(moved) == {AVAIL}:
        return dict(out, after=_ask(mins))  # time changed but the live offer still fits: keep it

    new_offer = None
    if not paused:
        skip = set(done_opps) | ({current.opp_id} if current else set())
        opps = [o for o in mock.get("/org/opportunities?status=open") if o["opp_id"] not in skip]
        new_offer = match.offer_for(p, opps)
        if new_offer and mins is not None and new_offer.minutes > mins:
            new_offer = None  # never ask for more than they said
    out["offer"] = new_offer
    if new_offer and current and not out["retire"]:
        out["retire"] = replace(current, status="declined")  # replaced by the better fit
    out["changed"] = bool(new_offer or out["retire"])
    out["after"] = _ask(mins) if AVAIL in moved else ("paused" if paused else _task(new_offer or (
        None if out["retire"] else current)))
    return out


def follow_ups_due(as_of_iso: str, offers=None) -> list[Offer]:
    """Live offers whose agreed check-in date is on or before `as_of_iso`."""
    day = str(as_of_iso)[:10]
    offers = contract.load("offers") if offers is None else offers
    return [o for o in offers if o.status in LIVE and o.follow_up_on and o.follow_up_on[:10] <= day]


def follow_up_message(person: Person, offer: Offer, completed: bool, as_of_iso: str) -> dict:
    """Content for a thank-you (+ one next step that fits) or a gentle check-in. No opt-out footer."""
    first = (person.name or "there").split(" ")[0]
    if not completed:
        return {
            "purpose": "volunteer_asks",
            "subject": f"Checking in: {offer.title}",
            "body": (f"Hi {first},\n\nJust checking in on \"{offer.title}\". No rush. If it doesn't fit "
                     "right now, reply and we'll take it off your list, no questions asked. If you're done, "
                     "reply \"done\" so we can thank you properly.\n\nThank you,\nQWELL"),
            "why": f"Check-in agreed for {offer.follow_up_on} on {offer.opp_id}; not marked done yet",
            "related_id": offer.opp_id,
            "next_offer": None,
        }
    mins = _mins(person.current(AVAIL))
    opps = [o for o in mock.get("/org/opportunities?status=open") if o["opp_id"] != offer.opp_id]
    nxt = match.offer_for(person, opps)
    if nxt and mins is not None and nxt.minutes > mins:
        nxt = None
    if nxt:
        step = (f"If you'd like another, here's one: {nxt.title}. {nxt.reason} "
                "Reply yes and we'll send it over, or skip it, that's fine too.")
    else:
        step = "We'll let you know when something comes up that fits the time you have. No need to reply."
    return {
        "purpose": "direct_reply",
        "subject": "Thank you",
        "body": f"Hi {first},\n\nThank you for taking on \"{offer.title}\". It really helps.\n\n{step}\n\nThank you,\nQWELL",
        "why": f"{offer.opp_id} done; thanks" + (f" + next step {nxt.opp_id} ({nxt.minutes} min)" if nxt else ""),
        "related_id": offer.opp_id,
        "next_offer": nxt,
    }
