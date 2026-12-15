"""Proof page (T78, owner: E): the app audits itself live, on a private copy, at $0.

"Run all checks" runs app.outbox.proof.run_all(): a temp state folder, a private mock API on a
free port, Claude paused. The desk's real queue, state/ and the mock on :8787 are never touched.
"""
import html
import threading
import time
from datetime import datetime

TITLE = "Proof"
ORDER = 90
E = html.escape
_LAST = {"results": None, "at": "", "seconds": 0.0}
_LOCK = threading.Lock()

CSS = """<style>
.proof td{vertical-align:top}.proof .st{white-space:nowrap;font-weight:800}
.proof .ev{color:var(--muted);font-size:14px}
</style>"""


def post(form):
    from app.outbox.proof import run_all
    with _LOCK:  # one run at a time: run_all swaps contract.STATE while it runs
        t0 = time.time()
        res = run_all()
        _LAST.update(results=res, at=datetime.now().strftime("%H:%M"), seconds=time.time() - t0)
    return "/proof"


def _row(sym, word, cls, title, ev, secs):
    return (f'<tr><td class="st"><span class="tag {cls}">{sym} {word}</span></td><td><b>{E(title)}</b></td>'
            f'<td class="ev">{E(ev)}</td><td class="muted">{E(secs)}</td></tr>')


def render(query):
    from app.outbox.proof import CHECKS
    res = _LAST["results"]
    intro = ('<div class="card"><div class="kicker">Proof</div><h1>The desk checks itself</h1>'
             '<p>Every claim in our demo, checked live against the pack\'s data. Runs on a private copy: nothing '
             'here touches the desk\'s real queue, costs nothing, and calls no AI.</p>'
             '<form method="post" action="/proof" style="margin:0">'
             '<button class="btn big" type="submit">Run all checks</button></form></div>')
    if not res:
        rows = "".join(_row("·", "NOT RUN YET", "", t, "", "") for _, t, _ in CHECKS)
        summary = f'<p class="muted">{len(CHECKS)} checks, not run yet.</p>'
    else:
        look = {"pass": ("✓", "PASS", "ok"), "fail": ("✗", "FAIL", "warn"), "skip": ("–", "SKIP", "pend")}
        rows = "".join(_row(*look.get(r["status"], ("?", r["status"].upper(), "")), r["title"], r["evidence"],
                            f'{r["seconds"]:.2f} s') for r in res)
        n = sum(r["status"] == "pass" for r in res)
        skipped = sum(r["status"] == "skip" for r in res)
        failed = sum(r["status"] == "fail" for r in res)
        word = "✓" if not failed else f"✗ {failed} failing ·"
        summary = (f'<h2>{E(word)} {n} of {len(res)} checks pass'
                   f'{f" ({skipped} skipped)" if skipped else ""} · {_LAST["seconds"]:.1f} s · $0 · '
                   f'run at {E(_LAST["at"])}</h2>')
    table = ('<table class="proof"><tr><th>Result</th><th>Check</th><th>Evidence (from the real code)</th>'
             f'<th>Time</th></tr>{rows}</table>')
    return CSS + intro + f'<div class="card">{summary}{table}</div>'
