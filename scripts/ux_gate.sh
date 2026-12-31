#!/usr/bin/env bash
# Usage: scripts/ux_gate.sh [--results DIR]     (run as fichero-ux, in its logged-in Aqua session)
#
# ux_gate.sh -- the UX gate (#8044, spec: ui-testing-strategy `ui-testing.ux-gate`). The 2026.12.17 crashes
# (#8041, #8042, #8043) passed every test because nothing ran the real app over a realistic library. This does:
#   1. the shared-session XCUITests (plan fichero-ui-general, a seeded engine),
#   2. the embedded-engine XCUITests (plan fichero-embedded: cold launch, launch stability, and CrashPathsUITests over
#      test-fixtures/build_unembedded_pdf_library.py: scroll, open several PDFs, 3 minutes of derivative backlog,
#      quit + relaunch),
#   3. the kill -9 engine + relaunch test, on its own (the app legitimately restarts its engine there),
#   4. scripts/ux_smoke.py against the built app.
# Results dir: *.xcresult, screenshots/, engine.log, crash-reports/, engine-restarts.txt, verdict.txt.
# RED (exit 1) on any failed leg, any new Fichero / Fichero Server crash report, or an engine auto-restart outside leg 3.
# Env: FICHERO_REUSE_ENGINE_BUNDLE=1 reuses a built engine bundle (as verify_embedded_launch.sh does).
# Keeps the last 7 runs under $HOME/ux-gate-results.
set -uo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT" || exit 2
case "${1:-}" in
  --help|-h) sed -n '2,/^set -uo/p' "${BASH_SOURCE[0]}" | sed -e '$d' -e 's/^# \{0,1\}//'; exit 0 ;;
esac
RESULTS=""
if [ "${1:-}" = "--results" ]; then RESULTS="${2:?--results needs a directory}"; shift 2; fi
[ $# -eq 0 ] || { echo "error: unknown argument '$1'" >&2; exit 2; }

[ "$(id -un)" = "fichero-ux" ] || { echo "ux_gate: run it as fichero-ux (this is $(id -un))" >&2; exit 2; }
[ "$(launchctl managername 2>/dev/null)" = "Aqua" ] || { echo "ux_gate: not in the Aqua session; XCUITest needs it" >&2; exit 2; }

STAMP="$(date +%Y%m%d-%H%M%S)"
if [ -z "$RESULTS" ]; then
  ls -1dt "$HOME"/ux-gate-results/*/ | tail -n +8 | xargs rm -rf
  RESULTS="$HOME/ux-gate-results/$STAMP"
fi
mkdir -p "$RESULTS/screenshots" "$RESULTS/crash-reports" || exit 2
PROJECT="fichero/fichero.xcodeproj"
DD="$ROOT/fichero/build/dd-ux-gate"
ENGINE_BUNDLE="fichero-server/build/fichero_server/macos/app/Fichero Server.app"
REPORTS_DIR="$HOME/Library/Logs/DiagnosticReports"
ENGINE_LOG="$HOME/Library/Containers/app.fichero.fichero/Data/Library/Logs/Fichero/engine.log"
MARKER="$RESULTS/.started"
touch "$MARKER"
START_ISO="$(date '+%Y-%m-%d %H:%M:%S')"
FAILS=()
fail() { FAILS+=("$1"); echo "UX GATE: $1" >&2; }

if [ "${FICHERO_REUSE_ENGINE_BUNDLE:-0}" = "1" ] && [ -d "$ENGINE_BUNDLE" ]; then
  echo "-- reusing engine bundle --"
else
  echo "-- building engine bundle --"
  ./fichero-server/scripts/build_backend_bundle.sh || { echo "UX GATE RED: engine bundle build failed" >&2; exit 1; }
fi
[ -d "$ENGINE_BUNDLE" ] || { echo "UX GATE RED: engine bundle missing: $ENGINE_BUNDLE" >&2; exit 1; }

# One XCUITest leg: name, scheme, plan, then extra build args. Its xcresult lands in the results dir.
leg() {
  local name="$1" scheme="$2" plan="$3"; shift 3
  echo "-- leg $name: $scheme / $plan --"
  xcodebuild -project "$PROJECT" -scheme "$scheme" -testPlan "$plan" -derivedDataPath "$DD" \
    -destination 'platform=macOS' -resultBundlePath "$RESULTS/$name.xcresult" -skipPackagePluginValidation \
    "$@" test > "$RESULTS/$name.log" 2>&1 || fail "XCUITest leg $name failed (see $name.log, $name.xcresult)"
  xcrun xcresulttool export attachments --path "$RESULTS/$name.xcresult" --output-path "$RESULTS/screenshots/$name" >/dev/null 2>&1 || true
}
KILL_TEST="FicheroUITests/CrashPathsUITests/testKillNineEngineAndRelaunchReachesLibrary"
leg ui-general "Fichero (Dev Local)" fichero-ui-general
leg embedded "Fichero (Dev Embedded)" fichero-embedded "-skip-testing:$KILL_TEST"
EMBEDDED_END="$(date '+%Y-%m-%d %H:%M:%S')"
leg kill-engine "Fichero (Dev Embedded)" fichero-embedded "-only-testing:$KILL_TEST"

APP="$(find "$DD/Build/Products" -maxdepth 2 -name 'Fichero.app' -print -quit 2>/dev/null)"
if [ -n "$APP" ]; then
  python3 scripts/ux_smoke.py --app "$APP" --out "$RESULTS/screenshots/ux_smoke" > "$RESULTS/ux_smoke.log" 2>&1 \
    || fail "scripts/ux_smoke.py failed (see ux_smoke.log)"
else
  fail "no built Fichero.app under $DD/Build/Products for ux_smoke.py"
fi

[ -f "$ENGINE_LOG" ] && cp "$ENGINE_LOG" "$RESULTS/engine.log"

# A new crash report from Fichero or the engine since the gate started.
find "$REPORTS_DIR" -maxdepth 1 \( -name 'Fichero*.ips' -o -name 'Fichero*.crash' \) -newer "$MARKER" \
  -exec cp {} "$RESULTS/crash-reports/" \; 2>/dev/null
if [ -n "$(ls -A "$RESULTS/crash-reports" 2>/dev/null)" ]; then
  fail "new crash report(s): $(ls "$RESULTS/crash-reports" | tr '\n' ' ')"
fi

# An engine auto-restart before the kill -9 leg began (that leg kills the engine on purpose).
log show --start "$START_ISO" --end "$EMBEDDED_END" --style compact \
  --predicate 'eventMessage CONTAINS "Auto-restarting engine after unexpected termination"' 2>/dev/null \
  | grep "Auto-restarting engine" > "$RESULTS/engine-restarts.txt"
if [ -s "$RESULTS/engine-restarts.txt" ]; then fail "engine restarted $(wc -l < "$RESULTS/engine-restarts.txt" | tr -d ' ') time(s) (engine-restarts.txt)"; fi

if [ ${#FAILS[@]} -eq 0 ]; then
  echo "GREEN" | tee "$RESULTS/verdict.txt"; exit 0
fi
# #9257: the nightly reads the failed tests and the results dir from this output
grep -h -E "error: -\[|Test Case .* failed" "$RESULTS"/*.log 2>/dev/null
echo "UX GATE RESULTS: $RESULTS"
{ echo "RED"; printf '%s\n' "${FAILS[@]}"; } | tee "$RESULTS/verdict.txt" >&2
exit 1
