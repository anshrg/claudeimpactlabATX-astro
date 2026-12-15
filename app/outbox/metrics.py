"""Time to first useful action and leadership minutes per 10 signups (T32, owner: E; brief item 6).

    from app.outbox.metrics import summary
    summary("2026-12-14T09:00:00-06:00")   # or a date "2026-12-14"; None = the mock clock, else Dec 13
    python -m app.outbox.metrics [as_of]   # prints the dict as JSON

Before (baseline) numbers come from the pack's snapshot of the manual process
(data/org-ops/volunteer-journey/onboarding_status.csv and baseline.json). After numbers come from
our own records: signup submitted_at (signups.csv) vs the first draft queued for that person in
state/drafts.json, and the time the mock outbox recorded it once a person approved it.
Leadership minutes count only hand-offs owned by a lead (CEO/CFO/CRO/CMO/CTO) in
state/handoffs.json, times a stated per-item assumption. Anything assumed is labelled an estimate.
No Claude calls; reads files only (the mock clock is used for the default as_of if it answers).
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import re
import statistics
import sys

from app import contract

DATA = contract.ROOT / "data" / "org-ops" / "volunteer-journey"
LEADERSHIP = ("CEO", "CFO", "CRO", "CMO", "CTO")
MINUTES_PER_LEADERSHIP_ITEM = 10   # estimate: read the prepared one-liner + source, decide, reply
MINUTES_PER_APPROVAL = 1           # estimate: ops lead reads a draft and clicks Approve
DEFAULT_AS_OF = "2026-12-13T23:59:59-06:00"
ALIASES = {"P-ALEX": "SU-ALEX"}    # the Alex replay keys Alex by person, the form by signup id


def _ts(s):
    """ISO time or date -> aware datetime (a bare date means the end of that day, Chicago)."""
    s = (s or "").strip()
    if not s:
        return None
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
        s += "T23:59:59-06:00"
    try:
        t = dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=dt.timezone(dt.timedelta(hours=-6)))


def _default_as_of():
    try:
        from shared import mock
        return mock.get("/clock")["now"]
    except Exception:
        return DEFAULT_AS_OF


def _rows(name):
    with open(DATA / name, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _median(xs):
    return round(statistics.median(xs), 1) if xs else None


def _baseline(as_of_date):
    """Manual process, from the pack: signup -> first reply (welcome_reply_on), website signups only."""
    days = []
    for r in _rows("onboarding_status.csv"):
        if not r["person_ref"].startswith("SU-") or not r["welcome_reply_on"] or r["signed_up"] > as_of_date:
            continue
        days.append((dt.date.fromisoformat(r["welcome_reply_on"]) - dt.date.fromisoformat(r["signed_up"])).days)
    est = json.loads((DATA / "baseline.json").read_text())["estimates_unverified"]
    return {"median_days": _median(days), "n": len(days),
            "leadership_minutes_per_10": est["leadership_minutes_per_10_signups"]["value"],
            "minutes_per_signup_by_hand": est["minutes_per_signup_by_hand"]["value"]}


def _recorded_at(d):
    m = re.search(r"recorded ([^\s,;]+)", d.note or "")
    return _ts(m.group(1)) if m and d.status in ("approved", "sent") else None


def summary(as_of: str | None = None) -> dict:
    as_of = as_of or _default_as_of()
    cut = _ts(as_of) or _ts(DEFAULT_AS_OF)
    signups = {s["signup_id"]: _ts(s["submitted_at"]) for s in _rows("signups.csv")}
    signups = {k: t for k, t in signups.items() if t <= cut}

    first_draft, first_sent = {}, {}
    for d in contract.load("drafts"):
        sid = next((r for r in (ALIASES.get(d.person_ref, d.person_ref), d.related_id) if r in signups), None)
        made = _ts(d.created_at)
        if not sid or not made or made > cut or d.status in ("rejected",):
            continue
        if sid not in first_draft or made < first_draft[sid]:
            first_draft[sid] = made
        sent = _recorded_at(d)
        if sent and sent <= cut and (sid not in first_sent or sent < first_sent[sid]):
            first_sent[sid] = sent

    handoffs = contract.load("handoffs")
    routed = {ALIASES.get(h.person_ref, h.person_ref) for h in handoffs} & set(signups)
    acted = set(first_draft) | routed
    hours = lambda m: [(m[s] - signups[s]).total_seconds() / 3600 for s in m]
    started = min(first_draft.values()) if first_draft else None
    # Signups that arrived after the desk was switched on (or within the day before): the fair
    # per-signup speed. The backlog's wait is mostly time before the system existed.
    fresh = {s: t for s, t in first_draft.items() if started and signups[s] >= started - dt.timedelta(days=1)}

    lead_items = [h for h in handoffs if h.owner_role in LEADERSHIP]
    approvals = sum(1 for d in contract.load("drafts") if d.status in ("approved", "sent"))
    n = len(acted)
    per10 = lambda x: round(x * 10 / n, 1) if n else None
    base = _baseline(cut.date().isoformat())
    base_hours = base["median_days"] * 24 if base["median_days"] is not None else None

    return {
        "as_of": as_of,
        "signups": len(signups),
        "with_first_action": n,
        "drafted": len(first_draft),
        "routed_to_a_person": len(routed),
        "approved_and_recorded": len(first_sent),
        "median_hours_to_first_action": _median(hours(first_draft)),
        "median_hours_to_first_action_new_signups": _median(hours(fresh)),
        "new_signups_since_start": len(fresh),
        "median_hours_to_approved_reply": _median(hours(first_sent)),
        "baseline_median_hours": base_hours,
        "baseline_signups_with_reply": base["n"],
        "leadership_items": len(lead_items),
        "leadership_items_by_role": {r: sum(h.owner_role == r for h in lead_items) for r in LEADERSHIP
                                     if any(h.owner_role == r for h in lead_items)},
        "leadership_minutes_per_10_signups": per10(len(lead_items) * MINUTES_PER_LEADERSHIP_ITEM),
        "baseline_leadership_minutes_per_10": base["leadership_minutes_per_10"],
        "ops_lead_approval_minutes_per_10_signups": per10(approvals * MINUTES_PER_APPROVAL),
        "baseline_ops_minutes_per_10_signups": base["minutes_per_signup_by_hand"] * 10,
        "assumptions": {"minutes_per_leadership_item": MINUTES_PER_LEADERSHIP_ITEM,
                        "minutes_per_approval": MINUTES_PER_APPROVAL},
        "method": ("Hours from each signup's submitted_at to the first draft queued for that person (and to the "
                   "outbox record once approved), vs the pack's manual baseline of signup to first reply in "
                   "onboarding_status.csv; leadership minutes = lead-owned hand-offs x "
                   f"{MINUTES_PER_LEADERSHIP_ITEM} min, per 10 signups handled."),
        "estimate_labels": [
            f"leadership_minutes_per_10_signups is an estimate: {MINUTES_PER_LEADERSHIP_ITEM} min per lead-owned "
            "hand-off is assumed, not timed",
            f"ops_lead_approval_minutes_per_10_signups is an estimate: {MINUTES_PER_APPROVAL} min per approval "
            "is assumed, not timed",
            "baseline_leadership_minutes_per_10 and baseline_ops_minutes_per_10_signups are QWELL's unverified "
            "planning estimates (baseline.json)",
            "baseline_median_hours is computed from dates only (days x 24), not times of day",
            "median_hours_to_first_action includes the backlog: signups that waited before the desk was switched "
            "on; median_hours_to_first_action_new_signups (signups from a day before the first draft on) is the per-signup speed",
        ],
    }


if __name__ == "__main__":
    print(json.dumps(summary(sys.argv[1] if len(sys.argv) > 1 else None), indent=1, default=str))
