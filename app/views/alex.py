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


def _replan_b(fn, p, log, new_facts):
    """T24: B's plan.replan decides; this page records the offer and drafts the message."""
    offers = [o for o in contract.load("offers") if o.person_ref == pipe.ALEX]
    current = next((o for o in offers if o.status in ("proposed", "offered")), None)
    r = fn(p, new_facts, tuple(log["done_opps"]), current)
    if r.get("retire"):
        contract.upsert("offers", r["retire"], "person_ref")
    cause, o, drafts = r.get("cause"), r.get("offer"), []
    mins = p.current("availability_minutes_per_week")
    if o:
        o.status = "proposed"
        contract.upsert("offers", o, "person_ref")
        intro = "Thank you for telling us your time has changed." if offers else "Thank you for signing up to help QWELL."
        drafts.append(pipe.queue_draft(pipe.make_draft(
            p, "volunteer_asks", f"A {o.minutes}-minute task, if you'd like it",
            f"Hi Alex,\n\n{intro} {o.reason}\n\nWould you like it? Reply yes and we'll send it over. "
            f"We'll check in on {o.follow_up_on}.",
            f"{cause['source_id'] if cause else 'plan'}: {r.get('before')} -> {r.get('after')}; offer {o.opp_id} "
            f"({o.minutes} min)", cause["source_id"] if cause else "")))
    elif cause and cause["key"] == "availability_minutes_per_week":
        drafts.append(pipe.queue_draft(pipe.make_draft(
            p, "direct_reply", "Thanks for letting us know",
            f"Hi Alex,\n\nThank you for telling us, and congratulations on the new job. We've updated your record: "
            f"we'll only send you short jobs that fit about {mins} minutes a week, and nothing bigger. No need to reply.",
            f"{cause['source_id']}: time now {mins} min/week; nothing open fits, so no new ask", cause["source_id"])))
    return drafts


def _replan(p, log, jump, ev_by_id, new_facts):
    """Re-offer if availability or skills changed, or a task was finished. Returns drafts created."""
    fn = pipe._real("app.core.plan", "replan")
    if fn:
        try:
            return _replan_b(fn, p, log, new_facts)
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
        contract.upsert("offers", current, "person_ref")
    o = pipe.offer_for(p, pipe.open_opps(), done=set(log["done_opps"]) | ({current.opp_id} if current else set()))
    cause = next((f for f in new_facts if f["key"] == "availability_minutes_per_week"), None) or \
        next((f for f in new_facts if f["key"] == "skills"), None)
    cite = f'You told us "{cause["quote"]}" ({cause["source_id"]}).' if cause else ""
    intro = ("Thank you for telling us your time has changed." if offers else
             "Thank you for signing up to help QWELL.")
    if o:
        o.status = "proposed"
        contract.upsert("offers", o, "person_ref")
        drafts.append(pipe.queue_draft(pipe.make_draft(
            p, "volunteer_asks", f"A {o.minutes}-minute task, if you'd like it",
            f"Hi Alex,\n\n{intro} {o.reason}\n\nWould you like it? Reply yes and "
            f"we'll send it over. We'll check in on {o.follow_up_on}.",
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


def post(form):
    a = form.get("action")
    _MSG["msg"] = ""
    try:
        if a == "jump":
            _MSG["msg"] = jump(form.get("to", ""))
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
.grid{display:grid;grid-template-columns:1fr 1fr;gap:14px}.grid .card{margin:0}
.big{font-size:21px;line-height:1.35;font-style:italic;border-left:5px solid #E44B7E;padding:4px 12px;margin:8px 0}
.new{background:#E44B7E;color:#fff}.old{opacity:.55}.mono{font-family:ui-monospace,monospace;font-size:13px}
.chg{font-size:18px;margin:6px 0}.chg s{opacity:.6}.chg b{color:#E44B7E}
.bar{display:flex;gap:8px;flex-wrap:wrap;align-items:center}.bar form{margin:0}
.btn[disabled]{opacity:.35;cursor:default} h3{margin:4px 0 8px}
.sup{background:#FABFC5}.pend{background:#FFF3C4}.appr{background:#D1C4EB}
pre.body{white-space:pre-wrap;font:inherit;background:#F5F1EC;border-radius:8px;padding:8px;margin:6px 0}
</style>"""


def _btn(action, label, cls="btn", disabled=False, **hidden):
    hid = "".join(f'<input type=hidden name="{k}" value="{E(str(v))}">' for k, v in hidden.items())
    return (f'<form method=post action=/alex><input type=hidden name=action value="{action}">{hid}'
            f'<button class="{cls}" {"disabled" if disabled else ""}>{E(label)}</button></form>')


def _snippet(body, quotes):
    """The sentence(s) of Alex's message that carry the facts, else the first lines."""
    for q in quotes:
        if q:
            return q
    lines = [l for l in body.splitlines() if l.strip() and not l.startswith(("Name:", "Email:", "Phone:", "ZIP:", "Pronouns:"))]
    return " ".join(lines[:3])[:280]


def render(query):
    try:
        clk = mock.get("/clock")
    except Exception as e:
        return f"<div class='card warn'><b>Mock API not running.</b> {E(str(e))}</div>"
    log = _log()
    now = clk["now"]
    times = {j["name"]: j["to"] for j in clk["suggested_jumps"]}
    jumps = "".join(_btn("jump", n.replace("_", " "), "btn", times[n] < now or
                         (times[n] == now and any(j["to"] == n for j in log["jumps"])), to=n) for n in JUMPS)
    msg = f"<p class='tag warn'>{E(_MSG['msg'])}</p>" if _MSG["msg"] else ""
    live = " ".join(f"<span class='tag {'ok' if ok else ''}' title='{'live' if ok else 'stand-in'}'>"
                    f"{who} {E(n)} {'live' if ok else 'stand-in'}</span>" for who, n, ok in pipe.parts())
    head = (f"{CSS}<div class=card><h2 style='margin:0 0 6px'>Alex Reyes (they/them): what they told us, and what "
            f"we did about it</h2><div class=bar><b>Scenario clock:</b> <span class=mono>{E(now)}</span> {jumps}"
            f"{_btn('reset', 'Reset', 'btn ghost')}</div>{msg}<div class=fiction style='margin-top:6px'>{live}</div></div>")
    if not log["jumps"]:
        return head + "<div class=card>Press <b>start</b> to read Alex's signup.</div>"

    latest = len(log["jumps"]) - 1
    tag = lambda i: "<span class='tag new'>new</span> " if i == latest else ""  # noqa: E731
    rows = list(enumerate(log["jumps"]))[::-1]  # newest first

    said = ""
    for i, j in rows:
        for s in j["said"][::-1]:
            qs = [f["quote"] for f in j["facts"] if f["source_id"] == s["id"]]
            nf = s["id"] in j["no_facts"]
            said += (f"<div class='{'' if i == latest else 'old'}'>{tag(i)}<span class=tag>{E(s['id'])}</span> "
                     f"<span class=mono>{E(s['at'][:10])} · {E(s['kind'])}</span>"
                     f"<div class=big>“{E(_snippet(s['body'], qs))}”</div>"
                     + (f"<div class='tag ok'>No facts recorded: "
                        f"{'survey participation stays out of the relationship record' if 'survey' in s['kind'] else 'nothing here changes the plan'}"
                        f"</div>" if nf else "") + "</div>")
        if not j["said"] and i == latest:
            said += f"<p>{tag(i)}Nothing new from Alex at {E(j['to'])}.</p>"
        if j["other"] and i == latest:
            said += "<p class=fiction>Also arrived: " + ", ".join(E(f"{o['id']} {o['kind']}") for o in j["other"]) + "</p>"

    p = pipe.person(pipe.ALEX)
    by_key = {}
    for f in p.facts:
        by_key.setdefault(_fd(f)["key"], []).append(_fd(f))
    new_ids = {(f["source_id"], f["key"]) for f in log["jumps"][latest]["facts"]}
    mem = ""
    for k, hist in sorted(by_key.items(), key=lambda kv: kv[1][-1]["at"], reverse=True):
        cur = hist[-1]
        val = ", ".join(cur["value"]) if isinstance(cur["value"], list) else cur["value"]
        old = "".join(f"<div class='old'>was <s>{E(str(h['value']))}</s> ({E(h['source_id'])})</div>" for h in hist[:-1][::-1])
        mem += (f"<div style='margin-bottom:10px'>{'<span class=\"tag new\">new</span> ' if (cur['source_id'], k) in new_ids else ''}"
                f"<b>{E(k.replace('_', ' '))}</b>: <span style='font-size:19px'>{E(str(val))}</span> "
                f"<span class=tag>{E(cur['source_id'])}</span><div class=quote>“{E(cur['quote'])}”</div>{old}</div>")
    mem = mem or "<p>Nothing yet.</p>"

    chg = ""
    for i, j in rows:
        for c in j.get("changes", []):
            b = c.get("because")
            chg += (f"<div class='chg {'' if i == latest else 'old'}'>{tag(i)}<b>{E(c['what'])}</b>: "
                    f"<s>{E(c['before'])}</s> → <b>{E(c['after'])}</b>"
                    + (f"<div class=quote style='font-size:15px'>because Alex said “{E(b['quote'])}” ({E(b['source_id'])})</div>"
                       if b else "") + "</div>")
    plan = "".join(f"<tr><td>{E(k)}</td><td>{E(v)}</td></tr>" for k, v in plan_now(log).items())
    chg = (chg or "<p>No change yet.</p>") + f"<h4 style='margin:12px 0 4px'>Plan now</h4><table>{plan}</table>"

    newest = set(log["jumps"][latest]["drafts"])
    order = [d for i, j in rows for d in j["drafts"]]
    drafts = {d.draft_id: d for d in contract.load("drafts")}
    extra = [d for d in drafts if drafts[d].person_ref == pipe.ALEX and d not in order]  # e.g. E's merged drafts
    order = sorted(extra, reverse=True) + order
    newest |= {d for d in extra if any(m in newest for m in drafts[d].note.replace(",", " ").split())} | \
        {d for d in extra if any(drafts[x].note.endswith(d) for x in newest if x in drafts)}
    dr = ""
    for did in order:
        d = drafts.get(did)
        if not d:
            continue
        cls = {"suppressed": "sup", "pending": "pend", "approved": "appr", "sent": "appr"}.get(d.status, "")
        acts = (f"<div class=bar>{_btn('approve', 'Approve → outbox', draft_id=did)}"
                f"{_btn('reject', 'Reject', 'btn ghost', draft_id=did)}</div>" if d.status == "pending" else "")
        dr += (f"<div class='card {'' if did in newest else 'old'}' style='margin:8px 0'>"
               f"{'<span class=\"tag new\">new</span> ' if did in newest else ''}<span class='tag {cls}'>{E(d.status)}</span> "
               f"<span class=tag>{E(d.purpose)}</span> <b>{E(d.subject)}</b>"
               f"<div class=fiction>why: {E(d.why)}</div>"
               + (f"<div><b>{'Suppressed' if d.status == 'suppressed' else 'Note'}:</b> {E(d.note)}</div>" if d.note else "")
               + (f"<div class=mono>outbox {E(d.outbox_id)} · recorded, not sent</div>" if d.outbox_id else "")
               + (f"<details><summary>message</summary><pre class=body>{E(d.body)}</pre></details>" if d.status != "suppressed" else "")
               + f"{acts}</div>")
    dr = dr or "<p>No drafts.</p>"
    hand = ""
    for i, j in rows:
        for h in j["handoffs"]:
            hand += f"<div class='card warn'>Hand-off to {E(h['owner_role'])}: {E(h['summary'])}</div>"

    return (head + hand + "<div class=grid>"
            f"<div class=card><h3>What Alex said</h3>{said}</div>"
            f"<div class=card><h3>What we remember</h3>{mem}</div>"
            f"<div class=card><h3>What changed in the plan</h3>{chg}</div>"
            f"<div class=card><h3>Drafts waiting for approval / suppressed</h3>"
            f"<p class=fiction>Nothing is sent without an Approve click.</p>{dr}</div></div>")
