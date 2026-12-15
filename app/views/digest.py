"""Monday digest page (owner: D, task T19).

Clayton's one page: the five counts (checked against GET /org/activation for the same date),
last week's movement, what needs a person this week, next actions by owner role, and the time
measures with the planning estimates labelled as unverified. "Download Markdown" gives the same
digest as a file. Claude's paragraph is optional (one small call, numbers checked); without it the
summary is written from the counts.

    /digest                       digest for the day before the scenario clock's date
    /digest?as_of=2026-12-13      a given date (end of that day)
    /digest?summary=1             add Claude's checked paragraph
    /digest?download=md           the Markdown file
"""
from __future__ import annotations

import html
import re

from app.digest.build import build, default_as_of, measures, plain_summary, summarize, to_markdown
from shared.mock import get

TITLE = "Monday digest"
ORDER = 40
E = html.escape

ROLE_NAMES = {"ops_lead": "Operations lead", "CEO": "CEO (Clayton)", "CRO": "CRO", "CTO": "CTO",
              "CMO": "CMO", "CFO": "CFO"}
KIND_TAG = {"crisis": "warn", "duplicate": "", "stall": "", "business": "ok", "language": "ok",
            "accessibility": "ok"}


def _counts_check(d):
    """Re-ask the API and compare: the page says so if the digest's counts ever drift from it."""
    api = get(f"/org/activation?as_of={d.as_of}")["counts"]
    if api == d.counts:
        return '<span class="tag ok">Counts match GET /org/activation for this date</span>'
    return f'<span class="tag warn">Counts differ from the API: {E(str(api))}</span>'


def render(query):
    as_of = query.get("as_of") or default_as_of()
    d = build(as_of, save=True)

    if query.get("download") == "md":
        para = summarize(d)[0] if query.get("summary") == "1" else plain_summary(d)
        return "text/markdown; charset=utf-8", to_markdown(d, para).encode()

    if query.get("summary") == "1":
        para, note = summarize(d)
        note = E(note)
    else:
        para = plain_summary(d)
        note = (f'Written from the counts. <a class="btn ghost" href="/digest?as_of={E(as_of)}&summary=1" '
                f'style="text-decoration:none;font-size:13px;padding:4px 12px">Ask Claude for a summary</a>')

    c = d.counts
    tiles = "".join(
        f'<div class=card style="flex:1;min-width:120px;margin:0;text-align:center">'
        f'<div style="font-size:32px;font-weight:800">{c.get(k, 0)}</div><div>{label}</div></div>'
        for k, label in (("active", "Active"), ("inactive", "Inactive"), ("never_activated", "Never activated"),
                         ("paused", "Paused"), ("withdrawn", "Withdrawn")))

    needs = []
    # Needs you = only what needs a leader (or is urgent); routine ops work lives in Next actions.
    mine = [n for n in d.needs_you if n.get("urgent") or n["owner_role"] != "ops_lead"]
    for i, n in enumerate(mine, 1):
        urgent = '<span class="tag warn">URGENT</span> ' if n.get("urgent") else ""
        role = f'<span class="tag {KIND_TAG.get(n["kind"], "")}">{E(ROLE_NAMES.get(n["owner_role"], n["owner_role"]))}</span>'
        style = ' style="background:var(--blush);border-radius:8px;padding:6px"' if n.get("urgent") else ""
        needs.append(f"<li{style}>{urgent}{role} {E(n['summary'])}</li>")

    by_role = {}
    for a in d.next_actions:
        by_role.setdefault(a["owner_role"], []).append(a["action"])

    def _say(x):  # plain, scannable: verb first, numbers bold, "1 people" -> "1 person"
        x = re.sub(r"\bthe 1 people\b", "the 1 person", x)
        x = re.sub(r"\b1 people\b", "1 person", x)
        x = E(x[:1].upper() + x[1:])
        return re.sub(r"(?<![-\w])(\d+)\b", r"<b>\1</b>", x)  # not the digits inside SU-0009

    blocks = []
    for r, acts in by_role.items():
        top, rest = acts[:3], acts[3:]
        more = (f"<details><summary>{len(rest)} more</summary><ul class=acts>"
                + "".join(f"<li>{_say(x)}</li>" for x in rest) + "</ul></details>") if rest else ""
        blocks.append(f"<div class=role><h4>{E(ROLE_NAMES.get(r, r))} <span class=muted>· {len(acts)} "
                      f"{'action' if len(acts) == 1 else 'actions'}</span></h4><ol class=acts>"
                      + "".join(f"<li>{_say(x)}</li>" for x in top) + f"</ol>{more}</div>")
    actions = "".join(blocks) or "<p>Nothing to do this week.</p>"

    m = measures(as_of)
    touches = (f"<tr><td>Times a lead stepped in by hand</td><td>{m['lead_touches']} across {m['lead_touch_people']} people</td>"
               "<td>onboarding status lead_touches (only in the Dec 13 snapshot)</td></tr>") if m['lead_touches'] is not None else ""
    leaders = sum(1 for n in d.needs_you if n["owner_role"] != "ops_lead")
    effort = f"""<table>
<tr><th>Measure</th><th>Value</th><th>Where it comes from</th></tr>
<tr><td>Time to first useful action (signup to first reply)</td><td>median {m['median_days_to_first_reply']:g} days</td>
    <td>onboarding status, {m['people_replied_to']} website signups replied to</td></tr>
<tr><td>Time to a first task today</td><td>median {m['median_days_to_first_task']:g} days</td>
    <td>activation, {m['people_with_a_first_task']} people with a first task</td></tr>
<tr><td>Still waiting for any reply</td><td>{m['waiting_for_a_reply']} people</td><td>onboarding status</td></tr>
{touches}
<tr><td>Minutes per signup by hand</td><td>{m['minutes_per_signup_by_hand']} min <span class="tag warn">estimate, unverified</span></td>
    <td>baseline.json planning guess, not measured</td></tr>
<tr><td>Leadership minutes per 10 signups</td><td>{m['leadership_minutes_per_10_signups']} min <span class="tag warn">estimate, unverified</span></td>
    <td>baseline.json planning guess, not measured</td></tr>
<tr><td>Items that need a leader this week</td><td>{leaders} of {len(d.needs_you)}</td>
    <td>this digest: everything else is the operations lead's routine work, drafted for approval</td></tr>
</table>
<p class=fiction>With the desk, each reply and first task is drafted when the signup arrives and waits for a
person to approve it. We'll measure the real minutes in the January pilot.</p>"""

    progress = "".join(f"<li>{E(p)}</li>" for p in d.progress)
    q_sum = "&summary=1" if query.get("summary") == "1" else ""
    return f"""
<div class=card>
  <form method=get action=/digest style="float:right;margin:0">
    <label>As of the end of <input type=date name=as_of value="{E(as_of)}"></label>
    <button class="btn ghost">Show</button>
  </form>
  <h2 style="margin-top:0">Monday digest, week ending {E(as_of)}</h2>
  <p style="font-size:17px">{E(para)}</p>
  <p class=fiction>{note}</p>
  <a class=btn style="text-decoration:none" href="/digest?as_of={E(as_of)}&download=md{q_sum}"
     download="qwell-digest-{E(as_of)}.md">Download Markdown</a>
</div>
<div style="display:flex;gap:12px;flex-wrap:wrap">{tiles}</div>
<p>{_counts_check(d)} <span class=fiction>In the pipeline: {sum(c.values())}. Active = a contribution
in the last 45 days.</span></p>
<div class=card><h3>Needs you this week</h3><p class=muted style='margin:0 0 6px'>Only what needs Clayton or another lead. Routine follow-ups are under Next actions.</p><ol class=needs>{''.join(needs) or '<li>Nothing needs a leader this week.</li>'}</ol></div>
<div class=card><h3>Next actions, by who does them</h3><p class=muted style='margin:0 0 8px'>Most urgent first. Top 3 per person; the rest are folded.</p>{actions}</div><style>.role{{margin:10px 0 14px}}.role h4{{margin:0 0 4px}}.acts{{margin:0;padding-left:22px}}.acts li{{margin:3px 0;line-height:1.45}}.muted{{color:var(--muted);font-weight:500}}.needs{{padding-left:24px;margin:6px 0 0}}.needs>li{{margin:0 0 14px;line-height:1.55;padding:8px 10px}}.needs>li:last-child{{margin-bottom:0}}</style>
<div class=card><h3>Last week</h3><ul>{progress}</ul></div>
<div class=card><h3>Time and effort</h3>{effort}</div>
"""
