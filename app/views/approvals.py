"""Approval queue page (T11, owner: E). Every outgoing draft waits here for a person.

Approve records it in the mock outbox (status recorded_not_sent: nothing is ever delivered).
Edit the subject or body in place before approving. Suppressed and merged drafts stay visible
with the reason, so the ops lead can see what the consent check stopped and why.
"""
import html

from app.outbox import queue

TITLE = "Approvals"
ORDER = 40
_MSG = {"text": ""}
_TAG = {"approved": "ok", "suppressed": "warn", "rejected": "warn", "merged": ""}


def _e(s):
    return html.escape(str(s or ""))


def post(form):
    a, did = form.get("action"), form.get("draft_id", "")
    try:
        if a == "approve":
            d = queue.approve(did, form.get("subject"), form.get("body"))
            extra = f" as {d.outbox_id}, recorded in the mock outbox, not sent" if d.status == "approved" else ""
            _MSG["text"] = f"{d.draft_id}: {d.status}{extra}. {d.note}"
        elif a == "save":
            d = queue.edit(did, form.get("subject"), form.get("body"))
            _MSG["text"] = f"{d.draft_id}: edits saved."
        elif a == "reject":
            d = queue.reject(did, form.get("why", ""))
            _MSG["text"] = f"{d.draft_id}: rejected."
    except Exception as e:
        _MSG["text"] = f"Couldn't {a} {did}: {e}"
    return "/approvals"


def _card(d):
    note = f"<p class='tag warn'>{_e(d.note)}</p>" if d.note else ""
    to = f"{_e(d.to)} · {_e(d.channel)} · <span class=tag>{_e(d.purpose)}</span>"
    subject = (f"<input name=subject value=\"{_e(d.subject)}\" style='width:100%'>"
               if d.channel != "sms" else "")
    return f"""<div class=card><form method=post action=/approvals>
<input type=hidden name=draft_id value="{_e(d.draft_id)}">
<p><b>{_e(d.draft_id)}</b> to {to} <span class=fiction>drafted {_e(d.created_at)}</span></p>
<p class=quote>Why: {_e(d.why)}</p>{note}
{subject}
<textarea name=body rows=9 style='width:100%'>{_e(d.body)}</textarea>
<p><button class=btn name=action value=approve>Approve</button>
<button class="btn ghost" name=action value=save>Save edits</button>
<button class="btn ghost" name=action value=reject>Reject</button></p>
</form></div>"""


def render(query):
    try:
        waiting, done = queue.pending(), queue.history()
    except Exception as e:
        return f"<div class=card><p class='tag warn'>Couldn't load drafts: {_e(e)}</p></div>"
    msg = f"<div class=card><p>{_e(_MSG['text'])}</p></div>" if _MSG["text"] else ""
    head = (f"<div class=card><h2>Approval queue</h2><p>{len(waiting)} waiting for a person. "
            "Nothing leaves without Approve, and Approve only records the message in the mock outbox: "
            "nothing is delivered. Consent is checked again at the moment you approve.</p></div>")
    cards = "".join(_card(d) for d in sorted(waiting, key=lambda d: d.created_at)) or \
        "<div class=card><p>Nothing waiting.</p></div>"
    rows = "".join(
        f"<tr><td>{_e(d.draft_id)}</td><td><span class='tag {_TAG.get(d.status, '')}'>{_e(d.status)}</span></td>"
        f"<td>{_e(d.to)}</td><td>{_e(d.purpose)}</td><td>{_e(d.subject)}</td>"
        f"<td>{_e(d.outbox_id)}</td><td>{_e(d.note)}</td></tr>"
        for d in sorted(done, key=lambda d: d.draft_id, reverse=True))
    table = (f"<div class=card><h3>Decided</h3><table><tr><th>Draft</th><th>Status</th><th>To</th><th>Purpose</th>"
             f"<th>Subject</th><th>Outbox</th><th>Note</th></tr>{rows}</table></div>") if rows else ""
    return msg + head + cards + table
