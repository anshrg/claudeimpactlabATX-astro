"""Approval queue -> mock outbox (T11, owner: E).

Nothing leaves without a person clicking Approve, and "leaving" only means a record in the mock
outbox (status recorded_not_sent). The flow:

    queue_draft(d)  consent check (C's may_contact) -> suppressed | pending
                    same person + same scenario day + same channel -> merged into one message
                    same person + same related_id + same purpose already queued -> returns that one
    approve(id)     consent re-checked at the current clock (Alex may have paused since) ->
                    POST /outbox -> approved (OB-xxxx) | suppressed (409, reason kept)
    reject(id), edit(id, subject, body), pending(), history()

    python -m app.outbox.queue            # list the queue
"""
from __future__ import annotations

import importlib
import re
import sys

from app import contract
from app.contract import PURPOSES, Draft, Person
from shared import mock

OPT_OUT = {"fundraising_appeals": "fundraising emails", "program_updates": "program updates",
           "volunteer_asks": "volunteer requests", "event_invites": "event invitations",
           "direct_reply": "these emails"}
# A trailing "From QWELL ... opt out ..." line, added by whoever drafted the message.
_FOOTER = re.compile(r"\n*\s*From QWELL\.?[^\n]*(opt out|STOP)[^\n]*\s*$", re.I)
_OPT_OUT_WORDS = re.compile(r"opt out|unsubscribe|reply stop", re.I)
OPEN = ("pending",)


# ------------------------------------------------------------------ helpers

def _real(module, name):
    try:
        return getattr(importlib.import_module(module), name)
    except Exception:
        return None


def _all():
    return contract.load("drafts")


def _get(draft_id):
    d = next((x for x in _all() if x.draft_id == draft_id), None)
    if d is None:
        raise KeyError(f"no draft {draft_id}")
    return d


def _save(d):
    return contract.upsert("drafts", d, "draft_id")


def _next_id():
    nums = [int(m.group(1)) for d in _all() if (m := re.search(r"(\d+)$", d.draft_id or ""))]
    return f"DR-{max(nums or [0]) + 1:04d}"


def _now():
    try:
        return mock.get("/clock")["now"]
    except Exception:
        return ""


def _person(ref, email=""):
    """B's memory first, then the store, then a bare record carrying the address we're writing to."""
    fn = _real("app.core.memory", "person")
    if fn:
        try:
            p = fn(ref)
            if p:
                return p
        except Exception:
            pass
    p = next((x for x in contract.load("people") if x.person_ref == ref), None)
    return p or Person(ref, ref, email=email)


def _consent(d):
    """(ok, reason). C's may_contact when it exists; else A's stand-in; else let the outbox decide."""
    p = _person(d.person_ref, d.to)
    for mod in ("app.checks.consent", "app.views._a_pipeline"):
        fn = _real(mod, "may_contact")
        if fn:
            try:
                return fn(p, d.purpose)
            except Exception as e:
                print(f"[outbox] {mod}.may_contact raised {e!r}", file=sys.stderr)
    return True, "warning: consent not checked here; the mock outbox will still refuse opt-outs"


def footer(purposes):
    """The line every draft ends with: who it's from and how to opt out of each purpose in it."""
    what = " or ".join(dict.fromkeys(OPT_OUT.get(p, "these emails") for p in purposes))
    return f"From QWELL. Reply STOP to opt out of {what}."


def _strip_footer(body):
    return _FOOTER.sub("", body or "").rstrip()


def _ensure_footer(d):
    if not (d.body and "QWELL" in d.body and _OPT_OUT_WORDS.search(d.body)):
        d.body = _strip_footer(d.body) + "\n\n" + footer([d.purpose])
    return d


def _same_day(a, b):
    return (a or "")[:10] == (b or "")[:10]


# ------------------------------------------------------------------ the contract functions

def queue_draft(d: Draft) -> Draft:
    """Consent-check a draft and put it in the approval queue. Returns the stored draft
    (status pending, suppressed or merged; a merged draft's note names the draft it joined)."""
    if d.purpose not in PURPOSES:
        raise ValueError(f"unknown purpose {d.purpose!r}; use one of {PURPOSES}")
    d.draft_id = d.draft_id or _next_id()
    d.created_at = d.created_at or _now()
    d.status = d.status or "pending"
    _ensure_footer(d)
    drafts = _all()

    # Already queued for the same reason (a re-run, a pasted-twice notice): don't make a second one.
    if d.related_id:
        same = next((x for x in drafts if x.draft_id != d.draft_id and x.person_ref == d.person_ref
                     and x.related_id == d.related_id and x.purpose == d.purpose
                     and x.status in ("pending", "approved", "sent")), None)
        if same:
            return same

    ok, why = _consent(d)
    if not ok:
        d.status, d.note = "suppressed", why
        return _save(d)
    if str(why).startswith("warning"):
        d.note = why

    # One person, one message a day: fold into a pending draft to them from the same scenario day.
    target = next((x for x in drafts if x.draft_id != d.draft_id and x.status in OPEN
                   and x.person_ref == d.person_ref and x.channel == d.channel
                   and _same_day(x.created_at, d.created_at)), None)
    if target:
        _merge(target, d)
        d.status, d.note = "merged", f"merged into {target.draft_id}"
        _save(target)
        return _save(d)
    return _save(d)


def _merge(target: Draft, d: Draft):
    purposes = [target.purpose] + [p for p in re.findall(r"also covers (\w+)", target.note)] + [d.purpose]
    target.body = (_strip_footer(target.body) + "\n\n---\n\n" + _strip_body_greeting(_strip_footer(d.body))
                   + "\n\n" + footer(purposes))
    if d.subject and d.subject not in target.subject:
        target.subject = f"{target.subject} + {d.subject}" if target.subject else d.subject
    target.why = f"{target.why} | {d.draft_id}: {d.why}"
    extra = f"merged {d.draft_id}" + (f"; also covers {d.purpose}" if d.purpose != target.purpose else "")
    target.note = f"{target.note}; {extra}".strip("; ")


def _strip_body_greeting(body):
    """Drop a second 'Hi Alex,' so the merged message reads as one letter."""
    return re.sub(r"^\s*(Hi|Hello|Dear)\b[^\n]*,\s*\n+", "", body, count=1)


def approve(draft_id: str, subject: str | None = None, body: str | None = None) -> Draft:
    """A person approved it: re-check consent now, then record it in the mock outbox (never sent)."""
    d = _get(draft_id)
    if d.status not in OPEN:
        return d
    if subject is not None:
        d.subject = subject.strip()
    if body is not None:
        d.body = body.replace("\r\n", "\n")
    _ensure_footer(d)
    if d.purpose == "direct_reply" and not d.related_id:
        d.note = "a direct reply needs the message it answers (related_id); not recorded"
        return _save(d)

    # The clock may have moved since it was queued; a merged draft must pass for every purpose in it.
    for purpose in dict.fromkeys([d.purpose] + re.findall(r"also covers (\w+)", d.note)):
        probe = Draft(**{**d.__dict__, "purpose": purpose})
        ok, why = _consent(probe)
        if not ok:
            d.status, d.note = "suppressed", f"at approval ({purpose}): {why}"
            return _save(d)

    payload = {"to": d.to, "channel": d.channel, "purpose": d.purpose, "body": d.body}
    if d.channel != "sms":
        payload["subject"] = d.subject
    if d.related_id:
        payload["related_id"] = d.related_id
    try:
        code, res = mock.post("/outbox", payload, allow_error=True)
    except RuntimeError as e:
        d.note = str(e)
        return _save(d)
    if code == 201:
        d.status, d.outbox_id = "approved", res.get("id", "")
        warn = "; ".join(map(str, res.get("warnings") or []))
        d.note = f"recorded {res.get('at', '')}, not sent" + (f"; {warn}" if warn else "")
    elif code == 409:
        d.status = "suppressed"
        d.outbox_id = res.get("id", "")  # SX-xxxx: the outbox's own suppression record
        d.note = f"outbox refused: {res.get('detail') or res.get('reason')}"
    else:
        d.note = f"outbox {code}: {res.get('error')} {res.get('detail') or res.get('fields') or ''}".strip()
    return _save(d)


def reject(draft_id: str, why: str = "") -> Draft:
    d = _get(draft_id)
    if d.status in OPEN:
        d.status = "rejected"
        d.note = (f"{d.note}; " if d.note else "") + (why or "rejected by approver")
        _save(d)
    return d


def edit(draft_id: str, subject: str | None = None, body: str | None = None) -> Draft:
    d = _get(draft_id)
    if d.status in OPEN:
        if subject is not None:
            d.subject = subject.strip()
        if body is not None:
            d.body = body.replace("\r\n", "\n")
        _save(d)
    return d


def pending():
    return [d for d in _all() if d.status in OPEN]


def history():
    return [d for d in _all() if d.status not in OPEN]


if __name__ == "__main__":
    for d in _all():
        print(f"{d.draft_id:8} {d.status:10} {d.purpose:20} {d.to:30} {d.subject[:40]!r} {d.note}")
