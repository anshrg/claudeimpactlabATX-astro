# Decisions

Append-only. One line per decision that someone else's work depends on, newest at the bottom.
Format: `- D## [time] (who) decision — why`. To reverse one, add a new line that says so.

- D01 [17:30] (setup) Everyone commits to `main`; no feature branches or PRs — 2-hour build, ownership by directory avoids conflicts.
- D02 [17:30] (setup) Coordination lives in `team/` (TEAM.md, TASKS.md, DECISIONS.md); task claims go through `team/tasks.py`.
- D03 [17:30] (setup) All Claude calls go through `shared/llm.py`; model set by `QWELL_MODEL`; `PAUSED` file stops every call.
- D04 [17:30] (setup) Usage logs (`runs/`) stay local and untracked; each person reports totals with `python shared/llm.py report`.
- D05 [17:40] (setup) Contract is code (`app/contract.py` + `fixtures/`), not prose; no central registry file every workstream edits (lesson from the Tavily build's app.py conflicts).
- D06 [17:40] (setup) Commit before pull; no `--autostash`. Commit messages start with the task id (`T07: ...`).
- D07 [17:40] (setup) Claude responses cache to `cache/llm/`; demo runs with `QWELL_LLM_CACHE=fallback`.
- D08 [18:15] (anshrg) Tentative Track 1. Five owners A-E; stdlib web app on :8800 with pages auto-discovered from app/views/; runtime state in state/ (gitignored), examples in fixtures/.
- D09 [18:25] (Joohyun, C) Consent: fundraising appeals need a recorded opt-in (no record = blocked); other purposes with no record are allowed with a "warning:" reason for the approver. Otherwise the person's most recent words win (SU-0024's form beats donors.csv); DNC blocks every purpose, even direct replies.
- D10 [18:55] (Colby, E) Outbox queue: use `app.outbox.queue.queue_draft/approve`. Same person (person_ref or address) + same scenario day -> one combined draft, recorded under its strictest purpose (fundraising > event > volunteer > program > direct_reply); originals stay as status "merged". Consent re-checked per part at approval; a part that no longer passes is dropped and the draft returns for review. Gift thank-yous are `direct_reply` with related_id = gift ref. Footers: use `queue.footer(purposes)`.
- D11 [18:35] (Joohyun, C) Consent details: a purpose left unticked on the signup form counts as "no" (not "no record"); a paused signup (SU-0023) pauses volunteer asks only, until the date in its note ("until January" = Jan 1, 2027), then the form's opt-in applies again. Tests start a private mock on a free port via `tests/_mockserver.py`; reuse it for any test that needs the API.
- D12 [18:34] (Stanley, D) Digest (`app/digest/build.py`): counts are `GET /org/activation` verbatim; reads open hand-offs from `state/handoffs.json` (C's `screen()` output, crisis shown first with resources) and the approval queue from `state/drafts.json` (pending / suppressed). `Digest.needs_you` items are Handoff-shaped dicts that also use kinds `stall`, `duplicate`, `approvals`; `person_ref` may list several refs. Stall thresholds: no reply >7 days, unsigned >=12, no first task >=14, offered-not-done >=14, no check-in >7. Claude only writes the optional summary paragraph, from counts and kinds (no names), numbers checked.
