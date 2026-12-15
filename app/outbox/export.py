"""Portable export (T22, owner: E). QWELL's records out as plain CSV, loadable anywhere.

    python -m app.outbox.export              # writes state/exports/*.csv, prints row counts
    python -m app.outbox.export some/dir     # somewhere else
    from app.outbox.export import csv_text   # csv_text("people") -> str (the Export page uses this)

Files (UTF-8, header row, one record per row, lists joined with "; "):
  people.csv    one row per person: ids, contact, language, what they told us (current value of each
                fact + its source id), contact permission per purpose as of the scenario clock,
                stage and next action
  offers.csv    first tasks offered, with the reason and the agreed follow-up date
  drafts.csv    every drafted message and what happened to it (pending/approved/suppressed/merged...)
  handoffs.csv  decisions waiting for a person, with the owner role
  gifts.csv     the gift ledger (approved rows + TOTAL), same as the Gifts page export

Import presets (T69), built from the files above with a CRM's own column names:
  attio_people.csv   Attio People CSV import: Name, Email addresses, Phone numbers, Description, plus
                     custom attributes. People on data/fundraising/do_not_contact.csv get blank contact
                     fields and consent_* = "do_not_contact".

Never exported: member_ref, survey answers (neither is in the contract), and the quoted words of a
crisis hand-off (the summary and owner are enough for whoever picks it up).
"""
from __future__ import annotations

import csv
import importlib
import io
import sys
from pathlib import Path

from app import contract
from app.contract import PURPOSES, STATE, Person

EXPORT_DIR = STATE / "exports"
KINDS = ("people", "offers", "drafts", "handoffs", "gifts")
PRESETS = ("attio_people",)
DNC_FILE = contract.ROOT / "data" / "fundraising" / "do_not_contact.csv"
ATTIO_PEOPLE = ["Name", "Email addresses", "Phone numbers", "Description", "language",
                "availability_minutes_per_week", "skills", "remote_only", "stage", "next_action",
                "consent_fundraising_appeals", "consent_program_updates", "consent_volunteer_asks",
                "consent_event_invites"]
FACT_KEYS = ("availability_minutes_per_week", "skills", "interest", "remote_only",
             "accessibility", "paused_until", "contact_pause", "giving_interest")


def _flat(v):
    if isinstance(v, (list, tuple)):
        return "; ".join(map(str, v))
    if isinstance(v, dict):
        return "; ".join(f"{k}={x}" for k, x in v.items())
    return "" if v is None else str(v)


def _fn(module, name):
    try:
        return getattr(importlib.import_module(module), name)
    except Exception:
        return None


def _people():
    """Everyone we hold a record for: the people store, plus anyone only named on an offer/draft/hand-off."""
    people = {p.person_ref: p for p in contract.load("people")}
    remembered = _fn("app.core.memory", "person")
    refs = list(people)
    for kind in ("offers", "drafts", "handoffs"):
        refs += [r.person_ref for r in contract.load(kind)]
    for ref in dict.fromkeys(refs):
        if remembered:
            try:
                p = remembered(ref)
                if p and (p.name or p.facts):
                    people[ref] = p
                    continue
            except Exception:
                pass
        people.setdefault(ref, Person(ref, ""))
    return list(people.values())


def _permissions(p):
    """{purpose: "yes" | "no: why" | "ask: why"} as of the scenario clock, via C's may_contact."""
    may = _fn("app.checks.consent", "may_contact")
    out = {}
    for purpose in PURPOSES:
        if not may or not (p.email or p.phone):
            out[purpose] = "unknown"
            continue
        try:
            ok, why = may(p, purpose)
        except Exception as e:  # mock API down: say so once per cell, briefly
            out[purpose] = "unknown (mock API not reachable)" if "not reachable" in str(e) else "unknown"
            continue
        why = str(why or "")
        out[purpose] = ("ask: " + why.removeprefix("warning:").strip()) if ok and why.startswith("warning") \
            else ("yes" if ok else f"no: {why}")
    return out


def _stage_and_next(ref, offers, drafts, handoffs):
    open_h = [h for h in handoffs if h.person_ref == ref and h.status == "open"]
    if open_h:
        h = sorted(open_h, key=lambda h: not h.urgent)[0]
        return ("needs a person" + (" (urgent)" if h.urgent else ""), f"{h.owner_role}: {h.summary}")
    mine = [o for o in offers if o.person_ref == ref]
    waiting = [d for d in drafts if d.person_ref == ref and d.status == "pending"]
    if mine:
        o = mine[-1]
        if o.status == "done":
            return "active", "offer a next task"
        if o.status == "declined":
            return "declined offer", "offer something else or check in"
        if o.status == "offered":
            return "offered", f"follow up on {o.follow_up_on} about {o.title}"
        return "offer proposed", "approve the offer draft" if waiting else f"draft the offer: {o.title}"
    if waiting:
        return "draft waiting", f"approve {waiting[0].draft_id}"
    return "new", "match a first task"


def rows(kind):
    """(header, list of rows) for one export kind."""
    if kind == "gifts":
        text = _fn("app.gifts.ledger", "csv_text")
        if text:
            r = list(csv.reader(io.StringIO(text())))
            return (r[0], r[1:]) if r else ([], [])
        kind_rows = contract.load("gifts")
        head = ["gift_ref", "date", "donor_label", "amount_usd", "purpose", "status", "duplicate_of"]
        return head, [[_flat(getattr(g, h)) for h in head] for g in kind_rows]

    offers, drafts, handoffs = contract.load("offers"), contract.load("drafts"), contract.load("handoffs")
    if kind == "people":
        head = (["person_ref", "name", "email", "phone", "language", "signup_id", "volunteer_id", "donor_id"]
                + list(FACT_KEYS) + ["fact_sources"] + [f"ok_{p}" for p in PURPOSES]
                + ["stage", "next_action"])
        out = []
        for p in sorted(_people(), key=lambda p: p.person_ref):
            facts = [f if isinstance(f, dict) else f.__dict__ for f in p.facts]
            sources = dict.fromkeys(f.get("source_id", "") for f in facts if f.get("source_id"))
            perms = _permissions(p)
            stage, nxt = _stage_and_next(p.person_ref, offers, drafts, handoffs)
            out.append([p.person_ref, p.name, p.email, p.phone, p.current("language", p.language),
                        p.ids.get("signup", ""), p.ids.get("volunteer", ""), p.ids.get("donor", "")]
                       + [_flat(p.current(k)) for k in FACT_KEYS] + [_flat(list(sources))]
                       + [perms[x] for x in PURPOSES] + [stage, nxt])
        return head, out
    if kind == "offers":
        head = ["person_ref", "opp_id", "title", "minutes", "reason", "follow_up_on", "status"]
        return head, [[_flat(getattr(o, h)) for h in head] for o in offers]
    if kind == "drafts":
        head = ["draft_id", "person_ref", "to", "channel", "purpose", "subject", "body", "why",
                "created_at", "related_id", "status", "outbox_id", "note"]
        return head, [[_flat(getattr(d, h)) for h in head] for d in drafts]
    if kind == "handoffs":
        head = ["person_ref", "kind", "owner_role", "summary", "source_id", "quote", "urgent", "status"]
        return head, [[_flat("" if (h.kind == "crisis" and c == "quote") else getattr(h, c)) for c in head]
                      for h in sorted(handoffs, key=lambda h: (not h.urgent, h.status != "open"))]
    if kind == "attio_people":
        return ATTIO_PEOPLE, _attio_people()
    raise ValueError(f"unknown export {kind!r}; use one of {KINDS + PRESETS}")


def _dnc():
    """(emails, entity ids) on the do-not-contact list."""
    emails, ids = set(), set()
    try:
        with open(DNC_FILE, newline="", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                emails.add((r.get("email") or "").strip().lower())
                ids.add((r.get("entity_id") or "").strip())
    except OSError:
        pass
    return emails - {""}, ids - {""}


def _attio_people():
    """Attio People rows from the people export (same data, Attio's column names)."""
    head, body = rows("people")
    emails, ids = _dnc()
    out = []
    for r in body:
        p = dict(zip(head, r))
        dnc = (p["email"].strip().lower() in emails
               or any(p[k] in ids for k in ("person_ref", "signup_id", "volunteer_id", "donor_id") if p[k]))
        ref_ids = ", ".join(f"{k.removesuffix('_id')} {p[k]}" for k in ("signup_id", "volunteer_id", "donor_id")
                            if p[k])
        desc = f"QWELL {p['person_ref']}" + (f" ({ref_ids})" if ref_ids else "")
        if dnc:
            desc += "; on the do-not-contact list"
        consent = {x: ("do_not_contact" if dnc else p[f"ok_{x}"]) for x in
                   ("fundraising_appeals", "program_updates", "volunteer_asks", "event_invites")}
        out.append([p["name"] or p["person_ref"], "" if dnc else p["email"], "" if dnc else p["phone"], desc, p["language"],
                    p["availability_minutes_per_week"], p["skills"], p["remote_only"], p["stage"],
                    p["next_action"]] + [consent[x] for x in
                                         ("fundraising_appeals", "program_updates", "volunteer_asks",
                                          "event_invites")])
    return out


def csv_text(kind) -> str:
    head, body = rows(kind)
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(head)
    w.writerows(body)
    return buf.getvalue()


def export_all(directory=EXPORT_DIR) -> dict:
    """Write every kind to <directory>/<kind>.csv. Returns {kind: data rows written}."""
    d = Path(directory)
    d.mkdir(parents=True, exist_ok=True)
    counts = {}
    for kind in KINDS + PRESETS:
        text = csv_text(kind)
        (d / f"{kind}.csv").write_text(text, encoding="utf-8")
        counts[kind] = max(text.count("\n") - 1, 0)
    return counts


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else EXPORT_DIR
    for k, n in export_all(target).items():
        print(f"{target / (k + '.csv')}: {n} rows")
