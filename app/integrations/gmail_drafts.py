"""Approved drafts -> Gmail drafts, never sent (T68, owner: E).

A person approves a message in the queue (app.outbox.queue.approve); the mock outbox records it.
This connector then puts exactly that recorded text into the coordinator's Gmail as a *draft*, so a
person still presses Send in Gmail. Nothing here ever sends.

    python -m app.integrations.gmail_drafts            # the plan: create / skip + why, and counts
    python -m app.integrations.gmail_drafts --apply    # write the drafts (file mode: .eml files)

Modes (env QWELL_INTEGRATIONS, default "file"):
  file  writes state/integrations/gmail_drafts/<draft_id>.eml (byte-identical on rerun) and one
        JSON line per change to state/integrations/log.jsonl. No network, no credentials.
  api   not built yet (see TODO below).

TODO(T60, api mode): re-base GmailDrafts on app.integrations.base.Connector once A lands it, and in
api mode call users.drafts.create ONLY, with the OAuth scope
https://www.googleapis.com/auth/gmail.compose and nothing wider. Never call users.messages.send or
users.drafts.send. Credentials come from app.integrations.google_auth (never from this file).
Idempotency in api mode: keep draft_id -> Gmail draft id in the log and skip ids already created.

What becomes a draft: only queue drafts with status "approved"/"sent" AND an outbox_id (OB-...), in
the exact words recorded in the outbox: the subject and the body with the QWELL footer and opt-out
line, in the person's language when it went out translated (read from the translation cache only;
this never calls Claude). Skipped, with the reason: pending, merged, suppressed, rejected, anyone on
the do-not-contact list, crisis hand-offs, anything carrying private markers, and any draft whose
recorded text can't be known for sure.
"""
from __future__ import annotations

import csv
import hashlib
import json
import os
import re
import sys
from dataclasses import asdict, dataclass
from email.message import EmailMessage
from email.policy import SMTP
from pathlib import Path

from app import contract

FROM = "QWELL <volunteer@qwell.example>"
DNC_CSV = contract.ROOT / "data" / "fundraising" / "do_not_contact.csv"
# Things that must never leave the machine (same spirit as shared.llm.check_payload).
_PRIVATE = re.compile(r"member_ref|\bm_[0-9a-f]{8}\b|DEMO_PRIVATE_|answer-keys", re.I)
_OPT_OUT_WORDS = re.compile(r"unsubscribe|opt[ -]?out|\bstop\b", re.I)


@dataclass
class Change:
    """One thing push() would do. Matches the T60 connector interface (action/key/why/payload_summary)."""
    action: str            # create | skip
    key: str               # the queue draft_id
    why: str
    payload_summary: str = ""


def _mode():
    return os.environ.get("QWELL_INTEGRATIONS", "file").strip().lower() or "file"


def _out_dir():
    return contract.STATE / "integrations" / "gmail_drafts"


def _log_path():
    return contract.STATE / "integrations" / "log.jsonl"


def _paused():
    try:
        from shared.llm import is_paused
        return is_paused()
    except Exception:
        return (contract.ROOT / "PAUSED").exists() or os.environ.get("QWELL_PAUSE") == "1"


def _dnc_emails():
    try:
        with open(DNC_CSV, newline="") as f:
            return {(r.get("email") or "").strip().lower() for r in csv.DictReader(f)} - {""}
    except OSError:
        return set()


def _crisis_sources():
    """source_ids of crisis hand-offs: those belong to a person, never to a draft."""
    srcs = set()
    for h in contract.load("handoffs"):
        if h.kind == "crisis":
            if h.source_id:
                srcs.add(h.source_id)
    return srcs


def recorded_text(d):
    """(subject, body, lang) exactly as approve() recorded them in the outbox, or (None, None, why).

    English: the stored draft text (approve() saved it after adding the footer). Another language:
    the cached translation keyed the same way app.core.language.outgoing keys it. No cache entry
    means we can't know what was recorded, so we skip rather than guess (and never call Claude)."""
    try:
        from app.core.language import _load, language_for
    except Exception as e:
        return None, None, f"language module unavailable ({e}); recorded text unknown"
    lang = language_for(d.person_ref)
    if lang == "en":
        return d.subject, d.body, "en"
    key = hashlib.sha1(f"{lang}\n{d.subject}\n{d.body}".encode()).hexdigest()[:16]
    hit = _load().get(key)
    if not hit or not hit.get("translated"):
        return None, None, f"no cached {lang} translation for this text; recorded text unknown"
    return hit.get("subject") or d.subject, hit.get("body") or "", lang


def build_message(d, subject, body):
    """A deterministic RFC 5322 message: no Date, no Message-ID, so reruns are byte-identical."""
    m = EmailMessage(policy=SMTP)
    m["From"] = FROM
    m["To"] = d.to.strip()
    if d.channel != "sms":
        m["Subject"] = subject
    m["X-QWELL-Draft-Id"] = d.draft_id
    m["X-QWELL-Purpose"] = d.purpose
    m["X-QWELL-Outbox-Id"] = d.outbox_id
    m.set_content(body)
    return m.as_bytes()


def _skip(d, why):
    return Change("skip", d.draft_id, why, f"{d.purpose} to {d.to}")


class GmailDrafts:
    """Gmail drafts from approved queue drafts. plan() looks, push() writes (file mode only today)."""
    name = "gmail_drafts"

    def __init__(self):
        self._bytes = {}

    def plan(self, as_of=None):
        """Every queue draft as a create or a skip, with the reason. Writes nothing.
        as_of is accepted for the connector interface; approvals are already as-of the clock."""
        self._bytes = {}
        dnc, crisis = _dnc_emails(), _crisis_sources()
        out_dir = _out_dir()
        changes = []
        for d in contract.load("drafts"):
            if d.status not in ("approved", "sent"):
                changes.append(_skip(d, f"status {d.status}: only approved drafts become Gmail drafts"))
                continue
            if not d.outbox_id.startswith("OB-"):
                changes.append(_skip(d, "no outbox record (OB-...); not approved through the outbox"))
                continue
            if d.to.strip().lower() in dnc:
                changes.append(_skip(d, "on the do-not-contact list"))
                continue
            if d.related_id and d.related_id in crisis:
                changes.append(_skip(d, "answers a crisis hand-off; a person handles it, never a draft"))
                continue
            if d.channel != "email":
                changes.append(_skip(d, f"channel {d.channel}: Gmail drafts are email only"))
                continue
            subject, body, lang = recorded_text(d)
            if subject is None:
                changes.append(_skip(d, lang))
                continue
            if "QWELL" not in body or not _OPT_OUT_WORDS.search(body):
                changes.append(_skip(d, "recorded body lacks the QWELL footer / opt-out line"))
                continue
            if _PRIVATE.search(subject + "\n" + body + "\n" + d.to):
                changes.append(_skip(d, "carries a private marker (member_ref / survey); never exported"))
                continue
            data = build_message(d, subject, body)
            path = out_dir / f"{d.draft_id}.eml"
            if path.exists():
                same = path.read_bytes() == data
                changes.append(_skip(d, "already a Gmail draft" if same
                                     else "already a Gmail draft (text differs; left as is, a person decides)"))
                continue
            self._bytes[d.draft_id] = data
            changes.append(Change("create", d.draft_id, f"approved {d.outbox_id}, {lang}",
                                  f"{d.purpose} to {d.to}: {subject[:50]}"))
        return changes

    def push(self, apply=False):
        """Dry run unless apply=True. Refuses entirely when PAUSED. Never sends anything."""
        if _paused():
            return {"refused": "paused"}
        mode = _mode()
        if mode == "api":
            raise NotImplementedError("api mode arrives with T60")
        if mode != "file":
            raise ValueError(f"QWELL_INTEGRATIONS={mode!r}; use file or api")
        changes = self.plan()
        creates = [c for c in changes if c.action == "create"]
        result = {"mode": mode, "applied": bool(apply), "created": 0, "skipped": len(changes) - len(creates),
                  "would_create": len(creates), "changes": [asdict(c) for c in changes]}
        if not apply:
            return result
        out_dir = _out_dir()
        out_dir.mkdir(parents=True, exist_ok=True)
        log = _log_path()
        with open(log, "a") as f:
            for c in changes:
                if c.action == "create":
                    (out_dir / f"{c.key}.eml").write_bytes(self._bytes[c.key])
                    result["created"] += 1
                f.write(json.dumps({"connector": self.name, "mode": mode, **asdict(c)}) + "\n")
        return result


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    apply = "--apply" in argv
    g = GmailDrafts()
    res = g.push(apply=apply)
    if res.get("refused"):
        print(f"Refused: {res['refused']} (remove PAUSED / unset QWELL_PAUSE). Nothing written.")
        return 1
    print(f"{'ACTION':7} {'DRAFT':9} WHY")
    for c in res["changes"]:
        print(f"{c['action']:7} {c['key']:9} {c['why']}")
    verb = "created" if apply else "would create"
    print(f"\n{res['created'] if apply else res['would_create']} {verb}, {res['skipped']} skipped "
          f"(mode {res['mode']}; drafts only, nothing is ever sent)")
    if not apply and res["would_create"]:
        print("Run with --apply to write them.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
