"""C: screen QWELL's inbox into state/handoffs.json so the app and the digest show it  (T33)

    from app.checks.inbox import screen_inbox, ordered, set_status
    summary = screen_inbox()        # runs screen() on data/org-ops/inbox.jsonl, saves the hand-offs
    python -m app.checks.inbox      # the same from the command line

Each hand-off's person_ref and source_id are the message id (MSG024), never an email address.
Re-running is safe: a message already screened keeps its record and its status (taken / resolved).
Rules only for the inbox; screen() asks Claude only about softer distress words, and none of the
pack's inbox messages needs that.
"""
from __future__ import annotations

import json

from app import contract
from app.checks.screen import screen
from app.contract import ROOT

INBOX = ROOT / "data" / "org-ops" / "inbox.jsonl"
ROLE_ORDER = {"ops_lead": 0, "CEO": 1, "CRO": 2, "CTO": 3, "CFO": 4, "CMO": 5}
KIND_ORDER = {"crisis": 0, "privacy": 1, "scam": 1, "language": 2, "accessibility": 3, "business": 4, "large_gift": 5,
              "complaint": 6, "own_data": 7, "unsure": 8}


def messages():
    with open(INBOX) as fh:
        return {m["message_id"]: m for m in map(json.loads, fh)}


def screen_inbox():
    """Screen every inbox message; add new hand-offs to state. Returns counts for the page."""
    msgs = messages()
    have = contract.load("handoffs")
    known = {h.source_id for h in have}
    added, agent = [], []
    for mid, m in sorted(msgs.items(), key=lambda kv: kv[1]["received_at"]):
        if mid in known:
            continue
        h = screen(m["body"], mid, mid)
        if h:
            added.append(h)
        else:
            agent.append(mid)
    contract.save("handoffs", have + added)
    return {"messages": len(msgs), "added": len(added), "already": len(msgs) - len(added) - len(agent),
            "crisis": sum(h.kind == "crisis" for h in added), "agent": agent}


def ordered(items=None):
    """Urgent first, then open before taken before resolved, then by owner and kind."""
    items = contract.load("handoffs") if items is None else items
    status = {"open": 0, "taken": 1, "resolved": 2}
    return sorted(items, key=lambda h: (not h.urgent, status.get(h.status, 3), ROLE_ORDER.get(h.owner_role, 9),
                                        KIND_ORDER.get(h.kind, 9), h.source_id))


def set_status(source_id, kind, status):
    if status not in ("open", "taken", "resolved"):
        raise ValueError(status)
    items = contract.load("handoffs")
    for h in items:
        if h.source_id == source_id and h.kind == kind:
            h.status = status
    contract.save("handoffs", items)


if __name__ == "__main__":
    s = screen_inbox()
    print(f"{s['messages']} messages: {s['added']} new hand-offs ({s['crisis']} crisis), "
          f"{len(s['agent'])} stay with the agent: {', '.join(s['agent'])}")
