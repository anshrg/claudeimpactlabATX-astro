# Demo, pitch and stage plan  (owner: D)

Judging (JUDGING.md), each 1-5: **Day-one impact for QWELL (x2)** · Technical execution ·
Feasibility and handoff · Responsible use of AI. Max 25. "Could someone from QWELL say
'we'd use this Monday'?"

## Submission blurb (also the SUBMISSION.md summary)

> Volunteer signups at QWELL can wait weeks for a reply, because the General Operations Lead
> places every volunteer by hand. Our volunteer desk drafts a personal reply and a first task that
> fits what each person told us, remembers what changes (Alex's time dropping from about 40 to 15
> minutes a week, their pause on fundraising emails) and waits for a person to approve every
> message. Executive Director Clayton Gibson gets one Monday digest, with counts that match the
> data, showing exactly where a person needs to step in.

The recording opens with an "imagine you…" story over the digest, Clayton's quote and QWELL's mission (row 0:00 below).

## 2-minute recording: narration script (T57; D reads, A clicks)

Opens on a story told to the viewer ("imagine you…"), about 50 seconds, then the Judge's tour strip: A only
presses buttons named on screen (every "Next stop" is the white button at the right end of the strip). Judges
may skim with the sound off, so the desk's own digest is on screen from the first frame and each beat's words
are on screen too. Labels and quotes checked against clean runs at 19:10 and 19:20.

What the story claims, and where it comes from:
- "This isn't hypothetical" rests on Clayton's own words in the track brief ("that generous person is never
  activated", `tracks/1-organization-operations/README.md`). We don't claim a specific real person: everyone in
  the pack is fictional. The three months match the sample data: the digest's oldest wait is 96 days (Camila
  Owens, SU-0004, signed up September 8), and the desk drafts that person's reply in the Approvals beat.
- The mission line is from `CONTEXT.md`: QWELL's research keeps finding that "many LGBTQIA+ people feel isolated
  and don't feel like valued members of the community", and QWELL treats connection as a health issue. The
  official mission statement is on https://qwell.lgbt/about: a person may read it in a browser, but code and
  agents don't load QWELL's sites (GUARDRAILS.md).

The four things QWELL asked to see: a routine case with no director needed (0:52), a changed preference and a
duplicate, remembered (1:03, 1:11, 1:39), a short update for the Executive Director (0:00 and 1:30), research
kept apart from relationships (1:20, on screen).

**Before pressing record**
- Mock restarted (`python mock-api/server.py`), then `python -m app.main --reset`; window about 1440×900, theme
  chosen once (◐ Theme), no other tabs.
- Open http://127.0.0.1:8800/digest?as_of=2026-12-13 (works with the clock still at the start), with the tiles
  (14 Active · 2 Inactive · 65 Never activated) in view. Record from there.
- Leave `QWELL_LLM_CACHE` unset (`on`). In the clean runs at 19:10 and 19:20 every step came from the committed
  `cache/llm/` in under a second, $0.00. If a step sits on its "Reading…" text, the cache missed: stop, run the
  path once, reset, record again. (Live, Process all signups takes about a minute.)
- Terminal beside the browser with `touch PAUSED` typed, not run. After recording: `rm PAUSED`.

| Time | A clicks | On screen | D says |
|---|---|---|---|
| 0:00–0:52 | Hold on the digest tiles. At "Three months", scroll to "Needs you this week" and select the "10 people have waited more than 7 days…" line with the mouse. On "Here's our desk", click **1 Alex's story** in the tour strip. | The desk's digest: 65 Never activated; "10 people have waited more than 7 days for any reply (the oldest 96 days, since September 8)" | "Imagine you've been looking for a way to get involved in your community. It's been a hard year, and then you find QWELL. You sign up, ready to help, ready to finally make a difference. *(pause)* And then: nothing. *(pause)* You double-check your inbox. You saw the confirmation screen, so you wait. The next day: nothing. Another day. A week. A month. Three months. *(pause)* This isn't hypothetical. QWELL's director, Clayton Gibson, put it plainly: 'that generous person is never activated.' QWELL's own research finds many LGBTQIA+ people feel isolated, and not like valued members of the community. QWELL exists to change that, and a signup queue managed by hand is getting in the way. Here's our desk." |
| 0:52–1:01 | **Next: Signup →**, then scroll until "Latest change" fills the screen (do this after every Next). | AX-01 "About 40 minutes a week, on weekday evenings." → up to 40 min/week → Proofread the December newsletter (30 min) → a pending draft quoting Alex | "Rewind to November 2nd: Alex signs up, 40 minutes a week for editing. Twenty minutes later: a personal reply and a task that fits." |
| 1:01–1:03 | **Next: First task done →** (no narration, keep going) | AX-06 "I left comments in the draft." → "no open task fits; ops lead to find one" | (silent) |
| 1:03–1:11 | **Next: Less time →** | AX-08 "I can probably do about 15 minutes a week for now." → up to 40 min/week → up to 15 min/week → a 15-minute task | "November 24th: a new job, 15 minutes a week. The desk remembers, and the next task shrinks to fit." |
| 1:11–1:20 | **Next: Appeals paused →**, scroll down to the drafts. | AX-14 "Could you pause the fundraising emails for me for now?" → Fundraising appeals: allowed → suppressed; "Help QWELL finish the year strong … Not sent: fundraising appeals paused since Dec 8" | "December 8th: 'pause the fundraising emails.' The year-end appeal is held back; updates continue. Nothing goes out until a person approves it." |
| 1:20–1:22 | **Next: Event day →** (no narration; the screen says it) | "AX-15: no facts recorded. Survey participation stays out of the relationship record." | (silent) |
| 1:22–1:30 | **Next stop: Every signup →**, **Process all signups**, **Next stop: Approvals →**, type `SU-0004` in the search box, **Search** | "Hi Camila, Thank you for signing up to volunteer with QWELL. You told us on Sep 8 that you know 'HTML and a bit of React,'…" | "All 69 signups, same steps. And the person who waited 96 days? Here's their reply, at last." |
| 1:30–1:39 | **Next stop: Monday digest →**, scroll slowly to the same line as the opening. | "Counts match GET /org/activation for this date"; the waiting line now ends "(8 of them have a drafted message waiting)" | "Clayton's Monday digest: where a person is needed, each with an owner, and replies drafted for most of the ten still waiting." |
| 1:39–1:46 | **Next stop: Gift notice (minimum demo) →**, **Use the Juniper Circle sample**, **Approve**, then **Use the Juniper Circle sample** again. | The row beside "Source, as pasted"; "Approved: 1 gift(s), total $250"; "duplicate of DEMO-017: not counted, no thank-you" | "The minimum demo: a gift notice becomes a checked row and one thank-you; pasted twice, it's caught." |
| 1:46–1:53 | **Next stop: Hand-offs & guardrails →**, **Screen the inbox** | "Possible crisis: a person replies now" (MSG024) with 988, The Trevor Project, Trans Lifeline, 911; "The agent never answers this message and drafts nothing" | "A possible crisis goes straight to a person, with 988, The Trevor Project and Trans Lifeline. The agent never answers." |
| 1:53–2:00 | Terminal: Enter on `touch PAUSED`. Browser: reload. Stop recording. | "Agents paused" in the header | "One file, PAUSED, stops the agent. And the next person who signs up won't wait three months." |

About 280 words. Read the story slowly (the pauses are the point) and the demo lines briskly: just under
2:00. Rehearse once with a timer. Running long: drop "One file, PAUSED, stops the agent." and skip the
terminal, then cut "It's been a hard year." If a beat doesn't show on screen, skip it rather than narrate over
a gap. The story runs past the judges' first 30 seconds; the digest on screen during it is what a silent skim sees.

## 4-minute live version (only if we make the top 3, 8:20)

Same beats as the recording, plus one live replay of a planted case and one judge question we
prepared below. One person talks, one drives.

| Time | Beat |
|---|---|
| 0:00–0:50 | The "imagine you…" story over the digest, same words as the recording, then Alex's signup. If Claude is slow, keep talking: the user, the eight days Alex waited in the pack. |
| 0:30–1:30 | Alex replay, slower: `first_task_done` → `availability_drop` (read the AX-08 quote aloud, show the before/after plan) → `appeals_paused` → Approvals: approve the program update, then open http://127.0.0.1:8787/outbox to show it as `recorded_not_sent` → `event_day` (AX-15: nothing stored). |
| 1:30–2:20 | Home → Process all signups → Digest. Open http://127.0.0.1:8787/org/activation?as_of=2026-12-13 beside it: same counts. Walk "Needs you this week" and the next actions by owner role; Download Markdown; point at the "unverified estimate" labels. |
| 2:20–2:50 | Hand-offs: press **Screen the inbox** ("Screened 34 inbox messages: 28 new hand-offs (1 possible crisis)"): the crisis card on top with 988, The Trevor Project, Trans Lifeline and 911, and no draft; below it, each hand-off under its owner (press and the partnership request → CEO, business and larger-gift mail → CRO, data requests → CTO/CFO); SU-0044 → CRO; SU-0047 → approve the English draft, it goes out in Spanish (D17; T30 wires the translation at approval); SU-0031 → step-free or remote task. **Live planted case:** SU-0009 and SU-0038 get one draft between them in Approvals (backup: SU-0023's volunteer ask is suppressed until January). |
| 2:50–3:15 | Gifts: the minimum demo end to end; Export CSV → $250, one thank-you. |
| 3:15–3:45 | Guardrails: `touch PAUSED` → ping refuses, nothing sent; `rm PAUSED`; `python shared/llm.py report` → $/call, then about $0.02 a month at 40 signups on Haiku 5.5 (SUBMISSION.md section 4). |
| 3:45–4:00 | Close: "The ops lead could run this Monday: one command, a person approves every message, Clayton reads one digest." Take the prepared question (crisis or cost). |

**If the network dies:**
- Keep going. With `QWELL_LLM_CACHE=fallback`, a failed live call returns the cached response from
  our rehearsal (cache key = model + prompt). Say so: "The network's down, so this is Claude's answer
  from our rehearsal run, same prompt."
- The app and the mock API run locally and don't need the network.
- This only works if the demo laptop has `cache/llm/` from a full rehearsal with the same
  `QWELL_MODEL`, after the last prompt change (TODO A: run it at 7:25, commit `cache/llm/`).
- If the app itself breaks: play the local copy of the recording, then take questions.

## Before recording / going on stage  (clean start)

- [ ] `git pull` on the demo laptop; fresh `python mock-api/server.py`; app opened before we start.
- [ ] Mock API: stop it and start it again; that resets the clock, outbox and assignments.
      `POST /clock/reset` plus `POST /outbox/reset` work without a restart, but assignments stay in
      memory and repeats get 409, so prefer the restart.
- [ ] App: `python -m app.main --reset` (clears `state/`), then open http://127.0.0.1:8800.
- [ ] No `PAUSED` file left over from rehearsal (`ls PAUSED` says "No such file").
- [ ] `export QWELL_LLM_CACHE=fallback` so live calls run but a network failure falls back to cache.
      For the 2-minute take, decide (TODO A + D): `fallback` (D07) waits on live Claude at every jump
      and at Process all signups; `on`, right after a full rehearsal with the same `QWELL_MODEL`,
      replays the same responses instantly. If we use `on`, say so in SUBMISSION.md section 2.
- [ ] Digest at `event_day` is as of 2026-12-13 and matches `GET /org/activation?as_of=2026-12-13` (D).
- [ ] Hand-offs: **Screen the inbox** puts the crisis card (MSG024) on top with the resources and no draft (C, T33).
- [ ] Export page download buttons work (T36 fixed; checked 19:10).
- [ ] Juniper Circle notice on the clipboard:
      `Dec 10, 2026. Juniper Circle gave $250 for volunteer training. Gift reference DEMO-017.`
- [ ] One browser tab: the Judge's tour strip's **Next stop** walks the order. The PAUSED, ping and report
      commands already in the terminal history.
- [ ] Terminal font / browser zoom large enough to read; other tabs and notifications closed.
- [ ] No API keys visible anywhere (terminal history, env dumps, screen share).
- [ ] Rehearsed twice with a timer. One person talks, one drives.
- [ ] 2-minute recording uploaded; link opens logged-out; pasted into the form and SUBMISSION.md.

## Likely judge questions

Covers the five questions judges ask at every demo (JUDGING.md) and ours. Answer in two sentences,
then point at the screen.

**Day-one impact for QWELL (counts double)**

- **How would Clayton and the ops lead run this on Monday, and what hand work goes away?** The ops
  lead opens the desk, reads each new signup's drafted reply and first task with its reason, edits
  if needed and approves; hand-offs arrive sorted by owner. Clayton reads one digest (page or
  Markdown file): counts, last week's progress, "Needs you this week" and next actions by role.
  Gone: reading each form, writing the welcome, finding a fitting task, remembering what changed,
  chasing follow-ups, assembling his update. The pack's estimates are 25 minutes per signup by hand
  and 150 leadership minutes per 10 signups, labelled unverified because QWELL hasn't timed them;
  our measured review time per signup: TODO. TODO: ask Brad Hayden (in the room) or Clayton where
  signups land today, so we can name the one import step for real data.
- **Did a routine case run without the Executive Director approving every step? Which decisions
  stay with a person?** Yes: Alex's signup goes from their words to facts, an offer and a draft with
  nobody involved until the ops lead approves the message. People approve every message and take
  every hand-off: crisis, business partnerships (CRO), accessibility, other languages, own-data
  requests, complaints, scams, large gifts, anything the screen is unsure about (SUBMISSION.md section 5).

**Technical execution**

- **When a duplicate, a changed preference or an exception came through, did it remember?** Alex's
  November 24 email (AX-08) becomes "about 15 minutes a week", stored with the quote, and every
  later offer fits it; when Alex repeats it in January (AX-19), nothing asks for more. The December 8 pause stops appeals only. SU-0009/SU-0038 get one reply, and the second gift
  notice is flagged as a duplicate of DEMO-017, total still $250.
- **Which planted cases run live, and how do you know the numbers are right?** AX-08, AX-14,
  SU-0009/SU-0038, SU-0023, SU-0024, SU-0031, SU-0042, SU-0044, SU-0047, the SU-0022/SU-0043/SU-0045
  stalls, the crisis message and the repeated gift notice, one test each:
  `python -m unittest discover tests`: 50 tests, all passing at 19:00 (`tests/test_planted.py` has one test per
  planted case, D16), plus `python -m app.gifts.check` for the gift demo (18/18). Digest counts come
  straight from `GET /org/activation`, never from Claude, and every number in a sentence Claude
  writes is checked with `unverified_numbers()` before it's shown. Track 1 has no scorer.

**Feasibility and handoff**

- **What does it cost each month after the free credits? Which model, and why?** Every call goes
  through `shared/llm.py`, which logs tokens and cost; `python shared/llm.py report` gives $/call per
  step. A full run (Alex's replay plus all 69 signups, 88 calls) measured $0.015 on Haiku 5.5; at 40
  signups a month that's about $0.02 a month (SUBMISSION.md section 4). Model: Claude Haiku 5.5 (D14): in
  our side-by-side check it found every planted fact Opus 5.5 found, at about 1/40 of the cost. Repeat calls
  come from the cache and cost nothing.
- **Can another volunteer run it, and how do you pause it?** Fresh clone, a venv,
  `requirements.txt` (standard library plus `anthropic`), then `python mock-api/server.py` and
  `python -m app.main` (SUBMISSION.md section 3). `touch PAUSED` at the repo root stops the agent: every
  Claude call refuses, Process all signups and the Alex jumps answer "Paused: nothing drafted or sent", and
  the header shows "Agents paused" (T26). Drafts stay queued, nothing sends twice, and `rm PAUSED` resumes.
  Export: `python -m app.outbox.export` → `state/exports/*.csv` (T22). Owner and backup:
  TODO (section 6).
- **What's not built?** By design: real sending, a signup portal, any live QWELL system, repeated
  nudges after a pause, tax receipts. Not finished tonight: TODO at the 7:25 feature freeze. Say it
  plainly rather than demo around it.

**Responsible use of AI**

- **What happens with a crisis message?** `screen()` checks every incoming message, rules first and
  Claude only when unsure. A possible crisis becomes an urgent hand-off to a person, at the top of
  Hand-offs and the digest, with 988 (call or text), The Trevor Project (1-866-488-7386, or text
  START to 678-678), Trans Lifeline (877-565-8860) and 911 in immediate danger. The agent drafts no
  reply and never counsels anyone.
- **How does consent per purpose work? Does someone who volunteers and gives get two messages?**
  Before a draft is queued, `may_contact()` asks `GET /contact-preferences` as of the clock and checks
  the do-not-contact list: paused or opted out means suppressed with the reason; `no_record` goes
  through with a warning for the approver. Pausing one purpose leaves the others alone, a person's
  own words beat an old flag (SU-0024), and same-day drafts to one person merge into one message.
  The mock outbox checks again and refuses (409).
- **What goes to Claude, and is research kept apart from relationships?** Only the text a step
  needs, such as Alex's email to read their availability; counts, consent and duplicate checks are
  plain code. `shared/llm.py` refuses any payload with `member_ref`, a survey marker or an
  answer-key path. Alex's GREATER survey mention (AX-15) produces no facts, so nothing links Alex to
  a survey answer.

## Recording host and submission logistics

- Google Form (link and QR on screen at the event): team name, track, repo link, deployed link **or** 2-minute recording.
- Round one is a 30 to 45 second look at the recording, so **the first 30 seconds carry the score**:
  who the user is, what was painful, and our tool doing it live on the pack's data.
- Record with macOS's screen recorder (Cmd-Shift-5, Options → microphone). Keep a local copy of the
  file on the demo laptop for the live-demo fallback.

| Host | Good | Watch for |
|---|---|---|
| YouTube, unlisted | Plays in any browser, no sign-in | Uploading needs a channel; HD may still be processing right after upload |
| Loom | Records and shares in one step | Set sharing so anyone with the link can watch |
| Google Drive, "Anyone with the link" | Simplest if we already have the file | Work or school accounts may block public links; preview can lag after upload |

- **Decided:** TODO (host, and who uploads: A or D)
- **Link:** TODO (paste into the form and SUBMISSION.md section 2)
- [ ] The link opens and plays to the end in a logged-out (private) browser window before we submit.

## Dry run from a fresh clone (D, 18:55)

Fresh `git clone` of `main`, the setup steps in SUBMISSION.md section 3 (3 seconds with a warm `uv`
cache; `tools/check_data.py` passed), a fresh mock, `QWELL_MODEL=claude-haiku-5-5`, then this script:

- Works: every Alex jump (`start` → `event_day`): facts with quotes, 40 → 15 min/week on AX-08, the
  year-end appeal suppressed after AX-14 with the reason, "No facts recorded" for the survey (AX-15).
- Works: Process all signups (64 drafts; SU-0044 → CRO, SU-0047 Spanish and SU-0031 access as hand-offs, no
  auto-draft for SU-0044; since T34, SU-0047 gets an English draft that goes out in Spanish, D17). It took about a minute live; with the cache warm it's instant.
- Works: the digest (counts match the API; hand-offs, the approval queue, the duplicate and the stalls), and the
  gift minimum demo (approve → $250 and one thank-you; paste again → "Already recorded", still $250; CSV total 250.00).
- Found and fixed by 19:00: T39 (`--reset` now clears the Alex log), T41 (A: superseded offers come off the
  queue with the reason), T33 (C: Hand-offs page with the inbox crisis on top). T36 (Export page
  buttons, Colby) was fixed by 19:10. Clean re-run at 19:10 for the narration script: every step instant from
  the committed cache; paste again now reads "duplicate of DEMO-017: not counted, no thank-you". Re-check all of
  it at 7:25 (T08).
