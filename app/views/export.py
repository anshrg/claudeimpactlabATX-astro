"""Export page (T22, owner: E): download QWELL's records as CSV to load into any other tool."""
import html
from datetime import date

from app.outbox import export

TITLE = "Export"
ORDER = 90
_ABOUT = {
    "people": "one row per person: ids, contact, what they told us, permission per purpose as of the clock, stage, next action",
    "offers": "first tasks offered, the reason, and the agreed follow-up date",
    "drafts": "every drafted message and what happened to it",
    "handoffs": "decisions waiting for a person, with who should take them",
    "gifts": "the gift ledger: approved gifts and a total",
    "attio_people": "people with Attio's import column names (Name, Email addresses, ...); do-not-contact rows have no contact fields",
}


def render(query):
    kind = query.get("download")
    if kind in export.KINDS + export.PRESETS:
        return ("text/csv; charset=utf-8", export.csv_text(kind).encode())
    stamp = date.today().isoformat()
    try:
        empty = all(len(export.csv_text(k).strip().splitlines()) <= 1 for k in export.KINDS if k != "gifts")
    except Exception:
        empty = False
    note = ("<p><b>Nothing to export yet.</b> Records appear here after you process signups or approve a gift; "
            "the files below download with just their header row until then.</p>" if empty else "")
    items = "".join(
        f"<tr><td><a class=btn href='/export?download={k}' download='qwell_{k}_{stamp}.csv'>{k}.csv</a></td>"
        f"<td>{html.escape(_ABOUT[k])}</td></tr>" for k in export.KINDS + export.PRESETS)
    return (f"<div class=card><h2>Take your records with you</h2>"
            "<p>Plain CSV with a header row, so it opens in a spreadsheet and imports into Mailchimp, "
            "Attio or another CRM. Nothing here depends on a paid service. "
            "From a terminal: <code>python -m app.outbox.export</code> writes them all to "
            f"<code>state/exports/</code>.</p>{note}<p><span class='tag ok'>Recorded, not sent</span> "
            "Drafts in drafts.csv were recorded in the mock outbox only; nothing was delivered. "
            f"Suppressed rows keep their reason.</p><table>{items}</table></div>")
