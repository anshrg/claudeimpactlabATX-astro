# Demo, pitch and stage plan  (owner: D)

Judging (JUDGING.md), each 1-5: **Day-one impact for QWELL (x2)** · Technical execution ·
Feasibility and handoff · Responsible use of AI. Max 25. "Could someone from QWELL say
'we'd use this Monday'?"

## Submission blurb (also the SUBMISSION.md summary)

> TBD: what we built, who at QWELL uses it, what changes for them. 3-4 sentences.

## Submission logistics

- Google Form (link and QR on screen at the event): team name, track, repo link, deployed link **or** 2-minute recording.
- Recording host: TBD (an unlisted YouTube or Loom link, or a Google Drive file shared "anyone with the link").
  Check that the link opens in a logged-out browser window before submitting.
- Round one is a 30 to 45 second look at the recording, so **the first 30 seconds carry the score**:
  who the user is, what was painful, and our tool doing it live on the pack's data.

## 2-minute recording script  (record from a clean state: restart the mock server / `POST /clock/reset`)

The QWELL team asks every team to show these four things; the script should hit each one:
1. A routine case that runs without the Executive Director approving every step.
2. A replay of a duplicate, a changed preference or an exception, and how the system remembers.
3. A short update for the Executive Director: progress, next action, what needs a person.
4. Anonymous research kept apart from identifiable relationships (where the track touches it).

| Time | What we say | What we click / run |
|---|---|---|
| 0:00 | Hook: the user, the pain (quote the brief), and the result on screen at once | |
| 0:15 | Routine case | |
| 0:45 | Planted case: duplicate / changed preference / exception | |
| 1:15 | The Executive Director's update | |
| 1:40 | Guardrails + cost: who decides what, cost per run, how to pause | |
| 1:55 | Close: what QWELL can use Monday | |

## 4-minute live version (only if we make the top 3, 8:20)

Same beats as the recording, plus one live replay of a planted case and one judge question we
prepared below. One person talks, one drives.

## Before recording / going on stage

- [ ] `git pull` on the demo laptop; fresh `python mock-api/server.py`; app opened before we start.
- [ ] `export QWELL_LLM_CACHE=fallback` so live calls run but a network failure falls back to cache.
- [ ] Terminal font / browser zoom large enough to read; other tabs and notifications closed.
- [ ] No API keys visible anywhere (terminal history, env dumps, screen share).
- [ ] Rehearsed twice with a timer. One person talks, one drives.
- [ ] 2-minute recording uploaded; link opens logged-out; pasted into the form and SUBMISSION.md.

## Likely judge questions  (fill in our answers)

From JUDGING.md "what judges ask at every demo":
- **Did a routine case run without the Executive Director approving every step?**
- **When a duplicate, changed preference or exception came through, did it remember?**
- **Did the Executive Director get a short update with progress, next action, judgment calls?**
- **Is anonymous research kept apart from identifiable relationships?**
- **Can another volunteer run it? What does it cost after the free credits? Which decisions stay with a person?**

Ours:
- "What exactly goes to Claude, and what stays on the machine?"
- "What happens with a crisis message?" (a person, right away, with the resources in GUARDRAILS.md)
- "How do you know the numbers in the drafts are right?" (`unverified_numbers` check)
- "How do you pause it?" (`touch PAUSED`; drafts stay queued, nothing sends twice)
- "Which model, and why?" (cheapest that holds quality; tokens per run from `shared/llm.py report`)
