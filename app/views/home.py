"""Home page (owner: A). The demo's starting point: what this is, where each part lives, and the
T21 "Process all signups" button that fills the approval queue and digest with real planted cases."""
import html
from collections import Counter

from app import contract

TITLE = "Home"
ORDER = 0
_LAST = {"summary": None, "error": ""}
E = html.escape


def post(form):
    if form.get("action") == "signups":
        from shared.llm import is_paused
        if is_paused():
            _LAST["error"] = "Paused (PAUSED file): nothing drafted or sent"
            return "/home"
        from app.views._a_pipeline import process_signups
        try:
            _LAST["summary"], _LAST["error"] = process_signups(), ""
        except Exception as e:
            _LAST["error"] = str(e)
    return "/home"


CSS = """<style>
.hero h1{font-size:36px;line-height:44px;max-width:860px;margin:6px 0 10px}
.hero .lede{font-size:18px;color:var(--muted);max-width:780px;margin:0}
.step{display:block;text-decoration:none;color:var(--ink);transition:transform .1s,box-shadow .15s}
.step:hover{transform:translateY(-2px);box-shadow:0 10px 26px #24212B14}
.step .num{width:34px;height:34px;border-radius:50%;background:var(--pink);color:#fff;font-weight:800;
 display:flex;align-items:center;justify-content:center;margin-bottom:10px}
.step h3{margin:0 0 4px}.step p{margin:0;color:var(--muted);font-size:14.5px;line-height:1.45}
.step .go{display:inline-block;margin-top:10px;font-weight:800;color:var(--pink);font-size:14px}
.stats{display:flex;gap:10px;flex-wrap:wrap;margin:12px 0 0}
.stat{background:var(--surface);border-radius:12px;padding:10px 16px;min-width:110px}
.stat b{display:block;font-size:26px;font-weight:800;line-height:1.1}.stat span{font-size:13px;color:var(--muted);font-weight:700}
.proc{display:grid;grid-template-columns:1.3fr 1fr;gap:24px;align-items:center}
@media (max-width:900px){.proc{grid-template-columns:1fr}}
</style>"""

STEPS = [
    ("/alex", "Alex replay", "Move the clock. Alex says their time dropped to 15 minutes a week, and the plan "
     "changes. They pause appeals, and the year-end appeal is held back."),
    ("/home#signups", "Every signup", "Run all signups through the same steps: a reply and a first task that fits, "
     "duplicates merged, paused people held."),
    ("/approvals", "Approve", "A person reads each draft, with why it was written, and approves it. "
     "Nothing goes out on its own."),
    ("/digest", "Monday digest", "Clayton gets one short page: counts from the system, who's stuck, "
     "and what needs a person."),
]


def render(query):
    try:
        from shared import mock
        clock = mock.get("/clock")["now"]
    except Exception as e:
        clock = f"mock API not reachable ({e})"
    drafts = contract.load("drafts")
    counts = Counter(d.status for d in drafts if d.person_ref != "P-ALEX")
    handoffs = [h for h in contract.load("handoffs")]
    s = _LAST["summary"]

    steps = "".join(
        f"<a class='card step' href='{href}'><div class=num>{i}</div><h3>{E(t)}</h3><p>{E(d)}</p>"
        f"<span class=go>Open →</span></a>" for i, (href, t, d) in enumerate(STEPS, 1))

    stat = lambda n, label: f"<div class=stat><b>{n}</b><span>{E(label)}</span></div>"  # noqa: E731
    stats = (stat(counts.get("pending", 0), "waiting for approval") + stat(counts.get("suppressed", 0), "held back")
             + stat(counts.get("approved", 0) + counts.get("sent", 0), "approved") + stat(len(handoffs), "hand-offs to a person"))
    last = ""
    if s:
        nice = {"signups": "signups at the clock", "need_a_reply": "need a reply", "processed": "processed now",
                "duplicates_merged": "duplicates merged", "facts": "facts remembered", "handoffs": "hand-offs",
                "drafts": "drafts", "suppressed": "held back", "no_fit": "no task fits yet"}
        last = ("<p class=muted style='margin-top:12px'><b>Last run:</b> "
                + " · ".join(f"{v} {E(nice.get(k, k.replace('_', ' ')))}" for k, v in s.items()) + "</p>")
    if _LAST["error"]:
        last += f"<div class='tag warn' style='margin-top:10px'>{E(_LAST['error'])}</div>"

    return f"""{CSS}<div class=hero><div class=kicker>QWELL volunteer desk · Track 1 prototype</div>
<h1>A volunteer desk that remembers what each person told us, offers work that fits, and only asks Clayton
about the things that need him.</h1>
<p class=lede>Every offer to help gets a quick, personal reply and a first task that fits. A person approves every
message. The Executive Director reads one short Monday digest.</p></div>
<h3 style='margin:22px 0 0'>Demo in 60 seconds</h3>
<div class=grid4 style='margin-top:10px'>{steps}</div>
<div class=card id=signups><div class=proc><div><div class=kicker>Every signup, same steps</div>
<h2 style='margin:4px 0 6px'>Process all signups</h2>
<p class=muted style='margin:0'>Reads every signup visible at the scenario clock
(<b>{E(clock[:10])}</b>), remembers what each person said, finds a task that fits, checks consent per purpose
and drafts a reply for approval. Placed and withdrawn people are skipped; a duplicate signup gets one message.
Nothing is sent.</p>
<form method=post action=/home data-busy="Reading every signup…" style='margin-top:14px'>
<input type=hidden name=action value=signups><button class="btn big">Process all signups</button></form>{last}</div>
<div><div class=stats>{stats}</div>
<p style='margin-top:12px'><a href=/approvals><b>Open the approval queue →</b></a></p></div></div></div>"""
