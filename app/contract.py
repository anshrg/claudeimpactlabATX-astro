"""THE TEAM CONTRACT for Track 1 (Modern Organization Operations).

Every record that crosses an ownership boundary is defined here, plus the store that persists it.
Change this file only in its own commit (`T##: contract: ...`) with a line in team/DECISIONS.md.
Never add a field silently; never add a field that holds survey answers or member_ref.

Store: one JSON file per kind under state/ (gitignored, runtime). `python -m app.main --reset`
clears it. fixtures/ holds hand-written examples of every record, for building views and checks
before the real producer exists:  load("drafts", source=FIXTURES).

Function signatures other owners call (implementations live in the owner's directory):

  B  app/core/extract.py   facts_from_message(person_ref: str, message: dict) -> list[Fact]
                           message = an item from GET /test-inbox or /story/alex (has body, received_at/at, message_id/event_id)
  B  app/core/memory.py    remember(facts: list[Fact]) -> None ; person(person_ref: str) -> Person
  B  app/core/match.py     offer_for(person: Person, opportunities: list[dict]) -> Offer | None
  C  app/checks/screen.py  screen(text: str, person_ref: str = "", source_id: str = "") -> Handoff | None
                           (crisis, business inquiry, own-data request, complaint, scam, other language, unsure)
  C  app/checks/consent.py may_contact(person: Person, purpose: str) -> tuple[bool, str]
                           (asks GET /contact-preferences as of the clock; honours paused / opted_out / DNC)
  E  app/outbox/queue.py   queue_draft(d: Draft) -> Draft   (runs may_contact; merges same-person same-day drafts)
                           approve(draft_id: str) -> Draft  (POST /outbox; 409 -> status "suppressed")
  E  app/gifts/ledger.py   parse_notice(text: str) -> GiftRow ; add(row: GiftRow) -> GiftRow (flags duplicates)
                           export_csv(path: str) -> int (rows written)
  D  app/digest/build.py   build(as_of: str) -> Digest ; to_markdown(d: Digest) -> str

Views (A owns app/main.py): each app/views/<name>.py defines
  TITLE: str, ORDER: int, render(query: dict) -> str (an HTML fragment),
  and optionally post(form: dict) -> str | None (a path to redirect to).
app/main.py discovers them; adding a page never touches a shared file.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATE = ROOT / "state"
FIXTURES = ROOT / "fixtures"

PURPOSES = ("fundraising_appeals", "program_updates", "volunteer_asks", "event_invites", "direct_reply")
OWNER_ROLES = ("ops_lead", "CEO", "CTO", "CMO", "CRO", "CFO")


@dataclass
class Fact:
    """Something a person told us, with its source, so the system can remember and explain it."""
    person_ref: str            # P-ALEX / SU-0042 / V0083 ...
    key: str                   # availability_minutes_per_week | skills | language | remote_only |
                               # accessibility | paused_until | interest | giving_interest | contact_pause
    value: object              # e.g. 15, ["editing"], "es", True, "2027-01-01"
    source_id: str             # AX-08, SU-0031, a test-inbox message_id ...
    quote: str                 # the exact words that support it (shown in the UI)
    at: str                    # ISO time the person said it (scenario time)


@dataclass
class Person:
    person_ref: str
    name: str
    email: str = ""
    phone: str = ""
    language: str = "en"
    ids: dict = field(default_factory=dict)   # {"signup": "SU-ALEX", "volunteer": "V-ALEX", "donor": "D-ALEX"}
    facts: list = field(default_factory=list)  # list[Fact] (latest per key wins; history kept)

    def current(self, key, default=None):
        vals = [f for f in self.facts if (f["key"] if isinstance(f, dict) else f.key) == key]
        if not vals:
            return default
        last = vals[-1]
        return last["value"] if isinstance(last, dict) else last.value


@dataclass
class Offer:
    person_ref: str
    opp_id: str
    title: str
    minutes: int
    reason: str                # why it fits, citing the person's own words (shown to judges)
    follow_up_on: str          # ISO date we agreed to check back
    status: str = "proposed"   # proposed | offered | done | declined


@dataclass
class Draft:
    draft_id: str
    person_ref: str
    to: str
    channel: str               # email | sms
    purpose: str               # one of PURPOSES
    subject: str
    body: str                  # must say it's from QWELL and how to opt out
    why: str                   # one line for the approver: what triggered it
    created_at: str            # scenario clock time
    related_id: str = ""       # e.g. AX-08 for a direct_reply
    status: str = "pending"    # pending | approved | rejected | sent | suppressed | merged
    outbox_id: str = ""        # OB-0001 once recorded by the mock outbox
    note: str = ""             # suppression reason, merge target, etc.


@dataclass
class Handoff:
    """A decision that belongs to a person. The agent prepares it; it never acts on it."""
    person_ref: str
    kind: str                  # crisis | business | own_data | complaint | scam | language | accessibility | unsure | large_gift | privacy (D23)
    owner_role: str            # who should take it (OWNER_ROLES)
    summary: str               # one line for the digest
    source_id: str = ""
    quote: str = ""
    urgent: bool = False       # crisis = True: shown at the top, resources attached
    status: str = "open"       # open | taken | resolved


@dataclass
class GiftRow:
    gift_ref: str              # DEMO-017, DEMO-AX-1201 ...
    date: str                  # ISO date
    donor_label: str
    amount_usd: float
    purpose: str               # the donor's stated purpose, kept verbatim
    source_text: str           # the notice as pasted, shown beside the row
    status: str = "pending"    # pending | approved | duplicate
    duplicate_of: str = ""     # gift_ref of the row it duplicates
    thank_you: str = ""        # editable draft text in QWELL's voice


@dataclass
class Digest:
    as_of: str
    counts: dict               # must equal GET /org/activation?as_of=... counts
    progress: list             # strings: last week's movement
    needs_you: list            # list[Handoff] as dicts, most urgent first
    next_actions: list         # [{"owner_role", "action"}]
    minutes_saved_estimate: str = ""  # labelled as an estimate


KINDS = {"facts": Fact, "people": Person, "offers": Offer, "drafts": Draft,
         "handoffs": Handoff, "gifts": GiftRow, "digests": Digest}


def _path(kind, source=None):
    return (source or STATE) / f"{kind}.json"


def load(kind, source=None):
    """All records of a kind as dataclass instances. Missing file = empty list."""
    p = _path(kind, source)
    if not p.exists():
        return []
    cls = KINDS[kind]
    names = {f.name for f in fields(cls)}
    return [cls(**{k: v for k, v in row.items() if k in names}) for row in json.loads(p.read_text())]


def save(kind, items):
    STATE.mkdir(exist_ok=True)
    rows = [asdict(i) if not isinstance(i, dict) else i for i in items]
    tmp = _path(kind).with_suffix(".tmp")
    tmp.write_text(json.dumps(rows, indent=1, default=str))
    tmp.replace(_path(kind))


def upsert(kind, item, key):
    """Replace the record whose `key` field matches, or append. Returns the item."""
    items = load(kind)
    k = getattr(item, key)
    items = [i for i in items if getattr(i, key) != k] + [item]
    save(kind, items)
    return item


def reset():
    for kind in KINDS:
        p = _path(kind)
        if p.exists():
            p.unlink()
