"""Hand-offs page (owner: C, T33). What belongs to a person, crisis first. The agent prepares; people decide.

Reads state/handoffs.json (from "Process all signups", the Alex replay and "Screen the inbox").
No email addresses are shown: people appear as their message or signup id and first name.
"""
import html
from collections import OrderedDict

from app import contract
from app.checks.inbox import messages, ordered, screen_inbox, set_status
from app.checks.screen import RESOURCES

TITLE = "Hand-offs"
ORDER = 45
E = html.escape
ROLE_NAMES = {"ops_lead": "General Operations Lead", "CEO": "Executive Director (CEO)", "CRO": "Chief Revenue Officer",
              "CTO": "Chief Technology Officer", "CFO": "Chief Financial Officer", "CMO": "Chief Marketing Officer"}
KIND_NAMES = {"crisis": "possible crisis", "privacy": "privacy breach", "scam": "scam", "language": "language", "accessibility": "accessibility",
              "business": "business", "large_gift": "larger gift", "complaint": "complaint",
              "own_data": "their own data", "unsure": "a person decides"}
KIND_TAG = {"crisis": "warn", "privacy": "warn", "scam": "warn", "language": "ok", "accessibility": "ok", "business": "pend",
            "large_gift": "pend", "complaint": "peach", "own_data": "", "unsure": ""}
_LAST = {"msg": ""}

CSS = """<style>
.crisis{border:2px solid #C2185B;background:var(--crisis-bg)}
.crisis h2{margin:0 0 6px;color:var(--crisis-ink)}
.crisis ul{margin:8px 0 4px 18px;padding:0}.crisis li{margin:2px 0}
.ho{width:100%;border-collapse:collapse}.ho td{padding:8px 6px;border-top:1px solid var(--line);vertical-align:top}
.ho .q{font-style:italic;color:var(--muted)}
.ho form{display:inline;margin:0}.done td{opacity:.55}
</style>"""


def post(form):
    action = form.get("action", "")
    if action == "screen":
        s = screen_inbox()
        _LAST["msg"] = (f"Screened {s['messages']} inbox messages: {s['added']} new hand-offs"
                        f"{' (' + str(s['crisis']) + ' possible crisis)' if s['crisis'] else ''}; "
                        f"{len(s['agent'])} are volunteer questions the agent can draft a reply to.")
    elif action in ("taken", "resolved", "open"):
        set_status(form.get("source_id", ""), form.get("kind", ""), action)
    return "/handoffs"


def _who(h, inbox):
    m = inbox.get(h.source_id)
    if m:
        return f"{E(m['from_name'])} <span class='muted'>({E(h.source_id)}: “{E(m['subject'])}”)</span>"
    return E(h.person_ref or h.source_id)


def _buttons(h):
    nxt = {"open": [("taken", "I'm on it")], "taken": [("resolved", "Done"), ("open", "Reopen")],
           "resolved": [("open", "Reopen")]}.get(h.status, [])
    return " ".join(f"<form method=post><input type=hidden name=source_id value='{E(h.source_id)}'>"
                    f"<input type=hidden name=kind value='{E(h.kind)}'>"
                    f"<button class='btn quiet' name=action value={a}>{label}</button></form>" for a, label in nxt)


def _protocol(h):
    """B's breach protocol under a privacy hand-off (D23); the person's details never appear here."""
    if h.kind != "privacy":
        return ""
    try:
        from app.core.privacy_sweep import PROTOCOL
    except Exception:
        return ""
    head, *steps = PROTOCOL.strip().splitlines()
    items = "".join(f"<li>{E(st.split('. ', 1)[-1])}</li>" for st in steps)
    return f"<details><summary class='muted'>{E(head)}</summary><ol style='margin:6px 0 0 18px'>{items}</ol></details>"


def _crisis_card(h, inbox):
    items = "".join(f"<li>{E(r.strip())}</li>" for r in RESOURCES.split(";"))
    quote = f"<p class='q'>“{E(h.quote)}”</p>" if h.quote else ""
    return (f"<div class='card crisis'><h2>Possible crisis: a person replies now</h2>"
            f"<p><b>{_who(h, inbox)}</b> · owner: {E(ROLE_NAMES.get(h.owner_role, h.owner_role))} · "
            f"<span class='tag warn'>{E(h.status)}</span></p>{quote}"
            f"<p><b>The agent never answers this message</b> and drafts nothing for this person. "
            f"Don't counsel; reply as a person and share:</p><ul>{items}</ul>"
            f"<p>{_buttons(h)}</p></div>")


def render(query):
    items = ordered()
    inbox = messages()
    crisis = [h for h in items if h.kind == "crisis" and h.status != "resolved"]
    rest = [h for h in items if h not in crisis]
    flash = f"<div class='card ok'>{E(_LAST['msg'])}</div>" if _LAST["msg"] else ""
    _LAST["msg"] = ""
    head = (f"<div class='card'><h1 style='margin:0 0 6px'>Hand-offs: what needs a person</h1>"
            f"<p class='muted' style='margin:0 0 12px'>The agent flags these and stops. A crisis, a business, "
            f"money, a complaint, someone's own data or anything unclear goes to the person who owns it "
            f"(roles from QWELL's team list). Rules decide; Claude only double-checks softer distress words.</p>"
            f"<form method=post style='margin:0'><button class='btn' name=action value=screen>Screen the inbox</button> "
            f"<span class='muted'>{len(inbox)} messages in data/org-ops/inbox.jsonl</span></form></div>")
    if not items:
        return CSS + flash + head + ("<div class='card'><p>No hand-offs yet. Press <b>Screen the inbox</b>, or "
                                     "<b>Process all signups</b> on Home.</p></div>")
    by_role = OrderedDict()
    for h in rest:
        by_role.setdefault(h.owner_role, []).append(h)
    open_n = sum(h.status == "open" for h in items)
    summary = (f"<p class='muted'>{len(items)} hand-offs, {open_n} open. Open ones appear in Clayton's "
               f"Monday digest under “Needs you”.</p>")
    groups = []
    for role, hs in by_role.items():
        rows = "".join(
            f"<tr class='{'done' if h.status == 'resolved' else ''}'>"
            f"<td><span class='tag {KIND_TAG.get(h.kind, '')}'>{E(KIND_NAMES.get(h.kind, h.kind))}</span></td>"
            f"<td><b>{_who(h, inbox)}</b><br>{E(h.summary)}"
            f"{'<br><span class=q>“' + E(h.quote) + '”</span>' if h.quote else ''}{_protocol(h)}</td>"
            f"<td style='white-space:nowrap'><span class='tag'>{E(h.status)}</span><br>{_buttons(h)}</td></tr>"
            for h in hs)
        groups.append(f"<div class='card'><h2 style='margin:0 0 6px'>{E(ROLE_NAMES.get(role, role))} "
                      f"<span class='muted' style='font-size:15px'>({len(hs)})</span></h2>"
                      f"<table class='ho'>{rows}</table></div>")
    return CSS + flash + head + "".join(_crisis_card(h, inbox) for h in crisis) + summary + "".join(groups)
