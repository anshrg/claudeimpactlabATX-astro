"""Pipeline glue for the Alex replay (T20) and the all-signups batch (T21). Owner: A.

Each step tries the owner's real function first (B app.core, C app.checks, E app.outbox) and
falls back to a small local stand-in, so the page works now and upgrades itself as their code
lands. `parts()` says which is which, and the page shows it.

    python -m app.views._a_pipeline signups     # T21: run every signup at the clock
"""
from __future__ import annotations

import datetime as dt
import importlib
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict

from app import contract
from app.contract import Draft, Fact, Handoff, Offer, Person
from shared import mock

ALEX = "P-ALEX"
ALEX_EMAIL = "alex.reyes@example.net"
LOG = contract.STATE / "_a_alex.json"
FACT_KEYS = ("availability_minutes_per_week", "skills", "language", "remote_only", "accessibility",
             "paused_until", "interest", "giving_interest", "contact_pause")
OPT_OUT = {"fundraising_appeals": "fundraising emails", "program_updates": "program updates",
           "volunteer_asks": "volunteer requests", "event_invites": "event invitations",
           "direct_reply": "these emails"}


# ------------------------------------------------------------------ real-or-stand-in lookup

def _real(module, name):
    try:
        return getattr(importlib.import_module(module), name)
    except Exception:  # module or function not there yet
        return None


PARTS = [("B", "app.core.extract", "facts_from_message"), ("B", "app.core.memory", "remember"),
         ("B", "app.core.match", "offer_for"), ("C", "app.checks.screen", "screen"),
         ("C", "app.checks.consent", "may_contact"), ("E", "app.outbox.queue", "queue_draft"),
         ("E", "app.outbox.queue", "approve")]


def parts():
    return [(who, f"{name}()", _real(mod, name) is not None) for who, mod, name in PARTS]


def paused():
    """T26: the PAUSED file (or QWELL_PAUSE=1) stops every agent action, not only Claude calls."""
    from shared.llm import is_paused
    return is_paused()


def now():
    return mock.get("/clock")["now"]


# ------------------------------------------------------------------ B: extract / remember / match

SYSTEM = ("You read one message a person sent to QWELL, a volunteer-run LGBTQIA+ nonprofit, and list only "
          "the facts that change how QWELL should work with them. Return JSON only: a list of objects "
          '{"key", "value", "quote"}. Allowed keys: availability_minutes_per_week (integer minutes per week), '
          "skills (list of short lowercase words), language (ISO code, only if not English), remote_only (true), "
          "accessibility (short text), paused_until (ISO date), interest (short text), giving_interest "
          "(short text, never invent an amount), contact_pause (one of fundraising_appeals, program_updates, "
          "volunteer_asks, event_invites). `quote` must be copied exactly from the message. "
          "Never record anything about surveys, research participation, health or identity. "
          "If nothing changes, return [].")
_PII = re.compile(r"^(Email|Phone|ZIP|Name|Pronouns)\s*:.*$", re.M)


def _norm(s):
    return re.sub(r"\s+", " ", s or "").strip().lower()


def _stand_in_extract(person_ref, message):
    from shared.llm import ask_json, unverified_numbers
    body = _PII.sub("", message.get("body", "")).strip()
    if not body:
        return []
    try:
        rows = ask_json(f"Message:\n{body}", SYSTEM, tag="a_extract", max_tokens=1500)
    except Exception as e:
        print(f"[alex] extract failed for {message.get('event_id')}: {e}", file=sys.stderr)
        return []
    out = []
    for r in rows if isinstance(rows, list) else []:
        key, val, quote = r.get("key"), r.get("value"), (r.get("quote") or "").strip()
        if key not in FACT_KEYS or not quote or _norm(quote) not in _norm(body):
            continue  # unknown key, or a "quote" that isn't in the message
        if "survey" in _norm(quote) or "research" in _norm(quote):
            continue  # research stays out of the relationship record
        if unverified_numbers(json.dumps(val), body):
            continue  # a number Claude wrote that the person never said
        if key == "availability_minutes_per_week":
            try:
                val = int(val)
            except (TypeError, ValueError):
                continue
        out.append(Fact(person_ref, key, val, message.get("event_id") or message.get("message_id", ""),
                        quote, message.get("at") or message.get("received_at", "")))
    return out


def extract(person_ref, message):
    fn = _real("app.core.extract", "facts_from_message")
    if fn:
        try:
            return list(fn(person_ref, message) or [])
        except Exception as e:
            print(f"[alex] B extract raised {e!r}; using stand-in", file=sys.stderr)
    return _stand_in_extract(person_ref, message)


def _fd(f):
    return asdict(f) if not isinstance(f, dict) else f


def remember(facts, person_seed=None):
    facts = list(facts)
    fn = _real("app.core.memory", "remember")
    if fn and person_seed is None:
        try:
            return fn(facts)
        except Exception as e:
            print(f"[alex] B remember raised {e!r}; using stand-in", file=sys.stderr)
    have = contract.load("facts")
    seen = {(f.person_ref, f.source_id, f.key) for f in have}
    new = [f if isinstance(f, Fact) else Fact(**f) for f in facts]
    have += [f for f in new if (f.person_ref, f.source_id, f.key) not in seen]
    contract.save("facts", have)
    people = {p.person_ref: p for p in contract.load("people")}
    refs = {f.person_ref for f in new} | ({person_seed.person_ref} if person_seed else set())
    for ref in refs:
        p = people.get(ref) or person_seed or _seed(ref)
        p.facts = [_fd(f) for f in have if f.person_ref == ref]
        people[ref] = p
    contract.save("people", list(people.values()))


def _seed(ref):
    if ref == ALEX:
        return Person(ALEX, "Alex Reyes", ALEX_EMAIL, "512-555-0142", "en",
                      {"signup": "SU-ALEX", "volunteer": "V-ALEX", "donor": "D-ALEX"})
    return Person(ref, ref)


def person(ref):
    fn = _real("app.core.memory", "person")
    if fn:
        try:
            p = fn(ref)
            if p:
                return p
        except Exception:
            pass
    for p in contract.load("people"):
        if p.person_ref == ref:
            return p
    return _seed(ref)


def _quote_for(p, key):
    for f in reversed(p.facts):
        f = _fd(f)
        if f["key"] == key:
            return f
    return None


def _skill_fit(p, o):
    """An opportunity skill the person named, in a skills fact or in their own quoted words."""
    words = " ".join(str(_fd(f)["value"]) + " " + _fd(f)["quote"] for f in p.facts).lower()
    return any(k.strip().lower() in words for k in o.get("skills", "").split(";") if k.strip())


def _stand_in_offer(p, opps, done=()):
    mins = p.current("availability_minutes_per_week")
    skills = {s.lower() for s in (p.current("skills") or [])}
    fits = [o for o in opps if o.get("status") == "open" and o.get("remote_ok") is True
            and o["opp_id"] not in done and (mins is None or o["minutes_needed"] <= int(mins))
            and (not skills or _skill_fit(p, o))]
    if not fits:
        return None
    o = sorted(fits, key=lambda o: o["minutes_needed"])[0]
    f = _quote_for(p, "availability_minutes_per_week") or _quote_for(p, "skills")
    said = f' You told us "{f["quote"].rstrip(".")}".' if f else ""  # the source id goes in Draft.why, not the email
    clock = dt.datetime.fromisoformat(now()).date()
    follow = min(dt.date.fromisoformat(o["due"]), clock + dt.timedelta(days=7)) if o.get("due") else clock + dt.timedelta(days=7)
    return Offer(p.person_ref, o["opp_id"], o["title"], o["minutes_needed"],
                 f"{o['title']}: about {o['minutes_needed']} minutes, from home.{said}", follow.isoformat())


def offer_for(p, opps, done=()):
    fn = _real("app.core.match", "offer_for")
    if fn:
        try:
            o = fn(p, [x for x in opps if x["opp_id"] not in done])
            return o
        except Exception as e:
            print(f"[alex] B offer_for raised {e!r}; using stand-in", file=sys.stderr)
    return _stand_in_offer(p, opps, done)


def open_opps():
    return mock.get("/org/opportunities?status=open")


# ------------------------------------------------------------------ C: screen / consent

CRISIS = re.compile(r"\b(suicid|kill myself|end my life|self[- ]harm|want to die|hurt myself)", re.I)


def screen(text, person_ref="", source_id=""):
    fn = _real("app.checks.screen", "screen")
    if fn:
        try:
            return fn(text, person_ref, source_id)
        except Exception as e:
            print(f"[alex] C screen raised {e!r}; using stand-in", file=sys.stderr)
    if CRISIS.search(text or ""):  # stand-in: crisis only; C's screen covers the rest
        return Handoff(person_ref, "crisis", "CEO", "Message suggests someone may be in crisis: a person replies now "
                       "(988, Trevor Project 1-866-488-7386, Trans Lifeline 877-565-8860, 911)", source_id, "", True)
    return None


def _stand_in_consent(p, purpose):
    if purpose == "direct_reply":
        return True, "a one-to-one reply to their own message"
    ent = (p.ids or {}).get("volunteer") or (p.ids or {}).get("donor") or p.person_ref
    code, body = mock.get(f"/contact-preferences?entity_id={ent}&purpose={purpose}", allow_error=True)
    if code == 404:
        ok_for = (p.ids or {}).get("ok_to_contact_for", "")
        if ok_for and purpose not in ok_for:
            return False, f"not ticked on their signup form (ok to contact for: {ok_for.replace(';', ', ')})"
        if ok_for:
            return True, "ticked on their signup form"
        return True, "warning: no consent on record for this purpose; a person should decide"
    for e in body.get("entities", []):
        if e.get("do_not_contact"):
            return False, "on the do-not-contact list"
        for pref in e.get("preferences", []):
            if pref["purpose"] != purpose:
                continue
            st = pref["status"]
            if st in ("paused", "opted_out"):
                since = (pref.get("updated_at") or "")[:10]
                src = f" ({pref['source']})" if pref.get("source") else ""
                return False, f"{st.replace('_', ' ')} since {since}{src}"
            if st == "no_record":
                return True, "warning: no consent on record for this purpose; a person should decide"
            return True, f"{st.replace('_', ' ')}"
    return True, "warning: no consent on record"


def may_contact(p, purpose):
    fn = _real("app.checks.consent", "may_contact")
    if fn:
        try:
            return fn(p, purpose)
        except Exception as e:
            print(f"[alex] C may_contact raised {e!r}; using stand-in", file=sys.stderr)
    return _stand_in_consent(p, purpose)


# ------------------------------------------------------------------ E: queue / approve

def _next_draft_id():
    n = max([int(m.group(1)) for d in contract.load("drafts") if (m := re.search(r"(\d+)$", d.draft_id))] or [0])
    return f"DR-{n + 1:04d}"


def make_draft(p, purpose, subject, body, why, related_id=""):
    body = body.rstrip() + f"\n\nFrom QWELL. Reply STOP to opt out of {OPT_OUT.get(purpose, 'these emails')}."
    return Draft(_next_draft_id(), p.person_ref, p.email, "email", purpose, subject, body, why, now(), related_id)


def queue_draft(d):
    fn = _real("app.outbox.queue", "queue_draft")
    if fn:
        try:
            return fn(d)
        except Exception as e:
            print(f"[alex] E queue_draft raised {e!r}; using stand-in", file=sys.stderr)
    ok, why = may_contact(person(d.person_ref), d.purpose)
    if not ok:
        d.status, d.note = "suppressed", why
    elif why.startswith("warning"):
        d.note = why
    return contract.upsert("drafts", d, "draft_id")


def approve(draft_id):
    fn = _real("app.outbox.queue", "approve")
    if fn:
        try:
            return fn(draft_id)
        except Exception as e:
            print(f"[alex] E approve raised {e!r}; using stand-in", file=sys.stderr)
    d = next(x for x in contract.load("drafts") if x.draft_id == draft_id)
    if d.status != "pending":
        return d
    code, res = mock.post("/outbox", {"to": d.to, "channel": d.channel, "purpose": d.purpose, "subject": d.subject,
                                      "body": d.body, "related_id": d.related_id}, allow_error=True)
    if code == 201:
        d.status, d.outbox_id = "approved", res.get("id", "")
        if res.get("warnings"):
            d.note = "; ".join(map(str, res["warnings"]))
    elif code == 409:
        d.status, d.note = "suppressed", f"outbox refused: {res.get('reason')} {res.get('detail') or res.get('message') or ''}".strip()
    else:
        d.note = f"outbox {code}: {res}"
    return contract.upsert("drafts", d, "draft_id")


def reject(draft_id):
    d = next(x for x in contract.load("drafts") if x.draft_id == draft_id)
    if d.status == "pending":
        d.status = "rejected"
        contract.upsert("drafts", d, "draft_id")
    return d


# ------------------------------------------------------------------ T21: every signup at the clock

def _signup_person(s):
    name = " ".join(x for x in (s.get("first_name"), s.get("last_name")) if x) or s["signup_id"]
    ids = {"signup": s["signup_id"], "ok_to_contact_for": s.get("ok_to_contact_for") or ""}
    if s.get("volunteer_id"):
        ids["volunteer"] = s["volunteer_id"]
    return Person(s["signup_id"], name, s.get("email") or "", s.get("phone") or "", "en", ids)


def _signup_message(s):
    parts = [("How I'd like to help", s.get("how_to_help")), ("Skills", s.get("skills_free_text")),
             ("Availability", s.get("availability_free_text")), ("Interests", s.get("interests_free_text")),
             ("Notes", s.get("notes"))]
    body = "\n".join(f"{k}: {v}" for k, v in parts if v)
    return {"event_id": s["signup_id"], "message_id": s["signup_id"], "at": s["submitted_at"],
            "received_at": s["submitted_at"], "body": body}


CHECK_IN = re.compile(r"(check in on )(\d{4}-\d{2}-\d{2})")


def refresh_check_ins(now=None):
    """T89: a draft still waiting for approval never promises a check-in date that has passed.
    Moves it (and its proposed offer) to a week after the scenario clock. Returns the draft ids changed."""
    try:
        today = dt.date.fromisoformat(str(now or mock.get("/clock")["now"])[:10]).isoformat()
    except Exception:
        return []
    new = (dt.date.fromisoformat(today) + dt.timedelta(days=7)).isoformat()
    changed, stale = [], set()
    for d in contract.load("drafts"):
        if d.status not in ("pending", "merged"):
            continue
        old = [m.group(2) for m in CHECK_IN.finditer(d.body or "") if m.group(2) < today]
        if old:
            d.body = CHECK_IN.sub(lambda m: m.group(1) + (new if m.group(2) < today else m.group(2)), d.body)
            stale |= {(d.person_ref, x) for x in old}
            changed.append(d)
    for d in changed:
        contract.upsert("drafts", d, "draft_id")
    for o in contract.load("offers"):
        if o.status == "proposed" and (o.person_ref, (o.follow_up_on or "")[:10]) in stale:
            o.follow_up_on = new
            contract.upsert("offers", o, "person_ref")
    return [d.draft_id for d in changed]


def privacy_sweep(use_judge=True):
    """T84/D23: B's sweep removes survey/research details from facts and people and adds an urgent
    hand-off for the Executive Director. It never breaks the page that calls it (None on failure)."""
    try:
        from app.core.privacy_sweep import sweep
        return sweep(use_judge=use_judge)
    except Exception as e:
        print(f"[pipeline] privacy sweep skipped: {e!r}", file=sys.stderr)
        return None


def ask_line(o):
    """T95: B's closing line: 'Reply 1 or 2 ...' when the offer has two options, else 'Reply yes ...'."""
    try:
        from app.core.match import ask_line as fn
        return fn(o)
    except Exception:
        return "Would you like it? Reply yes and we'll send it over."


def process_signups(workers=8):
    """Facts, hand-offs, offers and drafts for every signup visible at the clock. Returns a summary."""
    if paused():
        return {"paused": "PAUSED is on: nothing read, drafted or sent"}
    refresh_check_ins()  # T89: earlier drafts still waiting never promise a past date
    signups = [s for s in mock.get("/org/signups") if s["signup_id"] != "SU-ALEX"]  # Alex runs on the replay page
    # Who needs us: no reply yet (new), replied but no task yet (contacted), and paused (to show the check).
    # Placed people are on the roster and withdrawn people asked us to stop: no draft for them.
    needs = [s for s in signups if s["status"] in ("new", "contacted", "paused")]
    by_email = {}
    for s in sorted(needs, key=lambda s: s["submitted_at"]):
        by_email.setdefault((s.get("email") or s["signup_id"]).strip().lower(), []).append(s)
    dupes = {g[-1]["signup_id"]: [x["signup_id"] for x in g[:-1]] for g in by_email.values() if len(g) > 1}
    needs = [g[-1] for g in by_email.values()]  # one person, one message: the latest signup speaks for them
    done = {d.related_id for d in contract.load("drafts")} | {h.source_id for h in contract.load("handoffs")}
    todo = [s for s in needs if s["signup_id"] not in done]
    msgs = {s["signup_id"]: _signup_message(s) for s in todo}
    with ThreadPoolExecutor(workers) as ex:  # Claude calls in parallel; state writes stay sequential
        facts = dict(zip(msgs, ex.map(lambda sid: extract(sid, msgs[sid]), msgs)))
    opps = open_opps()
    summary = {"signups": len(signups), "need_a_reply": len(needs), "processed": len(todo),
               "duplicates_merged": sum(map(len, dupes.values())), "facts": 0, "handoffs": 0, "drafts": 0,
               "suppressed": 0, "no_fit": 0}
    handoffs = contract.load("handoffs")
    for s in todo:
        sid = s["signup_id"]
        seed = _signup_person(s)
        remember(facts[sid], person_seed=seed)
        summary["facts"] += len(facts[sid])
        h = screen(msgs[sid]["body"], sid, sid)
        if h:
            handoffs.append(h)
            contract.save("handoffs", handoffs)
            summary["handoffs"] += 1
            if h.kind not in ("accessibility", "language"):
                continue  # T29: crisis, business, unsure ... a person takes it; no automatic draft
            # T34/D17: language -> English draft for the coordinator; it goes out in their language at approval
        p = person(sid)
        if not p.email:
            p = seed
        o = offer_for(p, opps)
        first = p.name.split(" ")[0]
        hello = ("Thank you for signing up to volunteer with QWELL." if s["status"] == "new" else
                 "Thanks again for signing up to volunteer with QWELL. We haven't found you a first task yet, so here's one.")
        dup = f" (also signed up as {', '.join(dupes[sid])}: one message)" if sid in dupes else ""
        if o:
            contract.upsert("offers", o, "person_ref")
            d = make_draft(p, "volunteer_asks", f"A first task that fits: {o.title}",
                           f"Hi {first},\n\n{hello} {o.reason}\n\n"
                           f"{ask_line(o)} We'll check in on {o.follow_up_on}.",
                           f"{sid} signup ({s['status']}): offer {o.opp_id} ({o.minutes} min){dup}", sid)
        else:
            summary["no_fit"] += 1
            d = make_draft(p, "direct_reply", "Thanks for signing up with QWELL",
                           f"Hi {first},\n\nThank you for signing up to volunteer with QWELL. We read what you wrote, "
                           "and we're finding a first task that fits it. We'll write again within a week.",
                           f"{sid} signup ({s['status']}): no open task fits yet; ops lead to find one{dup}", sid)
        if s["status"] == "paused":  # they asked us to wait: record it, send nothing
            d.purpose, d.status = "volunteer_asks", "suppressed"
            d.note = f"signup paused since {s.get('status_updated')}; no ask until they come back"
            contract.upsert("drafts", d, "draft_id")
        else:
            d = queue_draft(d)
        summary["drafts"] += 1
        summary["suppressed"] += d.status == "suppressed"
    rep = privacy_sweep()  # T84/D23: survey/research details never stay in a relationship record
    if rep is not None:
        summary["privacy_details_removed"] = len(rep.get("removed") or [])
    return summary


if __name__ == "__main__":
    if sys.argv[1:2] == ["signups"]:
        print(json.dumps(process_signups(), indent=1))
    else:
        print(__doc__)
