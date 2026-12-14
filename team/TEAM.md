# Team coordination

Four people, four Claude Code sessions, one repo, one `main` branch. This file is imported into
every session's context by the root `CLAUDE.md`. Keep it short and current. To change something
here that others depend on, add a line to `team/DECISIONS.md` and tell the team.

## The plan  (fill in once the track is picked; this is our PLAN)

- **Track:** TBD
- **The one user (a role from the brief):** TBD
- **What changes for them on Monday:** TBD
- **One-liner for the judges:** TBD

**Must have (the minimum demo; this is what we show even if nothing else lands):**
1. TBD

**Then, in order (full brief, only after the must-have runs end to end on `main`):**
1. TBD

**Out of scope (say no to these):** anything the track page lists as out of scope; live QWELL
systems; real sending; anything that needs an answer key.

**How we score on each judging line** (JUDGING.md; day-one impact counts double):
- Day-one impact: TBD (which manual step disappears for the user, and how they'd run it Monday)
- Technical execution: TBD (which planted cases we handle live; scorer result if the track has one)
- Feasibility and handoff: SUBMISSION.md, pause switch (`PAUSED`), cost from `shared/llm.py report`, export command
- Responsible AI: guardrails enforced in code (hooks, `shared/llm.py` guard), people approve every send/decision

**Architecture (one sketch, names match the contracts below):**
```text
TBD   e.g.  mock API / pack files -> app/ingest -> app/core (decisions, memory) -> app/views (digest, drafts) -> exports/
```

## Who owns what

Ownership is by directory, so four people can push to `main` without stepping on each other.

| Letter | Person | Role | Owns |
|---|---|---|---|
| A | TBD | Integrator + demo driver | `app/main.py` (entry point / CLI), run steps in README, `team/` docs |
| B | TBD | Core logic | `app/core/` |
| C | TBD | Planted cases + checks | `tests/`, `app/checks/`, scorer runs, accuracy audit |
| D | TBD | Output + handoff | `app/views/`, `team/DEMO.md`, `SUBMISSION.md`, exports |
| all | - | shared | `shared/`, `app/contract.py`, `fixtures/`, `requirements.txt`: change only with team agreement |

## Contracts  (first 15 minutes, before parallel work starts)

The contract is **code, not prose**: `app/contract.py` holds the record shapes and the function
signatures that cross ownership lines, plus `load_*`/`save_*` helpers, and `fixtures/` holds a few
hand-written sample records in that shape. Downstream people (views, checks) build against the
fixtures while upstream (core) is still being written. Change the contract only in its own commit,
with a line in `DECISIONS.md`. Nobody adds fields to it silently.

**No central registry files.** Last time every workstream had to add a line to one `app.py` page list
and we got merge conflicts. Design so that adding a feature means adding a new file in your own
directory (the entry point discovers `app/views/*.py`, checks discover `app/checks/*.py`, etc.).

## Rules for every session

- **Stay in your files.** Create new files only inside your own area. Need a change elsewhere?
  `python team/tasks.py add "..." --note "for <letter>: ..."` and tell that person.
- **Don't reformat or "clean up" code you don't own.**
- **No new dependencies** without team agreement. Today it's the standard library plus `anthropic`
  (`requirements.txt`). Ask your human; the integrator adds it.
- **Call Claude only through `shared/llm.py`** (`from shared.llm import ask`). It logs tokens/cost,
  honours the `PAUSED` switch, refuses private payloads, and caches responses (see below).
  The model is set by `QWELL_MODEL`; don't hard-code one.
- **Call the mock API through `shared/mock.py`.** Each person runs their own server
  (`python mock-api/server.py`); its clock and outbox are in memory, so nobody shares state.
- **Never read anything under `answer-keys/`.** A hook blocks it. Run the scorers in `tools/` instead.
- **Every number Claude writes is checked** with `shared.llm.unverified_numbers()` before display.

## Git

- Commit small and often. **Start commit messages with the task id**, e.g. `T07: dedupe gifts by ref`.
- **Commit before you pull.** Then `git pull --rebase` and push. Don't rely on `--autostash`:
  last time an autostash conflicted mid-build and a session had to untangle it.
- Push after a clean rebase and a quick run of your piece (your human can ask to approve pushes).
- Never force-push. Never commit `.env`, keys, `runs/` or `PAUSED` (a pre-commit hook checks).
- Task claims (`team/tasks.py`) push on their own and never push your code commits.

## Working protocol

1. **Start of session:** the SessionStart hook pulls and prints the board. Read it.
2. **Before starting any work:** `python team/tasks.py claim T07`. If it's taken, pick another.
   Discovered work: `python team/tasks.py add "title" --note "files: ...; done when: ..."`.
3. **Cross-cutting decisions** (schema, file names, model): one line in `team/DECISIONS.md`, commit it.
4. **When done:** `python team/tasks.py done T07 "what / where"`.
5. If the prompt hook says teammates pushed, commit your work and `git pull --rebase` before
   touching any file they changed.

## Claude response cache (offline demo fallback)

`shared/llm.py` stores each response in `cache/llm/` keyed by model + prompt (`QWELL_LLM_CACHE`):
`on` (default: reuse identical calls while developing, cheaper and faster), `fallback` (always call
live, use the cache only if the call fails: **use this for the demo**), `off`. Commit `cache/llm/`
for the demo path so the demo laptop can fall back if the network dies.

## Timeline (Mon Dec 14; build runs 6:05 to 8:00)

**How judging works (organizer page):** at 8:00 judges spend **30 to 45 seconds** on each team's
deployed link or **2-minute screen recording** and pick the top 3. Only those 3 demo live (8:20,
~4 min each). So the recording *is* round one: its first 30 seconds must show the user, the
problem and the thing working on the pack's data. Submit via the Google Form shown on screen:
team name, track, public repo link, and the deployed link or recording link.

| By | Checkpoint |
|---|---|
| 6:05 | Track picked, "The plan" filled in, owners set, `app/contract.py` + `fixtures/` committed, tasks added |
| 6:30 | `team/DEMO.md` started (D): blurb, recording script, judge Q&A; recording host decided |
| 6:50 | **Judging-card audit** (C or A): walk JUDGING.md + the track's traps against what runs; add round-2 tasks |
| 7:00 | **Minimum demo works end to end on `main`** |
| 7:25 | Feature freeze. Fresh clone + clean-start smoke test of the demo path |
| 7:35 | **Record the 2-minute video** (A drives, D narrates); upload; check the link opens logged-out |
| 7:50 | `SUBMISSION.md` complete, MIT `LICENSE` present; `git tag judged && git push --tags`; submit the form |
| 8:00 | Submissions close. Rehearse the 4-minute live version in case we're top 3 |

Clayton (QWELL's Executive Director) joins remotely via a calendar link shared during the event,
and Brad Hayden from QWELL is in the room. A 5-minute question to either about the user's real
Monday is the cheapest way to raise the double-weighted day-one impact score.

## Joining (each teammate, once)

```bash
git clone https://github.com/anshrg/claudeimpactlabATX-astro && cd claudeimpactlabATX-astro
uv venv --python 3.13 .venv && source .venv/bin/activate && uv pip install -r requirements.txt
ant auth login                        # or: export ANTHROPIC_API_KEY=...  (never commit it)
git config user.name "<first name>"   # your name on the task board
python tools/check_data.py            # exit 0 = data intact
claude                                # launch from the activated venv; approve the project's hooks
```
Plain `pip install` fails on Homebrew Python ("externally-managed-environment"), and macOS's own
`/usr/bin/python3` is 3.9, too old for `anthropic`; hence the venv. **Claude sessions activate it
automatically** (the SessionStart hook puts `.venv/bin` on PATH for every command Claude runs).
For your own terminals, either `source .venv/bin/activate`, or set up direnv once and the committed
`.envrc` activates it whenever you `cd` into the repo:
`brew install direnv && echo 'eval "$(direnv hook zsh)"' >> ~/.zshrc && exec zsh`, then `direnv allow` in the repo.
If Claude Code warns that its own login is expiring, run `/login` in Claude Code first; otherwise it
can switch to the `ant` sign-in and bill the conversation to the event's Console organization.
