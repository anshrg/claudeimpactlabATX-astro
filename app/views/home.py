"""Home page (owner: A). The demo's starting point: what this is, where each part lives, and the
T21 "Process all signups" button that fills the approval queue and digest with real planted cases."""
import html
from collections import Counter

from app import contract

TITLE = "Home"
ORDER = 0
_LAST = {"summary": None, "error": ""}


def post(form):
    if form.get("action") == "signups":
        from app.views._a_pipeline import process_signups
        try:
            _LAST["summary"], _LAST["error"] = process_signups(), ""
        except Exception as e:
            _LAST["error"] = str(e)
    return "/home"


def render(query):
    try:
        from shared import mock
        clock = mock.get("/clock")["now"]
    except Exception as e:
        clock = f"mock API not reachable ({e})"
    drafts = contract.load("drafts")
    counts = Counter(d.status for d in drafts if d.person_ref != "P-ALEX")
    s = _LAST["summary"]
    last = ""
    if s:
        last = ("<p><b>Last run:</b> " + ", ".join(f"{html.escape(k.replace('_', ' '))}: {v}" for k, v in s.items())
                + "</p>")
    if _LAST["error"]:
        last += f"<p class='tag warn'>{html.escape(_LAST['error'])}</p>"
    queue = (" · ".join(f"{v} {html.escape(k)}" for k, v in sorted(counts.items())) or "empty")
    return f"""<div class=card><h2>QWELL volunteer desk</h2>
<p>Every offer to help gets a quick, personal reply, a first task that fits and a follow-up,
while the Executive Director sees one short Monday digest of what needs a person.</p>
<p class=fiction>Track 1 prototype. Pages appear in the menu as each teammate adds theirs.</p></div>
<div class=card><h3>Process all signups</h3>
<p>Runs every signup visible at the scenario clock (<span class=tag>{html.escape(clock)}</span>) through the same
pipeline as Alex: read their words, remember the facts, find a task that fits, check consent, draft a reply
for approval. Placed and withdrawn people are skipped; duplicate signups get one message. Nothing is sent.</p>
<form method=post action=/home><input type=hidden name=action value=signups>
<button class=btn>Process all signups</button></form>
<p><b>Approval queue (signups):</b> {queue}</p>{last}</div>"""
