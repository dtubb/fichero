#!/usr/bin/env bash
# Usage: scripts/nightly-release.sh   (no arguments; run it again to resume a failed run)
#
# nightly-release.sh — one command for the nightly dev release (spec: release.nightly.* in
# docs/contributor_manual/specs/harness/release-and-versioning.md; #6665). Run it on the Pro, the only Mac
# with a Developer ID. The rules live in scripts/nightly_release.py (tested); this script orders the stages:
#
#   freeze     candidate = origin/integration head, written to the run's state file
#   pause      `builder queue pause` every lane with work (no new step starts); running sessions finish or stop
#   disk       measure; free only from nightly_release.py's fixed list, each with its size; refuse under ~10 GB
#   version    stamp FICHERO_RELEASE_VERSION (release-all.sh stamps and checks it); refuse an existing tag on
#              another commit, or a version not newer than the live appcast's newest
#   verify     verify_all.sh --full on the check runner, fresh clone at the candidate, in parallel; reported, never blocks
#   build      release-all.sh --dev --github --public --skip-testflight from the release worktree reset to the candidate
#   publish    (the build stage's --github step) then merge: PR integration -> main at the released sha, merged; main is never pushed
#   restore    resume the lanes this run paused
#   testflight only from a Mac with an Apple Distribution identity; else skipped, with the reason
#
# A failed stage stops the run; run it again and it resumes at that stage (a build that failed on disk frees from the
# list and goes on with --skip-app-build when the app is staged), never from the top.
#
# Env (a path or host unset where it is needed = the stage refuses, naming the variable):
#   FICHERO_NIGHTLY_RELEASE_TREE   the release worktree (required)
#   FICHERO_BUILDER_STATE          the builder's state dir with queue.json (required for the pause stage)
#   FICHERO_NIGHTLY_CHECK_HOST     ssh host of the check runner; FICHERO_NIGHTLY_VENV: the venv its .venv links point at
#   FICHERO_NIGHTLY_GATE_FOOTPRINT_MB / FICHERO_NIGHTLY_GATE_TIMEOUT: that machine's gate ceiling and phase timeout
#   FICHERO_NIGHTLY_SPARKLE_CACHE, FICHERO_NIGHTLY_JCM_INDEXES, FICHERO_NIGHTLY_PIP_CACHE: free-list paths
#   FICHERO_NIGHTLY_TESTFLIGHT_HOST: ssh host of the M4 Air; FICHERO_NOTIFY_IMESSAGE: the owner's handle for the texts
#   FICHERO_NIGHTLY_STATE: the state file (default build/nightly/state.json)
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
case "${1:-}" in
  --help|-h) sed -n '2,/^set -uo/p' "${BASH_SOURCE[0]}" | sed -e '$d' -e 's/^# \{0,1\}//'; exit 0 ;;
  "") ;;
  *) echo "error: unknown argument '$1' (this script takes none; --help lists the stages)" >&2; exit 2 ;;
esac

PY="$("$ROOT/scripts/find_project_python.sh" "$ROOT")" || exit 1
export PATH="$(dirname "$PY"):$PATH"
export FICHERO_NIGHTLY_STATE="${FICHERO_NIGHTLY_STATE:-$ROOT/build/nightly/state.json}"
nr() { "$PY" "$ROOT/scripts/nightly_release.py" "$@"; }
text() { echo "[nightly] $1"; "$PY" "$ROOT/scripts/release_guard.py" notify "Fichero nightly: $1" || true; }
need() { [ -n "${!1:-}" ] || { echo "error: $1 is not set" >&2; return 1; }; }
TREE="${FICHERO_NIGHTLY_RELEASE_TREE:-}"
BQ() { "$PY" -m fichero_builder queue "$@" --root "$ROOT" --state "$FICHERO_BUILDER_STATE"; }

state() { "$PY" -c 'import json,sys;print(json.load(open(sys.argv[1]))[sys.argv[2]])' "$FICHERO_NIGHTLY_STATE" "$1"; }

stage_freeze() {
  need FICHERO_NIGHTLY_RELEASE_TREE || return 1
  git -C "$ROOT" fetch -q --tags origin || return 1
  local sha version
  sha="$(git -C "$ROOT" rev-parse origin/integration)" || return 1
  version="${FICHERO_RELEASE_VERSION:-$(cd "$TREE" && git fetch -q origin && git reset -q --hard "$sha" && scripts/set-release-version.sh --print-version)}" || return 1
  nr state-init "$sha" "$version" && text "frozen at ${sha:0:9}, version $version"
}

stage_pause() {
  need FICHERO_BUILDER_STATE || return 1
  local lane paused=()
  while read -r lane; do
    [ -n "$lane" ] || continue
    BQ pause --lane "$lane" || return 1
    paused+=("$lane")
  done < <(nr lanes-to-pause "$FICHERO_BUILDER_STATE/queue.json")
  printf '%s\n' "${paused[@]+"${paused[@]}"}" > "$(dirname "$FICHERO_NIGHTLY_STATE")/paused-lanes"
  text "paused ${#paused[@]} lane(s): ${paused[*]:-none}"
}

app_staged() { [ -d "$TREE/fichero/build/xcode/Products/Release/Fichero.app" ]; }

stage_disk() {
  nr disk-plan ${APP_STAGED_FLAG:-}
  nr disk-free ${APP_STAGED_FLAG:-} || { text "not enough disk: $(nr disk-free 2>&1 | tail -1)"; return 1; }
}

stage_version() {
  nr version-guard "$(state version)"
}

stage_verify() {  # started here, collected after the build: the result is reported, not a gate
  need FICHERO_NIGHTLY_CHECK_HOST || return 1
  need FICHERO_NIGHTLY_VENV || return 1
  local sha dir; sha="$(state candidate)"; dir='$HOME/fichero-nightly/verify'
  ssh -o BatchMode=yes "$FICHERO_NIGHTLY_CHECK_HOST" "set -e; rm -rf $dir; git clone -q '$(git -C "$ROOT" remote get-url origin)' $dir; cd $dir; git checkout -q $sha;
    ln -s '$FICHERO_NIGHTLY_VENV' .venv; ln -s '$FICHERO_NIGHTLY_VENV' fichero-server/.venv;
    export PATH=/opt/homebrew/bin:\$PATH GATE_FOOTPRINT_MB=${FICHERO_NIGHTLY_GATE_FOOTPRINT_MB:-6144} GATE_TIMEOUT=${FICHERO_NIGHTLY_GATE_TIMEOUT:-3600};
    scripts/verify_all.sh --full" > "$(dirname "$FICHERO_NIGHTLY_STATE")/verify.log" 2>&1 &
  echo $! > "$(dirname "$FICHERO_NIGHTLY_STATE")/verify.pid"
}

stage_build() {
  local sha version; sha="$(state candidate)"; version="$(state version)"
  git -C "$TREE" fetch -q origin && git -C "$TREE" reset -q --hard "$sha" || return 1
  # the previous run's generated notes, saved as a patch before this run regenerates them
  git -C "$TREE" diff -- RELEASE_NOTES.md CHANGELOG.md > "$(dirname "$FICHERO_NIGHTLY_STATE")/previous-notes.patch" || true
  app_staged && local staged=--app-staged || local staged=
  FICHERO_RELEASE_VERSION="$version" "$TREE/scripts/release-all.sh" $(nr build-args $staged)
  local rc=$?
  if [ "$rc" -ne 0 ]; then text "the build failed (exit $rc); run again to resume at the build"; fi
  return "$rc"
}

stage_merge() {
  local sha version; sha="$(state candidate)"; version="$(state version)"
  local pr
  pr="$(cd "$TREE" && gh pr create --base main --head integration --title "release: $version" \
        --body "Nightly release $version, released at $sha.")" || return 1
  (cd "$TREE" && gh pr merge "$pr" --merge --match-head-commit "$sha") || return 1
  text "released $version; merged $pr into main"
}

stage_restore() {
  need FICHERO_BUILDER_STATE || return 1
  local lane
  while read -r lane; do [ -n "$lane" ] && BQ resume --lane "$lane"; done < "$(dirname "$FICHERO_NIGHTLY_STATE")/paused-lanes"
  text "lanes resumed"
}

stage_testflight() {
  if [ -z "${FICHERO_NIGHTLY_TESTFLIGHT_HOST:-}" ]; then text "TestFlight skipped: FICHERO_NIGHTLY_TESTFLIGHT_HOST is not set"; return 0; fi
  if ! ssh -o BatchMode=yes "$FICHERO_NIGHTLY_TESTFLIGHT_HOST" 'security find-identity -v -p codesigning | grep -q "Apple Distribution"'; then
    text "TestFlight skipped: $FICHERO_NIGHTLY_TESTFLIGHT_HOST has no Apple Distribution identity"; return 0
  fi
  ssh -o BatchMode=yes "$FICHERO_NIGHTLY_TESTFLIGHT_HOST" "cd \$HOME/fichero-nightly/testflight && git fetch -q origin && git checkout -q $(state candidate) && FICHERO_RELEASE_VERSION=$(state version) scripts/release-all.sh --skip-dmg --skip-notarize"
}

run_stage() {  # a stage already done is skipped; a failed one stops the run and is where the next run starts
  local s="$1"
  if [ -f "$FICHERO_NIGHTLY_STATE" ] && case " $(state done) " in *"'$s'"*) true ;; *) false ;; esac; then
    echo "[nightly] $s: done already"; return 0
  fi
  echo "[nightly] === $s ==="
  "stage_$s" || { text "$s FAILED; run again to resume there"; exit 1; }
  nr done "$s"
}

mkdir -p "$(dirname "$FICHERO_NIGHTLY_STATE")"
if [ ! -f "$FICHERO_NIGHTLY_STATE" ] || [ "$(nr next-stage)" = "" ]; then rm -f "$FICHERO_NIGHTLY_STATE"; run_stage freeze; fi
[ -z "$TREE" ] && { echo "error: FICHERO_NIGHTLY_RELEASE_TREE is not set" >&2; exit 1; }
APP_STAGED_FLAG=""; app_staged && APP_STAGED_FLAG="--app-staged"
for s in pause disk version verify build merge restore testflight; do run_stage "$s"; done

VERIFY_LOG="$(dirname "$FICHERO_NIGHTLY_STATE")/verify.log"
if [ -f "$(dirname "$FICHERO_NIGHTLY_STATE")/verify.pid" ]; then
  wait "$(cat "$(dirname "$FICHERO_NIGHTLY_STATE")/verify.pid")" 2>/dev/null
  text "verify_all --full on the check runner: $(tail -1 "$VERIFY_LOG" 2>/dev/null || echo 'no result')"
fi
text "nightly $(state version) done"
