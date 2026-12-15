# Submission: QWELL volunteer desk (Track 1)

Owner of this file: D (Stanley). Filled in as we go; every `TODO` is still open. Numbers below come
from the pack's synthetic data or from our own measured runs, and estimates are labelled as estimates.

## 1. Team and track

- Team name: TODO
- Team members: anshrg (integrator, demo driver), ochase10 (core agent: memory and matching),
  Joohyun-Lee (guardrails, consent, planted-case tests), Lim-Stanley (Monday digest, demo, submission),
  Colby / colby512 (minimum demo, approval queue, outbox, export)
- Track: Modern Organization Operations
- How far you got: the minimum demo (gift notice to a checked row, CSV and one thank-you; the repeat is
  flagged as a duplicate) and most of the full brief: Alex's replay on the scenario clock, a first task
  with a reason in the person's own words, memory of what changes, consent per purpose, an approval queue
  in front of the mock outbox, Clayton's Monday digest and a portable CSV export.
  Still in progress at 19:00 (TODO: final list at the 7:25 feature freeze): sending an approved reply in the
  person's language (T30) and the Export page's download buttons (T36; `python -m app.outbox.export` works).
- The QWELL user named in the brief: the General Operations Lead. Executive Director Clayton Gibson reads the digest.

**Summary.** Volunteer signups at QWELL can wait weeks for a reply, because the General Operations Lead
places every volunteer by hand. Our volunteer desk drafts a personal reply and a first task that fits what
each person told us, remembers what changes (Alex's time dropping from about 40 to 15 minutes a week, their
pause on fundraising emails) and waits for a person to approve every message. Executive Director Clayton
Gibson gets one Monday digest, with counts that match the data, showing exactly where a person needs to step in.

## 2. The demo judges see by 8:00

- Starting point: mock API restarted (scenario clock at `2026-11-02T09:00-06:00`), `python -m app.main --reset`,
  http://127.0.0.1:8800. Data: `data/org-ops/volunteer-journey/`, `data/story/`, contact preferences and the
  do-not-contact list, all through the mock API.
- The 2-minute recording follows the app's Judge's tour (Alex's story, Every signup, Approvals, Monday digest,
  Gift notice, Hand-offs). It replays Claude's answers from `cache/llm/`, saved from live Claude Haiku 5.5 calls
  with the same prompts, so each step is instant; live, Process all signups takes about a minute.
- Steps in the demo (script and timings in `team/DEMO.md`):
  1. **Routine case, no director needed.** Alex replay page, `start`: Alex's signup (AX-01) becomes facts
     (editing, about 40 minutes a week, email), an editing task that fits, with the reason in their own words,
     and a reply draft waiting for the ops lead. In the pack QWELL took eight days to reply.
  2. **Changed preference, remembered.** `availability_drop`: Alex's November 24 email (AX-08) cuts their time
     to about 15 minutes a week; the desk stores the quote and the next offer shrinks to fit.
  3. **Consent per purpose.** `appeals_paused`: after Alex's December 8 request (AX-14) the year-end appeal is
     suppressed, while a program update still waits for approval and is recorded as `recorded_not_sent`.
  4. **Research stays out.** `event_day`: Alex's mention of the GREATER survey (AX-15) produces no facts.
  5. **Clayton's update.** Home, Process all signups, then Monday digest (as of Sunday, December 13): the five
     counts checked live against `GET /org/activation`, last week's movement, "Needs you this week" (the
     approval queue, the SU-0009/SU-0038 duplicate with one reply drafted, SU-0022/SU-0043 placed but never
     followed up, SU-0045's missing workspace invite, Alex's agreement never sent, ten people waiting more
     than a week for any reply, unsigned agreements), next actions by owner role, Download Markdown.
  6. **Exceptions go to a person.** Hand-offs page, **Screen the inbox**: the crisis message (MSG024) on top with
     the crisis resources and no agent reply; SU-0044 to the CRO; SU-0031's access need; the inbox's scams and press.
  7. **Minimum demo.** Gifts: paste the Juniper Circle notice, approve, export ($250, one thank-you); paste
     again: "Already recorded", total still $250. Alex's December 1 gift (DEMO-AX-1201), which appears twice
     in the platform export, is flagged as a duplicate with one thank-you.
  8. **Guardrails.** `touch PAUSED` stops the agent (no Claude calls, nothing drafted, an "Agents paused" chip);
     `python shared/llm.py report` shows the cost per call.
- Planted cases handled: AX-08 (time drop, read from an email), AX-14 (pause appeals, keep program updates),
  AX-15 (no facts from the survey mention), SU-0009/SU-0038 (one person, one message), SU-0023 (paused until
  January: suppressed), SU-0024 (asked for no extra donation emails: the person's words beat `donors.csv`),
  SU-0022/SU-0043/SU-0045 and the unanswered September and October signups (digest stalls), the duplicate
  gift notice, SU-0044 (a business: handed to the CRO, no volunteer reply drafted), SU-0047 (wrote in Spanish:
  a note to the ops lead: approve the English draft, it goes out in Spanish, and so does the agreement; D17),
  SU-0031 (access need: handed to the ops lead before any offer), SU-0042 (remote only: offered a 20-minute task
  from home), the inbox's crisis message MSG024 (urgent hand-off with the resources; the agent never answers),
  its scams (handed to a person, never answered), DEMO-AX-1201 (Alex's gift listed twice in the platform
  export: one row, one thank-you), and large or unusual gifts (a hand-off to the CFO or CEO, not just a thank-you).
- Scorer output: Track 1 has no scorer. Instead the digest re-asks `GET /org/activation` for the same date and
  shows "Counts match" on the page, and `python -m unittest discover tests` passes: 50 tests at 19:00, offline and free
  (`tests/test_planted.py` has one test per planted case), plus `python -m app.gifts.check` (18/18).
- What is simulated: sending (the mock outbox records and never delivers), time (the mock's scenario clock),
  and every data feed (the pack's synthetic files served by the mock API).

## 3. How another volunteer runs it

- What they need: Python 3.13 (3.9 or newer works for the pack's tools), the `anthropic` package
  (`requirements.txt`; everything else is the standard library) and an Anthropic API key. No other accounts.
- Setup from a fresh clone:
  ```bash
  git clone https://github.com/anshrg/claudeimpactlabATX-astro && cd claudeimpactlabATX-astro
  uv venv --python 3.13 .venv && source .venv/bin/activate && uv pip install -r requirements.txt
  export ANTHROPIC_API_KEY=...          # or: ant auth login. Never commit it.
  python tools/check_data.py            # exit 0 = data intact
  python mock-api/server.py             # terminal 1: mock GREATER API on :8787
  python -m app.main --reset            # terminal 2: the desk on http://127.0.0.1:8800
  ```
- Where settings live: `QWELL_MODEL` (which Claude model; default `claude-opus-5-5`), `QWELL_LLM_CACHE`
  (`on`, `fallback` or `off`), `QWELL_PAUSE`; stall thresholds at the top of `app/digest/build.py`
  (no reply more than 7 days, agreement unsigned 12 days or more, and so on); message footers and merge rules in
  `app/outbox/queue.py`. A volunteer may change the model, the cache mode and the thresholds. Consent rules
  (`app/checks/consent.py`, decisions D09 and D11 in `team/DECISIONS.md`) change only with QWELL's agreement.
- How long setup takes: about 5 minutes on a new laptop, most of it installing `uv` and Python 3.13. In our
  18:55 dry run on a laptop that had them, the clone, install and data check took 3 seconds.
- Fictional test cases: `python -m unittest discover tests` ends with `OK`. In the app, the Alex replay page
  runs Alex's weeks one clock jump at a time, and the Monday digest shows "Counts match GET /org/activation".
- **How to pause it:** `touch PAUSED` at the repo root (or `QWELL_PAUSE=1`). Every Claude call refuses before
  anything leaves the machine. Nothing is ever sent by the agent: drafts wait in `state/drafts.json` until a
  person approves them, and approval only records them in the mock outbox. Resume with `rm PAUSED`; a draft
  that was approved can't be approved again, and the outbox warns about likely duplicates, so nothing goes
  twice. While paused, Process all signups and the Alex page refuse to run or approve ("Paused: nothing drafted
  or sent") and the header shows "Agents paused", so queued drafts simply wait.

## 4. What it costs after the free credits

Measured: tokens per call come from our own runs (the usage logged by `shared/llm.py` and kept with each
cached response), priced with the list prices in `shared/llm.py`. At 18:44 we ran the same 16 messages
(9 of Alex's, 7 planted signups), 3 task reasons and the digest summary on both models. Monthly figures
are **estimates** built on those measurements.

| Step | Claude call | Opus 5.5: tokens in / out, cost per call | Haiku 5.5: tokens in / out, cost per call |
|---|---|---|---|
| Read a signup or an email for facts | `b_extract` | 571 / 461, $0.0115 | 567 / 400, $0.00026 |
| One-sentence reason a task fits | `b_match_reason` | 255–266 / 234–437, $0.006–0.010 | 257 / 64, $0.00006 |
| Digest summary paragraph (optional) | `digest_summary` | 843 / 787, $0.019 | 757 / 1,165, $0.0007 |
| Gift notice fields the rules miss | `gift_parse` | not measured (the rules usually find every field) | not measured |

- Example monthly volume: 40 signups, 20 emails from volunteers, 4 Monday digests, 60 gift notices.
- Model or models used, and why: **Claude Haiku 5.5**. `app/main.py` sets `QWELL_MODEL=claude-haiku-5-5` unless
  the environment overrides it (decision D14).
  In the side-by-side test it found every planted fact Opus 5.5 found: Alex's 40 minutes and then 15 minutes a
  week (AX-01, AX-08, AX-19), the fundraising pause that keeps program updates (AX-14), nothing from the survey
  mention (AX-15), SU-0023's pause until January, SU-0024's "no extra donation emails", SU-0031's access need,
  SU-0042's remote-only, SU-0047's Spanish. All its task reasons passed the number-and-quote check, and its
  digest summary passed the number check. The differences were in how it worded interests, and it read
  SU-0001's "Small things online when I have time" as remote-only. It was also about twice as fast (2 seconds
  per message instead of 5). Rules, not the model, handle availability, fundraising pauses and the survey skip.
  A full demo run (Alex's replay plus all 69 signups, 88 live calls) cost $0.015 on Haiku 5.5 in our 18:55
  fresh-clone dry run.
- Tokens per run, measured: per signup (facts plus a task reason) about 820 input and 460 output tokens on
  Haiku 5.5, about 830 input and 700 to 900 output on Opus 5.5.
- AI cost per month (estimate): **about $0.02 on Haiku 5.5** (40 × $0.0003 + 20 × $0.00026 + 4 × $0.0007),
  under $0.05 even if every gift notice needed Claude. On Opus 5.5 it would be about $1.15 (under $1.90 with
  every gift notice). Repeat calls come from the cache and cost nothing.
- Hosting and software per month: $0. Standard-library Python on any laptop; no paid services.
- Volunteer minutes per month (estimate, unverified): about 1 to 2 minutes to read and approve each draft
  (about 60 drafts a month at this volume) and 10 minutes for Clayton's weekly digest. Measure it in the pilot.
- What still works if the AI budget is zero: everything except the free-text reading. Facts fall back to
  rules, task reasons to a template, and the digest summary to one written from the counts; counts,
  stalls, consent, duplicates, the approval queue, the gift ledger and the export don't use Claude at all.

## 5. Decisions that stay with a person

- Every outgoing message / the General Operations Lead / a draft with the reason it was written, the person's
  own words it relies on, and the consent check for that purpose; Approve, edit or reject.
- Someone who may be in crisis / a person on the team right away (the hand-off goes to the top of the digest)
  / an urgent hand-off with 988, The Trevor Project (1-866-488-7386, text START to 678-678), Trans Lifeline
  (877-565-8860) and 911; the agent drafts no reply and never counsels.
- A business partnership (SU-0044) / CRO / a hand-off saying it is a partnership request, not volunteering.
- An accessibility promise about a site (SU-0031) / ops lead / remote tasks that fit today, flagged for a person.
- A reply in another language (SU-0047) / the ops lead / an English draft to approve, which goes out in the
  person's language, and a note to send the agreement in it too (D17).
- A large or unusual gift / CFO or CEO / a `large_gift` hand-off beside the gift row, instead of only a thank-you.
- A question about someone's own data, a complaint about a partner, a likely scam, a reporter, anything the
  screen isn't sure about / the owner role on the hand-off (CEO, CRO, CTO, CFO, CMO, ops lead) / a one-line
  summary on the Hand-offs page and in the digest; the agent takes no action on it.
- Merging duplicate records (SU-0009/SU-0038) / ops lead / the matching fields and one combined draft.
- Who gets the volunteer agreement, a workspace invite or a check-in / ops lead and CTO / the digest's
  stall list with days waiting and the next action.

## 6. Owner and backup

- Proposed owner at QWELL: the General Operations Lead.
- Backup: the Executive Director (reads the digest every week, so sees at once if it stops).
- Who on our team can answer questions in January: GitHub handles anshrg, ochase10, Joohyun-Lee, Lim-Stanley, colby512.
- What the owner does each week: Monday morning, process new signups, approve or edit the drafts, hand the
  digest to Clayton (page or Markdown file), and glance at `python shared/llm.py report` for cost.

## 7. Portable export

- Format: CSV, five files, UTF-8 with a header row; lists are joined with "; ".
- What it contains: `people.csv`: ids, contact, language, what each person told us (current value of each fact
  plus its source id), contact permission per purpose as of the scenario clock, stage and next action;
  `offers.csv`: first tasks offered with the reason and the agreed follow-up date; `drafts.csv`: every drafted
  message and what happened to it; `handoffs.csv`: decisions waiting for a person, with the owner role;
  `gifts.csv`: the gift ledger with a total. Never exported: `member_ref`, survey answers, or the words of a
  crisis message. The Monday digest also downloads as Markdown.
- The command or button: `python -m app.outbox.export` (writes `state/exports/*.csv`), or the Export page's
  buttons (TODO: T36 fixes them); the Gifts page's Export CSV; Monday digest, Download Markdown.
- How to load it into another tool: open the CSVs in any spreadsheet, or use a CSV import in Mailchimp or Attio.
- Anything that lives only inside a paid or third-party service: nothing. Records live in `state/*.json` and
  the mock API.

## 8. The January measure

- Measure: the share of new website signups who complete a first task within seven days, with time to first
  useful action (signup to first reply) and how often a lead had to step in by hand alongside it.
- How it's collected without extra volunteer work: the Monday digest computes it from the onboarding and
  activation data every week (`measures()` in `app/digest/build.py`).
- Baseline, from the pack's data as of December 13: 5 of 77 people (6.5%) completed a first task within seven
  days (people who signed up at least a week before); median 4 days to a first reply and 11 days to a first task; 135 lead touches by hand across 82 people.
  Staff time is a planning estimate, unverified: 25 minutes per signup and 150 leadership minutes per 10 signups.
- What would count as success after four weeks (our proposal, for QWELL to adjust): every signup gets a reply
  drafted the same day and approved within 2 days, and at least a third of new signups finish a first task
  within seven days.

## 9. Data and privacy

- Pack files and endpoints used: `GET /org/signups` (and `/org/signups/{id}`), `/org/activation`,
  `/org/onboarding/status`, `/org/opportunities`, `POST /org/assignments`, `GET /story/alex`,
  `GET /contact-preferences`, `POST /outbox`, `/clock` (`/clock/advance`, `/clock/reset`); files:
  `data/fundraising/do_not_contact.csv` (consent) and `data/org-ops/volunteer-journey/baseline.json` (the
  planning estimates).
- Exactly which fields are sent to Claude: from a signup, only the free-text answers (how they'd like to help,
  skills, availability, interests) and a lead's note, never the name, email, phone or ZIP; from an email, its
  body; for a task reason, the person's quoted words and the task's title, minutes, place and skills; for a
  gift notice, the notice text, and only for fields the rules missed; for the digest summary, counts and kinds
  of items, no names. `shared/llm.py` refuses any payload containing `member_ref`, a survey marker or an
  answer-key path. Everything else stays on the machine.
- How contact preferences and opt-outs are honored for each purpose: before a draft is queued, `may_contact()`
  checks `GET /contact-preferences` as of the clock and the do-not-contact list for that one purpose; paused or
  opted out means suppressed with the reason shown to the approver. Pausing fundraising appeals (Alex, AX-14)
  leaves program updates alone. Consent is checked again at approval, and the mock outbox refuses (409) as a
  last line.
- How research or survey data is kept apart: the desk never reads survey data, and Alex's mention of the survey
  (AX-15) produces no facts, so nothing links Alex to a survey response.
- Answer keys: Track 1 has none and no scorer; no answer-key file was read or put in a prompt (a team hook
  blocks reading `answer-keys/`).
- What would need review before this touched real data: replacing the mock API with a real export of the
  signup form, QWELL's sign-off on the consent rules, where `state/` lives and how long it is kept, who can open
  the desk, and a review of the message templates by the ops lead.

## 10. Repo

- Repo URL: https://github.com/anshrg/claudeimpactlabATX-astro
- MIT License in the repo's root: yes (`LICENSE`).
- Commit or tag to judge: the `judged` tag (TODO 7:50: `git tag judged && git push --tags`).
- Screenshots or a short video: TODO (the 2-minute recording link, also in the submission form).
