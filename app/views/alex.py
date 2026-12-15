"""Alex replay (T20, owner A): drive the scenario clock and watch the agent remember and re-plan.

Each jump: POST /clock/advance -> GET /story/alex?since= -> for each of Alex's messages:
screen (C) -> extract facts (B) -> remember (B) -> re-plan (B match + C consent) -> drafts (E queue).
Nothing leaves without an Approve click; Approve records it in the mock outbox (never sent).
"""
from __future__ import annotations

import html
import json
import sys
from dataclasses import asdict

from app import contract
from app.views import _a_pipeline as pipe
from shared import mock

TITLE = "Alex replay"
ORDER = 10
JUMPS = ["start", "first_task_done", "availability_drop", "appeals_paused", "event_day"]
E = html.escape


# ------------------------------------------------------------------ replay log (state/_a_alex.json)

def _log():
    if pipe.LOG.exists():
        return json.loads(pipe.LOG.read_text())
    return {"processed": [], "jumps": [], "done_opps": []}


def _save(log):
    contract.STATE.mkdir(exist_ok=True)
    pipe.LOG.write_text(json.dumps(log, indent=1, default=str))


def _fd(f):
    return asdict(f) if not isinstance(f, dict) else f


# ------------------------------------------------------------------ the plan, as of now

def plan_now(log):
    p = pipe.person(pipe.ALEX)
    mins = p.current("availability_minutes_per_week")
    offer = next((o for o in contract.load("offers") if o.person_ref == pipe.ALEX and o.status in ("proposed", "offered")), None)
    appeals = pipe.may_contact(p, "fundraising_appeals")
    updates = pipe.may_contact(p, "program_updates")
    return {
        "Time we ask for": f"up to {mins} min/week" if mins is not None else "not known yet",
        "Next task": f"{offer.title} ({offer.minutes} min, check in {offer.follow_up_on})" if offer
                     else "none offered: no open task fits; ops lead to find one",
        "Fundraising appeals": "allowed" + (f" ({appeals[1]})" if appeals[1].startswith("warning") else "")
                               if appeals[0] else f"suppressed: {appeals[1]}",
        "Program updates": "allowed" if updates[0] else f"suppressed: {updates[1]}",
    }


# ------------------------------------------------------------------ one jump

def _draft_from(p, m, related_id=None):
    """A Draft from one of B's plan messages (purpose/subject/body/why/related_id)."""
    return pipe.queue_draft(pipe.make_draft(p, m["purpose"], m["subject"], m["body"], m["why"],
                                            related_id or m.get("related_id", "")))


def _supersede(opp_id, cause=None, new_offer=None, why=""):
    """T41: an offer draft Alex can no longer do comes off the queue, with the reason."""
    why = why or (f"superseded: Alex said \"{cause['quote']}\" ({cause['source_id']})" if cause else "superseded by a new plan")
    if new_offer:
        why += f"; replaced by {new_offer.opp_id} ({new_offer.minutes} min)"
    for d in contract.load("drafts"):
        if d.person_ref == pipe.ALEX and d.status == "pending" and d.purpose == "volunteer_asks" \
                and f"offer {opp_id}" in d.why:
            d.status, d.note = "rejected", why
            contract.upsert("drafts", d, "draft_id")


def _intro(offers, cause, jump):
    """T97: thank Alex for what actually happened, not always for a time change."""
    if not offers:
        return "Thank you for signing up to help QWELL."
    key = (cause or {}).get("key")
    if key == "availability_minutes_per_week":
        return "Thank you for telling us your time has changed."
    if key == "skills":
        return "Thank you for telling us more about what you'd like to do."
    done = (jump or {}).get("completed") or []
    if done:
        return f"Thank you for finishing \"{done[-1][0]['title']}\". It helped."
    if key:
        return "Thank you for letting us know."
    return "Here's another task that fits."


def _replan_b(fn, p, log, new_facts, jump=None):
    """T24: B's plan.replan decides; this page records the offer and drafts the message."""
    offers = [o for o in contract.load("offers") if o.person_ref == pipe.ALEX]
    current = next((o for o in offers if o.status in ("proposed", "offered")), None)
    r = fn(p, new_facts, tuple(log["done_opps"]), current)
    if r.get("retire"):
        contract.upsert("offers", r["retire"], "person_ref")
        _supersede(r["retire"].opp_id, r.get("cause"), r.get("offer"))
    cause, o, drafts = r.get("cause"), r.get("offer"), []
    mins = p.current("availability_minutes_per_week")
    if o:
        o.status = "proposed"
        contract.upsert("offers", o, "person_ref")
        intro = _intro(offers, cause, jump)
        drafts.append(pipe.queue_draft(pipe.make_draft(
            p, "volunteer_asks", f"A {o.minutes}-minute task, if you'd like it",
            f"Hi Alex,\n\n{intro} {o.reason}\n\n{pipe.ask_line(o)} "
            f"We'll check in on {o.follow_up_on}.",
            f"{cause['source_id'] if cause else 'plan'}: {r.get('before')} -> {r.get('after')}; offer {o.opp_id} "
            f"({o.minutes} min)", cause["source_id"] if cause else "")))
    elif cause and cause["key"] == "availability_minutes_per_week":
        drafts.append(pipe.queue_draft(pipe.make_draft(
            p, "direct_reply", "Thanks for letting us know",
            f"Hi Alex,\n\nThank you for telling us, and congratulations on the new job. We've updated your record: "
            f"we'll only send you short jobs that fit about {mins} minutes a week, and nothing bigger. No need to reply.",
            f"{cause['source_id']}: time now {mins} min/week; " + (
                f"live offer {current.opp_id} ({current.minutes} min) still fits" if current and mins is not None
                and current.minutes <= int(mins) else "nothing open fits, so no new ask"), cause["source_id"])))
    return drafts


def _replan(p, log, jump, ev_by_id, new_facts):
    """Re-offer if availability or skills changed, or a task was finished. Returns drafts created."""
    fn = pipe._real("app.core.plan", "replan")
    if fn:
        try:
            return _replan_b(fn, p, log, new_facts, jump)
        except Exception as e:
            print(f"[alex] B replan raised {e!r}; using stand-in", file=sys.stderr)
    drafts = []
    offers = [o for o in contract.load("offers") if o.person_ref == pipe.ALEX]
    current = next((o for o in offers if o.status == "proposed"), None)
    keys = {f["key"] for f in new_facts}
    mins = p.current("availability_minutes_per_week")
    stale = current and mins is not None and current.minutes > int(mins)
    if not (keys & {"availability_minutes_per_week", "skills"} or stale or (current is None and jump["finished"])):
        return drafts
    if current:
        current.status = "declined" if stale else current.status
        if stale:
            _supersede(current.opp_id, next((f for f in new_facts if f["key"] == "availability_minutes_per_week"), None))
        contract.upsert("offers", current, "person_ref")
    o = pipe.offer_for(p, pipe.open_opps(), done=set(log["done_opps"]) | ({current.opp_id} if current else set()))
    cause = next((f for f in new_facts if f["key"] == "availability_minutes_per_week"), None) or \
        next((f for f in new_facts if f["key"] == "skills"), None)
    cite = f'You told us "{cause["quote"]}" ({cause["source_id"]}).' if cause else ""
    intro = _intro(offers, cause, jump)
    if o:
        o.status = "proposed"
        contract.upsert("offers", o, "person_ref")
        drafts.append(pipe.queue_draft(pipe.make_draft(
            p, "volunteer_asks", f"A {o.minutes}-minute task, if you'd like it",
            f"Hi Alex,\n\n{intro} {o.reason}\n\n{pipe.ask_line(o)} "
            f"We'll check in on {o.follow_up_on}.",
            f"{cause['source_id'] if cause else 'plan'}: offer {o.opp_id} ({o.minutes} min) fits {mins} min/week",
            cause["source_id"] if cause else "")))
    elif cause and cause["key"] == "availability_minutes_per_week":
        drafts.append(pipe.queue_draft(pipe.make_draft(
            p, "direct_reply", "Thanks for letting us know",
            f"Hi Alex,\n\nThank you for telling us, and congratulations on the new job. We've updated your record: "
            f"we'll only send you short editing jobs that fit about {mins} minutes a week, and nothing bigger. "
            "No need to reply.",
            f"{cause['source_id']}: time dropped to {mins} min/week; nothing open fits, so no new ask",
            cause["source_id"])))
    return drafts


def _campaign(p, ev):
    """This week's planned mailings to Alex (Dec 7 leads sync): an appeal and a program update."""
    return [pipe.queue_draft(pipe.make_draft(
                p, "fundraising_appeals", "Help QWELL finish the year strong",
                "Hi Alex,\n\nThank you for being part of QWELL this year. If you can, a year-end gift keeps our "
                "volunteer days and the GREATER app going into the new year.",
                "Year-end appeal (planned at the Dec 7 leads sync), checked against Alex's preferences")),
            pipe.queue_draft(pipe.make_draft(
                p, "program_updates", "What's new at QWELL this month",
                "Hi Alex,\n\nA quick update: the December newsletter you helped proofread goes out this month, "
                "and our next volunteer day is coming up. Thank you for being part of it.",
                "Monthly program update; Alex asked to keep these (AX-14)"))]


def jump(to):
    log = _log()
    before = plan_now(log)
    clock = mock.get("/clock")["now"]
    target = next(j["to"] for j in mock.get("/clock")["suggested_jumps"] if j["name"] == to)
    if target > clock:
        mock.post("/clock/advance", {"to": to})
    elif target < clock:
        return f"The clock is already past {to}. Press Reset first."
    since = log["jumps"][-1]["clock"] if log["jumps"] else ""
    events = mock.get("/story/alex" + (f"?since={since}" if since else ""))["events"]
    if not events and not since:
        events = mock.get("/story/alex")["events"]
    events = [e for e in events if e["event_id"] not in log["processed"]]
    p = pipe.person(pipe.ALEX)
    if not p.facts and not p.email:
        p = pipe._seed(pipe.ALEX)
    entry = {"to": to, "clock": mock.get("/clock")["now"], "said": [], "other": [], "facts": [],
             "no_facts": [], "handoffs": [], "drafts": [], "finished": False}
    pipe.refresh_check_ins(entry["clock"])  # T89: drafts still waiting never promise a past check-in date
    for ev in events:
        log["processed"].append(ev["event_id"])
        if ev["from"] != "alex":
            entry["other"].append({"id": ev["event_id"], "kind": ev["kind"], "subject": ev.get("subject", "")})
            continue
        entry["said"].append({"id": ev["event_id"], "at": ev["at"], "kind": ev["kind"], "body": ev["body"]})
        h = pipe.screen(ev["body"], pipe.ALEX, ev["event_id"])
        if h:
            contract.save("handoffs", contract.load("handoffs") + [h])
            entry["handoffs"].append(_fd(h))
            if h.urgent:
                continue  # a person replies; the agent does nothing else with it
        facts = [_fd(f) for f in pipe.extract(pipe.ALEX, ev)]
        if facts:
            pipe.remember([contract.Fact(**f) for f in facts], person_seed=None if pipe._real(
                "app.core.memory", "remember") else p)
            entry["facts"] += facts
        else:
            entry["no_facts"].append(ev["event_id"])
        if ev["kind"] == "task_done":
            entry["finished"] = True
            for o in contract.load("offers"):
                if o.person_ref == pipe.ALEX and o.status in ("proposed", "offered"):
                    o.status = "done"
                    log["done_opps"].append(o.opp_id)
                    _supersede(o.opp_id, why=f"superseded: Alex already finished this task ({ev['event_id']})")
                    contract.upsert("offers", o, "person_ref")
                    entry.setdefault("completed", []).append((asdict(o), ev["event_id"]))
    p = pipe.person(pipe.ALEX)
    entry["drafts"] += [d.draft_id for d in _follow_ups(p, log, entry)]
    entry["drafts"] += [d.draft_id for d in _replan(p, log, entry, {}, entry["facts"])]
    pause = next((f for f in entry["facts"] if f["key"] == "contact_pause"), None)
    if pause:
        entry["drafts"].append(pipe.queue_draft(pipe.make_draft(
            p, "direct_reply", "Done: fundraising emails paused",
            "Hi Alex,\n\nDone. We've paused fundraising emails for you, and you'll keep getting program updates "
            "and the newsletter. Thank you for your monthly gift, and for telling us.",
            f"{pause['source_id']}: Alex asked to pause {pause['value']}", pause["source_id"])).draft_id)
    if to in ("appeals_paused", "event_day") and not any(j.get("campaign") for j in log["jumps"]):
        entry["campaign"] = True
        entry["drafts"] += [d.draft_id for d in _campaign(p, None)]
    after = plan_now(log)
    entry["changes"] = [{"what": k, "before": before[k], "after": after[k],
                         "because": _because(k, entry["facts"])} for k in after if after[k] != before[k]]
    log["jumps"].append(entry)
    _save(log)
    return ""


def _follow_ups(p, log, entry):
    """T24: thank-you + next step when a task is done; a check-in when the agreed date arrives (B's plan)."""
    msg = pipe._real("app.core.plan", "follow_up_message")
    due = pipe._real("app.core.plan", "follow_ups_due")
    if not msg:
        return []
    drafts, seen = [], set(log.setdefault("followed_up", []))
    try:
        for od, ev_id in entry.get("completed", []):
            m = msg(p, contract.Offer(**od), True, entry["clock"])
            drafts.append(_draft_from(p, m, ev_id))
            if m.get("next_offer"):
                nxt = m["next_offer"]
                nxt.status = "proposed"
                contract.upsert("offers", nxt, "person_ref")
        if due:
            for o in due(entry["clock"]):
                if o.person_ref != pipe.ALEX or o.opp_id in seen:
                    continue
                seen.add(o.opp_id)
                log["followed_up"].append(o.opp_id)
                drafts.append(_draft_from(p, msg(p, o, False, entry["clock"])))
    except Exception as e:
        print(f"[alex] B follow-ups raised {e!r}", file=sys.stderr)
    return drafts


def _because(k, facts):
    want = {"Time we ask for": "availability_minutes_per_week", "Next task": "availability_minutes_per_week",
            "Fundraising appeals": "contact_pause"}.get(k)
    hits = [f for f in facts if f["key"] == want] or (facts if k == "Next task" else [])
    return hits[-1] if hits else None  # the latest thing Alex said wins


def reset():
    mock.post("/clock/reset")
    mock.post("/outbox/reset", allow_error=True)
    contract.reset()
    if pipe.LOG.exists():
        pipe.LOG.unlink()


# ------------------------------------------------------------------ web

_MSG = {"msg": ""}
PAUSED_MSG = "Paused (PAUSED file): nothing drafted or sent"


def post(form):
    a = form.get("action")
    _MSG["msg"] = ""
    try:
        if a in ("jump", "approve", "play"):
            from shared.llm import is_paused
            if is_paused():
                _MSG["msg"] = PAUSED_MSG
                return "/alex"
        if a == "jump":
            _MSG["msg"] = jump(form.get("to", ""))
        elif a == "play":  # the whole story in one click, step by step through the same jump()
            done = {j["to"] for j in _log()["jumps"]}
            now = mock.get("/clock")["now"]
            times = {j["name"]: j["to"] for j in mock.get("/clock")["suggested_jumps"]}
            for n in JUMPS:
                if n not in done and times[n] >= now:
                    msg = jump(n)
                    if msg:
                        _MSG["msg"] = msg
                        break
        elif a == "reset":
            reset()
        elif a == "approve":
            d = pipe.approve(form["draft_id"])
            _MSG["msg"] = f"{d.draft_id}: {d.status}" + (f" ({d.outbox_id}, recorded in the mock outbox, not sent)"
                                                          if d.outbox_id else f": {d.note}" if d.note else "")
        elif a == "reject":
            pipe.reject(form["draft_id"])
    except Exception as e:
        _MSG["msg"] = f"Error: {e}"
    return "/alex"


CSS = """<style>
.stepper{display:flex;gap:0;margin:6px 0 4px;padding:0;list-style:none;counter-reset:s}
.stepper li{flex:1;position:relative;padding:0 10px 0 0}
.stepper li:before{content:"";position:absolute;top:17px;left:36px;right:4px;height:3px;background:var(--line);border-radius:3px}
.stepper li.done:before{background:var(--pink)} .stepper li:last-child:before{display:none}
.stepper .dot{position:relative;z-index:1;width:36px;height:36px;border-radius:50%;display:flex;align-items:center;
 justify-content:center;font-weight:800;background:var(--card);border:2px solid var(--line);color:var(--muted);font-size:15px}
.stepper li.done .dot{background:var(--pink);border-color:var(--pink);color:#fff}
.stepper li.cur .dot{background:var(--ink);border-color:var(--ink);color:var(--on-ink);box-shadow:0 0 0 5px #E44B7E33}
.stepper .lbl{font-weight:800;font-size:15px;margin-top:8px;text-transform:capitalize}
.stepper .dt{font-size:12px;font-weight:700;color:var(--pink);letter-spacing:.03em}
.proves{font-size:13px;margin:-4px 0 10px;color:var(--muted)}.proves b{font-size:11px;text-transform:uppercase;letter-spacing:.06em;margin-right:4px}
.proves span{display:inline-block;background:var(--rose);color:var(--ink);border-radius:999px;padding:2px 10px;font-weight:700}
.explain{font-size:18px;font-weight:600;background:var(--surface);border-radius:12px;padding:12px 16px;margin:12px 0 4px}
.stepper .cap{font-size:12.5px;line-height:1.35;color:var(--muted);margin-top:2px;padding-right:8px}
.stepper li.todo .lbl,.stepper li.todo .cap{opacity:.6}
.ctl{display:flex;gap:12px;align-items:center;flex-wrap:wrap;margin-top:16px}.ctl form{margin:0}
.clock{font-weight:700;font-size:14px;color:var(--muted)} .clock b{color:var(--ink)}
.flash{background:var(--butter);border-radius:12px;padding:10px 16px;font-weight:700;margin:10px 0}
.flash.err{background:var(--blush)}
.hero .row{display:grid;grid-template-columns:1.1fr 1fr;gap:28px;align-items:start}
@media (max-width:900px){.hero .row{grid-template-columns:1fr}}
.said{font-size:25px;line-height:1.38;font-weight:600;font-style:italic;border-left:6px solid var(--pink);padding:2px 0 2px 18px;margin:10px 0}
.said.sm{font-size:19px}
.delta{margin:6px 0 14px}.delta .what{font-size:13px;font-weight:800;text-transform:uppercase;letter-spacing:.06em;color:var(--muted)}
.delta .val{font-size:26px;font-weight:800;line-height:1.25}.delta .val s{opacity:.45;font-weight:700}
.delta .val .arrow{color:var(--pink);padding:0 6px}.delta .det{font-size:14px;color:var(--muted)}
.because{font-size:15px;color:var(--muted);font-style:italic;margin-top:2px}
.clean{background:var(--lav);border-radius:12px;padding:12px 16px;font-weight:700;font-size:17px;margin-top:10px}
.panel h3{display:flex;align-items:center;gap:8px}.panel h3 .n{font-size:13px;background:var(--surface);border-radius:999px;padding:2px 9px}
.item{padding:10px 0;border-bottom:1px solid var(--line)}.item:last-child{border-bottom:0}
.old{opacity:.5}.mono{font-family:ui-monospace,Menlo,monospace;font-size:12.5px;color:var(--muted)}
.mem .k{font-size:13px;font-weight:800;text-transform:uppercase;letter-spacing:.05em;color:var(--muted)}
.mem .v{font-size:20px;font-weight:800}.mem .hist{font-size:14px;color:var(--muted)}
.chg{font-size:17px;font-weight:700}.chg s{opacity:.5;font-weight:600}.chg .arrow{color:var(--pink)}
.draft{border:1px solid var(--line);border-radius:12px;padding:12px 14px;margin:10px 0;background:var(--card)}
.draft.st-suppressed{background:#FABFC522;border-color:var(--blush)}
.draft.st-approved,.draft.st-sent{background:#D1C4EB2a;border-color:var(--lav)}
.draft.st-merged,.draft.st-rejected{opacity:.5;padding:6px 12px}
.draft .subj{font-weight:800;font-size:16px;margin:6px 0 2px}.draft .why{font-size:13px;color:var(--muted)}
.draft .reason{margin-top:6px;font-weight:700}.draft .acts{display:flex;gap:8px;margin-top:10px}.draft form{margin:0}
.draft .btn{font-size:14px;padding:7px 16px}
pre.body{white-space:pre-wrap;font:inherit;font-size:14px;background:var(--surface);border-radius:8px;padding:10px;margin:6px 0}
details summary{cursor:pointer;font-size:13px;font-weight:700;color:var(--muted);margin-top:6px}
.handoff{background:#C8302A;color:#fff;border-radius:16px;padding:14px 20px;font-weight:700;margin:12px 0}
.parts{display:flex;gap:6px;flex-wrap:wrap;align-items:center;font-size:12px;color:var(--muted)}
.parts .tag{font-size:11px;padding:1px 8px}
</style>"""

LABEL = {"start": "Signup", "first_task_done": "First task done", "availability_drop": "Less time",
         "appeals_paused": "Appeals paused", "event_day": "Event day"}
WATCH = {"start": "Alex signs up offering editing, ~40 min a week. Watch: a first task with a reason that quotes them.",
         "first_task_done": "Alex finishes the proofread. Watch: completion recorded, a thank-you + a next step that fits.",
         "availability_drop": "Alex's time drops. Watch: the plan changes from 40 to 15 min/week; the old ask is withdrawn.",
         "appeals_paused": "Alex pauses fundraising emails. Watch: the year-end appeal is blocked; program updates still go.",
         "event_day": "Alex mentions the anonymous survey. Watch: we save nothing. Taking part in research is never tied to a person's record."}
EXPLAIN = {"start": "Alex's signup was read, their time and skills remembered, and a first task that fits was drafted "
                    "with a reason that quotes their own words. It waits for a person to approve it.",
           "first_task_done": "Alex finished their task: we record it, draft a thank-you and offer one next step "
                              "that still fits the time they have.",
           "availability_drop": "Alex said they now have about 15 minutes a week: the plan drops from 40 to 15, the "
                                "30-minute ask comes off the queue, and only a 15-minute task is offered.",
           "appeals_paused": "Alex asked to pause fundraising emails: the year-end appeal is blocked, the program "
                             "update still goes, and nothing is sent until a person clicks Approve.",
           "event_day": "Alex mentioned the wellbeing survey: nothing is recorded, because anonymous research stays "
                        "apart from the relationship record."}
PROVES = {"said": "Reads each person's own words (Claude via shared/llm.py)",
          "mem": "Remembers what Alex said, latest value wins, history kept, every fact quoted",
          "plan": "Track 1: \u201cwhen Alex's time drops from 40 to 15, the plan changes\u201d; follow-up at the agreed time",
          "drafts": "People approve every message · consent per purpose · no nudges after a pause"}
BUSY = {"start": "Reading Alex's signup…", "first_task_done": "Reading Alex's emails…",
        "availability_drop": "Reading Alex's email…", "appeals_paused": "Reading Alex's emails…",
        "event_day": "Reading Alex's email…"}


def _btn(action, label, cls="btn", disabled=False, busy="", **hidden):
    hid = "".join(f'<input type=hidden name="{k}" value="{E(str(v))}">' for k, v in hidden.items())
    b = f' data-busy="{E(busy)}"' if busy else ""
    return (f'<form method=post action=/alex{b}><input type=hidden name=action value="{action}">{hid}'
            f'<button class="{cls}" {"disabled" if disabled else ""}>{E(label)}</button></form>')


def _snippet(body, quotes):
    """The sentence of Alex's message that carries the fact (fuller than the bare quote), else the first lines."""
    import re as _re
    lines = [l for l in body.splitlines() if l.strip() and not l.startswith(
        ("Name:", "Email:", "Phone:", "ZIP:", "Pronouns:", "Hi", "Alex", "Thanks"))]
    text = " ".join(l.strip() for l in lines)
    sents = _re.split(r"(?<=[.!?])\s+", text)
    for q in quotes:
        if not q:
            continue
        ql = " ".join(q.split()).lower()
        for s in sents:
            if ql[:40] in " ".join(s.split()).lower():
                return s.strip()
        return q
    return " ".join(sents[:2])[:260]


def _date(iso):
    import datetime as _dt
    try:
        return _dt.datetime.fromisoformat(iso).strftime("%b %-d")
    except Exception:
        return iso[:10]


def _split(v):
    v = str(v)
    head, _, rest = v.partition(": ")
    return head, rest


def _delta(c, big=True):
    bh, _ = _split(c["before"])
    ah, ad = _split(c["after"])
    b = c.get("because")
    cls = "delta" if big else "item"
    because = (f"<div class=because>because Alex said “{E(b['quote'])}” <span class=tag>{E(b['source_id'])}</span></div>"
               if b else "")
    if big:
        return (f"<div class=delta><div class=what>{E(c['what'])}</div>"
                f"<div class=val><s>{E(bh)}</s><span class=arrow>→</span>{E(ah)}</div>"
                + (f"<div class=det>{E(ad)}</div>" if ad else "") + because + "</div>")
    return (f"<div class=chg><span class=muted>{E(c['what'])}:</span> <s>{E(bh)}</s> <span class=arrow>→</span> {E(ah)}</div>"
            + (f"<div class=det style='font-size:13px;color:var(--muted)'>{E(ad)}</div>" if ad else "") + because)


def _no_fact_line(said, ev_id):
    kind = next((s["kind"] for s in said if s["id"] == ev_id), "")
    if "survey" in kind:
        return f"{ev_id}: no facts recorded. Survey participation stays out of the relationship record."
    return f"{ev_id}: nothing here changes the plan, so nothing was recorded."


def render(query):
    try:
        clk = mock.get("/clock")
    except Exception as e:
        return f"<div class='card warn'><b>Mock API not running.</b> {E(str(e))}</div>"
    log = _log()
    now = clk["now"]
    meta = {j["name"]: j for j in clk["suggested_jumps"]}
    visited = [j["to"] for j in log["jumps"]]
    cur = visited[-1] if visited else None
    nxt = next((n for n in JUMPS if n not in visited and meta[n]["to"] >= now), None)

    steps = ""
    for i, n in enumerate(JUMPS, 1):
        state = "cur" if n == cur else "done" if (n in visited or meta[n]["to"] < now) else "todo"
        dot = "✓" if state == "done" else str(i)
        steps += (f"<li class={state}><div class=dot>{dot}</div><div class=dt>{E(_date(meta[n]['to']))}</div>"
                  f"<div class=lbl>{E(LABEL[n])}</div><div class=cap><b>Step {i} of 5.</b> {E(WATCH[n])}</div></li>")
    nbtn = (_btn("jump", f"Next: {LABEL[nxt]} →", "btn big", busy=BUSY[nxt], to=nxt) if nxt
            else "<span class='tag ok' style='font-size:15px;padding:8px 16px'>Replay complete</span>")
    flash = ""
    if _MSG["msg"]:
        err = _MSG["msg"].startswith(("Error", "Paused", "The clock"))
        flash = f"<div class='flash{' err' if err else ''}'>{E(_MSG['msg'])}</div>"
    head = (f"{CSS}<div class=hero><div class=kicker>Alex Reyes · they/them · fictional volunteer + monthly donor</div>"
            f"<h1 style='margin:2px 0 14px'>What Alex told us, and what changed because of it</h1>"
            f"<ol class=stepper>{steps}</ol>"
            f"<div class=ctl>{nbtn}"
            + f"{_btn('reset', 'Reset', 'btn quiet', busy='Resetting…')}"
            f"<span class=clock>Scenario clock: <b>{E(_date(now))}</b> {E(now[11:16])}</span></div>{flash}</div>")
    parts = ("<footer class=parts>Pipeline: " + " ".join(
        f"<span class='tag {'ok' if ok else ''}'>{who} {E(n)} {'live' if ok else 'stand-in'}</span>"
        for who, n, ok in pipe.parts()) + "</footer>")
    if not log["jumps"]:
        return (head + "<div class=card style='text-align:center;padding:36px'><h2>Press “Next: Signup →” to start. One step at a time, five steps.</h2><p class=muted>Each step moves the scenario clock, reads Alex's new emails, "
                "updates what we remember, re-plans, and drafts messages that wait for a person to approve.</p></div>"
                + parts)

    latest = len(log["jumps"]) - 1
    L = log["jumps"][latest]
    rows = list(enumerate(log["jumps"]))[::-1]  # newest first
    drafts = {d.draft_id: d for d in contract.load("drafts")}

    # ---- hero: the latest change
    with_facts = [s for s in L["said"] if any(f["source_id"] == s["id"] for f in L["facts"])]
    focus = (with_facts or L["said"])[-1:] if L["said"] else []
    lq = ""
    for s in focus:
        qs = [f["quote"] for f in L["facts"] if f["source_id"] == s["id"]]
        lq += (f"<div><span class='tag new'>{E(s['id'])}</span> <span class=mono>{E(_date(s['at']))} · "
               f"{E(s['kind'].replace('_', ' '))}</span><div class=said>“{E(_snippet(s['body'], qs))}”</div></div>")
    if not lq:
        lq = "<p class=muted style='font-size:18px'>Nothing new from Alex at this step.</p>"
    nf = "".join(f"<div class=clean>✓ {E(_no_fact_line(L['said'], i))}</div>" for i in L["no_facts"]
                 if any(s["id"] == i and "survey" in s["kind"] for s in L["said"]))
    ch = "".join(_delta(c) for c in L.get("changes", []))
    if not ch:  # e.g. after "Play the whole story": show the changes that mattered, each with Alex's words
        key = [c for j in log["jumps"][::-1] for c in j.get("changes", []) if c.get("because")]
        ch = ("<p class=muted style='font-size:16px;margin:4px 0 8px'>Nothing changed at this step. "
              "<b>The story so far:</b></p>" + "".join(_delta(c) for c in key)) if key else \
            "<p class=muted style='font-size:18px'>The plan didn't change.</p>"
    ld = [drafts[d] for d in L["drafts"] if d in drafts]
    tgt = {d.note.split()[-1] for d in ld if d.status == "merged" and d.note}  # E merges same-day drafts
    ld = [d for d in ld if d.status != "merged"] + [drafts[t] for t in tgt if t in drafts]
    npend = sum(d.status == "pending" for d in ld)
    nsup = sum(d.status == "suppressed" for d in ld)
    dsum = (f"<div style='margin-top:6px'><span class='tag pend'>{npend} draft{'s' if npend != 1 else ''} waiting for approval</span> "
            + (f"<span class='tag warn'>{nsup} suppressed</span>" if nsup else "") + "</div>") if ld else ""
    hero = (f"<div class=hero><div class=kicker>Latest change · {E(LABEL[L['to']])} · {E(_date(L['clock']))}</div>"
            f"<div class=explain>{E(EXPLAIN.get(L['to'], ''))}</div>"
            f"<div class=row><div><h3 class=muted style='margin-top:6px'>What Alex said</h3>{lq}{nf}</div>"
            f"<div><h3 class=muted style='margin-top:6px'>What changed in the plan</h3>{ch}{dsum}</div></div></div>")

    hand = "".join(f"<div class=handoff>Hand-off to {E(h['owner_role'])}: {E(h['summary'])}</div>"
                   for i, j in rows for h in j["handoffs"])

    # ---- panel 1: what Alex said
    said = ""
    for i, j in rows:
        for s in j["said"][::-1]:
            qs = [f["quote"] for f in j["facts"] if f["source_id"] == s["id"]]
            said += (f"<div class='item {'' if i == latest else 'old'}'>"
                     f"<span class='tag {'new' if i == latest else ''}'>{E(s['id'])}</span> "
                     f"<span class=mono>{E(_date(s['at']))} · {E(s['kind'].replace('_', ' '))}</span>"
                     f"<div class='said sm'>“{E(_snippet(s['body'], qs))}”</div>"
                     + (f"<div class='tag ok'>{E(_no_fact_line(j['said'], s['id']))}</div>" if s["id"] in j["no_facts"] else "")
                     + "</div>")
        if j["other"] and i == latest:
            said += ("<div class='item mono'>Also arrived (not from Alex): "
                     + ", ".join(E(f"{o['id']} {o['kind'].replace('_', ' ')}") for o in j["other"]) + "</div>")
    said = said or "<p class=muted>Nothing yet.</p>"

    # ---- panel 2: what we remember
    p = pipe.person(pipe.ALEX)
    by_key = {}
    for f in p.facts:
        by_key.setdefault(_fd(f)["key"], []).append(_fd(f))
    new_ids = {(f["source_id"], f["key"]) for f in L["facts"]}
    mem = ""
    for k, hist in sorted(by_key.items(), key=lambda kv: kv[1][-1]["at"], reverse=True):
        c = hist[-1]
        val = ", ".join(map(str, c["value"])) if isinstance(c["value"], list) else c["value"]
        old = " ".join(f"<s>{E(', '.join(map(str, h['value'])) if isinstance(h['value'], list) else str(h['value']))}</s> "
                       f"<span class=mono>{E(h['source_id'])}</span>" for h in hist[:-1][::-1])
        isnew = (c["source_id"], k) in new_ids
        mem += (f"<div class='item mem {'' if isnew else 'old' if latest else ''}'>"
                f"<div class=k>{'<span class=\"tag new\">new</span> ' if isnew else ''}{E(k.replace('_', ' '))}</div>"
                f"<div class=v>{E(str(val))} <span class=tag>{E(c['source_id'])}</span></div>"
                f"<div class=quote>“{E(c['quote'])}”</div>"
                + (f"<div class=hist>was {old}</div>" if old else "") + "</div>")
    mem = mem or "<p class=muted>Nothing yet.</p>"

    # ---- panel 3: plan changes + plan now
    chg = ""
    for i, j in rows:
        for c in j.get("changes", []):
            chg += f"<div class='item {'' if i == latest else 'old'}'>{_delta(c, big=False)}</div>"
    plan = "".join(f"<tr><th>{E(k)}</th><td>{E(v)}</td></tr>" for k, v in plan_now(log).items())
    chg = (chg or "<p class=muted>No change yet.</p>") + f"<h4 style='margin:16px 0 4px'>Plan now</h4><table>{plan}</table>"

    # ---- panel 4: drafts
    newest = set(L["drafts"])
    order = [d for i, j in rows for d in j["drafts"]]
    extra = [d for d in drafts if drafts[d].person_ref == pipe.ALEX and d not in order]  # e.g. E's merged drafts
    order = sorted(extra, reverse=True) + order
    newest |= {d for d in extra if any(drafts[x].note.endswith(d) for x in newest if x in drafts)}
    chip = {"pending": "pend", "suppressed": "warn", "approved": "ok", "sent": "ok"}
    dr = ""
    for did in order:
        d = drafts.get(did)
        if not d:
            continue
        st = d.status
        if st in ("merged", "rejected"):
            dr += (f"<div class='draft st-{st}'><span class=tag>{E(st)}</span> {E(d.subject)} "
                   f"<span class=mono>{E(d.note)}</span></div>")
            continue
        acts = (f"<div class=acts>{_btn('approve', 'Approve → outbox', 'btn', busy='Recording…', draft_id=did)}"
                f"{_btn('reject', 'Reject', 'btn quiet', draft_id=did)}</div>" if st == "pending" else "")
        reason = ""
        if st == "suppressed":
            reason = f"<div class=reason>Not sent: {E(d.note)}</div>"
        elif d.note:
            reason = f"<div class=why>Note: {E(d.note)}</div>"
        dr += (f"<div class='draft st-{st} {'' if did in newest else 'old'}'>"
               f"{'<span class=\"tag new\">new</span> ' if did in newest else ''}<span class='tag {chip.get(st, '')}'>{E(st)}</span> "
               f"<span class=tag>{E(d.purpose.replace('_', ' '))}</span>"
               f"<div class=subj>{E(d.subject)}</div><div class=why>Why: {E(d.why)}</div>{reason}"
               + (f"<div class=mono>{E(d.outbox_id)} · recorded in the mock outbox, not sent</div>" if d.outbox_id else "")
               + (f"<details><summary>Read the message</summary><pre class=body>{E(d.body)}</pre></details>"
                  if st != "suppressed" else "")
               + f"{acts}</div>")
    dr = dr or "<p class=muted>No drafts.</p>"
    npend_all = sum(1 for d in order if d in drafts and drafts[d].status == "pending")

    def panel(title, n, body, proves=""):
        pr = f"<div class=proves><b>Proves</b><span>{E(proves)}</span></div>" if proves else ""
        return (f"<div class='card panel'><h3>{title}{f' <span class=n>{n}</span>' if n is not None else ''}</h3>"
                f"{pr}{body}</div>")

    return (head + hand + hero + "<div class=grid2>"
            + panel("What Alex said", None, said, PROVES["said"])
            + panel("What we remember", len(by_key), mem, PROVES["mem"])
            + panel("What changed in the plan", None, chg, PROVES["plan"])
            + panel("Drafts waiting for approval / suppressed", npend_all,
                    "<p class=muted style='margin:0'><b>Nothing is sent without an Approve click.</b> "
                    "Approve records it in the mock outbox; nothing is delivered.</p>" + dr, PROVES["drafts"])
            + "</div>" + parts)
