#!/usr/bin/env bash
# The machine check a lane runs before it says READY; the conductor runs it again before review.
# A model's own report is not evidence: this is (spec harness/deterministic-conductor.md, conductor.ready-check).
#
# usage: scripts/lane_ready_check.sh [<rev>]       # default HEAD; compares against origin/integration
#        scripts/lane_ready_check.sh --no-guards [<rev>]  # the Builder: its own guards rung runs them from the pinned copy
#        scripts/lane_ready_check.sh --self-test   # proves each check can fail
# exit 0 = READY, 1 = not ready (each failing check is printed)
set -uo pipefail
PKG=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)  # the fichero-builder dir this script ships in: its rungs are imported from there
cd "$(git rev-parse --show-toplevel)"

run_lint() {  # $1 = ruff|swiftlint, file names on stdin: the ratchet runs from a fresh empty dir, so nothing the batch can write is importable by it
  local d rc; d=$(mktemp -d) || return 1
  cp "$(git rev-parse --show-toplevel)/fichero-builder/fichero_builder/lint.py" "$d/lint.py" || { rm -rf "$d"; return 1; }
  tr '\n' '\0' | xargs -0 python3 -I "$d/lint.py" --tool "$1" --base "$base"; rc=$?
  rm -rf "$d"; return $rc
}

pick_py() {  # tomllib is Python 3.11+: the system python3 may be older, so take the first interpreter that has it (run_fast_guards keeps
  # its own copy of this loop: a test cuts that function out of this file and runs it alone)
  local py
  for py in "${FICHERO_PYTHON_BIN:-}" python3.13 python3.12 python3.11 python3; do
    [ -n "$py" ] && command -v "$py" >/dev/null && "$py" -c 'import tomllib' 2>/dev/null && { echo "$py"; return 0; }; done
  return 1
}

run_builder_rungs() {  # $1 base, $2 rev: the builder's own spec-touched, diff-bound and spec-clean rungs, its functions (#8560), not a copy
  local py; py=$(pick_py) || { echo "FAIL: no python with tomllib (3.11+) to run the builder's spec-touched and diff-bound rungs"; return 1; }
  PYTHONPATH="$PKG" "$py" - "$1" "$2" <<'PYEOF'
import sys
from pathlib import Path
try:
    from fichero_builder import check_tool, landed, spec_tool
except Exception as e:  # noqa: BLE001 - a rung that cannot run is NOT READY, never skipped
    sys.exit(f"FAIL: the builder's rungs could not load: {type(e).__name__}: {e}")
base, rev = sys.argv[1:3]
import os
bad = [] if os.environ.get("FICHERO_LADDER_RUNGS") else [r for r in (spec_tool.spec_touched(".", base, rev), check_tool.diff_bound(".", base, rev, check_tool.load(Path(".")))) if not r.get("ok")]  # the ladder runs those two itself
if why := landed.untrailed_spec_flips_message(".", landed.commits_of(".", base, rev)):  # #8649: the landing's own spec-clean rule, at the check
    print(f"FAIL: spec-clean: {why}")
    bad.append({"ok": False, "name": "spec-clean", "_printed": True})
if why := landed.done_when_missing_message(".", landed.commits_of(".", base, rev), rev):  # #8649: every test a flipped behaviour's step names exists
    print(f"FAIL: done-when: {why}")
    bad.append({"ok": False, "name": "done-when", "_printed": True})
for r in bad:
    if r.get("_printed"):
        continue
    print(f"FAIL: {r['name']}: " + "\n".join(((r.get("stderr_tail") or r.get("stdout_tail") or "red, no message").strip()).splitlines()[:40]))
sys.exit(1 if bad else 0)
PYEOF
}

run_fast_guards() {  # prints each red guard with its output tail; returns 1 if any is red
  # tomllib is Python 3.11+: the system python3 may be older, so take the first interpreter that has it
  local py
  for py in "${FICHERO_PYTHON_BIN:-}" python3.13 python3.12 python3.11 python3; do
    [ -n "$py" ] && command -v "$py" >/dev/null && "$py" -c 'import tomllib' 2>/dev/null && break; py=""; done
  [ -n "$py" ] || { echo "FAIL: no python with tomllib (3.11+) to read pipeline/projects/fichero.toml"; return 1; }
  "$py" - <<'PYEOF'
import glob, os, subprocess, sys, tomllib
cfg = tomllib.load(open("pipeline/projects/fichero.toml", "rb"))
rung = next((r for r in cfg["ladder"] if r.get("name") == "fast-guards"), None)
if rung is None:
    sys.exit("FAIL: no fast-guards rung in pipeline/projects/fichero.toml")
env = dict(os.environ, PYTHONPATH=":".join(os.path.abspath(p) for p in cfg["repo"]["python_path"].split(":")))
env.update(cfg["repo"].get("test_env", {}))
guards = [g for g in sorted(glob.glob("scripts/check_*.py")) if not any(k in g for k in rung["skip"])]
if len(guards) < 20:  # a guard that finds nothing to run is blind, not green
    sys.exit(f"FAIL: only {len(guards)} guards found under scripts/check_*.py")
bad = []
for g in guards:
    for attempt in (1, 2):  # a timeout under load is run once more, as the ladder's guards rung does (2026-11-07: load 95, a 10 s guard timed out)
        try:
            r = subprocess.run([sys.executable, g], env=env, capture_output=True, text=True, timeout=rung.get("timeout_s", 60))
            if r.returncode:
                bad.append(f"FAIL: {g}\n" + "\n".join((r.stdout + r.stderr).splitlines()[-40:]))
            break
        except subprocess.TimeoutExpired:
            if attempt == 2:
                bad.append(f"FAIL: {g}: timeout (twice)")
print("\n".join(bad))
sys.exit(1 if bad else 0)
PYEOF
}

check() {  # check <rev> -> prints FAIL lines, returns count
  local rev=$1 base fails=0 n
  base=$(git merge-base origin/integration "$rev" 2>&1) || { echo "FAIL: git could not find the merge base with origin/integration: $(echo "$base" | head -2 | tr '\n' ' ')"; return 1; }
  n=$(git rev-list --count "$base..$rev" 2>&1) || { echo "FAIL: git could not count the commits ahead of origin/integration: $(echo "$n" | head -2 | tr '\n' ' ')"; return 1; }
  # 1. on current integration history: a branch from the pre-rewrite history is thousands ahead
  # the cap is [check].max_commits of the harness.toml in the tree (the pinned copy's under the ladder: a worker cannot raise it); default 100
  local cap
  cap=$(awk '/^\[/{s=($0=="[check]")} s && /^max_commits[[:space:]]*=/{sub(/^[^=]*=/,""); sub(/#.*/,""); gsub(/[^0-9]/,""); print; exit}' harness.toml 2>/dev/null)
  [ -n "$cap" ] || cap=100
  [ "$n" -le "$cap" ] || { echo "FAIL: $n commits ahead of origin/integration (cap $cap); rebase onto it"; fails=$((fails+1)); }
  [ "$n" -gt 0 ] || { echo "FAIL: nothing to check: no commits ahead of origin/integration"; fails=$((fails+1)); }
  # 2. no private manuscripts in the tree
  if git ls-tree -r --name-only "$rev" -- "docs/user_manual/002 documents" "docs/user_manual/010 Prototypes" | grep -q .; then
    echo "FAIL: private docs/user_manual folders are tracked"; fails=$((fails+1)); fi
  # 3. every commit authored by the agent and citing an issue
  local aliases  # the alias ids [models.display] maps to a display name (agent-profiles.trailer.one-line): a trailer must carry the display name, not these
  aliases=$(awk '/^\[/{s=($0=="[models.display]")} s && /^"?[A-Za-z0-9._\/-]+"?[[:space:]]*=/{sub(/[[:space:]]*=.*/,""); gsub(/"/,""); print}' harness.toml)
  while IFS=$'\t' read -r sha email subj; do
    [ "$email" = "noreply@anthropic.com" ] || { echo "FAIL: $sha author is $email, not the agent"; fails=$((fails+1)); }
    git log -1 --format=%B "$sha" | grep -qE '#[0-9]{3,5}' || { echo "FAIL: $sha cites no issue: $subj"; fails=$((fails+1)); }
    # trailers and empty commits are judged here, in 3 s, not by the review (a 13-min ladder was spent on each refusal): exactly one
    # `Written-By: <model> using ...` of the form `<model> using <harness> using Fichero Builder`, the model not an alias id of [models.display] (an unlisted name passes through), at most one `Spec-change:`, a commit that changes a file
    local msg wb sc model
    msg=$(git log -1 --format=%B "$sha")
    wb=$(printf '%s\n' "$msg" | grep -c '^Written-By: ')
    sc=$(printf '%s\n' "$msg" | grep -c '^Spec-change: ')
    if [ "$wb" -eq 0 ]; then echo "FAIL: $sha has no 'Written-By: <model>' trailer: $subj"; fails=$((fails+1))
    elif [ "$wb" -gt 1 ]; then echo "FAIL: $sha has more than one Written-By trailer: $subj"; fails=$((fails+1))
    else
      printf '%s\n' "$msg" | grep -qE '^Written-By: .+ using .+ using Fichero Builder$' || { echo "FAIL: $sha Written-By is not '<model> using <harness> using Fichero Builder': $subj"; fails=$((fails+1)); }
      model=$(printf '%s\n' "$msg" | sed -n 's/^Written-By: //p' | sed 's/ using .*//')
      ! printf '%s\n' "$aliases" | grep -qxF -- "$model" || { echo "FAIL: $sha Written-By names the alias '$model': use its [models.display] name: $subj"; fails=$((fails+1)); }
    fi
    printf '%s\n' "$msg" | awk '{l[NR]=$0} NF{n=NR} END{ if (l[n] !~ /^Written-By: /) exit 1; for (i=1;i<n;i++) if (l[i] ~ /^Spec-change: / && i != n-1) exit 1 }' \
      || { echo "FAIL: $sha trailers out of order: Written-By is the last line, Spec-change directly above it: $subj"; fails=$((fails+1)); }
    [ "$sc" -le 1 ] || { echo "FAIL: $sha has more than one Spec-change trailer: $subj"; fails=$((fails+1)); }
    [ -n "$(git diff-tree -m --no-commit-id --name-only -r "$sha")" ] || { echo "FAIL: $sha is an empty commit: $subj"; fails=$((fails+1)); }
  done < <(git log --format=$'%h\t%ae\t%s' "$base..$rev")
  # 4. lint the changed files
  local py sw
  py=$(git diff --name-only --diff-filter=AM "$base" "$rev" -- '*.py')
  sw=$(git diff --name-only --diff-filter=AM "$base" "$rev" -- '*.swift')
  # the findings are printed (first 40 lines): a coder told only "ruff failed" fixed the wrong thing twice (2026-10-25)
  local out
  if [ -n "$py" ] && [ "$rev" = HEAD ]; then
    # a ratchet (2026-11-02): a rule a touched file already broke on base refuses only if its count grows; a new file, any
    out=$(echo "$py" | run_lint ruff 2>&1) || { echo "FAIL: ruff on the changed Python (more findings than on base)"; echo "$out" | head -40; fails=$((fails+1)); }; fi
  if [ -n "$sw" ] && [ "$rev" = HEAD ] && command -v swiftlint >/dev/null; then
    out=$(echo "$sw" | run_lint swiftlint 2>&1) || { echo "FAIL: swiftlint on the changed Swift (more findings than on base)"; echo "$out" | head -40; fails=$((fails+1)); }; fi
  # 4b. the fast guards (#6140): the SAME set the runner's fast-guards rung runs: every scripts/check_*.py except the
  # skip list in pipeline/projects/fichero.toml, read from there so no second list is kept here. 60 s each.
  if [ "$rev" = HEAD ] && [ -z "${NO_GUARDS:-}" ]; then
    out=$(run_fast_guards) || { echo "$out"; fails=$((fails+1)); }; fi
  # 5. a source change comes with a test change
  local src tst
  src=$(git diff --name-only "$base" "$rev" -- 'fichero-server/src/*.py' 'fichero/fichero/*.swift' | head -1)
  tst=$(git diff --name-only "$base" "$rev" -- '*test*' '*Tests*' | head -1)
  [ -z "$src" ] || [ -n "$tst" ] || { echo "FAIL: source changed with no test change"; fails=$((fails+1)); }
  # 6. the builder's spec-touched and diff-bound rungs over the same range (#8560: READY steps bounced there); the ladder's own ready
  # rung sets FICHERO_LADDER_RUNGS, since it runs both itself (and there a maintainer batch is not size-bound)
  # (spec-clean, #8649, is no ladder rung: it runs under the ladder too)
  out=$(run_builder_rungs "$base" "$rev") || { echo "$out"; fails=$((fails+1)); }
  return $fails
}

if [ "${1:-}" = "--self-test" ]; then
  # each case must FAIL: no commits ahead, and (on a scratch commit) a missing issue + wrong author + no test
  out=$(check origin/integration) && { echo "self-test FAIL: an empty range passed"; exit 1; }
  echo "$out" | grep -q "nothing to check" || { echo "self-test FAIL: empty range not reported"; exit 1; }
  tmp=$(echo "no issue here" | GIT_AUTHOR_EMAIL=someone@example.com GIT_COMMITTER_EMAIL=someone@example.com \
        git commit-tree "$(git rev-parse origin/integration^{tree})" -p origin/integration)
  out=$(check "$tmp")
  for want in "not the agent" "cites no issue" "Written-By: <model>" "trailers out of order" "empty commit"; do
    echo "$out" | grep -q "$want" || { echo "self-test FAIL: '$want' not caught"; exit 1; }; done
  # a scratch commit that breaks check_folder_organization (a new Swift dumping-ground folder) must be NOT READY
  wt=$(mktemp -d); git worktree add -q --detach "$wt" origin/integration || { echo "self-test FAIL: no scratch tree"; exit 1; }
  trap 'git worktree remove --force "$wt" >/dev/null 2>&1' EXIT
  mkdir "$wt/fichero/fichero/ScratchDump"
  for i in $(seq 1 25); do echo "struct S$i {}" > "$wt/fichero/fichero/ScratchDump/S$i.swift"; done
  git -C "$wt" add -A
  git -C "$wt" -c user.email=noreply@anthropic.com -c user.name=Claude commit -qm "scratch dump (#6140)"
  out=$(cd "$wt" && check HEAD) && { echo "self-test FAIL: a broken check_folder_organization passed"; exit 1; }
  echo "$out" | grep -q "check_folder_organization" || { echo "self-test FAIL: check_folder_organization not run"; exit 1; }
  echo "self-test OK"; exit 0
fi

run_pinned_ready() {  # $1 the pinned copy's folder, $2 rev: the presubmit's verdict, the same function (check_tool.pinned_ready, #8484)
  local py; py=$(pick_py) || { echo "FAIL: no python with tomllib (3.11+) to run the pinned ready check"; return 1; }
  PYTHONPATH="$PKG" "$py" - "$1" "$2" <<'PYEOF'
import subprocess, sys
from pathlib import Path
from fichero_builder import check_tool, pinned_check
pinned, rev = sys.argv[1:3]
want = subprocess.run(["git", "rev-parse", "--verify", "-q", f"{rev}^{{commit}}"], capture_output=True, text=True).stdout.strip()
if not want:
    print(f"FAIL: {rev} is not a commit of this tree"); sys.exit(1)
try:
    ok, said = pinned_check.pinned_ready(Path(".").resolve(), want, pinned, check_tool.load(pinned), timeout_s=1200)  # the presubmit's PRESUBMIT_TIMEOUT_S
except subprocess.TimeoutExpired:
    print("FAIL: the pinned ready check timed out after 1200 s"); sys.exit(1)
except (RuntimeError, ValueError, OSError) as e:  # said, never a traceback: a red the lane can read
    print(f"FAIL: the pinned ready check could not run: {type(e).__name__}: {e}"); sys.exit(1)
if not ok:
    print(said); sys.exit(1)
PYEOF
}

if [ "${1:-}" = "--pinned" ]; then  # the presubmit's verdict over the pinned copy (#8484): the same guards, bounds and order `builder done` runs
  pinned=${2:?"FAIL: --pinned needs the pinned copy's folder"}; rev=${3:-HEAD}
  if out=$(run_pinned_ready "$pinned" "$rev"); then echo "READY: $(git rev-parse --short "$rev")"; exit 0; fi
  echo "$out"; echo "NOT READY"; exit 1
fi

NO_GUARDS=""
if [ "${1:-}" = "--no-guards" ]; then NO_GUARDS=1; shift; fi  # twice per check was minutes, and a timeout under load refused a green batch
rev=${1:-HEAD}
if out=$(check "$rev"); then echo "READY: $(git rev-parse --short "$rev")"; exit 0; fi
echo "$out"; echo "NOT READY"; exit 1
