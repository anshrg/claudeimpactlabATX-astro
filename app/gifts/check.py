"""One-command demo check for the Gifts minimum demo (T40, owner: E).

    python -m app.gifts.check

Runs on a temporary state/ folder (the real one is never touched), offline, with no Claude calls:
paste the Juniper Circle notice -> approve -> paste again, then checks the duplicate flag, the CSV
TOTAL, the single thank-you and its wording; then imports the platform export and checks that
DEMO-AX-1201 is flagged duplicate exactly once and that a re-import adds nothing; and checks the
large-gift hand-off. Prints PASS/FAIL lines; exits 1 on any failure.
"""
from __future__ import annotations

import csv
import io
import os
import sys
import tempfile
from pathlib import Path

from app import contract

NOTICE = "Dec 10, 2026. Juniper Circle gave $250 for volunteer training. Gift reference DEMO-017."
results = []


def check(name, ok, detail=""):
    results.append(ok)
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"  ({detail})" if detail else ""))


def main():
    # No server needed: point the mock client at a closed port unless the caller chose one.
    os.environ.setdefault("MOCK_API", "http://127.0.0.1:9")
    tmp = Path(tempfile.mkdtemp(prefix="qwell_gifts_check_"))
    contract.STATE = tmp

    import shared.llm as llm

    def no_claude(*a, **k):
        raise RuntimeError("check runs offline: no Claude calls")
    llm.ask = llm.ask_json = no_claude

    from app.gifts import import_export, ledger, review, thanks

    # ---- minimum demo
    first = ledger.add(ledger.parse_notice(NOTICE))
    check("Juniper notice parsed", (first.gift_ref, first.amount_usd, first.purpose) ==
          ("DEMO-017", 250.0, "volunteer training"), f"{first.gift_ref} {first.amount_usd} {first.purpose}")
    r = ledger.approve(0)
    thanks.queue_thank_you(r)
    again = ledger.add(ledger.parse_notice(NOTICE))
    check("second paste flagged duplicate", again.status == "duplicate" and again.duplicate_of == "DEMO-017",
          f"status={again.status} of={again.duplicate_of}")
    rows = list(csv.reader(io.StringIO(ledger.csv_text())))
    tot = next((x for x in rows if x and x[0] == "TOTAL"), None)
    check("CSV TOTAL is 250.00", tot is not None and tot[3] == "250.00", f"TOTAL={tot[3] if tot else None}")
    check("CSV has one gift row", len(rows) == 3, f"{len(rows) - 2} gift row(s)")
    ty = [d for d in contract.load("drafts") if d.related_id == "DEMO-017"]
    check("exactly one thank-you draft", len(ty) == 1, f"{len(ty)} draft(s)")
    body = ty[0].body if ty else ""
    check("thank-you says 'volunteer training'", "volunteer training" in body)
    check("thank-you says 'QWELL'", "QWELL" in body)
    check("thank-you has an opt-out line", any(w in body.lower() for w in ("opt out", "stop", "unsubscribe")))
    check("thank-you is a direct_reply", bool(ty) and ty[0].purpose == "direct_reply", ty[0].purpose if ty else "")

    # ---- T37 platform import
    res = import_export.import_platform_export()
    ax = [d for d in res["duplicates"] if d.startswith("DEMO-AX-1201")]
    check("import flags DEMO-AX-1201 duplicate exactly once", len(ax) == 1 and len(res["duplicates"]) == 1,
          f"duplicates={res['duplicates']}")
    check("import reads every row", res["rows"] == res["added"] == 161, f"rows={res['rows']} added={res['added']}")
    n = len(ledger.rows())
    res2 = import_export.import_platform_export()
    check("re-import adds nothing", res2["added"] == 0 and len(ledger.rows()) == n,
          f"added={res2['added']} skipped={res2['skipped_already_imported']}")
    check("import creates no drafts", len(contract.load("drafts")) == 1, f"{len(contract.load('drafts'))} draft(s)")
    check("CSV TOTAL still 250.00 before approvals",
          next(x for x in csv.reader(io.StringIO(ledger.csv_text())) if x and x[0] == "TOTAL")[3] == "250.00")
    print("      " + import_export.summary(res))

    # ---- T38 large gifts
    hs = [h for h in contract.load("handoffs") if h.kind == "large_gift"]
    big = next((h for h in hs if h.source_id == "AB18156183"), None)  # $10,000 Giving Tuesday gift
    check("$10,000 gift handed to the CEO", big is not None and big.owner_role == "CEO" and not big.urgent,
          big.owner_role if big else "missing")
    check("hand-off summaries carry no email address", all("@" not in h.summary for h in hs), f"{len(hs)} hand-offs")
    check("no hand-off for the $250 Juniper gift", review.reason(first) is None and
          not any(h.source_id == "DEMO-017" for h in hs))
    review.flag(next(r for r in ledger.rows() if r.gift_ref == "AB18156183"))
    check("hand-offs deduped by source_id+kind",
          sum(1 for h in contract.load("handoffs") if h.source_id == "AB18156183") == 1)

    failed = results.count(False)
    print(f"\n{'PASS' if not failed else 'FAIL'}: {len(results) - failed}/{len(results)} checks (state in {tmp})")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
