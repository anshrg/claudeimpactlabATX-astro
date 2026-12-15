"""Approved gift -> thank-you draft in the approval queue (T10 x T11, owner: E).

One thank-you per gift: the draft's related_id is the gift reference, and queue_draft returns the
existing draft if that reference was already queued. Duplicate rows never get here (the ledger
refuses to approve them). The address is optional: if the notice has none, the Approvals page
asks for one before the message can be recorded.
"""
from __future__ import annotations

import re

from app.contract import Draft, GiftRow
from app.outbox import queue


def person_ref_for(row: GiftRow) -> str:
    slug = re.sub(r"[^A-Za-z0-9]+", "-", row.donor_label.strip()).strip("-").upper()
    return f"DONOR-{slug or row.gift_ref}"


def queue_thank_you(row: GiftRow, to: str = "") -> Draft:
    if row.status != "approved":
        raise ValueError(f"{row.gift_ref}: only an approved gift gets a thank-you")
    d = Draft(draft_id="", person_ref=person_ref_for(row), to=(to or "").strip(), channel="email",
              purpose="direct_reply", subject=f"Thank you from QWELL",
              body=row.thank_you,
              why=f"{row.gift_ref}: {row.donor_label} gave ${row.amount_usd:,.2f} for {row.purpose} "
                  f"(approved on the Gifts page)",
              created_at="", related_id=row.gift_ref)
    return queue.queue_draft(d)
