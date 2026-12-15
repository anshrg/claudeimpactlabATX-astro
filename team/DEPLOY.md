# Public link (T58)

One Docker container on Render's free plan runs both the mock API (private, inside the container)
and the volunteer desk (public). Files: `Dockerfile`, `.dockerignore`, `render.yaml`, `deploy/start.sh`.
Local runs are unchanged: `python -m app.main` still serves 127.0.0.1:8800.

## First deploy (one person, ~5 minutes)

1. Sign in at https://dashboard.render.com with GitHub (the account that owns `anshrg/claudeimpactlabATX-astro`).
2. **New → Blueprint**, pick the repo, branch `main`. Render reads `render.yaml` and shows one web
   service, `qwell-volunteer-desk`.
3. It asks for `ANTHROPIC_API_KEY`: paste a key from console.anthropic.com (the event Organization).
   Leaving it empty also works: every Claude step falls back to the committed cache, then to rules/templates.
4. **Apply**. The first build takes 2 to 4 minutes. The link is `https://qwell-volunteer-desk.onrender.com`
   (or with a suffix if the name is taken), shown at the top of the service page.
5. Check it in a private window: Home → **Process all signups**, Alex → **Play the whole story**,
   Hand-offs → **Screen the inbox**, Approvals, Digest.
6. Paste the link into SUBMISSION.md section 2 and the Google Form.

## What visitors get

- Every deploy or restart is a clean demo (`--reset`, fresh mock API). All visitors share one desk.
- Claude: `QWELL_LLM_CACHE=on` answers from `cache/llm/` first (free, instant) and calls Haiku only
  for prompts not in the cache. To stop all Claude calls, set `QWELL_PAUSE=1` in Render → Environment
  (the same pause switch as the `PAUSED` file); the desk keeps working on rules.
- Free plan sleeps after 15 minutes without traffic; the next visit waits ~30 to 60 s. Keep it awake
  during judging (7:45 to 9:00) from any laptop:
  `while true; do curl -s -o /dev/null https://<your-link>/; sleep 600; done`

## At submission (7:50)

`autoDeploy` is on, so every push to `main` redeploys and resets the demo. Once the link is in the form,
turn it off: service → **Settings → Build & Deploy → Auto-Deploy: No**. Redeploy by hand with
**Manual Deploy → Deploy latest commit**.
