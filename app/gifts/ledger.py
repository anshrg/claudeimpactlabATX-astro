"""Gift ledger for the minimum demo (T10, owner: E).

    parse_notice(text) -> GiftRow      pull date, donor, amount, purpose, reference out of a notice
    add(row) -> GiftRow                store it; a second copy of the same gift is flagged "duplicate"
    update(idx, **fields) / approve(idx) / reject(idx)
    export_csv(path) -> int            approved, non-duplicate rows only (+ a TOTAL line)

Parsing is deterministic first (regex): the notice format is plain and a number must never be
invented. Only if the regex misses a field do we ask Claude (via shared.llm), and every number in
Claude's answer is checked against the pasted text before it reaches the row.

Rows live in state/gifts.json (contract.load/save). gift_ref repeats when a duplicate is pasted,
so rows are addressed by their position in that list.

    python -m app.gifts.ledger "Dec 10, 2026. Juniper Circle gave $250 for volunteer training. Gift reference DEMO-017."
"""
from __future__ import annotations

import csv
import datetime as dt
import io
import re
import sys

from app import contract
from app.contract import GiftRow
from app.outbox.queue import footer  # one opt-out line for every draft, so merged letters have one

COLUMNS = ["gift_ref", "date", "donor_label", "amount_usd", "purpose", "status", "thank_you", "source_text"]

_MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}

_DATE_ISO = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")
_DATE_US = re.compile(r"\b([A-Za-z]{3})[a-z]*\.?\s+(\d{1,2}),?\s+(\d{4})\b")
_AMOUNT = re.compile(r"\$\s?(\d[\d,]*(?:\.\d{1,2})?)")
_REF = re.compile(r"\b(?:gift\s+)?(?:reference|ref)\b[\s:#.]*([A-Z0-9][A-Z0-9-]{2,})", re.I)
_DONOR = re.compile(r"(?:^|[.;]\s*)([A-Z][\w&'’.\- ]{1,80}?)\s+(?:gave|donated|contributed|sent|pledged)\b")
_PURPOSE = re.compile(r"\$\s?[\d,.]+\s+(?:to|for|toward|towards)\s+([^.;\n]+)", re.I)


# ---------------------------------------------------------------- parsing

def _parse_date(text):
    m = _DATE_ISO.search(text)
    if m:
        return f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
    m = _DATE_US.search(text)
    if m and m.group(1).lower() in _MONTHS:
        return dt.date(int(m.group(3)), _MONTHS[m.group(1).lower()], int(m.group(2))).isoformat()
    return ""


def _regex_fields(text):
    t = " ".join(text.split())
    amount = _AMOUNT.search(t)
    ref = _REF.search(t)
    donor = _DONOR.search(t)
    purpose = _PURPOSE.search(t)
    return {
        "date": _parse_date(t),
        "donor_label": donor.group(1).strip() if donor else "",
        "amount_usd": float(amount.group(1).replace(",", "")) if amount else None,
        "purpose": purpose.group(1).strip() if purpose else "",
        "gift_ref": ref.group(1).upper() if ref else "",
    }


def _claude_fields(text, missing):
    """Ask Claude only for fields the regex couldn't find. Never trust a number it can't cite."""
    try:
        from shared.llm import ask_json, unverified_numbers
        got = ask_json(
            "Extract these fields from a gift notice. Use only what the notice says; use \"\" or "
            "null if a field isn't there. Reply with JSON only: "
            '{"date": "YYYY-MM-DD", "donor_label": "", "amount_usd": null, "purpose": "", "gift_ref": ""}'
            f"\n\nNotice:\n{text}",
            system="You copy facts out of donation notices for a small nonprofit. Never guess.",
            max_tokens=400, tag="gift_parse")
    except Exception as e:  # paused, offline, refused: the person fills the row in by hand
        return {}, f"Claude not used ({type(e).__name__}); fill in the missing fields by hand."
    out = {k: got.get(k) for k in missing if got.get(k) not in (None, "")}
    if "amount_usd" in out:
        try:
            n = float(str(out["amount_usd"]).replace("$", "").replace(",", ""))
        except ValueError:
            n = None
        shown = None if n is None else (str(int(n)) if n == int(n) else str(n))
        if shown is None or unverified_numbers(shown, text):
            out.pop("amount_usd")  # Claude wrote a number that isn't in the notice
        else:
            out["amount_usd"] = n
    return out, "Claude filled: " + ", ".join(out) if out else ""


def parse_notice(text: str) -> GiftRow:
    text = text.strip()
    f = _regex_fields(text)
    missing = [k for k, v in f.items() if v in (None, "")]
    if missing:
        extra, _ = _claude_fields(text, missing)
        f.update(extra)
    row = GiftRow(gift_ref=f["gift_ref"] or "", date=f["date"] or "", donor_label=f["donor_label"] or "",
                  amount_usd=float(f["amount_usd"] or 0), purpose=f["purpose"] or "", source_text=text)
    row.thank_you = thank_you(row)
    return row


def missing_fields(row: GiftRow):
    return [k for k in ("gift_ref", "date", "donor_label", "amount_usd", "purpose")
            if not getattr(row, k)]


# ---------------------------------------------------------------- thank-you (QWELL voice)

def money(x):
    return f"${x:,.0f}" if float(x) == int(x) else f"${x:,.2f}"


def thank_you(row: GiftRow) -> str:
    """A short, editable draft. Keeps the donor's stated purpose word for word."""
    who = row.donor_label or "friend"
    purpose = row.purpose or "our work"
    return (f"Dear {who},\n\n"
            f"Thank you for your gift of {money(row.amount_usd)} for {purpose}. "
            f"We'll put it to exactly that use, and we'll tell you what it made possible.\n\n"
            f"With gratitude,\nQWELL Community Foundation\n\n"
            + footer(["direct_reply"]))


# ---------------------------------------------------------------- the ledger

def rows():
    return contract.load("gifts")


def _same_gift(a: GiftRow, b: GiftRow):
    if a.gift_ref and b.gift_ref:
        return a.gift_ref.upper() == b.gift_ref.upper()
    # No reference on one side: fall back to date + donor + amount.
    return (a.date, a.donor_label.strip().lower(), round(a.amount_usd, 2)) == \
           (b.date, b.donor_label.strip().lower(), round(b.amount_usd, 2))


def find_original(row: GiftRow, items=None):
    for i, other in enumerate(items if items is not None else rows()):
        if other.status != "duplicate" and other.status != "rejected" and _same_gift(row, other):
            return i, other
    return None, None


def add(row: GiftRow) -> GiftRow:
    """Store a parsed row. If the same gift is already in the ledger, store it flagged as a
    duplicate with no thank-you, so it never counts twice and never gets a second letter."""
    items = rows()
    _, orig = find_original(row, items)
    if orig is not None:
        row.status = "duplicate"
        row.duplicate_of = orig.gift_ref or f"{orig.donor_label} {orig.date}"
        row.thank_you = ""
    items.append(row)
    contract.save("gifts", items)
    if row.status not in ("duplicate", "rejected"):
        from app.gifts import review  # T38: large or unusual gifts go to a person
        review.flag(row)
    return row


def email_for(row: GiftRow) -> str:
    """A donor address found in the row's source (platform export line or pasted notice), else ""."""
    m = re.search(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", row.source_text or "")
    return m.group(0) if m else ""


def update(idx: int, **changes) -> GiftRow:
    items = rows()
    row = items[idx]
    if row.status == "duplicate":
        raise ValueError("Duplicates can't be edited; edit the original row instead.")
    for k, v in changes.items():
        if k == "amount_usd":
            v = float(str(v).replace("$", "").replace(",", "") or 0)
        if k in {"gift_ref", "date", "donor_label", "amount_usd", "purpose", "thank_you"}:
            setattr(row, k, v.strip() if isinstance(v, str) else v)
    contract.save("gifts", items)
    return row


def approve(idx: int) -> GiftRow:
    items = rows()
    row = items[idx]
    if row.status == "duplicate":
        raise ValueError(f"Row {idx} duplicates {row.duplicate_of}; it can't be approved.")
    gaps = missing_fields(row)
    if gaps:
        raise ValueError("Fill in before approving: " + ", ".join(gaps))
    row.status = "approved"
    contract.save("gifts", items)
    return row


def reject(idx: int) -> GiftRow:
    items = rows()
    items[idx].status = "rejected"
    contract.save("gifts", items)
    return items[idx]


def approved():
    return [r for r in rows() if r.status == "approved"]


def total(items=None):
    return round(sum(r.amount_usd for r in (items if items is not None else approved())), 2)


def csv_text() -> str:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(COLUMNS)
    items = approved()
    for r in items:
        w.writerow([r.gift_ref, r.date, r.donor_label, f"{r.amount_usd:.2f}", r.purpose, r.status,
                    r.thank_you, r.source_text])
    w.writerow(["TOTAL", "", "", f"{total(items):.2f}", "", f"{len(items)} gift(s)", "", ""])
    return buf.getvalue()


def export_csv(path: str) -> int:
    with open(path, "w", newline="") as fh:
        fh.write(csv_text())
    return len(approved())


if __name__ == "__main__":
    notice = " ".join(sys.argv[1:]) or \
        "Dec 10, 2026. Juniper Circle gave $250 for volunteer training. Gift reference DEMO-017."
    r = parse_notice(notice)
    print(r)
