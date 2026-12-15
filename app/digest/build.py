"""Clayton's Monday digest (owner: D, task T18).

    build(as_of) -> Digest          counts straight from GET /org/activation?as_of= (never from Claude)
    to_markdown(d, summary="") -> str
    summarize(d) -> (text, note)    optional one-paragraph summary by Claude, numbers checked

    python -m app.digest.build                 # digest for the day before the mock's clock date
    python -m app.digest.build 2026-12-13      # a given date (end of that day)
    python -m app.digest.build 2026-12-13 --summary   # add Claude's paragraph (one small call)

Sources, all through the mock API (shared/mock.py), all "as of" the date:
  GET /org/activation        the five counts, first tasks and contributions
  GET /org/onboarding/status where each person is stuck and for how long (the quiet stalls)
  GET /org/signups           first names and the duplicate check (as of the clock)
  state/handoffs.json        open hand-offs from C's screen() (crisis, business, language ...)
Names and refs stay in the digest. Claude only ever sees counts and kinds, never names or words.
"""
from __future__ import annotations

import datetime as dt
import json
import re
import statistics
import sys
from collections import Counter, defaultdict
from dataclasses import asdict

from app import contract
from app.contract import Digest
from shared.mock import get

BASELINE = contract.ROOT / "data" / "org-ops" / "volunteer-journey" / "baseline.json"

# How long a wait is too long. The data says where people are stuck; these say when to raise it.
NO_REPLY_DAYS = 7          # signup with no reply at all (brief: "no reply > 7 days")
UNSIGNED_DAYS = 12         # agreement sent, not signed (brief: "unsigned agreements >= 12 days")
NO_TASK_DAYS = 14          # agreement signed, no first task offered (target is 7 days)
NOT_DONE_DAYS = 14         # first task offered, not done, nobody followed up
NO_CHECKIN_DAYS = 7        # first task done, nobody thanked them or checked in

# Who owns each onboarding step (data/org-ops/volunteer-journey/onboarding_steps.json).
STEP_OWNER = {"welcome_reply": "ops_lead", "agreement_signed": "ops_lead", "workspace_invite": "CTO",
              "first_task_offered": "ops_lead", "first_task_done": "ops_lead", "checkin": "ops_lead"}

CRISIS_RESOURCES = ("988 Suicide & Crisis Lifeline (call or text 988); The Trevor Project 1-866-488-7386 "
                    "or text START to 678-678; Trans Lifeline 877-565-8860; 911 in immediate danger")

# Leadership roles first, the ops lead's routine work last.
ROLE_ORDER = {"CEO": 0, "CRO": 1, "CTO": 2, "CMO": 3, "CFO": 4, "ops_lead": 5}

# How a group of inbox hand-offs is described: (one, several).
KIND_WORDS = {
    "business": ("business or partner request", "business or partner requests"),
    "complaint": ("complaint", "complaints"),
    "large_gift": ("larger gift", "larger gifts"),
    "own_data": ("request about their own data", "requests about their own data"),
    "scam": ("likely scam", "likely scams"),
    "unsure": ("other message", "other messages"),
    "language": ("message in another language", "messages in another language"),
    "accessibility": ("access need", "access needs"),
}

HANDOFF_ACTION = {
    "crisis": "a person replies now with the crisis resources; the agent never answers it",
    "business": "reply about a partnership; take them out of the volunteer count",
    "language": "approve the English draft; it goes out in their language, and so does the agreement (D17)",
    "accessibility": "offer a remote or confirmed step-free task this week",
    "own_data": "answer their request about their own data",
    "complaint": "read the complaint and reply personally",
    "scam": "check it; don't reply or click anything",
    "large_gift": "decide how to thank and steward the gift",
    "unsure": "read it and decide who should reply",
}


# ----------------------------------------------------------------------------- small helpers

def _date(s):
    return dt.date.fromisoformat(str(s)[:10]) if s else None


def _nice(d):
    return f"{d:%B} {d.day}"


def default_as_of():
    """End of yesterday on the scenario clock: on Monday morning the digest covers up to Sunday night."""
    now = _date(get("/clock")["now"])
    return (now - dt.timedelta(days=1)).isoformat()


def _signups(as_of):
    """Signups visible at the clock and submitted by the end of as_of, by id."""
    end = _date(as_of)
    return {r["signup_id"]: r for r in get("/org/signups") if _date(r["submitted_at"]) <= end}


def _label(ref, signups):
    r = signups.get(ref)
    return f"{r['first_name']} ({ref})" if r and r.get("first_name") else ref


def _labels(refs, signups, limit=None):
    shown = [_label(r, signups) for r in refs[:limit]]
    more = len(refs) - len(shown)
    return ", ".join(shown) + (f" and {more} more" if more > 0 else "")


def _item(kind, owner_role, summary, refs=(), urgent=False, source_id="", quote=""):
    """A needs-you line, shaped like a contract Handoff (person_ref may list several refs)."""
    return {"person_ref": ", ".join(refs), "kind": kind, "owner_role": owner_role, "summary": summary,
            "source_id": source_id, "quote": quote, "urgent": urgent, "status": "open"}


def duplicates(signups):
    """Pairs of signups that are the same person: same name, and same phone or same email ignoring case."""
    groups = defaultdict(list)
    for r in signups.values():
        groups[(r["first_name"].strip().lower(), r["last_name"].strip().lower())].append(r)
    out = []
    for rows in groups.values():
        rows.sort(key=lambda r: r["submitted_at"])
        for i, a in enumerate(rows):
            for b in rows[i + 1:]:
                same_phone = a.get("phone") and a.get("phone") == b.get("phone")
                same_email = a["email"].lower() == b["email"].lower()
                if same_phone or same_email:
                    why = []
                    if same_phone:
                        why.append("same phone")
                    if same_email:
                        why.append("same email" if a["email"] == b["email"] else "emails differ only in capital letters")
                    out.append((a, b, " and ".join(why)))
    return out


# ----------------------------------------------------------------------------- the digest

def build(as_of=None, handoffs=None, drafts=None, save=False):
    """The Monday digest for the end of `as_of` (YYYY-MM-DD).

    `handoffs` defaults to the open ones in state/, `drafts` to every draft in state/ (the approval
    queue as it stands now, so Clayton sees what is waiting for the ops lead).
    """
    as_of = as_of or default_as_of()
    day = _date(as_of)
    week_start = day - dt.timedelta(days=6)
    in_week = lambda s: s is not None and week_start <= _date(s) <= day  # noqa: E731

    act = get(f"/org/activation?as_of={as_of}")
    onb = get(f"/org/onboarding/status?as_of={as_of}")
    signups = _signups(as_of)
    if handoffs is None:
        handoffs = [asdict(h) for h in contract.load("handoffs") if h.status == "open"]
    handoffs = [h if isinstance(h, dict) else asdict(h) for h in handoffs]
    if drafts is None:
        drafts = contract.load("drafts")
    drafts = [x if isinstance(x, dict) else asdict(x) for x in drafts]
    pending = [x for x in drafts if x["status"] == "pending"]
    held = [x for x in drafts if x["status"] == "suppressed"]
    drafted_for = {x["person_ref"] for x in pending} | {x["related_id"] for x in pending if x["related_id"]}

    counts = dict(act["counts"])  # verbatim: must equal the API for the same date
    people = act["items"]

    # --- last week: movement between Monday and Sunday, all counted from the API rows
    new_su = [p["person_ref"] for p in people if p["person_ref"].startswith("SU-") and in_week(p["signed_up"])]
    new_other = [p["person_ref"] for p in people if not p["person_ref"].startswith("SU-") and in_week(p["signed_up"])]
    firsts = sorted((p for p in people if in_week(p["first_task_on"])), key=lambda p: p["first_task_on"])
    contributed = [p for p in people if in_week(p["last_contribution_on"])]
    replies_su = sum(1 for o in onb if o["person_ref"].startswith("SU-") and in_week(o["welcome_reply_on"]))
    replies_other = sum(1 for o in onb if not o["person_ref"].startswith("SU-") and in_week(o["welcome_reply_on"]))
    progress = [
        f"New website signups: {len(new_su)}" + (f", plus {len(new_other)} volunteers who joined another way" if new_other else ""),
        f"First replies to website signups: {replies_su}"
        + (f" (plus {replies_other} welcome{'s' if replies_other != 1 else ''} to volunteers who joined another way)" if replies_other else ""),
        f"Volunteer agreements signed: {sum(1 for o in onb if in_week(o['agreement_signed_on']))}",
        f"First tasks offered: {sum(1 for o in onb if in_week(o['first_task_offered_on']))}",
        f"First tasks completed: {len(firsts)}" + (f" ({_labels([p['person_ref'] for p in firsts], signups)})" if firsts else ""),
        f"People who contributed: {len(contributed)} (a checked-in shift or a remote task)",
    ]
    for o in onb:
        if o["stuck_at"] == "paused":
            progress.append(f"For your information, no action needed: {_label(o['person_ref'], signups)} paused at their "
                            f"request {o['stuck_for_days']} days ago. Nothing goes to them until they're ready.")

    # --- needs you: hand-offs first (crisis on top), then the quiet stalls the data shows
    needs, actions, urgent_actions = [], [], []
    stuck = {o["person_ref"]: o for o in onb}

    def who(h):
        """A signup or volunteer by first name and ref; a message by its id. Never an email address."""
        ref = h.get("person_ref", "")
        if ref and "@" not in ref:
            return _label(ref, signups)
        return f"Message {h['source_id']}" if h.get("source_id") else "A message"

    def a_person_we_know(h):
        ref = h.get("person_ref", "")
        return bool(ref) and "@" not in ref and (ref in signups or ref in stuck or bool(re.match(r"(SU|V|P)-?[A-Z0-9]", ref)))

    # Urgent hand-offs and hand-offs about people in the pipeline, one line each (crisis on top).
    one_by_one = [h for h in handoffs if h.get("urgent") or a_person_we_know(h)]
    for h in sorted(one_by_one, key=lambda h: (not h.get("urgent"), ROLE_ORDER.get(h.get("owner_role"), 9))):
        h, label = dict(h), who(h)
        ref = h.get("person_ref", "")
        o = stuck.get(ref)
        text = f"{label}: {h['summary'].rstrip('. ')}."
        if o and o["stuck_at"] and h.get("kind") != "crisis":
            text += f" Where they are: {o['stuck_note'][0].lower() + o['stuck_note'][1:]}."
        if h.get("kind") == "crisis" and "988" not in text:
            text += f" Resources: {CRISIS_RESOURCES}."
        h["summary"] = text
        if "@" in ref:  # keep contact details out of the digest
            h["person_ref"] = h.get("source_id", "")
        needs.append(h)
        (urgent_actions if h.get("urgent") else actions).append(
            {"owner_role": h.get("owner_role", "ops_lead"),
             "action": f"{label}: {HANDOFF_ACTION.get(h.get('kind'), 'read it and decide')}"})

    # Everything else (the shared inbox: press, partners, bills ...): one line per owner role, so the
    # digest stays short. Message ids only, so whoever owns it can find it.
    by_role = defaultdict(list)
    for h in handoffs:
        if not (h.get("urgent") or a_person_we_know(h)):
            by_role[h.get("owner_role", "ops_lead")].append(h)
    for role in sorted(by_role, key=lambda r: ROLE_ORDER.get(r, 9)):
        hs = by_role[role]
        kinds = Counter(h.get("kind", "unsure") for h in hs)
        what = ", ".join(f"{n} {KIND_WORDS.get(k, (k, k))[n != 1]}" for k, n in kinds.most_common())
        ids = [h.get("source_id") or "?" for h in hs]
        n = len(hs)
        shown = ", ".join(ids[:8]) + (f" and {len(ids) - 8} more" if len(ids) > 8 else "")
        needs.append(_item("inbox", role, f"{n} inbox message{'s' if n != 1 else ''} handed to a person here: {what} ({shown}).", ids))
        act = f"answer the {n} inbox message{'s' if n != 1 else ''} handed to you ({what})"
        if kinds.get("scam"):
            act += "; don't reply to or click anything in a likely scam"
        actions.append({"owner_role": role, "action": act})

    # The approval queue: what the desk already drafted, waiting for the ops lead.
    if pending or held:
        n = len(pending)
        text = (f"{n} message{'s' if n != 1 else ''} the desk drafted {'are' if n != 1 else 'is'} waiting for a person "
                "to approve (replies and first tasks, each with the reason it fits)")
        if held:
            text += (f"; {len(held)} more {'were' if len(held) != 1 else 'was'} held back by the person's contact "
                     "preferences (paused, opted out or do not contact)")
        needs.append(_item("approvals", "ops_lead", text + ". Nothing goes out until someone approves it.",
                           sorted({x["person_ref"] for x in pending})))
        if pending:
            actions.append({"owner_role": "ops_lead",
                            "action": f"approve or edit the {n} drafted message{'s' if n != 1 else ''} on the Approvals page"})

    for a, b, why in duplicates(signups):
        ra, rb = a["signup_id"], b["signup_id"]
        one_draft = ra in drafted_for or rb in drafted_for
        tail = ("The desk drafted one reply for both; approve it and merge the two records." if one_draft
                else "Merge them and reply once.")
        needs.append(_item("duplicate", "ops_lead",
                           f"{_label(ra, signups)} and {rb} look like the same person ({why}; signed up "
                           f"{_nice(_date(a['submitted_at']))} and {_nice(_date(b['submitted_at']))}). {tail}",
                           [ra, rb]))
        actions.append({"owner_role": "ops_lead",
                        "action": (f"merge the records for {ra} and {rb} (one reply is already drafted)" if one_draft
                                   else f"merge {ra} and {rb} before replying, so they get one message")})

    def group(step, min_days, extra=lambda o: True):
        rows = [o for o in onb if o["stuck_at"] == step and (o["stuck_for_days"] or 0) >= min_days and extra(o)]
        return sorted(rows, key=lambda o: -o["stuck_for_days"])

    # Individual stalls the director should see by name.
    placed = [o for o in group("first_task_done", NOT_DONE_DAYS)
              if signups.get(o["person_ref"], {}).get("status") == "placed"]
    if placed:
        refs = [o["person_ref"] for o in placed]
        needs.append(_item("stall", "ops_lead",
                           f"Placed on the roster but never started: {_labels(refs, signups)}. First task offered "
                           f"{' and '.join(str(o['stuck_for_days']) for o in placed)} days ago; nobody has followed up.", refs))
        actions.append({"owner_role": "ops_lead", "action": f"check in with {_labels(refs, signups)} about their first task"})
    for o in group("workspace_invite", 1):
        ref = o["person_ref"]
        needs.append(_item("stall", "CTO", f"{_label(ref, signups)}: {o['stuck_note']}. The automatic invite didn't go out.", [ref]))
        actions.append({"owner_role": "CTO", "action": f"send {ref}'s workspace invite and find out why the automatic one failed"})
    never_sent = group("agreement_signed", 1, lambda o: not o["agreement_sent_on"])
    if never_sent:
        refs = [o["person_ref"] for o in never_sent]
        needs.append(_item("stall", "ops_lead", f"Volunteer agreement never sent: {_labels(refs, signups)}.", refs))
        actions.append({"owner_role": "ops_lead", "action": f"send the volunteer agreement to {_labels(refs, signups)}"})

    # Groups: one line each, oldest first.
    groups = [
        ("welcome_reply", NO_REPLY_DAYS, lambda o: True,
         lambda rows: f"{len(rows)} people have waited more than {NO_REPLY_DAYS} days for any reply (the oldest "
                      f"{rows[0]['stuck_for_days']} days, since {_nice(_date(rows[0]['signed_up']))})",
         lambda rows: f"reply to the {len(rows)} people with no reply, oldest first"),
        ("agreement_signed", UNSIGNED_DAYS, lambda o: bool(o["agreement_sent_on"]),
         lambda rows: f"{len(rows)} volunteer agreements unsigned for {UNSIGNED_DAYS} days or more (the oldest {rows[0]['stuck_for_days']} days)",
         lambda rows: f"send one friendly reminder to the {len(rows)} people with an unsigned agreement"),
        ("first_task_offered", NO_TASK_DAYS, lambda o: True,
         lambda rows: f"{len(rows)} people signed the agreement but haven't been offered a first task in {NO_TASK_DAYS}+ days "
                      f"(the target is 7)",
         lambda rows: f"offer a first task to the {len(rows)} people waiting since they signed"),
        ("first_task_done", NOT_DONE_DAYS, lambda o: o not in placed,
         lambda rows: f"{len(rows)} more people were offered a first task {NOT_DONE_DAYS}+ days ago and haven't done it; no follow-up yet",
         lambda rows: f"follow up with the {len(rows)} people whose first task is still open"),
        ("checkin", NO_CHECKIN_DAYS, lambda o: True,
         lambda rows: f"{len(rows)} people finished a first task more than {NO_CHECKIN_DAYS} days ago and nobody has thanked them or checked in",
         lambda rows: f"thank the {len(rows)} people who finished a first task, and suggest a next step that fits"),
    ]
    for step, days, extra, say, do in groups:
        rows = group(step, days, extra)
        if rows:
            refs = [o["person_ref"] for o in rows]
            ready = sum(1 for r in refs if r in drafted_for)
            note = f" The desk has drafted a message for {ready} of them; it's waiting for approval." if ready else ""
            needs.append(_item("stall", STEP_OWNER[step], f"{say(rows)}: {_labels(refs, signups, limit=10)}.{note}", refs))
            actions.append({"owner_role": STEP_OWNER[step], "action": do(rows) + (f" ({ready} of them have a drafted message waiting)" if ready else "")})

    actions = urgent_actions + sorted(actions, key=lambda a: ROLE_ORDER.get(a["owner_role"], 9))  # urgent first

    d = Digest(as_of=as_of, counts=counts, progress=progress, needs_you=needs, next_actions=actions,
               minutes_saved_estimate=_measures_line(as_of, people, onb))
    if save:
        contract.upsert("digests", d, "as_of")
    return d


# ----------------------------------------------------------------------------- measures

def measures(as_of, people=None, onb=None):
    """Time to first useful action today (from the data) and the baseline's planning estimates."""
    people = people if people is not None else get(f"/org/activation?as_of={as_of}")["items"]
    onb = onb if onb is not None else get(f"/org/onboarding/status?as_of={as_of}")
    # baseline.json "Time to first useful action": signup to first reply, website signups that got one.
    reply_days = [(_date(o["welcome_reply_on"]) - _date(o["signed_up"])).days for o in onb
                  if o["welcome_reply_on"] and o["person_ref"].startswith("SU-")]
    touches = [o["lead_touches"] for o in onb if o.get("lead_touches") is not None]
    task_days = [p["days_to_first_task"] for p in people if p["days_to_first_task"] is not None]
    waiting = [o for o in onb if o["stuck_at"] == "welcome_reply"]
    base = json.loads(BASELINE.read_text())["estimates_unverified"]
    return {
        "median_days_to_first_reply": statistics.median(reply_days) if reply_days else None,
        "people_replied_to": len(reply_days),
        "median_days_to_first_task": statistics.median(task_days) if task_days else None,
        "people_with_a_first_task": len(task_days),
        "waiting_for_a_reply": len(waiting),
        "lead_touches": sum(touches) if touches else None,  # only in the Dec 13 snapshot
        "lead_touch_people": len(touches),
        "minutes_per_signup_by_hand": base["minutes_per_signup_by_hand"]["value"],
        "leadership_minutes_per_10_signups": base["leadership_minutes_per_10_signups"]["value"],
    }


def _num(x):
    return f"{x:g}" if isinstance(x, float) else str(x)


def _measures_line(as_of, people, onb):
    m = measures(as_of, people, onb)
    return (f"From the data as of {_nice(_date(as_of))}: a median of {_num(m['median_days_to_first_reply'])} days from signup "
            f"to a first reply ({m['people_replied_to']} website signups) and {_num(m['median_days_to_first_task'])} days to a first "
            f"task ({m['people_with_a_first_task']} people). Planning estimates, unverified (baseline.json): "
            f"{m['minutes_per_signup_by_hand']} minutes per signup by hand and {m['leadership_minutes_per_10_signups']} "
            f"leadership minutes per 10 signups. With the desk, each reply and first task is drafted when the signup "
            f"arrives and a person approves it; leadership only sees the hand-offs above.")


# ----------------------------------------------------------------------------- output

def plain_summary(d):
    c = d.counts
    leaders = sum(1 for n in d.needs_you if n["owner_role"] != "ops_lead")
    return (f"As of {_nice(_date(d.as_of))}, {c['active']} people are active, {c['inactive']} inactive and "
            f"{c['never_activated']} have not done a first task yet. {len(d.needs_you)} items need a person this week, "
            f"{leaders} of them for leadership rather than the operations lead.")


def summarize(d):
    """(paragraph, note). Claude writes it from counts and kinds only; any number not in the digest is rejected."""
    from shared.llm import Paused, ask, unverified_numbers
    # Only counts and kinds: the bracketed names in the progress lines are cut before anything leaves.
    facts = {"as_of": d.as_of, "counts": d.counts, "last_week": [re.sub(r"\s*\(.*$", "", p) for p in d.progress[:6]],
             "needs_a_person": [{"kind": n["kind"], "owner_role": n["owner_role"], "urgent": n["urgent"],
                                 "people": len([r for r in n["person_ref"].split(", ") if r])} for n in d.needs_you]}
    prompt = ("Write a summary of at most three short sentences (under 70 words) for QWELL's Executive Director to read on Monday morning. "
              "Say how many people are active and how many have not started, what moved last week, and what "
              "needs a person this week. Use only numbers that appear in the data. No names, no headings, "
              "no bullet points.\n\nData:\n" + json.dumps(facts, indent=1))
    system = "You write for QWELL, an Austin LGBTQIA+ nonprofit: warm, plain and direct. Never guess."
    try:
        text = ask(prompt, system=system, tag="digest_summary", max_tokens=2000)
    except Paused:
        return plain_summary(d), "Claude is paused (PAUSED file), so this summary was written from the counts."
    except Exception as e:  # network, credentials: the digest still works without Claude
        return plain_summary(d), f"Claude wasn't reachable ({type(e).__name__}), so this summary was written from the counts."
    if "[cut off at max_tokens]" in text:
        return plain_summary(d), "Claude's summary was cut off, so this one was written from the counts."
    week_start = _date(d.as_of) - dt.timedelta(days=6)
    bad = unverified_numbers(text, facts, d.as_of.replace("-", " "), week_start.isoformat().replace("-", " "))
    if bad:
        return plain_summary(d), ("Claude's summary used numbers that aren't in the digest "
                                  f"({', '.join(sorted(bad))}), so it was replaced with one written from the counts.")
    return text, "Written by Claude from the counts only; every number checked against the digest."


def to_markdown(d, summary=""):
    day = _date(d.as_of)
    start = day - dt.timedelta(days=6)
    c = d.counts
    out = [f"# Monday digest for the Executive Director, week ending {day:%A}, {_nice(day)}, {day.year}", ""]
    if summary:
        out += [summary, ""]
    out += [f"## People as of {day:%A}, {_nice(day)}", "",
            f"- In the volunteer pipeline: {sum(c.values())}"]
    out += [f"- {k.replace('_', ' ').capitalize()}: {c[k]}" for k in ("active", "inactive", "never_activated", "paused", "withdrawn") if k in c]
    out += ["", "Counts come from `GET /org/activation` for the same date (active = a contribution in the last 45 days).", "",
            f"## Last week, {start:%A} {_nice(start)} to {day:%A} {_nice(day)}", ""]
    out += [f"- {p}" for p in d.progress]
    out += ["", "## Needs you this week", ""]
    if not d.needs_you:
        out.append("Nothing needs a person this week.")
    for i, n in enumerate([n for n in d.needs_you if n.get("urgent") or n["owner_role"] != "ops_lead"], 1):
        flag = "**URGENT** " if n.get("urgent") else ""
        out.append(f"{i}. {flag}[{n['owner_role']}] {n['summary']}")
    out += ["", "## Next actions, by who does them", ""]
    names = {"ops_lead": "Operations lead", "CEO": "CEO (Clayton)"}
    by_role = {}
    for a in d.next_actions:
        by_role.setdefault(a["owner_role"], []).append(re.sub(r"\b1 people\b", "1 person", a["action"]))
    for role, acts in by_role.items():
        out += [f"**{names.get(role, role)}**"] + [f"{i}. {x[:1].upper() + x[1:]}" for i, x in enumerate(acts, 1)] + [""]
    if d.minutes_saved_estimate:
        out += ["", "## Time and effort", "", d.minutes_saved_estimate]
    out += ["", "_Built by the QWELL volunteer desk from the pack's synthetic data. Nothing was sent; "
            "every message waits for a person to approve it._", ""]
    return "\n".join(out)


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    digest = build(args[0] if args else None)
    para, note = summarize(digest) if "--summary" in sys.argv else ("", "")
    print(to_markdown(digest, para))
    if note:
        print(f"<!-- {note} -->")
