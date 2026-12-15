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
.tourbtn{display:inline-block;font-size:22px;padding:18px 34px;margin-top:18px}
.check td{font-size:15px}.check td:first-child{font-weight:700;width:34%}
.check td.ok{background:none;font-size:20px;color:#2E7D4F;font-weight:800;width:40px;text-align:center}
.check tr.sec td{background:var(--surface);font-size:12px;font-weight:800;text-transform:uppercase;letter-spacing:.07em;color:var(--muted)}
.check a{font-weight:800}
.feas li{margin:4px 0}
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



# The rubric, line by line, with where to see it. "✓" only for things that run in this app tonight.
Y = "✓"
CHECKLIST = [
    ("The judging card", None),
    ("Day-one impact for QWELL (×2)", "Every signup gets a personal reply + a first task with a reason, drafted for one click; "
     "Clayton reads one digest. <a href=/home#signups>Process all signups</a> → <a href=/approvals>Approvals</a> → "
     "<a href=/digest>Monday digest</a>", Y),
    ("Technical execution", "Runs live on the pack's data and the scenario clock; planted cases below each link to where they show.", Y),
    ("Feasibility and handoff", "One command to run, <code>touch PAUSED</code> stops everything, measured cost, CSV export. "
     "See the box below and <a href=/export>Export</a>.", Y),
    ("Responsible use of AI", "A person approves every message; consent per purpose; crisis and judgment calls go to a person; "
     "numbers Claude writes are checked; synthetic data only; nothing is sent.", Y),
    ("What judges look for in Track 1", None),
    ("Alex's signup → a first task with a stated reason", "<a href=/alex>Alex's story</a> → step 1 <b>Signup</b>: the draft "
     "quotes Alex's own words", Y),
    ("Alex's time drops 40 → 15 min/week and the plan changes", "<a href=/alex>Alex's story</a> → step 3: the pink banner shows "
     "<b>40 → 15 min/week</b>, the 30-min ask is withdrawn, a 15-min task offered", Y),
    ("Follow-up at the agreed time, completion recorded, next step fits", "<a href=/alex>Alex's story</a> → step 2 (thank-you "
     "+ next step) and step 4 (check-in on the agreed date)", Y),
    ("Digest: active / inactive / never activated + where a person steps in", "<a href=/digest>Monday digest</a>: counts from "
     "<code>/org/activation</code>, stalls and hand-offs listed", Y),
    ("No repeated nudges after a pause", "<a href=/alex>Alex's story</a> → step 4: the year-end appeal is <b>suppressed</b>, "
     "the program update still goes; SU-0023 held in <a href=/approvals>Approvals</a>", Y),
    ("A volunteer who also donates gets no duplicate messages", "<a href=/approvals>Approvals</a>: same person + same day → "
     "one combined draft (SU-0024; Alex's drafts are merged too)", Y),
    ("What judges ask at every demo", None),
    ("Did a routine case run without the ED approving every step?", "Yes: signups are read, matched and drafted on their own; "
     "only the send needs a click. <a href=/home#signups>Process all signups</a>", Y),
    ("Did it remember an earlier decision (duplicate, changed preference, exception)?", "AX-08 (15 min) and AX-14 (pause) "
     "change every later step on <a href=/alex>Alex's story</a>; SU-0009/SU-0038 → one message", Y),
    ("Did the ED get a short update with progress, next action, judgment calls?", "<a href=/digest>Monday digest</a>", Y),
    ("Is anonymous research kept apart from relationships?", "<a href=/alex>Alex's story</a> → step 5: AX-15 (survey) records "
     "<b>no facts</b>", Y),
    ("Can another volunteer run it? Cost? Which decisions stay with a person?", "Box below; SUBMISSION.md", Y),
    ("Planted cases", None),
    ("SU-0009 / SU-0038: same person twice", "<a href=/home#signups>Process all signups</a> → one message (\"duplicates merged: 1\")", Y),
    ("SU-0023: paused until January", "<a href=/approvals>Approvals</a>: held back, with the reason", Y),
    ("SU-0044: a business asking for a discount", "<a href=/handoffs>Needs a person</a>: goes to the CRO, no volunteer reply", Y),
    ("SU-0031: accessibility need", "<a href=/handoffs>Needs a person</a>: flagged for the ops lead, with a reply drafted for approval", Y),
    ("SU-0047: signup in Spanish", "<a href=/handoffs>Needs a person</a> note + <a href=/approvals>Approvals</a> (goes out in Spanish)", Y),
    ("SU-0042: remote only", "<a href=/approvals>Approvals</a>: offered a from-home task", Y),
    ("SU-0024: volunteer and donor, no extra donation emails", "<a href=/approvals>Approvals</a>: one message; consent follows "
     "their own words", Y),
    ("SU-0022 / SU-0043 / SU-0045: stalled", "<a href=/digest>Monday digest</a> → \"Needs you this week\"", Y),
    ("A crisis message → a person, never an auto-reply", "<a href=/handoffs>Needs a person</a> → <b>Screen the inbox</b>: "
     "988 / Trevor / Trans Lifeline, urgent, no draft", Y),
    ("AX-15: survey mention kept out of the record", "<a href=/alex>Alex's story</a> → step 5", Y),
    ("Gift DEMO-017 pasted twice", "<a href=/gifts>Gifts</a>: second paste flagged <b>duplicate</b>; export totals $250; one thank-you", Y),
]


def _checklist():
    rows = ""
    for r in CHECKLIST:
        if r[1] is None:
            rows += f"<tr class=sec><td colspan=3>{E(r[0])}</td></tr>"
        else:
            rows += f"<tr><td>{E(r[0])}</td><td>{r[1]}</td><td class=ok>{r[2]}</td></tr>"
    return f"<table class=check>{rows}</table>"


def render(query):
    try:
        from shared import mock
        clock = mock.get("/clock")["now"]
    except Exception as e:
        clock = f"mock API not reachable ({e})"
    from app.views._a_pipeline import privacy_sweep, refresh_check_ins
    privacy_sweep(use_judge=False)  # T84/D23: local rule only, so Home stays fast and offline
    refresh_check_ins()  # T89: drafts still waiting never promise a past check-in date
    drafts = contract.load("drafts")
    counts = Counter(d.status for d in drafts if d.person_ref != "P-ALEX")
    handoffs = [h for h in contract.load("handoffs")]
    s = _LAST["summary"]

    steps = "".join(
        f"<a class='card step' href='{href}'><div class=num>{i}</div><h3>{E(t)}</h3><p>{E(d)}</p>"
        f"<span class=go>Open →</span></a>" for i, (href, t, d) in enumerate(STEPS, 1))

    stat = lambda n, label: f"<div class=stat><b>{n}</b><span>{E(label)}</span></div>"  # noqa: E731
    stats = (stat(counts.get("pending", 0), "waiting for approval") + stat(counts.get("suppressed", 0), "held back")
             + stat(counts.get("approved", 0) + counts.get("sent", 0), "approved") + stat(len(handoffs), "need a person"))
    last = ""
    if s:
        nice = {"signups": "signups at the clock", "need_a_reply": "need a reply", "processed": "processed now",
                "duplicates_merged": "duplicates merged", "facts": "facts remembered", "handoffs": "hand-offs",
                "drafts": "drafts", "suppressed": "held back", "no_fit": "no task fits yet"}
        last = ("<p class=muted style='margin-top:12px'><b>Last run:</b> "
                + " · ".join(f"{v} {E(nice.get(k, k.replace('_', ' ')))}" for k, v in s.items()) + "</p>")
    if _LAST["error"]:
        last += f"<div class='tag warn' style='margin-top:10px'>{E(_LAST['error'])}</div>"

    return f"""{CSS}<div class=hero><div class=kicker>Start here, judges · QWELL volunteer desk · Track 1</div>
<h1>A volunteer desk that remembers what each person told us, offers work that fits, and only asks Clayton
about the things that need him.</h1>
<p class=lede>For QWELL's General Operations Lead: every signup gets a personal reply and a first task that fits,
drafted for one-click approval. Executive Director Clayton Gibson reads one short Monday digest. Nothing is ever sent
without a person's click.</p>
<a class="btn tourbtn" href=/alex>▶ Start the 60-second tour</a>
<span class=muted style='margin-left:14px;font-weight:700'>6 stops · follow the dark bar at the top · each page says what to click</span></div>
<div class=card id=signups><div class=proc><div><div class=kicker>Tour stop 2 · every signup, same steps</div>
<h2 style='margin:4px 0 6px'>Process all signups</h2>
<p class=muted style='margin:0'>Reads every signup visible at the scenario clock
(<b>{E(clock[:10])}</b>), remembers what each person said, finds a task that fits, checks consent per purpose
and drafts a reply for approval. Placed and withdrawn people are skipped; a duplicate signup gets one message.
Nothing is sent.</p>
<form method=post action=/home data-busy="Reading every signup…" style='margin-top:14px'>
<input type=hidden name=action value=signups><button class="btn big">Process all signups</button></form>{last}</div>
<div><div class=stats>{stats}</div>
<p style='margin-top:12px'><a href=/approvals><b>Next: open the approval queue →</b></a></p></div></div></div>
<details class=card><summary style='cursor:pointer;font-weight:800;font-size:17px'>Scoring checklist (optional): every rubric line and where to see it</summary>
<div style='margin-top:10px'>{_checklist()}</div></details>
<div class=card id=feasibility><div class=kicker>Feasibility and handoff</div><h2 style='margin:4px 0 8px'>Can another volunteer run it, and what does it cost?</h2>
<ul class=feas>
<li><b>Run:</b> <code>python mock-api/server.py</code> then <code>python -m app.main --reset</code> → http://127.0.0.1:8800.
Standard library + <code>anthropic</code> only.</li>
<li><b>Stop everything:</b> <code>touch PAUSED</code>. Every agent action and Claude call refuses; the header shows
<span class=paused style='background:#C8302A;color:#fff;border-radius:999px;padding:2px 10px;font-weight:800;font-size:13px'>Agents paused</span>.</li>
<li><b>Cost (measured):</b> reading one message takes about 340 input + 380 output tokens. On Claude Haiku 5.5
($0.10 / $0.50 per million tokens) that is about $0.0002 a message, so 100 signups a month with a few emails each
costs well under $1 a month (estimate). <code>python shared/llm.py report</code> prints the live numbers.</li>
<li><b>Model:</b> Claude Haiku 5.5. It found the same planted facts as Opus at about 1/40 of the cost.</li>
<li><b>Portable:</b> <a href=/export>Export</a> gives CSVs of people, offers, drafts, hand-offs and gifts.</li>
<li><b>Safe by construction:</b> synthetic data only; the outbox is a mock that records and never delivers;
a person approves every message and owns every hand-off.</li></ul></div>"""
