"""Export page (T22, owner: E): download QWELL's records as CSV to load into any other tool."""
import html

from app.outbox import export

TITLE = "Export"
ORDER = 90
_ABOUT = {
    "people": "one row per person: ids, contact, what they told us, permission per purpose as of the clock, stage, next action",
    "offers": "first tasks offered, the reason, and the agreed follow-up date",
    "drafts": "every drafted message and what happened to it",
    "handoffs": "decisions waiting for a person, with who should take them",
    "gifts": "the gift ledger: approved gifts and a total",
}


def render(query):
    kind = query.get("download")
    if kind in export.KINDS:
        return ("text/csv; charset=utf-8", export.csv_text(kind).encode())
    items = "".join(
        f"<tr><td><a class=btn href='/export?download={k}' download='qwell_{k}.csv'>{k}.csv</a></td>"
        f"<td>{html.escape(_ABOUT[k])}</td></tr>" for k in export.KINDS)
    return (f"<div class=card><h2>Take your records with you</h2>"
            "<p>Plain CSV with a header row, so it opens in a spreadsheet and imports into Mailchimp, "
            "Attio or another CRM. Nothing here depends on a paid service. "
            "From a terminal: <code>python -m app.outbox.export</code> writes all five to "
            f"<code>state/exports/</code>.</p><table>{items}</table></div>")
