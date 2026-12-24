#!/usr/bin/env python3
"""The only way a worker starts (dev-workflows run.slice-zero item 3, #6116). Run AS the worker user.

Usage: scripts/harness_start.py --worktree DIR --brief FILE [--root DIR] [--session S] [--name N] [--model sonnet] [--print]
Refuses (exit 1, reasons on stderr) unless: [jail] present, we are the worker user, the probe fails on every deny_read
path, the rules file loads with every rung declared. Then writes settings (policy hook, empty strict MCP), installs the
clone's commit-msg hook and opens a tmux window. `--print` prepares and prints the claude argv without opening a pane."""
import argparse
import json
import shlex
import subprocess
import sys
import time
from pathlib import Path

sys.dont_write_bytecode = True  # #8032: run from a pinned tree, it leaves no __pycache__
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # the folder holding fichero_builder
from fichero_builder import jail as J  # noqa: E402
from fichero_builder.client import CHECKOUT as ROOT  # noqa: E402
from fichero_builder import start_tool as S  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--worktree", required=True)
ap.add_argument("--brief", required=True, help="file holding the brief text")
ap.add_argument("--root", default=str(ROOT))
ap.add_argument("--session", default="harness")
ap.add_argument("--name", default=f"worker-{int(time.time())}")
ap.add_argument("--model", default="sonnet")
ap.add_argument("--effort", default=None, choices=["low", "medium", "high"])
ap.add_argument("--resume", default="", help="resume this Claude session in the worktree (#8491); refused when it is not there")
ap.add_argument("--print", dest="dry", action="store_true")
a = ap.parse_args()

jail = J.load(a.root)
problems = S.refusals(a.root, jail)
if problems:
    print("harness_start refuses:\n- " + "\n- ".join(problems), file=sys.stderr)
    sys.exit(1)
J.note_unjailed(jail, "start", worker=a.name, kind="claude")
claude = S.find_claude(Path.home(), jail.workroot)
if not claude:
    print("harness_start refuses: no `claude` on the worker user's PATH (install it for that user)", file=sys.stderr)
    sys.exit(1)
# owner 2026-11-27: a `claude setup-token` in <workroot>/.claude-token (mode 600, the worker's; `auth login` under sudo finds no
# keychain), else the worker's own home. Read by the pane's shell as the worker, never by us: no token in argv, logs or our env
tokfile = next((p for p in (S.token_file(jail.workroot), Path.home() / ".claude-token") if p and p.exists()), Path.home() / ".claude-token")
tok = ""  # optional: without the file the worker's own /login session is used
if tokfile.exists():
    st = tokfile.stat()
    if (st.st_mode & 0o077) or not st.st_size:
        print(f"harness_start refuses: {tokfile} is empty or not mode 600", file=sys.stderr)
        sys.exit(1)
    tok = f'export CLAUDE_CODE_OAUTH_TOKEN="$(cat {shlex.quote(str(tokfile))})" && '
if not jail.workroot:  # the settings (the policy hook) are never written under a shared temp directory, in a folder any user can make first
    print("harness_start refuses: [jail] names no workroot for the worker's scratch folder", file=sys.stderr)
    sys.exit(1)
scratch = Path(jail.workroot) / a.name
argv = S.prepare(a.root, a.worktree, S.brief_prompt(a.brief), scratch, model=a.model, claude_bin=claude, effort=a.effort)  # never the text on tmux's line
try:
    argv += S.resume_args(Path.home(), a.worktree, a.resume) if a.resume else []  # before --append-system-prompt and the brief (_READ_PROMPT)
except RuntimeError as e:
    print(f"harness_start refuses: {e}", file=sys.stderr)
    sys.exit(1)
if a.dry:
    print(json.dumps(argv))
    sys.exit(0)
S.trust_folder(a.worktree)
env = f"FICHERO_HARNESS_LOG={shlex.quote(str(Path(jail.workroot) / 'log.jsonl'))} FICHERO_BUILDER={shlex.quote(a.name)}"
env += "".join(f" {k}={shlex.quote(v)}" for k, v in S.AUTHOR.items())  # the worker's commits are Claude's, whatever the jail's git config says
cmd = f"cd {shlex.quote(a.worktree)} && {tok}{env} {' '.join(shlex.quote(x) for x in S.capped(jail, argv))}"
has = subprocess.run(["tmux", "has-session", "-t", a.session], capture_output=True).returncode == 0
# "session:" = next free index; several lanes starting in one tick can still race for it, so retry (seen 2026-12-01 at 10 lanes)
for _ in range(5):
    r = subprocess.run(["tmux", "new-window" if has else "new-session", "-d", "-P", "-F", "#{pane_id}", "-t" if has else "-s",
                        a.session + ":" if has else a.session, "-n", a.name, cmd], capture_output=True, text=True)
    if "in use" not in r.stderr and "duplicate session" not in r.stderr:
        break
    has = True
    time.sleep(0.5)
if r.returncode:
    print(f"tmux failed: {r.stderr.strip()}", file=sys.stderr)
    sys.exit(1)
with open(Path(jail.workroot) / "log.jsonl", "a") as f:
    f.write(json.dumps({"at": time.time(), "started": a.name, "pane": r.stdout.strip()}) + "\n")
print(r.stdout.strip())
