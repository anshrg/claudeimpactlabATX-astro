#!/usr/bin/env python3
"""UserPromptSubmit: if teammates pushed since we last looked, tell Claude what changed.

Fetches at most once every 2 minutes so prompts stay fast. Prints nothing when up to date.
"""
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STAMP = ROOT / ".git" / "team_last_fetch"


def git(*args, timeout=6):
    try:
        r = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, timeout=timeout)
        return r.stdout.strip() if r.returncode == 0 else ""
    except Exception:
        return ""


if STAMP.exists() and time.time() - STAMP.stat().st_mtime < 120:
    raise SystemExit(0)
try:
    STAMP.touch()
except OSError:
    pass

git("fetch", "-q")
upstream = git("rev-parse", "--abbrev-ref", "@{u}")
if not upstream:
    raise SystemExit(0)
log = git("log", "--oneline", f"HEAD..{upstream}")
if not log:
    raise SystemExit(0)
files = git("diff", "--name-only", f"HEAD...{upstream}")
n = len(log.splitlines())
print(f"## Teammates pushed {n} new commit(s) to {upstream} since your last pull")
print("\n".join(log.splitlines()[:10]))
print("Files touched:", ", ".join(files.splitlines()[:20]))
if "team/" in files:
    print("The task board or team docs changed: commit your work, `git pull --rebase`, and re-read them before starting new work.")
else:
    print("Commit your work and `git pull --rebase` before editing any of those files.")
