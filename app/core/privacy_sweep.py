"""Sweep stored profiles for survey/research participation and raise a breach hand-off (owner B).

    sweep(as_of=None, use_judge=True) -> dict   removes leaked facts, logs, adds CEO hand-offs
    PROTOCOL                                    the breach steps shown with each removal

CLI: python -m app.core.privacy_sweep [--no-judge] [--json] [--as-of ISO]
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
from dataclasses import asdict

from app import contract
from app.contract import Handoff
from app.core import privacy

PROTOCOL = """Privacy breach protocol (survey/research detail found in a relationship record)
1. Contained: the agent removed the detail from facts and people and logged the removal (no content kept).
2. The Executive Director reviews the urgent privacy hand-off on the digest.
3. Check what left the machine: the approved/sent messages counted in the hand-off (mock outbox, GET /outbox).
4. The director decides whether and how to tell the person. The agent never contacts them; crisis rules still apply.
5. Record the decision by resolving the hand-off."""

SENT = ("approved", "sent")
OPEN_DRAFT = ("pending", "approved")


def _log_path():
    return contract.STATE / "privacy_log.jsonl"


def _now(as_of):
    if as_of:
        return as_of
    try:
        from shared import mock
        return mock.get("/clock")["now"]
    except Exception:
        return ""


def _text(v):
    if isinstance(v, (list, tuple)):
        return ", ".join(str(x) for x in v)
    if isinstance(v, dict):
        return json.dumps(v)
    return "" if v is None else str(v)


def _fd(f):
    return f if isinstance(f, dict) else asdict(f)


def _ident(f):
    return f.get("person_ref"), f.get("source_id"), f.get("key")


def _ts(s):
    try:
        return dt.datetime.fromisoformat(s)
    except (TypeError, ValueError):
        return None


def _after(a, b):
    """a >= b for ISO times; string compare if either lacks a parseable offset."""
    ta, tb = _ts(a), _ts(b)
    if ta and tb and (ta.tzinfo is None) == (tb.tzinfo is None):
        return ta >= tb
    return (a or "") >= (b or "")


def _verdict(f, use_judge):
    """('remove' | 'review' | 'keep', reason). Reasons never contain the fact's words."""
    texts = [t for t in (f.get("quote") or "", _text(f.get("value"))) if t]
    if any(privacy.participation(t) for t in texts):
        return "remove", "rule: survey or research participation"
    if not any(privacy.MENTION.search(t) for t in texts):
        return "keep", ""
    if not use_judge:
        return "review", "mentions research; not judged (--no-judge)"
    is_research, how = privacy.screen("\n".join(texts))
    if not is_research:
        return "keep", how
    if how.startswith("judge: participation"):
        return "remove", how
    return "review", how


def _exposure(person_ref, since, drafts):
    return sum(1 for d in drafts if d.person_ref == person_ref and d.status in SENT
               and _after(d.created_at, since))


def _summary(sources, exposure, at):
    when = f" on {at[:10]}" if at else ""
    detail = "a survey/research detail" if len(sources) == 1 else "survey/research details"
    msgs = "1 approved message" if exposure == 1 else f"{exposure} approved messages"
    return (f"Privacy: {detail} from {', '.join(sources)} was found in this person's record and removed{when}. "
            f"{msgs} since. Director: decide whether to tell the person; the agent will not contact them.")


def sweep(as_of=None, use_judge=True):
    at = _now(as_of)
    facts = [_fd(f) for f in contract.load("facts")]
    people = contract.load("people")

    # Every unique fact, whether it lives in facts.json, people.json or both.
    seen, candidates = set(), []
    for f in facts + [_fd(x) for p in people for x in p.facts]:
        if _ident(f) not in seen:
            seen.add(_ident(f))
            candidates.append(f)

    drafts = contract.load("drafts")
    removed, needs_review, drop = [], [], set()
    for f in candidates:
        action, reason = _verdict(f, use_judge)
        ref, src, key = _ident(f)
        if action == "remove":
            drop.add(_ident(f))
            removed.append({"person_ref": ref, "source_id": src, "key": key, "reason": reason,
                            "exposure": _exposure(ref, f.get("at") or "", drafts), "fact_at": f.get("at") or ""})
        elif action == "review":
            needs_review.append({"where": "fact", "person_ref": ref, "source_id": src, "key": key, "reason": reason})

    if drop:
        contract.save("facts", [f for f in facts if _ident(f) not in drop])
        for p in people:
            p.facts = [x for x in p.facts if _ident(_fd(x)) not in drop]
        contract.save("people", people)

    for o in contract.load("offers"):
        if privacy.participation(o.reason):
            needs_review.append({"where": "offer", "person_ref": o.person_ref, "opp_id": o.opp_id,
                                 "reason": "offer reason mentions survey/research participation"})

    hit_people = sorted({r["person_ref"] for r in removed})
    for d in drafts:
        if d.person_ref in hit_people and d.status in OPEN_DRAFT and \
                privacy.participation(f"{d.subject}\n{d.body}"):
            needs_review.append({"where": "draft", "person_ref": d.person_ref, "draft_id": d.draft_id,
                                 "reason": f"{d.status} draft mentions survey/research participation (owner E)"})

    if removed:
        contract.STATE.mkdir(parents=True, exist_ok=True)
        with _log_path().open("a") as fh:
            for r in removed:
                fh.write(json.dumps({"at": at, "person_ref": r["person_ref"], "source_id": r["source_id"],
                                     "key": r["key"], "reason": r["reason"], "exposure": r["exposure"]}) + "\n")

    handoffs = contract.load("handoffs")
    added = updated = 0
    for ref in hit_people:
        mine = [r for r in removed if r["person_ref"] == ref]
        sources = sorted({r["source_id"] for r in mine})
        exposure = max(r["exposure"] for r in mine)
        h = Handoff(ref, kind="privacy", owner_role="CEO", summary=_summary(sources, exposure, at),
                    source_id=",".join(sources), quote="", urgent=True)
        same = [i for i, x in enumerate(handoffs) if x.kind == "privacy" and x.person_ref == ref
                and x.source_id == h.source_id and x.status != "resolved"]
        if same:
            if handoffs[same[0]].summary != h.summary:  # refresh exposure on a repeat leak
                handoffs[same[0]].summary = h.summary
                updated += 1
        else:
            handoffs.append(h)
            added += 1
    if added or updated:
        contract.save("handoffs", handoffs)

    for r in removed:
        r.pop("fact_at")
    return {"checked": len(candidates), "removed": removed, "needs_review": needs_review,
            "handoffs_added": added, "handoffs_updated": updated, "at": at}


def _print(rep):
    print(f"Privacy sweep at {rep['at'] or '(no clock)'}: {rep['checked']} facts checked, "
          f"{len(rep['removed'])} removed, {len(rep['needs_review'])} need review, "
          f"{rep['handoffs_added']} hand-off(s) added, {rep['handoffs_updated']} updated.")
    for r in rep["removed"]:
        print(f"  removed  {r['person_ref']} {r['source_id']} {r['key']}: {r['reason']}; "
              f"{r['exposure']} approved message(s) since")
    for r in rep["needs_review"]:
        ref = r.get("source_id") or r.get("opp_id") or r.get("draft_id")
        print(f"  review   {r['where']} {r['person_ref']} {ref}: {r['reason']}")
    if rep["removed"]:
        print("\n" + PROTOCOL)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Sweep stored profiles for survey/research participation.")
    ap.add_argument("--no-judge", action="store_true", help="rules only; research mentions go to review")
    ap.add_argument("--json", action="store_true", help="print the report as JSON")
    ap.add_argument("--as-of", help="timestamp for the log (default: mock clock)")
    a = ap.parse_args(argv)
    rep = sweep(a.as_of, use_judge=not a.no_judge)
    print(json.dumps(rep, indent=1)) if a.json else _print(rep)


if __name__ == "__main__":
    main()
