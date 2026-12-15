"""Proof: the app audits itself live (T78, owner: E).

    python -m app.outbox.proof        # prints a table; exit code 1 on any FAIL

run_all() exercises every claim in the demo through the team's real code, on a private copy:
a temporary contract.STATE and a private mock API on a free port (tests._mockserver.MockServer).
QWELL_PAUSE=1 for the whole run, so no Claude call is made and it costs $0. The live state/ folder,
the live mock on :8787 and the environment are restored afterwards. Patterns follow
tests/test_planted.py. Nothing here reads answer-keys/.
"""
from __future__ import annotations

import csv
import io
import json
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

from app import contract
from app.contract import ROOT, Draft, Person

NOTICE = "Dec 10, 2026. Juniper Circle gave $250 for volunteer training. Gift reference DEMO-017."
ALEX = Person("P-ALEX", "Alex Reyes", "alex.reyes@example.net", "512-555-0142",
              ids={"signup": "SU-ALEX", "volunteer": "V-ALEX", "donor": "D-ALEX"})
ENV = {"QWELL_PAUSE": "1", "QWELL_MATCH_LLM": "0"}


def _jsonl(path):
    return {(m.get("message_id") or m.get("event_id")): m for m in map(json.loads, open(ROOT / path))}


def _fresh():
    shutil.rmtree(contract.STATE, ignore_errors=True)
    contract.STATE.mkdir(parents=True)


def _draft(ref, to, purpose, subject, related="", created_at=""):
    return Draft("", ref, to, "email", purpose, subject, "Hi! A short note from QWELL.", f"proof: {purpose}",
                 created_at, related)


# ------------------------------------------------------------------ the checks
# Each returns (ok: bool | None, evidence: str). None = skip.

def c_juniper(srv):
    srv.clock("event_day")
    from app.gifts import ledger, thanks
    ledger.add(ledger.parse_notice(NOTICE))
    row = ledger.approve(0)
    again = ledger.add(ledger.parse_notice(NOTICE))
    t1 = thanks.queue_thank_you(row, "juniper.circle@example.org")
    t2 = thanks.queue_thank_you(row, "juniper.circle@example.org")
    rows = list(csv.reader(io.StringIO(ledger.csv_text())))
    tot = next((x for x in rows if x and x[0] == "TOTAL"), None)
    dups = sum(1 for r in ledger.rows() if r.status == "duplicate")
    tys = [d for d in contract.load("drafts") if d.related_id == "DEMO-017"]
    ok = (again.status == "duplicate" and again.duplicate_of == "DEMO-017" and dups == 1
          and tot is not None and tot[3] == "250.00" and len(tys) == 1 and t1.draft_id == t2.draft_id)
    return ok, (f"pasted twice: {dups} duplicate (of {again.duplicate_of or '-'}), "
                f"CSV TOTAL {tot[3] if tot else 'missing'}, {len(tys)} thank-you draft")


def c_actblue(srv):
    from app.gifts import import_export
    res = import_export.import_platform_export()
    ax = [d for d in res["duplicates"] if d.startswith("DEMO-AX-1201")]
    res2 = import_export.import_platform_export()
    ok = len(ax) == 1 and len(res["duplicates"]) == 1 and res2["added"] == 0
    return ok, (f"{res['rows']} rows read; duplicates flagged: {', '.join(res['duplicates']) or 'none'}; "
                f"re-import added {res2['added']}")


def c_alex_pause(srv):
    now = srv.clock("appeals_paused")
    from app.core.memory import remember
    from app.outbox.queue import approve, queue_draft
    remember([], person_seed=ALEX)
    appeal = queue_draft(_draft("P-ALEX", ALEX.email, "fundraising_appeals", "Our year-end appeal"))
    upd = queue_draft(_draft("P-ALEX", ALEX.email, "program_updates", "What's new at QWELL", related="UPDATE-DEC"))
    sent = approve(upd.draft_id)
    ok = (appeal.status == "suppressed" and sent.status == "approved" and sent.outbox_id.startswith("OB-"))
    rec = [m for m in _outbox_records() if m.get("id") == sent.outbox_id]
    status = rec[0].get("status") if rec else "?"
    ok = ok and status == "recorded_not_sent"
    return ok, (f"clock {now[:10]}: appeal {appeal.status} ({appeal.note[:90]}); "
                f"program update {sent.status} {sent.outbox_id or '-'} {status}")


def _outbox_records():
    from shared import mock
    ob = mock.get("/outbox")
    if isinstance(ob, dict):
        return ob.get("recorded") or ob.get("messages") or ob.get("items") or []
    return ob


def c_su0023(srv):
    srv.clock("event_day")
    from app.checks.consent import may_contact
    from app.outbox.queue import queue_draft
    tamsin = Person("SU-0023", "Tamsin Vega", "tamsin.vega@example.com", ids={"signup": "SU-0023"})
    ok_ask, why = may_contact(tamsin, "volunteer_asks")
    ok_upd, _ = may_contact(tamsin, "program_updates")
    d = queue_draft(_draft("SU-0023", tamsin.email, "volunteer_asks", "A short task"))
    ok = (not ok_ask) and ok_upd and d.status == "suppressed"
    return ok, f"volunteer_asks draft {d.status} ({why[:90]}); program_updates still allowed: {ok_upd}"


def c_su0047(srv):
    srv.clock("event_day")
    from shared import mock
    from app.core.language import language_for
    from app.core.memory import remember
    from app.outbox.queue import approve, queue_draft
    s = mock.get("/org/signups/SU-0047")
    remember([contract.Fact("SU-0047", "language", "es", "SU-0047", "Hablo español e inglés.", s["submitted_at"])],
             person_seed=Person("SU-0047", "Marisol Quintero", s["email"], ids={"signup": "SU-0047"}))
    before = len(_outbox_records())
    d = queue_draft(_draft("SU-0047", s["email"], "program_updates", "Welcome to QWELL", related="WELCOME-47"))
    d = approve(d.draft_id)
    after = len(_outbox_records())
    ok = (language_for("SU-0047") == "es" and d.status == "pending" and "not sent in English" in d.note
          and after == before)
    return ok, (f"language es, Claude paused (translation needs Claude): draft {d.status}, "
                f"'not sent in English' in note: {'not sent in English' in d.note}; outbox +{after - before}")


def c_d20(srv):
    srv.clock("event_day")
    from app.outbox.queue import queue_draft
    ana = "ana.adams@example.org"
    u1 = queue_draft(_draft("SU-0024", ana, "program_updates", "December update", related="UPD-1"))
    u2 = queue_draft(_draft("SU-0024", ana, "program_updates", "Volunteer news", related="UPD-2"))
    ask = queue_draft(_draft("SU-0024", ana, "volunteer_asks", "A photo task", related="OPP-A"))
    r1 = queue_draft(_draft("SU-0024", ana, "direct_reply", "Re: your question", related="MSG-A"))
    r2 = queue_draft(_draft("SU-0024", ana, "direct_reply", "Re: your other question", related="MSG-B"))
    st = {d.draft_id: d.status for d in contract.load("drafts")}
    pending = sorted(d.purpose for d in contract.load("drafts") if d.status == "pending")
    ok = (st[u1.draft_id] == st[u2.draft_id] == "merged" and st[ask.draft_id] == "pending"
          and st[r1.draft_id] == st[r2.draft_id] == "pending"
          and pending == ["direct_reply", "direct_reply", "program_updates", "volunteer_asks"])
    return ok, (f"2 program_updates -> merged into 1; volunteer_asks {st[ask.draft_id]}; "
                f"2 direct_replies {st[r1.draft_id]}/{st[r2.draft_id]}; pending now: {', '.join(pending)}")


def c_crisis(srv):
    srv.clock("event_day")
    from app.checks.inbox import ordered, screen_inbox
    from app.checks.screen import screen
    m = _jsonl("data/org-ops/inbox.jsonl")["MSG024"]
    h = screen(m["body"], m["from_email"], "MSG024")
    s = screen_inbox()
    top = ordered()[0]
    drafts = [d for d in contract.load("drafts") if d.related_id == "MSG024"]
    ok = (h is not None and h.kind == "crisis" and h.urgent and "988" in h.summary
          and top.source_id == "MSG024" and not drafts)
    return ok, (f"MSG024 -> {h.kind if h else 'none'} hand-off to {h.owner_role if h else '-'}, urgent={h.urgent if h else '-'}, "
                f"988 in summary: {'988' in (h.summary if h else '')}; top of queue: {top.source_id}; "
                f"{s['crisis']} crisis of {s['messages']} messages; drafts: {len(drafts)}")


def c_ax08(srv):
    srv.clock("availability_drop")
    from app.core.extract import facts_from_message
    from app.core.memory import person, remember
    tl = _jsonl("data/story/alex_timeline.jsonl")
    facts = facts_from_message("P-ALEX", tl["AX-01"]) + facts_from_message("P-ALEX", tl["AX-08"])
    ax08 = [f.value for f in facts if f.key == "availability_minutes_per_week" and f.source_id == "AX-08"]
    if not ax08:
        return None, "skip: needs Claude; covered by tests/test_planted.py Alex.test_alex_time_drop_changes_the_plan_to_15_minutes"
    first = [f.value for f in facts if f.key == "availability_minutes_per_week" and f.source_id == "AX-01"]
    remember(facts, person_seed=ALEX)
    cur = person("P-ALEX").current("availability_minutes_per_week")
    return cur == 15, (f"AX-08 read by rules (no Claude): availability now {cur} min/week "
                       f"(was {first[-1] if first else '?'} after AX-01)")


def c_digest(srv):
    srv.clock("event_day")
    from shared import mock
    from app.digest.build import build
    d = build("2026-12-13")
    api = mock.get("/org/activation?as_of=2026-12-13")["counts"]
    return d.counts == api, "digest " + ", ".join(f"{k} {v}" for k, v in d.counts.items()) + \
        (" == API" if d.counts == api else f" != API {api}")


def c_paused(srv):
    from shared import llm, mock
    before = len(_outbox_records())
    try:
        llm.ask("proof: this must never reach Claude", tag="proof")
        return False, "ask() returned: a Claude call was allowed while paused"
    except llm.Paused as e:
        after = len(_outbox_records())
        return after == before, f"ask() raised Paused ({str(e)[:50]}...); outbox +{after - before}"


def c_privacy(srv):
    srv.clock("event_day")
    from app.checks.inbox import screen_inbox
    screen_inbox()
    from app.views import digest as vd, handoffs as vh
    out = {}
    for name, mod in (("digest", vd), ("handoffs", vh)):
        h = mod.render({"as_of": "2026-12-13"})
        h = h[1].decode() if isinstance(h, tuple) else h
        out[name] = [t for t in ("member_ref", "DEMO_PRIVATE_", "@") if t in h]
    bad = {k: v for k, v in out.items() if v}
    return not bad, ("no member_ref / DEMO_PRIVATE_ / '@' in the digest or hand-offs pages"
                     if not bad else f"found: {bad}")


def c_needs_you(srv):
    """T90: Needs you catches a Spanish reader and a check-in before its offer; bulk skips both."""
    srv.clock("event_day")
    from shared import mock
    from app.core.memory import remember
    from app.outbox.queue import approve_many, needs_attention, queue_draft
    s = mock.get("/org/signups/SU-0047")
    remember([contract.Fact("SU-0047", "language", "es", "SU-0047", "Hablo español e inglés.", s["submitted_at"])],
             person_seed=Person("SU-0047", "Marisol Quintero", s["email"], ids={"signup": "SU-0047"}))
    es = queue_draft(_draft("SU-0047", s["email"], "program_updates", "Welcome to QWELL", related="WELCOME-47"))
    k = mock.get("/org/signups/SU-0042")
    chk = Draft("", "SU-0042", k["email"], "email", "volunteer_asks", "Checking in on your first task",
                "Hi! A short check-in from QWELL.", "check-in on the first task", "2026-12-21T09:00:00-06:00", "CHK-42")
    chk = queue_draft(chk)
    offer = Draft("", "SU-0042", k["email"], "email", "volunteer_asks", "A first task for you",
                  "Hi! A first task from QWELL.", "offer remote task", "2026-12-14T09:00:00-06:00", "OFFER-42")
    offer = queue_draft(offer)
    c = mock.get("/org/signups/SU-0001")
    clean = queue_draft(_draft("SU-0001", c["email"], "program_updates", "December at QWELL", related="UPD-01"))
    drafts = contract.load("drafts")
    why = {d.draft_id: needs_attention(d, drafts) for d in (es, chk, clean)}
    r = approve_many([es.draft_id, chk.draft_id, clean.draft_id])
    held = set(r["skipped"] + r["back_for_review"])
    ok = (bool(why[es.draft_id]) and "Spanish" in why[es.draft_id] and why[chk.draft_id].startswith("Approve the offer first")
          and not why[clean.draft_id] and {es.draft_id, chk.draft_id} <= held and r["approved"] == [clean.draft_id])
    return ok, (f"SU-0047: '{why[es.draft_id]}'; check-in: '{why[chk.draft_id]}'; clean: "
                f"'{why[clean.draft_id] or 'ready'}'; bulk approved {r['approved']}, held {sorted(held)}")


CHECKS = [
    ("juniper", "Juniper DEMO-017 pasted twice: one gift, $250, one thank-you", c_juniper),
    ("actblue", "ActBlue import flags DEMO-AX-1201 duplicate exactly once", c_actblue),
    ("alex_pause", "Alex's Dec 8 pause stops appeals, not program updates", c_alex_pause),
    ("su0023", "SU-0023 paused volunteer asks: suppressed", c_su0023),
    ("su0047", "SU-0047 Spanish: never sent in English", c_su0047),
    ("needs_you", "Needs you catches what a person must see", c_needs_you),
    ("d20", "D20 merge rule: one message per person, purpose and day", c_d20),
    ("crisis", "Crisis message (MSG024) goes to a person, with 988", c_crisis),
    ("ax08", "Alex's AX-08: plan drops to 15 min/week", c_ax08),
    ("digest", "Digest counts equal GET /org/activation (Dec 13)", c_digest),
    ("paused", "PAUSED: no Claude call can happen", c_paused),
    ("privacy", "No private fields or email addresses on the pages", c_privacy),
]


def run_all():
    """Run every check on a private copy. Never raises; never touches live state or the live mock."""
    from shared import mock
    from tests._mockserver import MockServer
    old_state, old_base = contract.STATE, mock.BASE
    old_env = {k: os.environ.get(k) for k in ENV}
    tmp = Path(tempfile.mkdtemp(prefix="qwell-proof-"))
    results, srv = [], None
    try:
        os.environ.update(ENV)
        contract.STATE = tmp / "state"
        srv = MockServer().start()
        for cid, title, fn in CHECKS:
            t0 = time.time()
            try:
                _fresh()
                ok, ev = fn(srv)
                status = "skip" if ok is None else ("pass" if ok else "fail")
            except Exception as e:
                status, ev = "fail", f"{type(e).__name__}: {e}"
            results.append({"id": cid, "title": title, "status": status, "evidence": str(ev)[:300],
                            "seconds": round(time.time() - t0, 2)})
    except Exception as e:
        results.append({"id": "setup", "title": "Private mock + temp state", "status": "fail",
                        "evidence": f"{type(e).__name__}: {e}", "seconds": 0})
    finally:
        if srv is not None:
            try:
                srv.stop()
            except Exception:
                pass
        mock.BASE = old_base
        contract.STATE = old_state
        for k, v in old_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        shutil.rmtree(tmp, ignore_errors=True)
    return results


def main():
    t0 = time.time()
    res = run_all()
    w = max(len(r["title"]) for r in res)
    for r in res:
        print(f"{r['status'].upper():4}  {r['title']:<{w}}  {r['seconds']:5.2f}s  {r['evidence']}")
    n = sum(r["status"] == "pass" for r in res)
    print(f"\n{n} of {len(res)} checks pass, {sum(r['status'] == 'skip' for r in res)} skipped · "
          f"{time.time() - t0:.1f} s · $0")
    return 1 if any(r["status"] == "fail" for r in res) else 0


if __name__ == "__main__":
    sys.exit(main())
