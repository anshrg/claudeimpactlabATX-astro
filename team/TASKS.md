# Task board

The board lines are edited only through `python team/tasks.py` (list / add / claim / done /
release / block), which pushes each change by itself so two people can't claim the same task.
Format: `- [status] ID | owner | title | note`. Statuses: `open`, `claimed`, `blocked`, `done`.

## Board

- [open] T01 | - | Pick the track; fill in "The plan" in team/TEAM.md | whole team, 5 min
- [open] T02 | - | Assign letters A-D to people in the team/TEAM.md owners table | whole team
- [open] T03 | - | Write app/contract.py (record shapes, signatures, load/save) + fixtures/ samples | A, before parallel work
- [open] T04 | - | Break the minimum demo into tasks on this board, with briefs below | A
- [done] T05 | anshrg | Smoke-test shared/llm.py with the team's credentials (python shared/llm.py ping) | ping OK on Opus 5.5 with anshrg's credentials
- [open] T06 | - | Start team/DEMO.md: blurb, recording script, judge Q&A; pick recording host | D, by 6:30
- [open] T07 | - | Judging-card audit at 6:50: JUDGING.md + track traps vs what runs; add round-2 tasks | C or A
- [open] T08 | - | 7:25 fresh-clone smoke test, then record + upload the 2-minute video by 7:45 | A + D
- [open] T09 | - | Fill in SUBMISSION.md as we go (cost from `python shared/llm.py report`) | D

## Briefs

Longer descriptions for tasks that need them. One `### T## title` heading each, with
**Files:**, **Done when:**, and a short **Status:** line the owner updates. Edit by hand and commit
(`T##: brief`); keep the board lines above in sync through `team/tasks.py`.
