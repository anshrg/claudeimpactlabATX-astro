#!/usr/bin/env python3
"""SessionStart: sync with the team and show the board. Stdout is added to Claude's context."""
import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

# Activate the repo's .venv for every Bash command Claude runs this session, whether or not the
# terminal that launched `claude` had it active. Claude Code sources CLAUDE_ENV_FILE before each command.
venv = ROOT / ".venv"
env_file = os.environ.get("CLAUDE_ENV_FILE")
if env_file and (venv / "bin" / "python").exists():
    with open(env_file, "a") as f:
        f.write(f'export VIRTUAL_ENV="{venv}"\nexport PATH="{venv}/bin:$PATH"\n')
venv_note = ("Python: using the repo's .venv for all commands." if (venv / "bin" / "python").exists() else
             "Python: no .venv yet. Ask your human to run the setup in team/TEAM.md (Joining).")


def git(*args, timeout=15):
    try:
        r = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, timeout=timeout)
        return r.returncode, (r.stdout + r.stderr).strip()
    except Exception as e:
        return 1, str(e)


# Use the repo's shared git hooks (secret scan before commit).
git("config", "core.hooksPath", ".githooks")

code, out = git("pull", "--ff-only", "-q")
sync = "Pulled latest main." if code == 0 else (
    "Could NOT fast-forward from origin (local commits or changes). "
    "Commit your work, then `git pull --rebase`, before editing shared files.\n" + out[-400:])

print("## Team sync (from .claude/hooks/session_start.py)")
print(sync)
print(venv_note)
_, branch = git("status", "-sb")
print("git:", branch.splitlines()[0] if branch else "?")

board = ROOT / "team" / "TASKS.md"
if board.exists():
    live = [l for l in board.read_text().splitlines() if l.startswith("- [") and not l.startswith("- [done]")]
    print("\n### Task board (open / claimed / blocked)")
    print("\n".join(live) or "(empty)")

dec = ROOT / "team" / "DECISIONS.md"
if dec.exists():
    lines = [l for l in dec.read_text().splitlines() if l.startswith("- D")]
    print("\n### Latest decisions")
    print("\n".join(lines[-6:]))

print("\nProtocol: claim a task with `python team/tasks.py claim T##` before starting it; "
      "stay in your own directory (team/TEAM.md); log cross-cutting choices in team/DECISIONS.md; "
      "small commits, pull --rebase, push often.")
