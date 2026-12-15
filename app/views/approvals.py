"""Approval queue page (T11 + T31, owner: E). Every outgoing draft waits here for a person.

Approve records it in the mock outbox (status recorded_not_sent: nothing is ever delivered).
At demo scale ("Process all signups" makes dozens of drafts) the page splits the queue:

  Needs you    drafts to read one by one (no address, no consent on record, changed since queued,
               a combined message, a fundraising appeal, a failed approval). Open, never batched.
  Ready        clean drafts, one line each; expand to read or edit. "Approve checked" records the
               ticked ones one at a time, each with its own consent re-check.
  Decided      what was recorded, suppressed, merged or rejected, and why.

Filters: ?purpose=volunteer_asks  ?q=SU-0042  ?show=decided
"""
import html
from collections import Counter
from urllib.parse import urlencode

from app.contract import PURPOSES
from app.outbox import queue

TITLE = "Approvals"
ORDER = 40
_MSG = {"text": ""}
_TAG = {"approved": "ok", "suppressed": "warn", "rejected": "warn", "merged": ""}
DECIDED_LIMIT = 40


def _e(s):
    return html.escape(str(s or ""), quote=True)


def _back(form):
    keep = {k: form[k] for k in ("purpose", "q", "show") if form.get(k)}
    return "/approvals" + (f"?{urlencode(keep)}" if keep else "")


def post(form):
    a, did = form.get("action"), form.get("draft_id", "")
    try:
        if a == "approve":
            d = queue.approve(did, form.get("subject"), form.get("body"), form.get("to"))
            extra = f" as {d.outbox_id}, recorded in the mock outbox, not sent" if d.status == "approved" else ""
            _MSG["text"] = f"{d.draft_id}: {d.status}{extra}. {d.note}"
        elif a == "save":
            d = queue.edit(did, form.get("subject"), form.get("body"), form.get("to"))
            _MSG["text"] = f"{d.draft_id}: edits saved."
        elif a == "reject":
            d = queue.reject(did, form.get("why", ""))
            _MSG["text"] = f"{d.draft_id}: rejected."
        elif a in ("approve_checked", "reject_checked"):
            ids = [k[5:] for k, v in form.items() if k.startswith("pick_") and v]
            if not ids:
                _MSG["text"] = "Nothing ticked."
            elif a == "reject_checked":
                for i in ids:
                    queue.reject(i, "rejected in bulk by approver")
                _MSG["text"] = f"Rejected {len(ids)}: {', '.join(ids)}."
            else:
                r = queue.approve_many(ids)
                bits = [f"{len(v)} {k.replace('_', ' ')}" for k, v in r.items() if v]
                held = r["suppressed"] + r["back_for_review"] + r["skipped"]
                _MSG["text"] = ("Recorded in the mock outbox, not sent: " + ", ".join(bits) + "."
                                + (f" Look at: {', '.join(held)}." if held else ""))
    except Exception as e:
        _MSG["text"] = f"Couldn't {a} {did}: {e}"
    return _back(form)


def _hidden(query):
    return "".join(f"<input type=hidden name={k} value=\"{_e(query[k])}\">"
                   for k in ("purpose", "q", "show") if query.get(k))


def _translation(d):
    """What actually goes out when the person reads another language (T30). Same cached text that
    queue.approve() records; the first render of a new draft calls Claude once (~5s)."""
    m = queue.outgoing(d)
    lang = m.get("lang", "en")
    if lang == "en":
        return ""
    name = queue.language_name(lang)
    if not m.get("translated"):
        return (f"<p><span class='tag warn'>Goes out in {_e(name)}, but there's no translation yet: "
                f"{_e(m.get('note'))}. Approve will hold it rather than send English.</span></p>")
    subj = f"<p><b>{_e(m.get('subject'))}</b></p>" if d.channel != "sms" and m.get("subject") else ""
    return (f"<div style='border-left:3px solid var(--line);padding-left:10px'>"
            f"<p><span class=tag>Goes out in {_e(name)}</span> <span class=fiction>translated from the English above; "
            f"this exact text is what Approve records. Edit the English and save to re-translate.</span></p>"
            f"{subj}<p class=quote style='white-space:pre-wrap'>{_e(m.get('body'))}</p></div>")


def _editor(d, drafts, query, reason=""):
    note = f"<p class='tag warn'>{_e(d.note)}</p>" if d.note else ""
    ps = queue.parts(d, drafts)
    combo = ""
    if ps:
        items = "".join(f"<li>{_e(p.draft_id)} <span class=tag>{_e(p.purpose)}</span> {_e(p.why)}</li>" for p in ps)
        combo = (f"<p><b>One message for {len(ps)} drafts</b> to the same person today, all "
                 f"<span class=tag>{_e(d.purpose)}</span> (only same-purpose drafts are combined, so "
                 f"each part keeps its own consent); consent for each part is checked again when you "
                 f"approve.</p><ul>{items}</ul>")
    placeholder = " placeholder='add a fake address, e.g. name@example.org'" if not d.to else ""
    subject = (f"<input name=subject value=\"{_e(d.subject)}\" style='width:100%'>"
               if d.channel != "sms" else "")
    why_flag = f" <span class='tag warn'>{_e(reason)}</span>" if reason else ""
    return f"""<form method=post action=/approvals>{_hidden(query)}
<input type=hidden name=draft_id value="{_e(d.draft_id)}">
<p><b>{_e(d.draft_id)}</b>{why_flag} to <input name=to value="{_e(d.to)}"{placeholder} style='width:300px'>
· {_e(d.channel)} · <span class=tag>{_e(d.purpose)}</span> <span class=fiction>drafted {_e(d.created_at)}</span></p>
<p class=quote>Why: {_e(d.why)}</p>{combo}{note}
{subject}
<textarea name=body rows=8 style='width:100%'>{_e(d.body)}</textarea>
{_translation(d)}
<p><button class=btn name=action value=approve>Approve</button>
<button class="btn ghost" name=action value=save>Save edits</button>
<button class="btn ghost" name=action value=reject>Reject</button></p></form>"""


def _filters(query, waiting):
    by = Counter(d.purpose for d in waiting)
    cur = query.get("purpose", "")

    def chip(label, purpose, n):
        q = {k: v for k, v in query.items() if k in ("q", "show") and v}
        if purpose:
            q["purpose"] = purpose
        on = " ok" if purpose == cur else ""
        return f"<a class='tag{on}' href='/approvals{'?' + urlencode(q) if q else ''}'>{_e(label)} {n}</a>"

    chips = chip("all", "", len(waiting)) + " " + " ".join(
        chip(p.replace("_", " "), p, by[p]) for p in PURPOSES if by[p])
    show = "pending" if query.get("show") != "decided" else "decided"
    other = "decided" if show == "pending" else "pending"
    q_other = {k: v for k, v in query.items() if k in ("purpose", "q") and v}
    if other == "decided":
        q_other["show"] = "decided"
    return f"""<div class=card><form method=get action=/approvals style="display:flex;gap:8px;align-items:center;flex-wrap:wrap">
<b>Waiting:</b> {chips}
<input name=q value="{_e(query.get('q', ''))}" placeholder="search name, address, SU-0042…" style="width:220px">
{"<input type=hidden name=purpose value='" + _e(cur) + "'>" if cur else ""}
<button class="btn ghost">Search</button>
<a href="/approvals?{urlencode(q_other)}">show {other}</a></form></div>"""


def _match(d, query):
    if query.get("purpose") and d.purpose != query["purpose"]:
        return False
    q = (query.get("q") or "").strip().lower()
    return not q or q in " ".join((d.draft_id, d.person_ref, d.to, d.subject, d.why, d.related_id)).lower()


def _is_offer(d):
    return "offer " in (d.why or "").lower() or (d.subject or "").lower().startswith("a first task")


def _is_followup(d):
    text = f"{d.why} {d.subject}".lower()
    return not _is_offer(d) and any(w in text for w in ("check-in", "check in", "follow-up", "follow up"))


def _offer_first(d, waiting):
    """T55: a check-in shouldn't go before the offer it checks in on. "" = no hold."""
    if not _is_followup(d):
        return ""
    for o in waiting:
        if o.draft_id == d.draft_id or o.person_ref != d.person_ref or not _is_offer(o):
            continue
        if (d.related_id and o.related_id == d.related_id) or (o.created_at or "") <= (d.created_at or ""):
            return f"Approve the offer first: {o.subject}"
    return ""


def _sent_badge(d):
    if d.status == "approved" and d.outbox_id:
        return "<span class='tag ok'>Recorded, not sent</span>"
    if d.status == "suppressed":
        return f"<span class='tag warn'>Suppressed: {_e(d.note or 'no permission for this purpose')}</span>"
    return f"<span class='tag {_TAG.get(d.status, '')}'>{_e(d.status)}</span>"


def render(query):
    try:
        drafts = queue._all()
    except Exception as e:
        return f"<div class=card><p class='tag warn'>Couldn't load drafts: {_e(e)}</p></div>"
    waiting = [d for d in drafts if d.status in queue.OPEN]
    msg = f"<div class=card><p>{_e(_MSG['text'])}</p></div>" if _MSG["text"] else ""
    _MSG["text"] = ""
    head = (f"<div class=card><h2>Approval queue</h2><p><b>{len(waiting)}</b> waiting for a person. "
            "Nothing leaves without Approve, and Approve only records the message in the mock outbox: "
            "nothing is delivered. Consent is checked again, for each message, at the moment you approve.</p></div>")
    out = msg + head + _filters(query, waiting)

    if query.get("show") == "decided":
        done = sorted((d for d in drafts if d.status not in queue.OPEN and _match(d, query)),
                      key=lambda d: d.draft_id, reverse=True)
        counts = " · ".join(f"{n} {s}" for s, n in Counter(d.status for d in done).most_common())
        rows = "".join(
            f"<tr><td>{_e(d.draft_id)}</td><td>{_sent_badge(d)}</td>"
            f"<td>{_e(d.to)}</td><td>{_e(d.purpose)}</td><td>{_e(d.subject)}</td>"
            f"<td>{_e(d.outbox_id)}</td><td>{_e(d.note)}</td></tr>" for d in done[:DECIDED_LIMIT])
        more = f"<p class=fiction>Showing {DECIDED_LIMIT} of {len(done)}; search to narrow.</p>" \
            if len(done) > DECIDED_LIMIT else ""
        return out + (f"<div class=card><h3>Decided</h3><p>{_e(counts)}</p><table><tr><th>Draft</th><th>Status</th>"
                      f"<th>To</th><th>Purpose</th><th>Subject</th><th>Outbox</th><th>Note</th></tr>{rows}</table>"
                      f"{more}</div>" if done else "<div class=card><p>Nothing decided yet. Approved drafts show here as "
                      "<span class='tag ok'>Recorded, not sent</span>, with anything suppressed and why.</p></div>")

    shown = sorted((d for d in waiting if _match(d, query)), key=lambda d: d.created_at)
    attention = [(d, queue.needs_attention(d, drafts) or _offer_first(d, waiting)) for d in shown]
    needs = [(d, r) for d, r in attention if r]
    ready = [d for d, r in attention if not r]

    if needs:
        out += f"<div class=card><h3>Needs you ({len(needs)})</h3><p>Read these one by one; they're never approved in bulk.</p></div>"
        out += "".join(f"<div class=card>{_editor(d, drafts, query, r)}</div>" for d, r in needs)

    if ready:
        rows = "".join(
            f"""<div style="border-top:1px solid var(--line);padding:6px 0">
<label><input type=checkbox form=bulk name="pick_{_e(d.draft_id)}" value=1 checked>
<b>{_e(d.draft_id)}</b> <span class=tag>{_e(d.purpose)}</span> {_e(d.to)} · {_e(d.subject)}</label>
<details><summary class=quote>{_e(d.why)}</summary>{_editor(d, drafts, query)}</details></div>"""
            for d in ready)
        out += f"""<div class=card><h3>Ready ({len(ready)})</h3>
<p>Consent on record, an address and an opt-out line. Untick anything you want to hold back; open a line to read or edit it.</p>
<form id=bulk method=post action=/approvals>{_hidden(query)}
<button class=btn name=action value=approve_checked>Approve checked</button>
<button class="btn ghost" name=action value=reject_checked>Reject checked</button></form>
{rows}</div>"""

    if not shown:
        if query.get("purpose") or query.get("q"):
            out += "<div class=card><p>Nothing waiting for this filter.</p></div>"
        else:
            out += ("<div class=card><p><b>Nothing waiting for approval.</b> New drafts appear here after you "
                    "process signups or approve a gift. Nothing leaves QWELL without a person's Approve.</p></div>")
    return out
