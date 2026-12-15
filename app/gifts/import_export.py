"""Import the platform gift export into the ledger (T37, owner: E).

    import_platform_export(path=EXPORT) -> dict    rows -> GiftRow -> ledger.add() (flags duplicates)

gift_ref: the row's reference_code when it is a unique DEMO-style ref (DEMO-AX-1201), otherwise the
platform receipt_id. Generic codes like "monthly-web" are shared by many different gifts, so they
can't identify one. Alex Reyes's Dec 1 gift is in the file twice (lines 124 and 161, only the
payout_date differs); the second copy is flagged duplicate, not counted, and gets no thank-you.

Re-importing is safe: a line already in the ledger (same file + line, same text) is skipped, so a
second click never doubles anything. Bounced receipts come in as "rejected" (never counted).
Import only creates ledger rows. Thank-you drafts are made one at a time, when a person approves.

    python -m app.gifts.import_export
"""
from __future__ import annotations

import csv
import re

from app.contract import ROOT, GiftRow
from app.gifts import ledger

EXPORT = ROOT / "data" / "fundraising" / "track2" / "platform-exports" / "actblue_charities_export.csv"
_UNIQUE_REF = re.compile(r"^DEMO-[A-Z0-9-]+$", re.I)
PREFIX = "Platform export"


def gift_ref_for(r: dict) -> str:
    code = (r.get("reference_code") or "").strip()
    return code.upper() if _UNIQUE_REF.match(code) else (r.get("receipt_id") or "").strip()


def _source(name, lineno, raw):
    return f"{PREFIX} {name} line {lineno}: {raw}"


def is_imported(row: GiftRow) -> bool:
    return (row.source_text or "").startswith(PREFIX)


def import_platform_export(path=EXPORT) -> dict:
    path = str(path)
    name = path.rsplit("/", 1)[-1]
    with open(path, newline="") as fh:
        lines = fh.read().splitlines()
    header = next(csv.reader([lines[0]]))
    seen = {r.source_text for r in ledger.rows()}
    out = {"file": name, "rows": 0, "added": 0, "skipped_already_imported": 0, "duplicates": [],
           "bounced": 0, "needs_person": 0, "total_usd": 0.0}
    from app.gifts import review
    for lineno, raw in enumerate(lines[1:], start=2):
        if not raw.strip():
            continue
        out["rows"] += 1
        src = _source(name, lineno, raw)
        if src in seen:
            out["skipped_already_imported"] += 1
            continue
        r = dict(zip(header, next(csv.reader([raw]))))
        row = GiftRow(gift_ref=gift_ref_for(r), date=(r.get("date") or "")[:10],
                      donor_label=f"{r.get('donor_first_name', '')} {r.get('donor_last_name', '')}".strip(),
                      amount_usd=float(r.get("amount") or 0), purpose=(r.get("designation") or "").strip(),
                      source_text=src)
        row.thank_you = ledger.thank_you(row)
        if (r.get("receipt_status") or "").strip().lower() == "bounced":
            row.status = "rejected"
            out["bounced"] += 1
        row = ledger.add(row)
        seen.add(src)
        out["added"] += 1
        if row.status == "duplicate":
            out["duplicates"].append(f"{row.gift_ref} (line {lineno})")
        elif row.status != "rejected":
            out["total_usd"] += row.amount_usd
            if review.reason(row):
                out["needs_person"] += 1
    out["total_usd"] = round(out["total_usd"], 2)
    return out


def summary(res: dict) -> str:
    dups = ", ".join(res["duplicates"]) or "none"
    return (f"Imported {res['file']}: {res['rows']} rows read, {res['added']} added, "
            f"{res['skipped_already_imported']} already imported (skipped). "
            f"{len(res['duplicates'])} duplicate(s) flagged: {dups}. "
            f"{res['bounced']} bounced (not counted). {res['needs_person']} need a person. "
            f"New gifts total {ledger.money(res['total_usd'])}, waiting for approval.")


if __name__ == "__main__":
    print(summary(import_platform_export()))
