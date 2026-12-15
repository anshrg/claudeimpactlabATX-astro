"""Gift ledger -> Google Sheet, upsert by gift_ref (T69, owner: E).

    python -m app.integrations.sheets_gifts            # print the plan (what would change)
    python -m app.integrations.sheets_gifts --apply    # write it (file mode: state/integrations/sheets/)

One row per approved gift, keyed by gift_ref, so the same gift pasted or imported twice is still one
row (the duplicate is recorded as a skip with its reason). Rejected/bounced and pending gifts never
become rows. A final TOTAL row sums the approved gifts. Columns are spreadsheet friendly: ISO dates,
plain amounts with 2 decimals and no "$".

Privacy minimum: no email addresses, phone numbers or zip codes reach the sheet. The ledger's
source_text can hold a donor email, so the sheet only gets a short label ("pasted notice",
"actblue export line 124"), never the text itself.

Modes (env QWELL_INTEGRATIONS, default "file"):
  file  writes state/integrations/sheets/gifts.csv + gifts_state.json and appends to
        state/integrations/log.jsonl. No network, no credentials.
  api   not built yet (needs the T60 connector base).
TODO(T60, api mode): re-base SheetsGifts on app.integrations.base.Connector; push() reads the
  sheet's gift_ref column, then one spreadsheets.values.batchUpdate that updates matching rows,
  appends new ones and rewrites TOTAL. OAuth scope: https://www.googleapis.com/auth/spreadsheets only.
PAUSED (shared.llm.is_paused) refuses push and writes nothing.
"""
from __future__ import annotations

import csv
import datetime as dt
import hashlib
import io
import json
import os
import re
import sys
from dataclasses import asdict, dataclass

from app import contract

COLUMNS = ["gift_ref", "date", "donor_label", "amount_usd", "purpose", "status", "needs_person",
           "thank_you_status", "source"]
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_PHONE = re.compile(r"\+?\d[\d\s().-]{8,}\d")
_ZIP = re.compile(r"\b\d{5}(?:-\d{4})?\b")


@dataclass
class Change:
    action: str        # create | update | skip
    key: str           # gift_ref
    why: str


def _out_dir():
    return contract.STATE / "integrations" / "sheets"


def _log_path():
    return contract.STATE / "integrations" / "log.jsonl"


def _mode():
    return os.environ.get("QWELL_INTEGRATIONS", "file").strip().lower() or "file"


def _scrub(text):
    """Belt and braces: strip anything that looks like contact data from a cell."""
    s = _EMAIL.sub("", str(text or ""))
    s = _PHONE.sub("", s)
    return _ZIP.sub("", s).strip()


def _source_label(row):
    src = row.source_text or ""
    m = re.match(r"Platform export (\S+?)(?:_export)?\.csv line (\d+):", src)
    if m:
        platform = m.group(1).split("_")[0].lower()
        return f"{platform} export line {m.group(2)}"
    return "pasted notice"


def _thank_you_status(gift_ref, drafts):
    mine = [d for d in drafts if d.related_id == gift_ref]
    if not mine:
        return "none", ""
    d = mine[-1]
    status = "approved" if d.status in ("approved", "sent") else d.status
    return status, d.body


def _needs_person(row):
    from app.gifts import review
    r = review.reason(row)
    return f"{r[0]}: {r[1]}" if r else ""


class SheetsGifts:
    name = "sheets_gifts"

    def rows(self):
        """{gift_ref: row dict} for approved gifts, plus skips for duplicates and rejected gifts."""
        drafts = contract.load("drafts")
        out, skips = {}, []
        for g in contract.load("gifts"):
            key = g.gift_ref or f"{g.donor_label} {g.date}"
            if g.status == "duplicate":
                skips.append(Change("skip", key, f"duplicate of {g.duplicate_of}"))
                continue
            if g.status == "rejected":
                skips.append(Change("skip", key, "rejected (bounced or turned down), never counted"))
                continue
            if g.status != "approved":
                continue  # pending: becomes a row once a person approves it
            ty_status, ty_body = _thank_you_status(g.gift_ref, drafts)
            row = {"gift_ref": g.gift_ref, "date": (g.date or "")[:10], "donor_label": _scrub(g.donor_label),
                   "amount_usd": f"{g.amount_usd:.2f}", "purpose": g.purpose, "status": g.status,
                   "needs_person": _scrub(_needs_person(g)), "thank_you_status": ty_status,
                   "source": _source_label(g),
                   # not a column: lets an edited thank-you text count as an update
                   "_thank_you_sha": hashlib.sha256((ty_body or g.thank_you or "").encode()).hexdigest()[:12]}
            out[key] = row
        return out, skips

    def _last(self):
        p = _out_dir() / "gifts_state.json"
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}

    def plan(self, as_of=None):
        """List of Change. as_of is accepted for the Connector interface; the ledger has no clock."""
        current, skips = self.rows()
        last = self._last()
        changes = []
        for key, row in current.items():
            old = last.get(key)
            if old is None:
                changes.append(Change("create", key, f"new approved gift ${row['amount_usd']}"))
            elif old != row:
                diff = [c for c in row if row[c] != old.get(c)]
                diff = ["thank-you text" if c == "_thank_you_sha" else c for c in diff]
                changes.append(Change("update", key, "changed: " + ", ".join(diff)))
        for key in last:
            if key not in current:
                changes.append(Change("update", key, "no longer approved; row removed from the sheet"))
        return changes + skips

    def csv_text(self, current=None):
        current = current if current is not None else self.rows()[0]
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(COLUMNS)
        for row in current.values():
            w.writerow([row[c] for c in COLUMNS])
        total = sum(float(r["amount_usd"]) for r in current.values())
        w.writerow(["TOTAL", "", "", f"{total:.2f}", "", f"{len(current)} gift(s)", "", "", ""])
        return buf.getvalue()

    def push(self, apply=False):
        """Returns {"applied", "changes", "refused"}. apply=False only plans."""
        changes = self.plan()
        real = [c for c in changes if c.action != "skip"]
        result = {"applied": False, "refused": "", "changes": [asdict(c) for c in changes]}
        if not apply:
            return result
        from shared.llm import is_paused
        if is_paused():
            result["refused"] = "PAUSED is on: nothing was written."
            return result
        if _mode() == "api":
            raise NotImplementedError("api mode arrives with T60")
        current, _ = self.rows()
        d = _out_dir()
        d.mkdir(parents=True, exist_ok=True)
        (d / "gifts.csv").write_text(self.csv_text(current), encoding="utf-8")
        tmp = d / "gifts_state.json.tmp"
        tmp.write_text(json.dumps(current, indent=1), encoding="utf-8")
        tmp.replace(d / "gifts_state.json")
        with open(_log_path(), "a", encoding="utf-8") as fh:
            for c in changes:
                fh.write(json.dumps({"at": dt.datetime.now().isoformat(timespec="seconds"),
                                     "connector": self.name, "mode": "file", **asdict(c)}) + "\n")
        result["applied"] = True
        result["written"] = len(real)
        return result


def counts(changes):
    out = {"create": 0, "update": 0, "skip": 0}
    for c in changes:
        a = c["action"] if isinstance(c, dict) else c.action
        out[a] = out.get(a, 0) + 1
    return out


if __name__ == "__main__":
    apply = "--apply" in sys.argv[1:]
    res = SheetsGifts().push(apply=apply)
    for c in res["changes"]:
        print(f"{c['action']:6}  {c['key']:20}  {c['why']}")
    n = counts(res["changes"])
    print(f"{n['create']} create, {n['update']} update, {n['skip']} skip"
          + ("" if apply else "  (plan only; add --apply to write)"))
    if res["refused"]:
        print(res["refused"])
    elif res["applied"]:
        print(f"Wrote {_out_dir() / 'gifts.csv'}")
