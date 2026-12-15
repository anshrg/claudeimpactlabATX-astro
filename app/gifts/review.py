"""Large or unusual gifts go to a person (T38, owner: E).

    reason(row) -> (owner_role, why) | None     does this gift need a person to decide?
    flag(row) -> Handoff | None                 upsert a large_gift Handoff into state/handoffs.json

The ledger calls flag() for every new, non-duplicate row. The thank-you draft still exists; the
Gifts page shows "Needs a person" on the card so nobody treats the draft as the decision.
Handoffs are deduped by (source_id, kind); other people's handoffs are never touched.
"""
from __future__ import annotations

from app import contract
from app.contract import GiftRow, Handoff

LARGE_GIFT_USD = 1000.00       # at or above this: the CFO decides how it's recorded and thanked
VERY_LARGE_GIFT_USD = 5000.00  # at or above this: the CEO (Clayton) decides
# Plain program purposes (lower-case, matched as substrings). Anything else is a restricted or
# unusual purpose and a person checks we can honour it before the gift is booked.
PROGRAM_PURPOSES = ("general support", "greater app", "resource navigation", "giving tuesday",
                    "volunteer training", "our work", "programs", "where it's needed most",
                    "where most needed")


def _money(x):
    return f"${x:,.0f}" if float(x) == int(x) else f"${x:,.2f}"


def reason(row: GiftRow):
    if row.status in ("duplicate", "rejected"):
        return None
    why = []
    role = None
    if row.amount_usd >= VERY_LARGE_GIFT_USD:
        role, why = "CEO", [f"{_money(row.amount_usd)} is at or above {_money(VERY_LARGE_GIFT_USD)}"]
    elif row.amount_usd >= LARGE_GIFT_USD:
        role, why = "CFO", [f"{_money(row.amount_usd)} is at or above {_money(LARGE_GIFT_USD)}"]
    p = (row.purpose or "").strip().lower()
    if p and not any(k in p for k in PROGRAM_PURPOSES):
        role = role or "CFO"
        why.append(f"unusual purpose \"{row.purpose}\"")
    return (role, "; ".join(why)) if role else None


def flag(row: GiftRow):
    r = reason(row)
    if not r:
        return None
    role, why = r
    from app.gifts.thanks import person_ref_for
    # One line, no email address: the digest shows it as is.
    summary = (f"Gift {row.gift_ref}: {row.donor_label} gave {_money(row.amount_usd)} on {row.date} "
               f"for {row.purpose or 'no stated purpose'} ({why}). A person decides; thank-you draft is waiting.")
    h = Handoff(person_ref=person_ref_for(row), kind="large_gift", owner_role=role, summary=summary,
                source_id=row.gift_ref, urgent=False)
    items = contract.load("handoffs")
    kept = [x for x in items if not (x.kind == "large_gift" and x.source_id == row.gift_ref)]
    old = next((x for x in items if x.kind == "large_gift" and x.source_id == row.gift_ref), None)
    if old is not None:
        h.status = old.status  # someone may already have taken it
    contract.save("handoffs", kept + [h])
    return h
