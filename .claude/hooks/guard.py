#!/usr/bin/env python3
"""PreToolUse guard shared by the whole team (wired up in .claude/settings.json).

Blocks, for every teammate's Claude session:
  * reading, searching or listing anything under an answer-keys/ folder (instant fail at judging);
  * recursive grep without excluding answer-keys (it would dump answer keys into the context);
  * staging .claude/settings.local.json or .env files with git add.

Exit code 2 blocks the tool call and shows stderr to Claude.
"""
import json
import re
import sys

try:
    event = json.load(sys.stdin)
except Exception:
    sys.exit(0)

tool = event.get("tool_name", "")
inp = event.get("tool_input", {}) or {}
AK = re.compile(r"answer[-_]keys", re.I)


def block(msg):
    print(f"Blocked by team guard: {msg}", file=sys.stderr)
    sys.exit(2)


if tool == "Bash":
    raw = inp.get("command", "")
    # Excluding the folder is the safe pattern, so it doesn't count as touching it.
    cmd = re.sub(r"--exclude-dir[= ]['\"]?answer[-_]keys/?['\"]?", "--exclude-dir=X", raw)
    is_scorer = re.search(r"\btools/(score_\w+|test_scorers)\.py\b", cmd)
    harmless_git = re.match(r"\s*git\s+(add|commit|status|log|push|pull|fetch)\b", cmd)
    if AK.search(cmd) and not is_scorer and not harmless_git:
        block("answer-keys/ files must never be read into the conversation. "
              "Run the scorer in tools/ instead (see the track's CLAUDE.md).")
    if re.search(r"\bgrep\b[^|;&]*\s-[a-zA-Z]*[rR]", cmd) and "exclude-dir" not in cmd:
        block("recursive grep would read answer-keys/. Use the Grep tool or rg (both honor .ignore), "
              "or add --exclude-dir=answer-keys.")
    if re.search(r"\bgit\s+add\b", cmd) and re.search(r"settings\.local\.json|(^|\s|/)\.env\b", cmd):
        block("don't stage .claude/settings.local.json or .env files; they can hold secrets.")
else:
    # Read / Grep / Glob / Edit / Write / NotebookEdit: check paths and patterns, not file contents.
    fields = [inp.get(k, "") for k in ("file_path", "path", "pattern", "glob", "notebook_path")]
    if tool in ("Read", "Grep", "Glob", "NotebookRead") and any(AK.search(str(f)) for f in fields):
        block("answer-keys/ files must never be read into the conversation. Run the scorer in tools/ instead.")
    if tool in ("Edit", "Write", "NotebookEdit") and AK.search(str(inp.get("file_path", ""))):
        block("answer-keys/ files are scorer inputs; don't edit them.")

sys.exit(0)
