"""What each person has told us (T13, owner B).

    remember(facts, person_seed=None)   add facts; keeps state/facts.json and state/people.json current
    person(person_ref) -> Person        the person, with every fact in time order (latest per key wins)
    history(person_ref, key) -> list    that key's facts, oldest first, as dicts
"""
from __future__ import annotations

from dataclasses import asdict

from app import contract
from app.contract import Fact, Person

ALEX = "P-ALEX"


def _fd(f):
    return f if isinstance(f, dict) else asdict(f)


def _seed(ref):
    """A starting record for someone we haven't stored yet."""
    if ref == ALEX:
        return Person(ALEX, "Alex Reyes", "alex.reyes@example.net", "512-555-0142", "en",
                      {"signup": "SU-ALEX", "volunteer": "V-ALEX", "donor": "D-ALEX"})
    if ref.startswith("SU-"):
        try:
            from shared import mock
            code, s = mock.get(f"/org/signups/{ref}", allow_error=True)
            if code == 200 and isinstance(s, dict):
                s = s.get("signup", s)
                name = " ".join(x for x in (s.get("first_name"), s.get("last_name")) if x) or ref
                ids = {"signup": ref, "ok_to_contact_for": s.get("ok_to_contact_for") or ""}
                if s.get("volunteer_id"):
                    ids["volunteer"] = s["volunteer_id"]
                return Person(ref, name, s.get("email") or "", s.get("phone") or "", "en", ids)
        except Exception:
            pass
    return Person(ref, ref)


def _ordered(facts):
    return sorted((_fd(f) for f in facts), key=lambda f: f.get("at") or "")


def remember(facts, person_seed=None):
    facts = [f if isinstance(f, Fact) else Fact(**f) for f in facts]
    have = contract.load("facts")
    seen = {(f.person_ref, f.source_id, f.key) for f in have}
    new = []
    for f in facts:
        k = (f.person_ref, f.source_id, f.key)
        if k not in seen:
            seen.add(k)
            new.append(f)
    have += new
    contract.save("facts", have)

    people = {p.person_ref: p for p in contract.load("people")}
    refs = {f.person_ref for f in new} | ({person_seed.person_ref} if person_seed else set())
    for ref in refs:
        p = people.get(ref) or (person_seed if person_seed and person_seed.person_ref == ref else None) or _seed(ref)
        p.facts = _ordered(f for f in have if f.person_ref == ref)
        if p.current("language"):
            p.language = p.current("language")
        people[ref] = p
    contract.save("people", list(people.values()))


def person(person_ref):
    for p in contract.load("people"):
        if p.person_ref == person_ref:
            p.facts = _ordered(p.facts)
            return p
    p = _seed(person_ref)
    p.facts = _ordered(f for f in contract.load("facts") if f.person_ref == person_ref)
    return p


def history(person_ref, key):
    return [f for f in person(person_ref).facts if f["key"] == key]
