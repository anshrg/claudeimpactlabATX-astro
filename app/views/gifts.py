"""Gifts page (T10 minimum demo, owner: E).

Paste a gift notice -> an editable row beside its source -> approve -> CSV with a thank-you draft.
Pasting the same notice again is flagged as a duplicate and never counts or gets thanked twice.
"""
import html
from datetime import date

from app.gifts import import_export, ledger, review, thanks

TITLE = "Gifts"
ORDER = 30

SAMPLE = "Dec 10, 2026. Juniper Circle gave $250 for volunteer training. Gift reference DEMO-017."
_flash = {"msg": "", "kind": "ok"}


def _e(x):
    return html.escape(str(x), quote=True)


def _status_tag(r):
    if r.status == "duplicate":
        return f'<span class="tag warn">duplicate of {_e(r.duplicate_of)}: not counted, no thank-you</span>'
    if r.status == "approved":
        return '<span class="tag ok">approved</span>'
    if r.status == "rejected":
        return '<span class="tag">rejected</span>'
    return '<span class="tag">waiting for approval</span>'


def _person_tag(r):
    need = review.reason(r)
    if not need:
        return ""
    role, why = need
    return (f' <span class="tag warn">Needs a person ({_e(role)}): {_e(why)}. '
            f'The thank-you draft waits; a person decides.</span>')


def _compact_rows(items):
    """Imported platform rows: one table row each, so ~160 rows don't bury the paste demo."""
    if not items:
        return ""
    trs = []
    for i, r in items:
        act = ""
        if r.status == "pending":
            act = (f'<form method=post style="margin:0"><input type=hidden name=idx value="{i}">'
                   f'<button class=btn name=action value=approve_quick>Approve</button></form>')
        trs.append(f"<tr><td>{_e(r.gift_ref)}</td><td>{_e(r.date)}</td><td>{_e(r.donor_label)}</td>"
                   f"<td>{_e(ledger.money(r.amount_usd))}</td><td>{_e(r.purpose)}</td>"
                   f"<td>{_status_tag(r)}{_person_tag(r)}</td><td>{act}</td></tr>")
    return (f'<div class=card><details><summary><b>Imported from platform export ({len(items)} rows)</b> '
            '· open to review or approve them one by one</summary><table><tr><th>Ref</th><th>Date</th>'
            '<th>Donor</th><th>Amount</th><th>Purpose</th><th>Status</th><th></th></tr>'
            + "".join(trs) + "</table></details></div>")


def _row_card(i, r):
    src = f'<div style="flex:1;min-width:260px"><b>Source, as pasted</b><p class=quote>{_e(r.source_text)}</p></div>'
    if r.status in ("duplicate", "rejected"):
        body = (f"<p>{_e(r.gift_ref)} · {_e(r.date)} · {_e(r.donor_label)} · "
                f"{_e(ledger.money(r.amount_usd))} · {_e(r.purpose)}</p>")
        return f'<div class=card>{_status_tag(r)}{_person_tag(r)}<div style="display:flex;gap:24px;flex-wrap:wrap">{src}<div style="flex:1">{body}</div></div></div>'

    locked = r.status == "approved"
    dis = " readonly" if locked else ""
    gaps = ledger.missing_fields(r)
    gap_note = (f'<p class="tag warn">Check by hand: {_e(", ".join(gaps))} not found in the notice</p>'
                if gaps and not locked else "")

    def field(name, label, value, width="100%"):
        return (f'<label style="display:block;margin:4px 0"><small>{label}</small><br>'
                f'<input name="{name}" value="{_e(value)}" style="width:{width}"{dis}></label>')

    amount = f"{r.amount_usd:.2f}" if r.amount_usd else ""
    form = (f'<form method=post style="flex:1.4;min-width:320px">'
            f'<input type=hidden name=idx value="{i}">'
            f'<div style="display:grid;grid-template-columns:1fr 1fr;gap:4px 12px">'
            f'{field("date", "Date", r.date)}{field("gift_ref", "Gift reference", r.gift_ref)}'
            f'{field("donor_label", "Donor", r.donor_label)}{field("amount_usd", "Amount (USD)", amount)}'
            f'</div>{field("purpose", "Donor’s stated purpose (kept word for word)", r.purpose)}'
            f'<label><small>Thank-you draft (edit freely; nothing is sent)</small><br>'
            f'<textarea name="thank_you" rows=8 style="width:100%"{dis}>{_e(r.thank_you)}</textarea></label>'
            + ("" if locked else
               '<label style="display:block;margin:4px 0"><small>Thank-you goes to (optional: a fake address; '
               'you can add it on the Approvals page)</small><br>'
               '<input name="thank_to" placeholder="name@example.org" style="width:100%"></label>')
            + gap_note)
    if not locked:
        form += ('<p><button class=btn name=action value=approve>Approve</button> '
                 '<button class="btn ghost" name=action value=save>Save edits</button> '
                 '<button class="btn ghost" name=action value=reject>Reject</button></p>')
    form += "</form>"
    return f'<div class=card>{_status_tag(r)}{_person_tag(r)}<div style="display:flex;gap:24px;flex-wrap:wrap">{src}{form}</div></div>'


def render(query):
    if query.get("download") == "csv":
        return ("text/csv; charset=utf-8", ledger.csv_text().encode())

    items = ledger.rows()
    appr = ledger.approved()
    dups = sum(1 for r in items if r.status == "duplicate")
    flash = ""
    if _flash["msg"]:
        flash = f'<div class="card {_flash["kind"]}">{_e(_flash["msg"])}</div>'
        _flash["msg"] = ""

    paste = f"""<div class=card><h2>Record a gift</h2>
<p>Paste a gift notice. We pull out the date, donor, amount, purpose and reference, and show them
beside the notice so you can check and edit before anything is approved.</p>
<form method=post><input type=hidden name=action value=paste>
<textarea name=notice rows=3 style="width:100%" placeholder="{_e(SAMPLE)}"></textarea>
<p><button class=btn>Read the notice</button>
<button class="btn ghost" name=sample value=1>Use the Juniper Circle sample</button></p></form>
<form method=post><input type=hidden name=action value=import>
<p><button class="btn ghost">Import platform export</button> <small>({_e(import_export.EXPORT.name)};
duplicates are flagged, a second import adds nothing, no thank-yous are drafted until you approve a gift)</small></p></form></div>"""

    people = sum(1 for r in items if r.status != "rejected" and review.reason(r))
    tiles = [("Approved total", ledger.money(ledger.total(appr))), ("Gifts approved", len(appr)),
             ("Duplicates caught", dups), ("Need a person", people),
             ("Thank-you drafts", sum(1 for r in appr if r.thank_you))]
    figs = "".join(f'<div style="flex:1;min-width:120px;border:1px solid var(--line);border-radius:10px;'
                   f'padding:8px 12px;background:var(--surface)"><div style="font-size:1.4em;font-weight:700">'
                   f'{_e(v)}</div><small style="color:var(--muted)">{_e(k)}</small></div>' for k, v in tiles)
    fname = f"qwell_gifts_{date.today().isoformat()}.csv"
    summary = (f'<div class=card><div style="display:flex;gap:10px;flex-wrap:wrap;align-items:center">{figs}'
               f'<a class=btn href="/gifts?download=csv" download="{fname}">Export CSV</a></div>'
               '<p><small style="color:var(--muted)">Duplicates are never counted or thanked twice. '
               'Thank-you drafts wait on the Approvals page; nothing is sent.</small></p></div>')

    indexed = list(enumerate(items))
    cards = "".join(_row_card(i, r) for i, r in reversed(indexed) if not import_export.is_imported(r))
    table = _compact_rows([(i, r) for i, r in indexed if import_export.is_imported(r)])
    empty = ('<div class=card><p><b>No gifts yet.</b> Paste a notice above, or try the Juniper Circle '
             'sample, to see a gift row beside its source.</p></div>')
    return flash + paste + summary + ((cards + table) or empty)


def post(form):
    action = form.get("action", "")
    try:
        if action == "paste":
            text = SAMPLE if form.get("sample") else (form.get("notice") or "").strip()
            if not text:
                _flash.update(msg="Paste a notice first.", kind="warn")
                return "/gifts"
            row = ledger.add(ledger.parse_notice(text))
            if row.status == "duplicate":
                _flash.update(msg=f"Already recorded: this is {row.duplicate_of} again. "
                                  "It's flagged, not counted, and gets no second thank-you.", kind="warn")
            else:
                _flash.update(msg=f"Read {row.gift_ref or 'the notice'}. Check the row, then approve.", kind="ok")
            return "/gifts"
        if action == "import":
            res = import_export.import_platform_export()
            _flash.update(msg=import_export.summary(res), kind="ok")
            return "/gifts"

        idx = int(form["idx"])
        if action == "reject":
            ledger.reject(idx)
            _flash.update(msg="Rejected. It won't be exported.", kind="ok")
            return "/gifts"
        if action != "approve_quick":
            edits = {k: form.get(k, "") for k in ("date", "gift_ref", "donor_label", "amount_usd", "purpose", "thank_you")}
            ledger.update(idx, **edits)
        if action in ("approve", "approve_quick"):
            r = ledger.approve(idx)
            d = thanks.queue_thank_you(r, form.get("thank_to", "") or ledger.email_for(r))
            into = (d.note.split() or [d.draft_id])[-1]  # an empty note must not break the message
            where = {"pending": f"waiting on the Approvals page as {d.draft_id}",
                     "merged": f"folded into {into} on the Approvals page (one message to this person today)",
                     "suppressed": f"not queued: {d.note}"}.get(d.status, f"{d.draft_id}: {d.status}")
            person = " A person decides on this gift (see Needs a person)." if review.reason(r) else ""
            _flash.update(msg=f"Approved {r.gift_ref}. It's in the CSV export, and its thank-you is {where}.{person}",
                          kind="ok" if d.status != "suppressed" else "warn")
        else:
            _flash.update(msg="Saved.", kind="ok")
    except (ValueError, KeyError, IndexError) as e:
        _flash.update(msg=str(e), kind="warn")
    return "/gifts"
