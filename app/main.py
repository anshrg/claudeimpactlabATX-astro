"""Track 1 web app (owner: A). Standard library only.

    python -m app.main              # http://127.0.0.1:8800  (the mock API must run on :8787)
    python -m app.main --reset      # clear state/ for a clean demo, then serve

Pages are discovered from app/views/*.py (see app/contract.py for the interface), so adding a
page never edits this file. Each view's render() returns an HTML fragment; post() handles forms.
"""
import html
import json
import importlib
import os
import pkgutil
import sys
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from app import contract, views

# D14: the demo runs on Haiku 5.5 (D's T28 check: same planted facts as Opus, ~40x cheaper).
# Override with QWELL_MODEL=... in the environment.
os.environ.setdefault("QWELL_MODEL", "claude-haiku-5-5")

ROOT_DIR = __import__('pathlib').Path(__file__).resolve().parent.parent
PORT = 8800
CSS = """
.alertpill{background:#C8302A;color:#fff!important;border-radius:999px;padding:6px 14px;font-weight:800;opacity:1!important;margin-left:auto}
.alertpill.ok{background:var(--surface);color:var(--muted)!important}
.alertpill+.theme{margin-left:8px}
/* single "do this now" bar + the one button to press (pulses) */
.donow{display:flex;gap:14px;align-items:center;background:var(--card);border:3px solid var(--pink);border-radius:16px;
 padding:12px 20px;margin:0 0 18px;box-shadow:0 6px 20px #E44B7E22}
.donow .step{background:var(--pink);color:#fff;border-radius:999px;padding:3px 12px;font-size:13px;font-weight:800;white-space:nowrap}
.donow .hand{font-size:28px}.donow .act{font-size:20px;font-weight:800;line-height:1.3}.donow .read{font-size:15px;color:var(--muted);margin-top:2px}
@keyframes qpulse{0%{box-shadow:0 0 0 0 #E44B7Ecc}70%{box-shadow:0 0 0 14px #E44B7E00}100%{box-shadow:0 0 0 0 #E44B7E00}}
.do-this{animation:qpulse 1.4s infinite;outline:3px solid #E44B7E;outline-offset:3px;position:relative}

:root{--ink:#24212B;--muted:#24212Bb8;--pink:#E44B7E;--surface:#F5F1EC;--line:#E6E0D9;
 --lav:#D1C4EB;--rose:#E7C2D8;--blush:#FABFC5;--peach:#FFD6B6;--butter:#FFEFC2;
 --card:#fff;--bg:#F5F1EC;--head:#fffffff0;--on-ink:#fff;--crisis-bg:#FFF5F8;--crisis-ink:#9C1046;
 --grad:linear-gradient(180deg,#FAC1AC33 0,#FFDC9433 220px,#FAC1AC22 480px,#D5AFE21f 900px,#F5F1EC 1300px);color-scheme:light}
[data-theme=dark]{--ink:#EEEAF3;--muted:#EEEAF3a8;--surface:#2A2631;--line:#3B3644;
 --lav:#4E4370;--rose:#5E3F52;--blush:#6E3440;--peach:#6B4A33;--butter:#5E5230;
 --card:#211E28;--bg:#16141B;--head:#1B1921f0;--on-ink:#16141B;--crisis-bg:#341A25;--crisis-ink:#FF8FB3;
 --grad:linear-gradient(180deg,#E44B7E14 0,#16141B 640px);color-scheme:dark}
[data-theme=dark] header .logo{filter:drop-shadow(0 0 1px #ffffffaa)}
*{box-sizing:border-box}
body{font-family:'Plus Jakarta Sans',system-ui,-apple-system,'Segoe UI',sans-serif;font-weight:500;color:var(--ink);
 margin:0;font-size:16px;line-height:1.5;
 background:var(--grad) var(--bg)}
header{position:sticky;top:0;z-index:10;background:var(--head);backdrop-filter:blur(8px);border-bottom:1px solid var(--line);
 padding:10px 28px;display:flex;gap:6px;align-items:center}
header .logo{height:32px;display:block}
header a.home{display:flex;align-items:center;gap:10px;padding:0;margin-right:18px;opacity:1;background:none}
header .brand{font-weight:800;font-size:20px;letter-spacing:.06em;line-height:1}header .brand small{display:block;font-size:11px;letter-spacing:.08em;text-transform:uppercase;font-weight:700;color:var(--muted);margin-top:3px}
header b{font-weight:800;letter-spacing:.5px;margin-right:14px}
header a{color:var(--ink);text-decoration:none;font-weight:700;font-size:15px;padding:7px 14px;border-radius:999px;opacity:.75}
header a:hover{opacity:1;background:var(--surface)}
header a.on{opacity:1;background:var(--ink);color:var(--on-ink)}
header .theme{margin-left:auto;font:inherit;font-size:14px;font-weight:700;color:var(--ink);background:var(--surface);
 border:1px solid var(--line);border-radius:999px;padding:6px 12px;cursor:pointer}
header .paused{margin-left:8px;background:#C8302A;color:#fff;font-weight:800;border-radius:999px;padding:6px 14px;font-size:14px}
main{max-width:1180px;margin:28px auto 40px;padding:0 28px}
h1,h2,h3,h4{font-weight:800;letter-spacing:-.01em;margin:0 0 8px}
h1{font-size:32px;line-height:40px} h2{font-size:24px;line-height:32px} h3{font-size:18px;line-height:26px}
a{color:var(--pink)}
.card{background:var(--card);border-radius:16px;padding:18px 22px;margin:14px 0;border:1px solid var(--line);
 box-shadow:0 1px 2px #24212B0a,0 6px 20px #24212B08}
.btn{background:var(--pink);color:#fff;border:0;border-radius:999px;padding:9px 18px;font:inherit;font-weight:800;
 font-size:15px;cursor:pointer;transition:transform .08s,box-shadow .15s;box-shadow:0 2px 8px #E44B7E40}
.btn:hover{transform:translateY(-1px);box-shadow:0 4px 14px #E44B7E55}
.btn.ghost{background:var(--ink);color:var(--on-ink);box-shadow:none}
.btn.quiet{background:var(--card);color:var(--ink);border:1px solid var(--line);box-shadow:none}
.btn.big{font-size:19px;padding:14px 28px}
.btn[disabled]{opacity:.35;cursor:default;transform:none}
.tag{display:inline-block;border-radius:999px;padding:3px 11px;font-size:13px;font-weight:700;background:var(--line);
 line-height:18px;vertical-align:middle}
.warn{background:var(--blush)}.ok{background:var(--lav)}.pend{background:var(--butter)}.peach{background:var(--peach)}
.rose{background:var(--rose)}.new{background:var(--pink);color:#fff}
.quote{color:var(--muted);font-style:italic}
.muted{color:var(--muted)}
table{border-collapse:collapse;width:100%} td,th{padding:8px 10px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}
th{font-size:13px;text-transform:uppercase;letter-spacing:.04em;color:var(--muted)}
textarea,input,select{font:inherit;border:1px solid var(--line);border-radius:8px;padding:7px 9px;background:var(--surface);color:var(--ink)}
.fiction{font-size:12px;opacity:.7}
.grid2{display:grid;grid-template-columns:1fr 1fr;gap:16px}.grid2>.card{margin:0}
.grid4{display:grid;grid-template-columns:repeat(4,1fr);gap:14px}.grid4>.card{margin:0}
@media (max-width:900px){.grid2,.grid4{grid-template-columns:1fr}}
.kicker{font-size:13px;font-weight:800;text-transform:uppercase;letter-spacing:.08em;color:var(--pink)}
.hero{background:var(--card);border-radius:24px;padding:28px 32px;border:1px solid var(--line);
 box-shadow:0 10px 30px #24212B0d;margin:14px 0}
footer.page{margin-top:28px;padding-top:14px;border-top:1px solid var(--line)}
.busy{opacity:.6;pointer-events:none}
/* Judge's tour strip + per-page guide (shell) */
.tour{background:var(--ink);color:var(--on-ink);padding:8px 28px;display:flex;align-items:center;gap:6px;flex-wrap:wrap;font-size:14px}
.tour .lbl{font-weight:800;text-transform:uppercase;letter-spacing:.08em;font-size:12px;color:var(--pink);margin-right:6px}
.tour a{color:var(--on-ink);text-decoration:none;font-weight:700;padding:4px 10px;border-radius:999px;opacity:.7;white-space:nowrap}
.tour a .n{display:inline-block;width:20px;height:20px;line-height:20px;text-align:center;border-radius:50%;
 background:#ffffff26;margin-right:6px;font-size:12px}
.tour a:hover{opacity:1}.tour a.on{opacity:1;background:var(--pink);color:#fff}.tour a.on .n{background:#ffffff40}
.tour a.next{margin-left:auto;background:#fff;color:#24212B;opacity:1;padding:6px 16px;font-weight:800}
[data-theme=dark] .tour{background:#000}[data-theme=dark] .tour a:not(.next){color:#EEEAF3}
.guide{background:var(--card);border:2px solid var(--pink);border-radius:16px;margin:0 0 18px;box-shadow:0 6px 20px #E44B7E1a}
.guide summary{cursor:pointer;padding:12px 20px;font-weight:800;font-size:17px;list-style:none;display:flex;gap:10px;align-items:center}
.guide summary::-webkit-details-marker{display:none}
.guide summary .step{background:var(--pink);color:#fff;border-radius:999px;padding:2px 12px;font-size:13px}
.guide summary .hint{margin-left:auto;font-size:12px;font-weight:700;color:var(--muted)}
.guide .rows{display:grid;grid-template-columns:150px 1fr;gap:6px 14px;padding:0 20px 14px;font-size:16px}
.guide .k{font-size:12px;font-weight:800;text-transform:uppercase;letter-spacing:.06em;color:var(--muted);padding-top:3px}
.chip{display:inline-block;border-radius:999px;padding:3px 11px;font-size:13px;font-weight:700;margin:0 6px 4px 0;
 background:var(--lav);color:var(--ink)}
.chip.x2{background:var(--pink);color:#fff}.chip.tech{background:var(--peach)}.chip.feas{background:var(--butter)}.chip.rai{background:var(--rose)}
.proves{font-size:13px;margin:-2px 0 10px}.proves b{font-size:11px;text-transform:uppercase;letter-spacing:.06em;color:var(--muted);margin-right:6px}
"""


def discover():
    pages = []
    for m in pkgutil.iter_modules(views.__path__):
        try:
            mod = importlib.import_module(f"app.views.{m.name}")
            if hasattr(mod, "render"):
                pages.append((getattr(mod, "ORDER", 50), m.name, mod))
        except Exception:
            traceback.print_exc()
    return [(name, mod) for _, name, mod in sorted(pages)]


def _paused():
    try:
        from shared.llm import is_paused
        return is_paused()
    except Exception:
        return False


# Dark theme (T43): read the saved choice, or the system setting, before the first paint.
THEME_JS = """<script>
(function(){var t=null;try{t=localStorage.getItem('qwell-theme')}catch(e){}
 if(!t)t=window.matchMedia&&matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light';
 document.documentElement.dataset.theme=t;})();
function qwellTheme(){var t=document.documentElement.dataset.theme==='dark'?'light':'dark';
 document.documentElement.dataset.theme=t;try{localStorage.setItem('qwell-theme',t)}catch(e){}}
</script>"""

JS = """<script>
document.addEventListener('submit',function(e){var f=e.target,b=f.querySelector('button');
 if(!b)return;var t=f.getAttribute('data-busy');document.querySelectorAll('button').forEach(function(x){x.disabled=true});
 if(t){b.textContent=t;}document.body.classList.add('busy');});
</script>"""


# The judge's tour: same order on every page, so a tired judge can just press "Next stop".
TOUR = [("alex", "/alex", "Alex's story"), ("home", "/home#signups", "Every signup"),
        ("approvals", "/approvals", "Approvals"), ("digest", "/digest", "Monday digest"),
        ("gifts", "/gifts", "Gift notice (minimum demo)"), ("handoffs", "/handoffs", "Needs a person")]

# chip classes: x2 = day-one impact (double weight), tech, feas, rai
GUIDE = {
    "home": ("Start here", "The whole project on one page: what it does, the rubric checklist with links, and the signup batch.",
             "Press <b>▶ Start the 60-second tour</b>. Later, press <b>Process all signups</b> to fill the queue with every planted case.",
             [("x2", "Day-one impact ×2: replaces the ops lead's hand work"), ("feas", "Feasibility: one command, PAUSED, cost"),
              ("tech", "Technical: planted cases listed + linked")]),
    "alex": ("Stop 1 of 6", "One volunteer, Alex, over six weeks. The agent reads each email, remembers what Alex said, and changes the plan.",
             "Press <b>▶ Play the whole story</b> (or <b>Next</b> one step at a time). Watch the pink banner: 40 → 15 min/week, then the appeal blocked.",
             [("x2", "Day-one impact ×2: personal reply + first task with a reason"), ("tech", "Technical: plan changes 40 → 15 (AX-08)"),
              ("rai", "Responsible AI: appeal paused, survey kept out, nothing sent without Approve")]),
    "approvals": ("Stop 3 of 6", "Every message the agent drafted, waiting for a person. Suppressed ones show why (paused, opted out, not ticked).",
                  "Read a draft's <b>why</b>, edit it if you like, press <b>Approve</b>. It lands in the mock outbox: recorded, never sent.",
                  [("rai", "Responsible AI: a person approves every message"), ("tech", "Technical: consent per purpose, duplicates merged"),
                   ("x2", "Day-one impact ×2: one click instead of writing each reply")]),
    "digest": ("Stop 4 of 6", "Clayton's Monday digest: who is active, inactive or never activated, and exactly where a person must step in.",
               "Just read it. Counts come straight from the API (<code>/org/activation</code>), never from Claude.",
               [("x2", "Day-one impact ×2: one short Monday update for the ED"), ("tech", "Technical: counts equal the API; stalls listed"),
                ("rai", "Responsible AI: numbers checked")]),
    "gifts": ("Stop 5 of 6", "The minimum demo: a pasted gift notice becomes an editable row beside its source, then a thank-you and a CSV.",
              "Press <b>Use the Juniper Circle sample</b> → <b>Read the notice</b> → <b>Approve</b>. Paste it again: flagged <b>duplicate</b>, total stays $250.",
              [("tech", "Technical: minimum demo end to end"), ("rai", "Responsible AI: amounts checked against the source"),
               ("feas", "Feasibility: CSV export")]),
    "handoffs": ("Stop 6 of 6", "What the agent must NOT handle: crisis, business deals, other languages, data requests. Each goes to a named person.",
                 "Press <b>Screen the inbox</b>. A crisis message gets 988 / Trevor / Trans Lifeline and a person, never an automatic reply.",
                 [("rai", "Responsible AI: crisis → a person, no auto-reply"), ("tech", "Technical: SU-0044 → CRO, SU-0047 Spanish"),
                  ("x2", "Day-one impact ×2: Clayton only sees what needs him")]),
    "export": ("Extra", "Everything the desk knows, as plain CSV files: people, offers, drafts, hand-offs, gifts.",
               "Press a download button. Opens in any spreadsheet, Mailchimp or Attio import.",
               [("feas", "Feasibility: portable export, no paid tool lock-in")]),
}


def tour_strip(active):
    names = [t[0] for t in TOUR]
    i = names.index(active) if active in names else -1
    steps = "".join(f'<a class="{"on" if n == active else ""}" href="{href}"><span class=n>{k + 1}</span>{html.escape(label)}</a>'
                    for k, (n, href, label) in enumerate(TOUR))
    nxt = TOUR[i + 1] if 0 <= i < len(TOUR) - 1 else (TOUR[0] if i == -1 else None)
    nxt_html = (f'<a class=next href="{nxt[1]}">Next stop: {html.escape(nxt[2])} →</a>' if nxt
                else '<a class=next href="/home">Tour done: back to the checklist ✓</a>')
    return f'<nav class=tour><span class=lbl>Judge\'s tour</span>{steps}{nxt_html}</nav>'


def _alex_done():
    try:
        import json as _j
        log = _j.loads((contract.STATE / "_a_alex.json").read_text())
        return any(j.get("to") == "event_day" for j in log.get("jumps", []))
    except Exception:
        return False


def _has_signup_drafts():
    try:
        return any(d.person_ref.startswith("SU-") for d in contract.load("drafts"))
    except Exception:
        return False


NEXT = "Next stop"


def do_now(active):
    """ONE thing to do on this page: (step label, button text to press or None, instruction, what to read)."""
    alex_done, batch_done = _alex_done(), _has_signup_drafts()
    if active == "_a_intro":
        return ("Start here", "See it work", "Read this page (20 seconds), then click <b>▶ See it work</b>.", "")
    if active == "home":
        if not alex_done:
            return ("Start here", "Start the 60-second tour", "Click <b>▶ Start the 60-second tour</b>.", "")
        if not batch_done:
            return ("Stop 2 of 6", "Process all signups", "Click <b>Process all signups</b> (takes a few seconds).",
                    "It runs every signup through the same steps as Alex.")
        return ("Stop 2 of 6", NEXT, "Click <b>Next stop: Approvals →</b> (top right).",
                "Read the summary line: drafts made, duplicates merged, items that need a person.")
    if active == "alex":
        if not alex_done:
            return ("Stop 1 of 6", "Next:", "Click the pink <b>Next →</b> button, five times in all.",
                    "After each click, read the pink box: what Alex said, and what changed because of it.")
        return ("Stop 1 of 6", NEXT, "Read the pink box, then click <b>Next stop: Every signup →</b> (top right).",
                "<b>40 → 15 min/week</b> because Alex said so · the year-end appeal is <b>blocked</b> · nothing is sent without Approve.")
    if active == "approvals":
        if not batch_done:
            return ("Stop 3 of 6", NEXT, "Nothing here yet. Click <b>Every signup</b> in the tour bar, then <b>Process all signups</b>.", "")
        return ("Stop 3 of 6", "Approve", "Click <b>Approve</b> on any draft.",
                "Its status becomes <b>recorded, not sent</b>. Suppressed drafts say why (paused, opted out).")
    if active == "digest":
        return ("Stop 4 of 6", NEXT, "Just read, then click <b>Next stop →</b>.",
                "<b>Needs you this week</b>: the only things Clayton has to handle. Counts come from the API, not from Claude.")
    if active == "gifts":
        return ("Stop 5 of 6", "Use the Juniper Circle sample", "Click <b>Use the Juniper Circle sample</b>, then <b>Read the notice</b>, then <b>Approve</b>.",
                "Do it twice: the second one is flagged <b>duplicate</b> and the total stays <b>$250</b>.")
    if active == "handoffs":
        return ("Stop 6 of 6", "Screen the inbox", "Click <b>Screen the inbox</b>.",
                "A crisis message goes to a person with 988 / Trevor / Trans Lifeline. The agent never replies to it.")
    if active == "export":
        return ("Extra", "people.csv", "Click any <b>.csv</b> to download.", "Plain CSV: opens in a spreadsheet, Mailchimp or Attio.")
    return None


def guide(active):
    g = do_now(active)
    if not g:
        return ""
    step, target, click, read = g
    js = ("<script>addEventListener('DOMContentLoaded',()=>{const t=%s;if(!t)return;"
          "const el=[...document.querySelectorAll('main button,main a.btn,main input[type=submit],nav.tour a.next')]"
          ".find(b=>(b.textContent||b.value||'').includes(t)&&!b.disabled);if(el)el.classList.add('do-this');});</script>"
          % json.dumps(target or ""))
    return (f'<div class=donow><span class=step>{step}</span><span class=hand>👉</span>'
            f'<div><div class=act>{click}</div>' + (f'<div class=read>{read}</div>' if read else "") + f"</div></div>{js}")


def shell(active, body):
    nav = "".join(
        f'<a class="{"on" if n == active else ""}" href="/{n}">{html.escape(getattr(m, "TITLE", n))}</a>'
        for n, m in discover() if n != "handoffs")
    try:
        open_h = [h for h in contract.load("handoffs") if getattr(h, "status", "") == "open"]
        urgent = sum(1 for h in open_h if getattr(h, "urgent", False) is True)
        alert = (f'<a class=alertpill href="/handoffs">⚠ {len(open_h)} need a person'
                 + (f' · {urgent} urgent' if urgent else '') + '</a>') if open_h else \
                '<a class="alertpill ok" href="/handoffs">✓ Nothing needs a person</a>'
    except Exception:
        alert = '<a class="alertpill ok" href="/handoffs">Needs a person</a>'
    paused = '<span class="paused">Agents paused</span>' if _paused() else ""
    return ("<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>"
            "<title>QWELL volunteer desk</title>"
            "<link rel=preconnect href=https://fonts.googleapis.com>"
            "<link href='https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap' rel=stylesheet>"
            f"<style>{CSS}</style>{THEME_JS}"
            f'<header><a class=home href="/home"><img class=logo src="/static/qwell-logo.png" alt=""><span class=brand>QWELL<small>volunteer desk</small></span></a>'
            f"{nav}{alert}<button class=theme type=button onclick='qwellTheme()' title='Light or dark'>◐ Theme</button>{paused}</header>"
            f"{tour_strip(active)}<main>{body}"  # T98 (D): pink guide() bar removed, too cluttered
            f'<footer class=page><p class="fiction">All people and numbers are fictional (QWELL Impact Lab pack). '
            f"Nothing is sent: messages go to the mock outbox after a person approves them.</p></footer></main>{JS}")


BRAND = contract.ROOT / "brand"


def static(name):
    """Files from brand/ only (logos). No subpaths, no traversal."""
    if not name or "/" in name or "\\" in name or name.startswith(".") or not name.endswith(".png"):
        return None
    p = BRAND / name
    return p.read_bytes() if p.is_file() and p.resolve().parent == BRAND.resolve() else None


class Handler(BaseHTTPRequestHandler):
    def _page(self, name):
        pages = dict(discover())
        if name == "intro":  # the problem in 20 seconds (after the animated story at /)
            name = "_a_intro"
        if not pages:
            return None, "No views yet. Add app/views/<name>.py with TITLE, ORDER and render(query)."
        if name not in pages:
            name = next(iter(pages))
        return name, pages[name]

    def _send(self, code, body, ctype="text/html; charset=utf-8", headers=None):
        data = body.encode() if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        u = urlparse(self.path)
        if u.path in ("/", "/story"):  # the live site opens on E's animated story (T87), which hands off to /intro
            story = ROOT_DIR / "app" / "views" / "_a_story.html"
            if story.exists():
                return self._send(200, story.read_bytes())
        if u.path.startswith("/static/"):
            data = static(u.path[len("/static/"):])
            if data is None:
                return self._send(404, "not found", ctype="text/plain")
            return self._send(200, data, ctype="image/png", headers={"Cache-Control": "max-age=3600"})
        name, mod = self._page(u.path.strip("/").split("/")[0])
        if name is None:
            return self._send(200, shell("", mod))
        try:
            body = mod.render({k: v[0] for k, v in parse_qs(u.query).items()})
        except Exception:
            body = f"<pre>{html.escape(traceback.format_exc())}</pre>"
        if isinstance(body, tuple):  # (content_type, bytes) for downloads such as CSV
            return self._send(200, body[1], ctype=body[0])
        self._send(200, shell(name, body))

    def do_POST(self):
        u = urlparse(self.path)
        name, mod = self._page(u.path.strip("/").split("/")[0])
        n = int(self.headers.get("Content-Length") or 0)
        form = {k: v[0] for k, v in parse_qs(self.rfile.read(n).decode()).items()}
        try:
            target = mod.post(form) if hasattr(mod, "post") else None
        except Exception:
            return self._send(500, shell(name, f"<pre>{html.escape(traceback.format_exc())}</pre>"))
        self._send(303, "", headers={"Location": target or f"/{name}"})

    def log_message(self, *a):  # keep the terminal quiet; nothing personal is logged
        pass


def main():
    if "--reset" in sys.argv:
        contract.reset()
        for f in contract.STATE.glob("_a_*.json"):  # T39: the Alex replay log too
            f.unlink()
        print("state/ cleared.")
    # T58: deploy/start.sh sets these for the public deploy; local runs keep 127.0.0.1:8800.
    host = os.environ.get("QWELL_HOST", "127.0.0.1")
    port = int(os.environ.get("QWELL_PORT", PORT))
    print(f"QWELL volunteer desk on http://{host}:{port}  (mock API expected on :8787)")
    ThreadingHTTPServer((host, port), Handler).serve_forever()


if __name__ == "__main__":
    main()
