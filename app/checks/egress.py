"""C: may this payload leave the machine for an outside tool (Attio, Google)?  (T64)

    from app.checks.egress import allowed, require, handoff_task
    ok, why = allowed("attio", payload)     # (False, "...") names the first rule it breaks
    require("attio", payload)               # raises EgressBlocked; every connector calls this before a push
    handoff_task(h)                         # a Handoff as a summary-only task (no quote, no address)

Refused, for every system:
  - a system that isn't on the allowlist; any Gmail call that sends (drafts only)
  - member_ref (key or value: checked against the real values, locally), survey markers
    (DEMO_PRIVATE_*), survey fields (loneliness_score, gender_identity ...) or a survey answer's text
  - crisis content: crisis wording, a crisis hand-off's quote, or any hand-off that carries its quote
  - an inbox sender's address (hand-offs use the message id), unless that address is a known person
  - a do-not-contact person's address
  - an address that isn't fake (example.com/.org/.net or *.example) or listed in QWELL_SANDBOX_EMAILS
Refused for person records (attio, gmail, google_calendar, google_sheets): taking part in a survey or
research study (B's app.core.privacy.participation, D23), e.g. Alex's AX-15. Research as a *skill*
("Research and fact-checking", SU-0011/0016/0056) is fine (T81). The digest doc may name the program.

Standard library only; no network. Data files are read once and stay on this machine.
"""
from __future__ import annotations

import csv
import json
import os
import re
from functools import lru_cache

from app import contract
from app.contract import ROOT

SYSTEMS = {"attio", "google_docs", "google_drive", "google_sheets", "google_calendar", "gmail", "file"}
PERSON_SYSTEMS = {"attio", "gmail", "google_calendar", "google_sheets"}
FAKE_DOMAIN = re.compile(r"@([\w-]+\.)*(example\.(com|org|net)|[\w-]+\.example)$", re.I)
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
MARKER = re.compile(r"DEMO_PRIVATE_\d+")
RESEARCH = re.compile(r"\b(survey|surveys|questionnaire|research)\b", re.I)
SURVEY_KEYS = {"member_ref", "survey", "survey_answer", "survey_answers", "lack_companionship", "feel_left_out",
               "feel_isolated", "loneliness_score", "part_of_a_community", "feel_valued_member", "gender_identity",
               "sexual_orientation", "race_ethnicity", "disability", "housing", "age_band"}


class EgressBlocked(ValueError):
    pass


# ------------------------------------------------------------------ local reference data (read once)

def _csv(path, col):
    p = ROOT / path
    if not p.exists():
        return set()
    with open(p, newline="") as fh:
        return {(r.get(col) or "").strip().lower() for r in csv.DictReader(fh)} - {""}


@lru_cache(maxsize=1)
def _member_refs():
    return _csv("data/privacy/redemptions.csv", "member_ref")


@lru_cache(maxsize=1)
def _survey_texts():
    p = ROOT / "data/privacy/survey_free_text.jsonl"
    out = set()
    if p.exists():
        with open(p) as fh:
            lines = fh.readlines()
        for line in lines:
            t = _norm(json.loads(line).get("text", ""))
            if len(t) >= 20:
                out.add(t)
    return out


@lru_cache(maxsize=1)
def _people_emails():
    return (_csv("data/org-ops/volunteer-journey/signups.csv", "email") | _csv("data/org-ops/volunteers.csv", "email")
            | _csv("data/fundraising/donors.csv", "email") | {"alex.reyes@example.net"})


@lru_cache(maxsize=1)
def _inbox_emails():
    p = ROOT / "data/org-ops/inbox.jsonl"
    if not p.exists():
        return set()
    with open(p) as fh:
        return {json.loads(l)["from_email"].strip().lower() for l in fh}


@lru_cache(maxsize=1)
def _dnc_emails():
    return _csv("data/fundraising/do_not_contact.csv", "email")


def _crisis_texts():
    """Quotes of crisis hand-offs in state (not cached: hand-offs change while the app runs)."""
    return {_norm(h.quote) for h in contract.load("handoffs") if h.kind == "crisis" and len(h.quote or "") >= 12}


# ------------------------------------------------------------------ walking a payload

def _norm(s):
    return re.sub(r"\s+", " ", str(s)).strip().lower()


def _walk(x, keys, strings, dicts):
    if isinstance(x, dict):
        dicts.append(x)
        for k, v in x.items():
            keys.append(str(k).lower())
            _walk(v, keys, strings, dicts)
    elif isinstance(x, (list, tuple, set)):
        for v in x:
            _walk(v, keys, strings, dicts)
    elif isinstance(x, str):
        strings.append(x)
    elif hasattr(x, "__dataclass_fields__"):
        from dataclasses import asdict
        _walk(asdict(x), keys, strings, dicts)


def _participation(text):
    """B's local participation rule (D23); if it can't load, fall back to the stricter word check."""
    try:
        from app.core.privacy import participation
        return participation(text)
    except Exception:
        return bool(RESEARCH.search(text))


def _sandbox():
    return {e.strip().lower() for e in os.environ.get("QWELL_SANDBOX_EMAILS", "").split(",") if e.strip()}


# ------------------------------------------------------------------ the check

def allowed(system, payload):
    """(ok, reason). The first rule broken decides; reasons never repeat the blocked content."""
    from app.checks.screen import CRISIS, RESOURCES

    system = (system or "").strip().lower()
    if system not in SYSTEMS:
        return False, f"'{system}' isn't on the egress allowlist ({', '.join(sorted(SYSTEMS))})"
    keys, strings, dicts = [], [], []
    _walk(payload, keys, strings, dicts)
    blob = "\n".join(strings)
    low = _norm(blob)

    if system == "gmail":
        verbs = {_norm(d.get(k, "")) for d in dicts for k in ("action", "method", "op") if isinstance(d.get(k), str)}
        if verbs & {"send", "messages.send", "users.messages.send", "drafts.send", "users.drafts.send"}:
            return False, "Gmail can only create drafts here; nothing is ever sent"

    bad_keys = sorted(set(keys) & SURVEY_KEYS)
    if bad_keys:
        return False, f"identifying or survey field(s) {', '.join(bad_keys)} never leave this machine"
    if MARKER.search(blob):
        return False, "contains a survey marker (a confidential answer)"
    tokens = set(re.findall(r"\b[a-z]_[a-z0-9]{8}\b", blob.lower()))
    if tokens & _member_refs():
        return False, "contains a member_ref (identifying; aggregate it on this machine instead)"
    if any(t in low for t in _survey_texts()):
        return False, "contains a survey answer's text; survey answers are never linked to a person"
    if system in PERSON_SYSTEMS and _participation(blob):
        return False, "mentions taking part in a survey or research; that stays out of the relationship record"

    for d in dicts:
        if "kind" in d and "owner_role" in d and (d.get("quote") or "").strip():
            return False, f"a {d.get('kind')} hand-off must leave as a summary only, without the person's words"
    if CRISIS.search(blob.replace(RESOURCES, "")):
        return False, "contains crisis wording; a crisis stays with a person on this machine"
    if any(t in low for t in _crisis_texts()):
        return False, "contains the words of a crisis message"

    sandbox = _sandbox()
    for e in {m.lower() for m in EMAIL.findall(blob)}:
        if e in _dnc_emails():
            return False, "includes the address of someone on the do-not-contact list"
        if e in _inbox_emails() and e not in _people_emails():
            return False, "includes an inbox sender's address; hand-offs refer to the message id instead"
        if not FAKE_DOMAIN.search(e) and e not in sandbox:
            return False, "includes an address that isn't a fake or sandbox address (QWELL_SANDBOX_EMAILS)"
    return True, f"ok for {system}: {len(strings)} text field(s) checked"


def require(system, payload):
    """Raise EgressBlocked unless allowed(); returns the payload so a connector can write `body = require(...)`."""
    ok, why = allowed(system, payload)
    if not ok:
        raise EgressBlocked(f"Not sent to {system}: {why}.")
    return payload


def handoff_task(h):
    """A hand-off as an outside task: summary, owner and the source id only. Assignee from
    QWELL_ASSIGNEE_<ROLE> (e.g. QWELL_ASSIGNEE_CRO=...); blank means 'unassigned' in the tool."""
    d = h if isinstance(h, dict) else {k: getattr(h, k) for k in ("kind", "owner_role", "summary", "source_id",
                                                                   "urgent", "status", "person_ref")}
    role = d.get("owner_role") or "ops_lead"
    ref = d.get("source_id") or d.get("person_ref") or ""
    return {"title": f"{'URGENT: ' if d.get('urgent') else ''}{d.get('kind', 'hand-off')} ({ref})",
            "body": d.get("summary", ""), "owner_role": role,
            "assignee": os.environ.get(f"QWELL_ASSIGNEE_{role.upper()}", ""),
            "source_id": ref, "urgent": bool(d.get("urgent")), "status": d.get("status", "open")}


if __name__ == "__main__":  # python -m app.checks.egress  -> checks every hand-off in state as an Attio task
    for h in contract.load("handoffs"):
        ok, why = allowed("attio", handoff_task(h))
        print(f"{'ok ' if ok else 'NO '} {h.source_id:10} {h.kind:13} {why}")
