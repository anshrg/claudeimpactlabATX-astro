# Team coordination

Four people, four Claude Code sessions, one repo, one `main` branch. This file is imported into
every session's context by the root `CLAUDE.md`. Keep it short and current. To change something
here that others depend on, add a line to `team/DECISIONS.md` and tell the team.

## The plan  (TENTATIVE: Track 1, pending the team's final call)

- **Track:** 1, Modern Organization Operations (`tracks/1-organization-operations/CLAUDE.md`)
- **The one user:** QWELL's General Operations Lead; Executive Director Clayton reads the digest.
- **What changes for them on Monday:** every signup gets a personal reply and a fitting first task
  drafted for one-click approval; Clayton gets one Monday digest saying exactly where a person is needed.
- **One-liner for the judges:** "A volunteer desk that remembers what each person told us, offers
  work that fits, and only asks Clayton about the things that need him."

**Must have (minimum demo, owner E; works by 7:00 even if nothing else lands):**
1. Paste the Juniper Circle notice -> editable gift row beside its source -> approve -> CSV + thank-you draft.
2. Paste it again -> flagged duplicate; export still totals $250; still one thank-you.

**Then, in order (full brief):**
1. Alex replay on the scenario clock: signup -> first task offered with a reason (B) -> clock to
   `availability_drop` -> AX-08 read -> plan changes to <=15 min/week (B) -> follow-up drafted at the agreed date.
2. Every draft passes the consent check per purpose and lands in an approval queue; approve -> mock outbox (C, E).
3. Clayton's Monday digest: counts equal `GET /org/activation`, stalls and hand-offs listed, next actions (D).
4. Planted cases handled: SU-0009/SU-0038 duplicate, SU-0023 paused, SU-0044 -> CRO, SU-0031 accessibility,
   SU-0047 Spanish, SU-0042 remote only, SU-0024 volunteer+donor, SU-0022/0043/0045 stalls, crisis -> person (C).
5. Alex's pause (AX-14) stops appeals but not program updates; no duplicate messages to volunteer+donors (C, E).

**Out of scope:** a signup portal, real sending, repeated nudges after a pause, tax receipts, any live QWELL system.

**How we score on each judging line:**
- Day-one impact (x2): removes the ops lead's hand work (25 min/signup estimate) and gives Clayton one digest.
- Technical execution: runs live on the pack + clock; each planted case visible; digest counts match the API.
- Feasibility: stdlib + `anthropic` only, one command to run, `touch PAUSED` stops everything, cost per run from `shared/llm.py report`, CSV export.
- Responsible AI: people approve every message; consent per purpose; crisis and hand-offs go to a person; numbers checked.

**Architecture:**
```text
mock API (:8787)  /org/*, /test-inbox, /story/alex, /clock, /contact-preferences, /outbox
   -> B app/core: extract facts from messages (Claude) -> memory (state/facts.json) -> match offers
   -> C app/checks: screen (crisis/business/own-data/...) -> Handoff ; may_contact(person, purpose)
   -> E app/outbox: queue_draft -> approval queue -> approve -> POST /outbox ; app/gifts: notice -> ledger -> CSV
   -> D app/digest: build(as_of) -> Monday digest (counts from /org/activation)
   -> A app/main.py web app on :8800, pages auto-discovered from app/views/*.py
```

## Who owns what

Ownership is by directory, so five people can push to `main` without stepping on each other.
Each person also owns their own page file(s) in `app/views/`.

| Letter | Person | Role | Owns |
|---|---|---|---|
| A | anshrg | Integrator + demo driver | `app/main.py`, `app/views/home.py`, `app/views/alex.py` (clock replay page), README run steps, `team/` |
| B | ochase10 | Core agent: memory + matching | `app/core/` (extract, memory, match, plan) |
| C | Joohyun-Lee | Guardrails + planted cases + 6:50 audit | `app/checks/`, `tests/`, `app/views/handoffs.py` |
| D | Lim-Stanley | Digest + demo + submission | `app/digest/`, `app/views/digest.py`, `team/DEMO.md`, `SUBMISSION.md` |
| E | Colby (colby512) | Minimum demo + outbox + exports | `app/gifts/`, `app/outbox/`, `app/views/gifts.py`, `app/views/approvals.py` |
| all | - | shared | `shared/`, `app/contract.py`, `fixtures/`, `requirements.txt`: change only with team agreement |

## Contracts  (first 15 minutes, before parallel work starts)

The contract is **code, not prose** (now written): `app/contract.py` holds the record shapes and the function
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
