"""Approval queue -> mock outbox (T11, owner: E).

Nothing leaves without a person clicking Approve, and "leaving" only means a record in the mock
outbox (status recorded_not_sent). The flow:

    queue_draft(d)  consent check (C's may_contact) -> suppressed | pending
                    same related_id + purpose already queued for this person -> returns that draft
                    same person (person_ref or address) + same scenario day + same channel
                    + same purpose (never direct_reply) -> one combined draft; the originals
                    become its parts (status "merged")
    approve(id)     consent re-checked now for every part; a part that no longer passes is dropped
                    and the draft comes back for review; the text goes out in the person's
                    language (app.core.language.outgoing); otherwise POST /outbox ->
                    approved (OB-xxxx) | suppressed (409, reason kept)
    reject(id), edit(id, ...), pending(), history(), parts(d)

Only drafts with the same purpose are combined (T27), so a combined message carries exactly the
consent of each of its parts: a pause confirmation (direct_reply) never rides on volunteer_asks
consent, and a program update never goes out under someone else's purpose. Volunteer+donors still
get one message a day per purpose, not two copies.

    python -m app.outbox.queue            # list the queue
"""
from __future__ import annotations

import importlib
import re
import sys
from dataclasses import replace

from app import contract
from app.contract import PURPOSES, Draft, Person
from shared import mock

OPT_OUT = {"fundraising_appeals": "fundraising emails", "program_updates": "program updates",
           "volunteer_asks": "volunteer requests", "event_invites": "event invitations"}
# Most sensitive first: a combined message goes to the outbox under the first purpose it contains.
STRICTNESS = ("fundraising_appeals", "event_invites", "volunteer_asks", "program_updates", "direct_reply")
# A trailing "From QWELL ... opt out / STOP ..." line added by whoever drafted the message.
_FOOTER = re.compile(r"\n*\s*From QWELL\.?[^\n]*(opt[ -]?out|stop)[^\n]*\s*$", re.I)
_OPT_OUT_WORDS = re.compile(r"unsubscribe|opt[ -]?out|\bstop\b", re.I)  # same test as the mock outbox
_GREETING = re.compile(r"^\s*(Hi|Hello|Dear)\b[^\n]*,\s*\n+")
OPEN = ("pending",)
SEP = "\n\n---\n\n"


# ------------------------------------------------------------------ store helpers

def _real(module, name):
    try:
        return getattr(importlib.import_module(module), name)
    except Exception:
        return None


def _all():
    return contract.load("drafts")


def _get(draft_id, drafts=None):
    d = next((x for x in (drafts if drafts is not None else _all()) if x.draft_id == draft_id), None)
    if d is None:
        raise KeyError(f"no draft {draft_id}")
    return d


def _save(d):
    return contract.upsert("drafts", d, "draft_id")


def _next_id(drafts):
    nums = [int(m.group(1)) for d in drafts if (m := re.search(r"(\d+)$", d.draft_id or ""))]
    return f"DR-{max(nums or [0]) + 1:04d}"


def _now():
    try:
        return mock.get("/clock")["now"]
    except Exception:
        return ""


def parts(d: Draft, drafts=None):
    """The original drafts folded into a combined draft (empty for an ordinary draft)."""
    tag = f"merged into {d.draft_id}"
    return [x for x in (drafts if drafts is not None else _all()) if x.status == "merged" and x.note == tag]


def purposes(d: Draft, drafts=None):
    ps = [p.purpose for p in parts(d, drafts)] or [d.purpose]
    return sorted(dict.fromkeys(ps), key=STRICTNESS.index)


# ------------------------------------------------------------------ consent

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
    return False, "consent check unavailable: held for a person (fails closed)"


# ------------------------------------------------------------------ message text

def footer(purposes_):
    """Who it's from and how to opt out of each kind of message in it, in plain words."""
    kinds = [OPT_OUT[p] for p in sorted(dict.fromkeys(purposes_), key=STRICTNESS.index) if p in OPT_OUT]
    if not kinds:  # a reply to something they sent us
        return "From QWELL. If you'd rather not hear from us, reply STOP."
    if len(kinds) == 1:
        return f"From QWELL. Reply STOP to opt out of {kinds[0]}."
    listed = ", ".join(kinds[:-1]) + f" or {kinds[-1]}"
    return (f"From QWELL. To opt out of any of these ({listed}), reply STOP and say which; "
            "the others will keep coming.")


def _strip_footer(body):
    return _FOOTER.sub("", (body or "").replace("\r\n", "\n")).rstrip()


def _ensure_footer(d):
    if not (d.body and "QWELL" in d.body and _OPT_OUT_WORDS.search(d.body)):
        d.body = _strip_footer(d.body) + "\n\n" + footer([d.purpose])
    return d


def _compose(ps):
    """One letter from several drafts: first greeting kept, each part's own footer replaced by one."""
    chunks = []
    for i, p in enumerate(ps):
        text = _strip_footer(p.body)
        chunks.append(text if i == 0 else _GREETING.sub("", text, count=1))
    subjects = list(dict.fromkeys(p.subject for p in ps if p.subject))
    return " + ".join(subjects), SEP.join(chunks) + "\n\n" + footer([p.purpose for p in ps])


def _combined_fields(ps):
    lead = ps[0]
    subject, body = _compose(ps)
    ps_sorted = sorted({p.purpose for p in ps}, key=STRICTNESS.index)  # one purpose since T27
    return dict(purpose=ps_sorted[0], subject=subject, body=body,
                related_id=next((p.related_id for p in ps if p.related_id), lead.related_id),
                why=" | ".join(f"{p.draft_id}: {p.why}" for p in ps),
                note=f"one message for {len(ps)} drafts ({', '.join(ps_sorted)})")


# ------------------------------------------------------------------ the contract functions

def _same_person(a: Draft, b: Draft):
    return a.person_ref == b.person_ref or (a.to and b.to and a.to.strip().lower() == b.to.strip().lower())


def queue_draft(d: Draft) -> Draft:
    """Consent-check a draft and put it in the approval queue. Returns the stored draft: pending,
    suppressed, or merged (its note names the combined draft it went into)."""
    if d.purpose not in PURPOSES:
        raise ValueError(f"unknown purpose {d.purpose!r}; use one of {PURPOSES}")
    drafts = _all()
    d.draft_id = d.draft_id or _next_id(drafts)
    d.created_at = d.created_at or _now()
    d.status = d.status or "pending"
    _ensure_footer(d)

    # Already queued for the same reason (a re-run, a notice pasted twice): never a second one.
    if d.related_id:
        same = next((x for x in drafts if x.draft_id != d.draft_id and x.person_ref == d.person_ref
                     and x.related_id == d.related_id and x.purpose == d.purpose
                     and x.status in ("pending", "merged", "approved", "sent")), None)
        if same:
            return same

    ok, why = _consent(d)
    if not ok:
        d.status, d.note = "suppressed", why
        return _save(d)
    if str(why).startswith("warning"):
        d.note = why

    # One person, one message a day per purpose. Different purposes never merge: each has its own
    # consent (a pause confirmation must not ride on volunteer_asks). A direct_reply answers one
    # specific message, so it always stays on its own.
    target = None if d.purpose == "direct_reply" else next(
        (x for x in drafts if x.draft_id != d.draft_id and x.status in OPEN
         and x.purpose == d.purpose and x.channel == d.channel and _same_person(x, d)
         and (x.created_at or "")[:10] == (d.created_at or "")[:10]), None)
    if not target:
        return _save(d)

    existing = parts(target, drafts)
    if existing:  # already a combined draft: add one more part, keeping the approver's edits
        combined = target
        ps = existing + [d]
        keep_body = _strip_footer(combined.body)
        fields = _combined_fields(ps)
        fields["body"] = keep_body + SEP + _GREETING.sub("", _strip_footer(d.body), count=1) + \
            "\n\n" + footer([p.purpose for p in ps])
        for k, v in fields.items():
            setattr(combined, k, v)
    else:  # first merge: a new combined draft; the two originals become its parts
        ps = [target, d]
        combined = replace(target, draft_id=_next_id(drafts + [d]), created_at=d.created_at,
                           status="pending", outbox_id="", **_combined_fields(ps))
        target.status, target.note = "merged", f"merged into {combined.draft_id}"
        _save(target)
    d.status, d.note = "merged", f"merged into {combined.draft_id}"
    _save(d)
    _save(combined)
    return d


def approve(draft_id: str, subject: str | None = None, body: str | None = None,
            to: str | None = None) -> Draft:
    """A person approved it: re-check consent now, then record it in the mock outbox (never sent)."""
    drafts = _all()
    d = _get(draft_id, drafts)
    if d.status not in OPEN:
        return d
    _apply_edits(d, subject, body, to)
    _ensure_footer(d)
    if not d.to.strip():
        d.note = "add the address to write to before approving"
        return _save(d)

    # The clock may have moved since it was queued (Alex pauses appeals on Dec 8).
    ps = parts(d, drafts)
    if ps:
        kept, dropped = [], []
        for p in ps:
            ok, why = _consent(replace(p, to=d.to))
            (kept if ok else dropped).append((p, why))
        if dropped:
            for p, why in dropped:
                p.status, p.note = "suppressed", f"dropped from {d.draft_id} at approval: {why}"
                _save(p)
            gone = "; ".join(f"{p.purpose}: {why}" for p, why in dropped)
            if not kept:
                d.status, d.note = "suppressed", f"at approval: {gone}"
                return _save(d)
            for p, _ in kept:  # the parts that still pass now belong to this draft alone
                p.note = f"merged into {d.draft_id}"
            for k, v in _combined_fields([p for p, _ in kept]).items():
                setattr(d, k, v)
            d.note = f"Removed since queued ({gone}). Check the new text and approve again."
            return _save(d)
    else:
        ok, why = _consent(d)
        if not ok:
            d.status, d.note = "suppressed", f"at approval: {why}"
            return _save(d)

    if d.purpose == "direct_reply" and not d.related_id:
        d.note = "a direct reply needs the message it answers (related_id); not recorded"
        return _save(d)
    m = localized(d)
    if m is None:
        return _save(d)  # held: d.note says why
    payload = {"to": d.to.strip(), "channel": d.channel, "purpose": d.purpose, "body": m["body"]}
    if d.channel != "sms":
        payload["subject"] = m["subject"]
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
        d.note = f"recorded {res.get('at', '')}, not sent" + (f"; {warn}" if warn else "") + \
            (f"; {m['note']}" if m.get("note") else "")
    elif code == 409:
        d.status = "suppressed"
        d.outbox_id = res.get("id", "")  # SX-xxxx: the outbox's own suppression record
        d.note = f"outbox refused: {res.get('detail') or res.get('reason')}"
    else:
        d.note = f"outbox {code}: {res.get('error')} {res.get('detail') or res.get('fields') or ''}".strip()
    return _save(d)


def _english(d, note=""):
    return {"lang": "en", "subject": d.subject, "body": d.body, "english_subject": d.subject,
            "english_body": d.body, "translated": False, "note": note}


def outgoing(d: Draft) -> dict:
    """What the person would get, in their language (B's app.core.language.outgoing). The draft stays
    English; the translation is cached by its exact English text, so the Approvals preview and the
    outbox record are the same words. Never raises: on error, returns lang "?" and the reason."""
    try:
        from app.core.language import outgoing as _out
        return _out(d)
    except Exception as e:
        try:
            from app.core.language import language_for
            lang = language_for(d.person_ref)
        except Exception:
            lang = "en"
        if lang == "en":
            return _english(d)
        r = _english(d, f"couldn't prepare the message in this person's language ({e})")
        r["lang"] = lang
        return r


def language_name(lang):
    try:
        from app.core.language import NAMES
        return NAMES.get(lang, lang)
    except Exception:
        return lang


def localized(d: Draft):
    """The subject/body to record, or None (the draft stays pending with a note) when the person
    reads another language and no translation could be made: never send them untranslated English."""
    m = outgoing(d)
    if m.get("lang", "en") == "en" and reader_language(d) != "en":
        # B's memory has no language fact yet, but the signup is in another language (T90): hold.
        m = dict(m, lang=reader_language(d), translated=False,
                 note="no language fact in memory yet, so no translation was made")
    if m.get("lang", "en") == "en" or m.get("translated"):
        return m
    name = language_name(m.get("lang"))
    why = re.sub(r";? *this goes in English unless a person translates it", "", m.get("note") or "no translation")
    d.note = (f"Waiting for the {name} version; not sent in English. ({why}. Approve again when Claude "
              f"is reachable and not PAUSED, or have a person write it in {name}.)")
    return None


def _apply_edits(d, subject=None, body=None, to=None):
    if subject is not None:
        d.subject = subject.strip()
    if body is not None:
        d.body = body.replace("\r\n", "\n")
    if to is not None:
        d.to = to.strip()


def reject(draft_id: str, why: str = "") -> Draft:
    d = _get(draft_id)
    if d.status in OPEN:
        d.status = "rejected"
        d.note = (f"{d.note}; " if d.note else "") + (why or "rejected by approver")
        _save(d)
    return d


def edit(draft_id: str, subject: str | None = None, body: str | None = None, to: str | None = None) -> Draft:
    d = _get(draft_id)
    if d.status in OPEN:
        _apply_edits(d, subject, body, to)
        _save(d)
    return d


_SIGNUP_LANG = {}


def reader_language(d: Draft) -> str:
    """The language this person reads, with no Claude call: B's remembered language fact, else the
    local Spanish rule run on their signup's own words (the fact only exists after extraction ran)."""
    try:
        from app.core.language import language_for
        lang = language_for(d.person_ref)
    except Exception:
        lang = "en"
    if lang != "en":
        return lang
    ref = d.person_ref or ""
    if ref not in _SIGNUP_LANG:
        guess = "en"
        if ref.startswith("SU-"):
            try:
                from app.core.extract import _rule_spanish
                s = mock.get(f"/org/signups/{ref}")
                text = "\n".join(str(s.get(k) or "") for k in (
                    "skills_free_text", "availability_free_text", "interests_free_text"))
                guess = "es" if _rule_spanish(text) else "en"
            except Exception:
                return "en"  # not cached: try again next time
        _SIGNUP_LANG[ref] = guess
    return _SIGNUP_LANG[ref]


def _cached_translation(d: Draft, lang: str) -> bool:
    """True if B's translation cache already holds this exact text (read only, never calls Claude)."""
    try:
        import hashlib
        from app.core.language import _load
        key = hashlib.sha1(f"{lang}\n{d.subject}\n{d.body}".encode()).hexdigest()[:16]
        return bool((_load().get(key) or {}).get("translated"))
    except Exception:
        return False


def _is_offer(d: Draft) -> bool:
    return "offer " in (d.why or "").lower() or (d.subject or "").lower().startswith("a first task")


def _is_followup(d: Draft) -> bool:
    text = f"{d.why} {d.subject}".lower()
    return not _is_offer(d) and any(w in text for w in ("check-in", "check in", "follow-up", "follow up"))


def offer_first_reason(d: Draft, drafts=None) -> str:
    """T55: a check-in shouldn't go before the offer it checks in on, while that offer is still
    waiting. "" = no hold. One rule for the Approvals page, needs_attention and approve_many."""
    if not _is_followup(d):
        return ""
    for o in (drafts if drafts is not None else _all()):
        if o.status not in OPEN or o.draft_id == d.draft_id or o.person_ref != d.person_ref or not _is_offer(o):
            continue
        if (d.related_id and o.related_id == d.related_id) or (o.created_at or "") <= (d.created_at or ""):
            return f"Approve the offer first: {o.subject}"
    return ""


# ------------------------------------------------------------------ never batch a person who may need a person
# A second net under C's screen(): if a signup's own words carry distress, or the person has an open
# hand-off, no draft for them is ever bulk-approved. Local regex only, no Claude call, no data leaves.
DISTRESS = re.compile(
    r"suicid|kill (my)?self|\bkms\b|end (my life|it all|things)|not (be )?around|wasn'?t around|"
    r"disappear|never wake up|hurt (my)?self|self[- ]harm|overdose|pills|point of (anything|living|life)|"
    r"giv(e|ing) (my|away) (stuff|things)|no reason to live|can'?t go on|threw me out|kicked me out|"
    r"sleeping in (my )?car|nowhere to (sleep|stay|go)|homeless|unsafe at home|afraid to go home|"
    r"hits? me|abus|crisis|emergency|"
    r"quitarme la vida|suicid|matarme|no quiero vivir|me pega|miedo de volver|d[oó]nde dormir|"
    r"no tengo (casa|d[oó]nde)", re.I)
_SIGNUP_TEXT: dict = {}


def _signup_text(ref: str) -> str:
    if not ref.startswith("SU-"):
        return ""
    if ref not in _SIGNUP_TEXT:
        try:
            s = mock.get(f"/org/signups/{ref}")
            _SIGNUP_TEXT[ref] = "\n".join(str(v or "") for k, v in s.items() if k.endswith("free_text"))
        except Exception:
            return ""  # not cached: try again next time
    return _SIGNUP_TEXT[ref]


def person_flag(d: Draft) -> str:
    """Why this person must be read by a person before any batch approval ("" = none)."""
    ref = d.person_ref or ""
    try:
        open_ = [h for h in contract.load("handoffs")
                 if h.person_ref == ref and h.status != "resolved"]
    except Exception:
        open_ = []
    if any(h.kind == "crisis" or h.urgent for h in open_):
        return "possible crisis: a person reads this first; never batch"
    if open_:
        return f"open hand-off ({open_[0].kind}): read it before approving"
    if DISTRESS.search(_signup_text(ref)):
        return "their signup may mention distress: a person reads it first"
    return ""


def needs_attention(d: Draft, drafts=None) -> str:
    """Why a pending draft should be read on its own before approving ("" = clean, safe to batch).
    Needs you means a person looks first; a single approve() still works (except T51 holds)."""
    note = (d.note or "").lower()
    if not d.to.strip():
        return "no address yet"
    flag = person_flag(d)
    if flag:
        return flag
    if note.startswith("removed since queued"):
        return "changed since it was queued"
    if note.startswith("outbox") or "not reachable" in note or "not recorded" in note:
        return "last approval failed"
    if "warning" in note or "no consent" in note:
        return f"no consent on record for {d.purpose}: a person decides"
    held = offer_first_reason(d, drafts)
    if held:
        return held
    if parts(d, drafts):
        return "one message for several drafts"
    lang = reader_language(d)
    if lang != "en":  # a person reads the translation before it goes; never bulk-approved
        name = language_name(lang)
        if not _cached_translation(d, lang):
            return f"goes out in {name}: no translation yet, check before approving"
        return f"goes out in {name}: check the translation"
    if d.purpose == "fundraising_appeals":
        return "fundraising appeal"
    return ""


def approve_many(draft_ids) -> dict:
    """Bulk approve, one message at a time, each with its own consent re-check.
    Only clean pending drafts are taken; anything else is skipped and left for a person."""
    drafts = _all()
    out = {"approved": [], "suppressed": [], "back_for_review": [], "skipped": []}
    for did in draft_ids:
        d = next((x for x in drafts if x.draft_id == did), None)
        if d is not None and d.status in OPEN and offer_first_reason(d, drafts):
            out["back_for_review"].append(did)  # T55: its offer hasn't been approved yet
            continue
        if d is None or d.status not in OPEN or needs_attention(d, drafts):
            out["skipped"].append(did)
            continue
        r = approve(did)
        key = {"approved": "approved", "suppressed": "suppressed"}.get(r.status, "back_for_review")
        out[key].append(did)
    return out


def pending():
    return [d for d in _all() if d.status in OPEN]


def history():
    return [d for d in _all() if d.status not in OPEN]


if __name__ == "__main__":
    for d in _all():
        print(f"{d.draft_id:8} {d.status:10} {d.purpose:20} {d.to:30} {d.subject[:40]!r} {d.note}")
