#!/usr/bin/env python3
"""Team task board: the only way to edit team/TASKS.md.

Each change is built as a one-file commit directly on top of origin/main and pushed by itself,
without touching your working tree, your stash or your unpushed code commits. If someone pushed
first, it re-reads their board and retries, so two people can never both claim the same task.

    python team/tasks.py list [--all]          # the live board on origin (--all adds done)
    python team/tasks.py add "title" [--note "files: ..., done when: ..."]
    python team/tasks.py claim T07
    python team/tasks.py done T07 ["note"]
    python team/tasks.py release T07           # give a task back (anyone can free a stale claim)
    python team/tasks.py block T07 "why"

Your name on the board is $TEAM_MEMBER, else `git config user.name`.
Longer task briefs go in the "Briefs" section of TASKS.md as `### T07 ...` (edit that by hand and
commit it like any other file); this tool only rewrites the `- [status] T..` board lines.
"""
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REL = "team/TASKS.md"
BOARD = ROOT / REL
BRANCH = os.environ.get("TEAM_BRANCH", "main")
REMOTE_REF = f"origin/{BRANCH}"
LINE = re.compile(r"^- \[(\w+)\] (T\d+) \| ([^|]*) \| ([^|]*?)(?: \| (.*))?$")


def git(*args, check=True, input=None, env=None):
    r = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, input=input,
                       env={**os.environ, **(env or {})})
    if check and r.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed:\n{r.stderr.strip()}")
    return r.stdout.strip()


def me():
    name = os.environ.get("TEAM_MEMBER") or git("config", "user.name", check=False)
    if not name:
        sys.exit('Set your name first: git config user.name "<first name>"  (or export TEAM_MEMBER=...)')
    return name.split()[0]


def parse(text):
    lines = text.splitlines()
    tasks = {}
    for i, line in enumerate(lines):
        m = LINE.match(line)
        if m:
            status, tid, owner, title, note = m.groups()
            tasks[tid] = dict(i=i, status=status, id=tid, owner=owner.strip(), title=title.strip(),
                              note=(note or "").strip())
    return lines, tasks


def render(t):
    s = f"- [{t['status']}] {t['id']} | {t['owner'] or '-'} | {t['title']}"
    return s + (f" | {t['note']}" if t["note"] else "")


def remote_board():
    """(base commit sha, board text) as they are on origin right now."""
    git("fetch", "-q", "origin", BRANCH)
    base = git("rev-parse", REMOTE_REF)
    return base, git("show", f"{base}:{REL}")


def push_board(base, text, msg):
    """Commit `text` as team/TASKS.md on top of `base` and push just that commit. True if accepted."""
    with tempfile.TemporaryDirectory() as tmp:
        env = {"GIT_INDEX_FILE": str(Path(tmp) / "index")}
        git("read-tree", base, env=env)
        blob = git("hash-object", "-w", "--stdin", input=text)
        git("update-index", "--add", "--cacheinfo", f"100644,{blob},{REL}", env=env)
        tree = git("write-tree", env=env)
    commit = git("commit-tree", tree, "-p", base, "-m", msg)
    r = subprocess.run(["git", "push", "-q", "origin", f"{commit}:refs/heads/{BRANCH}"],
                       cwd=ROOT, capture_output=True, text=True)
    return r.returncode == 0


def sync_local():
    """Bring the local checkout up to date only when that's trivially safe."""
    git("fetch", "-q", "origin", BRANCH, check=False)
    ahead = git("rev-list", "--count", f"{REMOTE_REF}..HEAD", check=False) or "0"
    if ahead == "0" and subprocess.run(["git", "merge", "--ff-only", "-q", REMOTE_REF], cwd=ROOT,
                                       capture_output=True).returncode == 0:
        return
    print(f"(Board is updated on {REMOTE_REF}. Your local copy catches up on your next "
          "commit + `git pull --rebase`.)")


def mutate(fn, msg):
    """fn(lines, tasks) edits lines in place and returns a message to print, or exits."""
    for attempt in range(5):
        base, text = remote_board()
        lines, tasks = parse(text)
        out = fn(lines, tasks)
        if push_board(base, "\n".join(lines) + "\n", msg):
            print(out)
            sync_local()
            return
        print(f"(someone pushed first; re-reading the board, attempt {attempt + 2})")
    sys.exit("Couldn't push after 5 tries. Check your network and `git fetch`, then try again.")


def need(tasks, tid):
    tid = tid.upper()
    if tid not in tasks:
        sys.exit(f"No task {tid}. Run: python team/tasks.py list --all")
    return tasks[tid]


def cmd_list(show_all=False):
    try:
        _, text = remote_board()
    except RuntimeError:
        print("(offline: showing the local copy)")
        text = BOARD.read_text()
    _, tasks = parse(text)
    order = {"claimed": 0, "blocked": 1, "open": 2, "done": 3}
    for t in sorted(tasks.values(), key=lambda t: (order.get(t["status"], 9), t["id"])):
        if t["status"] != "done" or show_all:
            print(render(t))


def cmd_add(title, note=""):
    def fn(lines, tasks):
        nums = [int(k[1:]) for k in tasks] or [0]
        t = dict(status="open", id=f"T{max(nums) + 1:02d}", owner="-", title=title.replace("|", "/"),
                 note=note.replace("|", "/"))
        last = max((x["i"] for x in tasks.values()), default=len(lines) - 1)
        lines.insert(last + 1, render(t))
        return f"Added {render(t)}"
    mutate(fn, f"tasks: add {title[:50]}")


def cmd_set(tid, status, note=None):
    who = me()

    def fn(lines, tasks):
        t = need(tasks, tid)
        if status == "claimed":
            if t["status"] == "claimed" and t["owner"] == who:
                sys.exit(f"You already hold {t['id']}.")
            if t["status"] != "open":
                sys.exit(f"{t['id']} is {t['status']} by {t['owner']}. Pick another task, or talk to them.")
            t["owner"] = who
        elif status == "open":
            t["owner"] = "-"
        elif t["status"] == "claimed" and t["owner"] not in (who, "-"):
            sys.exit(f"{t['id']} is claimed by {t['owner']}, not you ({who}).")
        else:
            t["owner"] = who if t["owner"] in ("", "-") else t["owner"]
        t["status"] = status
        if note:
            t["note"] = note.replace("|", "/")
        lines[t["i"]] = render(t)
        return f"{status}: {render(t)}"
    mutate(fn, f"tasks: {status} {tid.upper()} ({who})")


def main(argv):
    if not argv or argv[0] in ("-h", "--help", "help"):
        print(__doc__)
        return
    cmd, rest = argv[0], argv[1:]
    if cmd == "list":
        cmd_list("--all" in rest)
    elif cmd == "add" and rest:
        note = rest[rest.index("--note") + 1] if "--note" in rest else ""
        cmd_add(rest[0], note)
    elif cmd == "claim" and rest:
        cmd_set(rest[0], "claimed")
    elif cmd == "done" and rest:
        cmd_set(rest[0], "done", rest[1] if len(rest) > 1 else None)
    elif cmd == "release" and rest:
        cmd_set(rest[0], "open")
    elif cmd == "block" and len(rest) > 1:
        cmd_set(rest[0], "blocked", rest[1])
    else:
        print(__doc__)
        sys.exit(2)


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except RuntimeError as e:
        sys.exit(str(e))
