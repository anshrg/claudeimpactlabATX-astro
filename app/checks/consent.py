"""C: may we contact this person for this purpose, as of the scenario clock?  (T16)

    from app.checks.consent import may_contact, check
    ok, reason = may_contact(person, "fundraising_appeals")
    # ok=False -> don't draft; show `reason` to the approver.
    # ok=True and reason starts with "warning:" -> allowed, but a person should look first.

Rules, in order (the first that applies decides):
  1. Do-not-contact list (mock API flag, or data/fundraising/do_not_contact.csv): never, for any purpose.
  2. direct_reply: allowed. A one-to-one answer to someone's own message isn't marketing.
  3. GET /contact-preferences says paused or opted_out right now: no. The outbox would refuse it anyway.
  4. Otherwise the most recent thing the person told us about this purpose wins:
       - the preference record's opt-in (donation checkout, volunteer join, ...)
       - their signup form: each purpose ticked or left unticked in `ok_to_contact_for`
       - a paused signup (SU-0023: "wait until January") pauses volunteer asks until the date in the note
       - their own words remembered by B: `contact_pause` facts (and `paused_until` from the same message)
     A pause whose end date has passed no longer counts. Ties go to the more careful answer.
     So SU-0024's form ("please don't send me extra donation emails", appeals unticked) beats an
     older donor-checkout opt-in.
  5. Nothing on record: fundraising appeals need a recorded opt-in, so no (team decision D09).
     Any other purpose is allowed with a warning so a person decides.

Standard library only. Reads the mock API through shared.mock, so it answers "as of" the mock's clock.
"""
from __future__ import annotations

import csv
import re
from datetime import datetime, timedelta, timezone

from app.contract import PURPOSES, ROOT
from shared import mock

CHICAGO = timezone(timedelta(hours=-6))  # scenario times are all -06:00 from Nov 2 on
DNC_CSV = ROOT / "data" / "fundraising" / "do_not_contact.csv"
WORDS = {"fundraising_appeals": "fundraising appeals", "program_updates": "program updates",
         "volunteer_asks": "volunteer asks", "event_invites": "event invitations",
         "direct_reply": "a direct reply"}
MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september",
          "october", "november", "december"]
_DNC = None


# ------------------------------------------------------------------ small helpers

def _ts(s):
    """ISO date or datetime -> aware datetime (a bare date means midnight Chicago time)."""
    if not s:
        return None
    s = str(s).strip()
    try:
        d = datetime.fromisoformat(s)
    except ValueError:
        try:
            d = datetime.fromisoformat(s[:10])
        except ValueError:
            return None
    return d if d.tzinfo else d.replace(tzinfo=CHICAGO)


def _day(d):
    return f"{d:%b} {d.day}, {d.year}" if d else "an unknown date"


def _get(path):
    """GET from the mock; None on 404 (unknown person, or not submitted yet at the clock)."""
    code, body = mock.get(path, allow_error=True)
    return body if code == 200 else None


def _field(f, name):
    return f.get(name) if isinstance(f, dict) else getattr(f, name, None)


def _dnc_rows():
    global _DNC
    if _DNC is None:
        with open(DNC_CSV, newline="") as fh:
            _DNC = {r["email"].strip().lower(): r for r in csv.DictReader(fh) if r.get("email")}
    return _DNC


def _pause_end_from_note(note, since):
    """'... wait until January ...' -> the first day of that month after `since`. None if no date."""
    text = (note or "").lower()
    m = re.search(r"until (\d{4}-\d{2}-\d{2})", text)
    if m:
        return _ts(m.group(1))
    m = re.search(r"until (?:early |mid-?)?(" + "|".join(MONTHS) + r")\b(?: (\d{4}))?", text)
    if not m or not since:
        return None
    month = MONTHS.index(m.group(1)) + 1
    year = int(m.group(2)) if m.group(2) else since.year + (1 if month <= since.month else 0)
    return datetime(year, month, 1, tzinfo=CHICAGO)


# ------------------------------------------------------------------ gathering what we know

def _preference_entities(person):
    """Every preference record that matches the person's ids or email, de-duplicated."""
    ids = person.ids or {}
    keys = [ids.get("volunteer"), ids.get("donor"), person.person_ref]
    if (ids.get("signup") or "") == "SU-ALEX":
        keys.append("SU-ALEX")
    seen, out = set(), []
    queries = [f"entity_id={k}" for k in keys if k and not str(k).startswith("SU-0")]
    if person.email:
        queries.append(f"email={person.email.strip()}")
    for q in queries:
        body = _get(f"/contact-preferences?{q}")
        for e in (body or {}).get("entities", []):
            if e["entity_id"] not in seen:
                seen.add(e["entity_id"])
                out.append(e)
    return out


def _signups(person):
    ids = person.ids or {}
    refs = [ids.get("signup"), person.person_ref if str(person.person_ref).startswith("SU-") else None]
    out = []
    for ref in dict.fromkeys(r for r in refs if r):
        s = _get(f"/org/signups/{ref}")
        if s:
            out.append(s)
    if not out and ids.get("ok_to_contact_for") is not None:  # A's Person carries the form's ticks
        out.append({"signup_id": ids.get("signup") or person.person_ref, "submitted_at": None,
                    "ok_to_contact_for": ids["ok_to_contact_for"], "status": "", "notes": ""})
    return out


def _statements(person, purpose, now, prefs):
    """Dated yes/no statements about this purpose. Each: (at, ok, reason, pause_end or None)."""
    out = []
    for e in prefs:
        for p in e.get("preferences", []):
            if p["purpose"] == purpose and p["status"] == "opted_in":
                out.append((_ts(p.get("updated_at")), True,
                            f"opted in on {_day(_ts(p.get('updated_at')))} ({p.get('source') or e['entity_id']})", None))

    for s in _signups(person):
        ticked = [t.strip() for t in (s.get("ok_to_contact_for") or "").split(";") if t.strip()]
        at = _ts(s.get("submitted_at"))
        if ticked or s.get("submitted_at"):
            if purpose in ticked:
                out.append((at, True, f"ticked {WORDS[purpose]} on their signup form ({s['signup_id']})", None))
            else:
                out.append((at, False, f"didn't tick {WORDS[purpose]} on their signup form ({s['signup_id']}, "
                                       f"{_day(at)}); they agreed to: {', '.join(WORDS.get(t, t) for t in ticked) or 'nothing'}",
                            None))
        if s.get("status") == "paused" and purpose == "volunteer_asks":
            since = _ts(s.get("status_updated"))
            end = _pause_end_from_note(s.get("notes"), since)
            note = (s.get("notes") or "").strip()
            out.append((since, False, f"asked on {_day(since)} for no volunteer asks"
                                      f"{' until ' + _day(end) if end else ''} ({s['signup_id']}: \"{note}\")", end))

    facts = [f for f in (person.facts or []) if (_ts(_field(f, "at")) or now) <= now]
    until_by_source = {_field(f, "source_id"): _ts(_field(f, "value")) for f in facts
                       if _field(f, "key") == "paused_until"}
    for f in facts:
        key, val, at = _field(f, "key"), _field(f, "value"), _ts(_field(f, "at"))
        src, quote = _field(f, "source_id"), _field(f, "quote") or ""
        if key == "contact_pause":
            paused = val if isinstance(val, list) else [val]
            if purpose in paused or "all" in paused:
                end = until_by_source.get(src)
                out.append((at, False, f"asked on {_day(at)} to pause {WORDS[purpose]}"
                                       f"{' until ' + _day(end) if end else ''} ({src}: \"{quote}\")", end))
        elif key == "paused_until" and purpose == "volunteer_asks":
            if not any(_field(g, "key") == "contact_pause" and _field(g, "source_id") == src for g in facts):
                end = _ts(val)
                out.append((at, False, f"asked on {_day(at)} for a break until {_day(end)} ({src}: \"{quote}\")", end))
    return out


# ------------------------------------------------------------------ the check

def check(person, purpose, now=None):
    """Full answer: {"ok", "reason", "warning", "rule", "as_of"}. may_contact() wraps this."""
    now_s = now or mock.get("/clock")["now"]
    now_t = _ts(now_s)

    def answer(ok, reason, rule, warning=False):
        return {"ok": ok, "reason": ("warning: " + reason) if warning else reason, "warning": warning,
                "rule": rule, "as_of": now_s, "purpose": purpose, "person_ref": person.person_ref}

    if purpose not in PURPOSES:
        return answer(False, f"unknown purpose {purpose!r}; expected one of {', '.join(PURPOSES)}", "purpose")

    prefs = _preference_entities(person)
    dnc = [e for e in prefs if e.get("do_not_contact")]
    local = _dnc_rows().get((person.email or "").strip().lower())
    if dnc or local:
        why = (local or {}).get("reason") or "asked not to be contacted"
        return answer(False, f"on the do-not-contact list ({why}); no contact for any purpose", "do_not_contact")

    if purpose == "direct_reply":
        return answer(True, "a one-to-one reply to their own message", "direct_reply")

    for e in prefs:
        for p in e.get("preferences", []):
            if p["purpose"] == purpose and p["status"] in ("paused", "opted_out"):
                since = _ts(p.get("updated_at"))
                note = f": {p['note']}" if p.get("note") else ""
                return answer(False, f"{WORDS[purpose]} {p['status'].replace('_', ' ')} since {_day(since)} "
                                     f"({p.get('source') or e['entity_id']}){note}", "preference_" + p["status"])

    live, ended = [], []
    for st in _statements(person, purpose, now_t, prefs):
        (ended if (st[3] and st[3] <= now_t) else live).append(st)
    if live:
        live.sort(key=lambda s: (s[0] or datetime.min.replace(tzinfo=CHICAGO), not s[1]))
        at, ok, reason, _ = live[-1]
        if ok and ended:
            reason += f"; their pause ended on {_day(max(s[3] for s in ended))}"
        older_yes = [s for s in live[:-1] if s[1]]
        if not ok and older_yes:  # the person's newer words beat an older opt-in (SU-0024)
            reason += f"; this overrides an older record: {older_yes[-1][2]}"
        return answer(ok, reason, "latest_statement")

    if purpose == "fundraising_appeals":
        return answer(False, "no opt-in to fundraising appeals on record; volunteering or giving isn't "
                             "consent to appeals, so ask a person before anyone sends one", "no_record_appeals")
    return answer(True, f"no consent on record for {WORDS[purpose]}; a person should decide", "no_record",
                  warning=True)


def may_contact(person, purpose):
    """Contract: (allowed, human-readable reason). Reasons that start with "warning:" mean a person decides."""
    r = check(person, purpose)
    return r["ok"], r["reason"]


if __name__ == "__main__":  # python -m app.checks.consent  (needs the mock API running)
    from app.contract import Person
    people = [Person("P-ALEX", "Alex Reyes", "alex.reyes@example.net",
                     ids={"signup": "SU-ALEX", "volunteer": "V-ALEX", "donor": "D-ALEX"}),
              Person("SU-0023", "Tamsin Vega", "tamsin.vega@example.com", ids={"signup": "SU-0023"}),
              Person("SU-0024", "Ana Adams", "ana.adams@example.org", ids={"signup": "SU-0024"}),
              Person("D0052", "Avery Young", "avery.young@example.net", ids={"donor": "D0052"})]
    print("as of", mock.get("/clock")["now"])
    for p in people:
        for purpose in PURPOSES:
            ok, why = may_contact(p, purpose)
            print(f"{p.person_ref:8} {purpose:20} {'YES' if ok else 'no ':3}  {why}")
