#!/usr/bin/env bash
set -euo pipefail

# One command for the three release tracks:
#   1. Developer ID DMG for direct/Sparkle distribution.
#   2. Optional Mac TestFlight upload via App Store Connect.
#   3. Optional universal iPhone/iPad TestFlight upload via App Store Connect.
#
# Usage:
#   scripts/release-all.sh [--skip-dmg] [--skip-notarize]
#                          [--skip-testflight | --skip-mac-testflight | --skip-ios-testflight]
#                          [--skip-app-build] [--mac-only | --ios-only] [--github] [--draft]
#                          [--dev | --public | --tier <release|beta|alpha|dev>]
# Default (no flag) = --dev (owner 2026-11-17: "only push --dev by default"): one dev DMG
# (ALL features), published as a GitHub PRE-RELEASE on the Sparkle dev channel, no site deploy.
# --public publishes that SAME dev DMG as the public download: GitHub Latest, the public appcast
# item and the site. Only when the owner asks. No alpha DMG is ever built by default: there is
# no public non-dev DMG (owner 2026-11-17); the alpha code path has gone untested for months.
# --tier narrows to one tier. TestFlight archives the dev surface (internal-only, #3365).
# A single-tier run always names its one DMG Fichero.dmg.
#
# See docs/contributor_manual/release/release-lane.md for required certificates/profiles and the
# repeatable DMG, Sparkle/GitHub, and Mac TestFlight release cycle.

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RELEASE_DIR="$ROOT_DIR/build/releases"
# --public: Fichero.dmg = alpha (the public download), Fichero-dev.dmg = dev (all features).
DMG_PATH="$RELEASE_DIR/Fichero.dmg"
DEV_DMG_PATH="$RELEASE_DIR/Fichero-dev.dmg"
MAC_ARCHIVE_PATH="$RELEASE_DIR/Fichero-macOS.xcarchive"
MAC_EXPORT_DIR="$RELEASE_DIR/testflight-export-macos"
MAC_EXPORT_OPTIONS="$RELEASE_DIR/ExportOptions-mac-testflight.plist"
IOS_ARCHIVE_PATH="$RELEASE_DIR/Fichero-iOS.xcarchive"
IOS_EXPORT_DIR="$RELEASE_DIR/testflight-export-ios"
IOS_EXPORT_OPTIONS="$RELEASE_DIR/ExportOptions-ios-testflight.plist"
SPARKLE_FEED_URL="${SPARKLE_FEED_URL:-https://tubb.ca/apps/fichero/appcast.xml}"
APP_STORE_CONNECT_KEY_PATH="${APP_STORE_CONNECT_KEY_PATH:-$HOME/Documents/Developer/Certificates/2026-07-5 App Store Connect/AuthKey_2MGYUR786H.p8}"
APP_STORE_CONNECT_KEY_ID="${APP_STORE_CONNECT_KEY_ID:-2MGYUR786H}"
APP_STORE_CONNECT_ISSUER_ID="${APP_STORE_CONNECT_ISSUER_ID:-6d2cfad9-6a3d-48a0-bdcc-9c75c308f812}"
MAC_APP_STORE_PROFILE_PATH="${MAC_APP_STORE_PROFILE_PATH:-$HOME/Downloads/Mac_App_Store_Connect.provisionprofile}"
MAC_APP_STORE_PROFILE_NAME="${MAC_APP_STORE_PROFILE_NAME:-Mac App Store Connect}"
MAC_APP_STORE_SIGNING_CERT="${MAC_APP_STORE_SIGNING_CERT:-7CD87BA09F2DA8A79652710DE0F5E3C5DCD2CC35}"
# Installer identity that signs the Mac App Store .pkg. This is a SEPARATE cert
# from the application cert above; provisioning profiles never carry it, so it must
# be named explicitly or xcodebuild tries (and fails) to resolve it via the profile.
MAC_APP_STORE_INSTALLER_CERT="${MAC_APP_STORE_INSTALLER_CERT:-3rd Party Mac Developer Installer}"
MAC_APP_STORE_PROFILE_UUID=""
IOS_APP_STORE_PROFILE_PATH="${IOS_APP_STORE_PROFILE_PATH:-$HOME/Downloads/App_Store_Connect.mobileprovision}"
IOS_APP_STORE_PROFILE_NAME="${IOS_APP_STORE_PROFILE_NAME:-App Store Connect}"
IOS_APP_STORE_SIGNING_CERT="${IOS_APP_STORE_SIGNING_CERT:-7CD87BA09F2DA8A79652710DE0F5E3C5DCD2CC35}"
IOS_APP_STORE_PROFILE_UUID=""
# Developer ID Application identity used by the DMG path (build-release-dmg.sh).
# Preflight test-signs with it so a missing keychain partition grant fails fast
# instead of hanging the DMG sign step 20 minutes in.
DEV_IDENTITY="${FICHERO_DEV_IDENTITY:-Developer ID Application: DANIEL GAVIN LIVINGSTONE TUBB (QAPB6CWYR6)}"
APP_BUNDLE_ID="${FICHERO_APP_BUNDLE_ID:-app.fichero.fichero}"

# Keep archive schemes aligned with the feature-tier build map.
# Sourced AFTER arg parsing below so --dev/--tier can set FICHERO_RELEASE_TIER
# before tier_build_map.sh resolves (scheme, config) from it.

project_setting() {
  # #3234: MARKETING_VERSION / CURRENT_PROJECT_VERSION live ONLY in
  # Version.xcconfig — project.pbxproj carries no version literals, so a raw
  # pbxproj grep would come back empty and silently break the release.
  local name="$1"
  awk -F' = ' -v name="$name" '$1 == name { print $2; exit }' \
    "$ROOT_DIR/fichero/Configs/Version.xcconfig"
}

app_store_version() {
  local raw="${1%%-*}"
  local IFS=.
  local part
  local out=()

  for part in $raw; do
    [ -n "$part" ] || continue
    out+=("$((10#$part))")
    [ "${#out[@]}" -lt 3 ] || break
  done

  if [ "${#out[@]}" -eq 0 ]; then
    echo "1.0"
  else
    local IFS=.
    echo "${out[*]}"
  fi
}

install_provisioning_profile() {
  local source_path="$1"
  local default_name="$2"
  local uuid_var="$3"
  [ -f "$source_path" ] || return 0

  local plist
  plist="$(mktemp)"
  security cms -D -i "$source_path" > "$plist"
  local profile_uuid profile_name
  profile_uuid="$(/usr/libexec/PlistBuddy -c 'Print :UUID' "$plist")"
  profile_name="$(/usr/libexec/PlistBuddy -c 'Print :Name' "$plist" 2>/dev/null || printf '%s' "$default_name")"
  local profile_ext
  profile_ext="${source_path##*.}"
  mkdir -p "$HOME/Library/MobileDevice/Provisioning Profiles"
  cp "$source_path" \
    "$HOME/Library/MobileDevice/Provisioning Profiles/$profile_uuid.$profile_ext"
  rm -f "$plist"
  printf -v "$uuid_var" '%s' "$profile_uuid"
  echo "  Installed provisioning profile: $profile_name ($profile_uuid)"
}

install_mac_app_store_profile() {
  install_provisioning_profile "$MAC_APP_STORE_PROFILE_PATH" "$MAC_APP_STORE_PROFILE_NAME" MAC_APP_STORE_PROFILE_UUID
}

install_ios_app_store_profile() {
  install_provisioning_profile "$IOS_APP_STORE_PROFILE_PATH" "$IOS_APP_STORE_PROFILE_NAME" IOS_APP_STORE_PROFILE_UUID
}

# ── Codesign keychain preflight ─────────────────────────────────────────────
# A codesign that needs a keychain partition grant pops a GUI prompt and hangs a
# headless release. Test-sign a throwaway binary with each identity the active
# lanes use BEFORE the long build, so a missing grant fails fast with the
# one-time fix instead of hanging mid-release. macOS ships no `timeout`, so the
# probe runs codesign in a subshell and kills it after HANG_SECONDS if it hasn't
# returned. On a keychain set up once (partition list persisted) every probe is
# instant and the whole lane runs unattended.
preflight_codesign_access() {
  local ids=("$@")
  local probe_dir probe_bin probe_src
  probe_dir="$(mktemp -d)"
  probe_src="$probe_dir/probe.c"
  probe_bin="$probe_dir/probe"
  printf 'int main(void){return 0;}\n' > "$probe_src"
  if ! cc -arch arm64 "$probe_src" -o "$probe_bin" 2>/dev/null; then
    echo "  codesign preflight: could not build probe binary (cc) — skipping" >&2
    rm -rf "$probe_dir"
    return 0
  fi
  local HANG_SECONDS=15
  local failed=0
  for id in "${ids[@]}"; do
    ( codesign --force --sign "$id" --timestamp=none "$probe_bin" >/dev/null 2>&1 ) &
    local pid=$!
    local hung=0 rc=0
    for _ in $(seq 1 "$HANG_SECONDS"); do
      kill -0 "$pid" 2>/dev/null || break
      sleep 1
    done
    if kill -0 "$pid" 2>/dev/null; then
      kill "$pid" 2>/dev/null || true
      wait "$pid" 2>/dev/null || true
      hung=1
    else
      wait "$pid"; rc=$?
    fi
    if [ "$hung" = 1 ] || [ "$rc" -ne 0 ]; then
      echo "error: codesign cannot access signing identity '$id' without a prompt." >&2
      echo "  The release would hang here. One-time setup — run in Terminal" >&2
      echo "  (asks for your login password ONCE, then persists):" >&2
      echo "    security set-key-partition-list -S apple-tool:,apple:,codesign: \\" >&2
      echo "      -s -k <login-pw> ~/Library/Keychains/login.keychain-db" >&2
      failed=1
    else
      echo "  codesign OK: $id"
    fi
  done
  rm -rf "$probe_dir"
  [ "$failed" = 0 ]
}

SKIP_DMG=false
SKIP_NOTARIZE=false
SKIP_APP_BUILD=false
RUN_MAC_TESTFLIGHT=true
RUN_IOS_TESTFLIGHT=true
RUN_GITHUB=false
GITHUB_ARGS=()
# Default: finish when the TestFlight upload succeeds and let Apple email the
# team when processing completes/fails (no polling, no JWT, no key dependency).
# Pass --wait-for-processing to instead block until each build reaches
# processingState=VALID in App Store Connect (polls the ASC REST API, like
# fastlane/pilot). Opt-in because it needs a valid ASC API key.
WAIT_FOR_PROCESSING=false

while [ $# -gt 0 ]; do
  case "$1" in
    --skip-dmg) SKIP_DMG=true ;;
    --skip-notarize) SKIP_NOTARIZE=true ;;
    --skip-app-build) SKIP_APP_BUILD=true ;;  # resume a run after the app is built and staged: the DMG stage packages it
    --skip-testflight)
      RUN_MAC_TESTFLIGHT=false
      RUN_IOS_TESTFLIGHT=false
      ;;
    --skip-mac-testflight) RUN_MAC_TESTFLIGHT=false ;;
    --skip-ios-testflight) RUN_IOS_TESTFLIGHT=false ;;
    --mac-only) RUN_IOS_TESTFLIGHT=false ;;
    --ios-only) RUN_MAC_TESTFLIGHT=false ;;
    --github) RUN_GITHUB=true ;;
    --draft) GITHUB_ARGS+=("--draft") ;;
    --prerelease) GITHUB_ARGS+=("--prerelease") ;;
    --wait-for-processing) WAIT_FOR_PROCESSING=true ;;
    --dev) FICHERO_RELEASE_TIER=dev ;;
    --public) PUBLIC_RELEASE=true ;;
    --tier)
      shift
      FICHERO_RELEASE_TIER="${1:?--tier requires a value: release|beta|alpha|dev}"
      ;;
    --tier=*) FICHERO_RELEASE_TIER="${1#--tier=}" ;;
    --help|-h)
      sed -n '2,20p' "$0"
      exit 0
      ;;
    *)
      echo "error: unknown argument: $1" >&2
      exit 2
      ;;
  esac
  shift
done

# DMG tiers for this run: the dev DMG only (owner 2026-11-17: "there is no public non-dev DMG, it's
# all the dev DMG"; the alpha tier has gone untested for months). --public changes how that one DMG
# is PUBLISHED (Latest, the public appcast item, the site), never what is built. An explicit --tier
# builds only that tier.
if [ -n "${FICHERO_RELEASE_TIER:-}" ]; then
  DMG_TIERS=("$FICHERO_RELEASE_TIER")
else
  DMG_TIERS=(dev)
  FICHERO_RELEASE_TIER=dev
fi

# Resolve the (scheme, configuration) build map from the selected feature tier.
# Done after arg parsing so --dev/--tier above take effect. (The DMG loop below
# re-sources this per tier; TestFlight uses this resolution.)
source "$ROOT_DIR/scripts/tier_build_map.sh"

mkdir -p "$RELEASE_DIR"

# ── Unattended guards + summary (release.lane.* in release-and-versioning.md) ──
# scripts/release_guard.py holds the logic so it is tested; this script only
# calls it. Every part is recorded in the summary file and printed as one
# table at the end, however the run ends.
GUARD_PY="$("$ROOT_DIR/scripts/find_project_python.sh" "$ROOT_DIR")"
guard() { "$GUARD_PY" "$ROOT_DIR/scripts/release_guard.py" "$@"; }
export FICHERO_RELEASE_SUMMARY="${FICHERO_RELEASE_SUMMARY:-$RELEASE_DIR/summary.tsv}"
: > "$FICHERO_RELEASE_SUMMARY"
PART_REASON="$RELEASE_DIR/.part-reason"
REL_LABEL="Fichero"
CURRENT_PART="Preflight"
# mark PART STATUS [REASON]: record it; text the owner on a failure and when a
# part goes live (FICHERO_NOTIFY_IMESSAGE; unset = no text).
mark() {
  guard part "$1" "$2" "${3:-}" || true
  case "$2:$1" in
    FAILED:*) guard notify "$REL_LABEL: $1 FAILED — ${3:-see the release log}" || true ;;
    OK:DMG|OK:Preflight) ;;
    OK:*) guard notify "$REL_LABEL: $1 is live${3:+ — $3}" || true ;;
  esac
}
# need_disk STAGE: thin Time Machine local snapshots if short, else refuse.
need_disk() { guard disk "$1"; }
on_exit() {
  local rc=$?
  if [ "$rc" -ne 0 ] && [ -n "$CURRENT_PART" ]; then
    mark "$CURRENT_PART" FAILED "stopped (exit $rc); see the log above"
  fi
  echo
  echo "=== Release summary ($REL_LABEL) ==="
  guard summary || true
}
trap on_exit EXIT
mark Preflight PENDING
if [ "$SKIP_DMG" = true ]; then mark DMG SKIPPED "--skip-dmg"; else mark DMG PENDING; fi
if [ "$RUN_MAC_TESTFLIGHT" = true ]; then mark "Mac TestFlight" PENDING; else mark "Mac TestFlight" SKIPPED "not requested"; fi
if [ "$RUN_IOS_TESTFLIGHT" = true ]; then mark "iOS TestFlight" PENDING; else mark "iOS TestFlight" SKIPPED "not requested"; fi
if [ "$RUN_GITHUB" = true ]; then mark "UX gate" PENDING; mark Publish PENDING; else mark Publish SKIPPED "no --github"; fi

echo "=== Fichero release ==="
echo "Sparkle feed: $SPARKLE_FEED_URL"

# ── Build number (release.update.build-number-bumped-and-above-published) ────
# 2026.11.14: a pinned FICHERO_RELEASE_VERSION skipped the stamp, so the build
# reused 23, already in the live appcast. Whenever this run builds a DMG, the
# build number is one above BOTH the local stamp and every published build
# (live appcast + release tags), pinned version or not. A TestFlight-only or
# publish-only run keeps the build of the DMG it goes with.
if [ "$SKIP_DMG" = false ] && [ "$SKIP_APP_BUILD" = true ]; then
  export FICHERO_BUILD_NUMBER="${FICHERO_BUILD_NUMBER:-$(project_setting CURRENT_PROJECT_VERSION)}"  # the staged app keeps its build number
elif [ "$SKIP_DMG" = false ]; then
  NEXT_BUILD="$(guard next-build)" || { echo "error: cannot choose a build number (see above)." >&2; exit 1; }
  export FICHERO_BUILD_NUMBER="${FICHERO_BUILD_NUMBER:-$NEXT_BUILD}"
fi

# Release notes first (the stamp checks the section exists and retitles nothing).
if [ -n "${FICHERO_RELEASE_VERSION:-}" ]; then NOTES_VERSION="$FICHERO_RELEASE_VERSION"
else
  NOTES_ARGS=()
  [ "${FICHERO_RELEASE_BETA:-0}" = "1" ] && NOTES_ARGS+=(--beta)
  NOTES_VERSION="$("$ROOT_DIR/scripts/set-release-version.sh" --print-version "${NOTES_ARGS[@]+"${NOTES_ARGS[@]}"}")"
fi
echo
echo "── Preflight: release notes for $NOTES_VERSION (auto-generated when none are hand-written) ──"
guard auto-notes "$NOTES_VERSION"

# ── Stamp the release version (once, up front) ───────────────────────────────
# Stamp across frontend + backend before any build path runs, so both the DMG and the
# TestFlight archive carry the same version. FICHERO_RELEASE_VERSION=<ver> stamps <ver> (a bare date takes the next free same-day number) and check-stamp refuses a different stamp
# (set-release-version.sh <ver>); without it, TODAY's dated version (channel defaults to the
# numeric release version; FICHERO_RELEASE_BETA=1 only for an explicitly requested prerelease
# suffix). After the stamp MARKETING_VERSION and the engine version must both equal it, else the
# run refuses. FICHERO_RELEASE_VERSION is exported afterward so the nested build-release-dmg.sh
# stamps the same version again (same build number).
echo
STAMP_ARGS=()
if [ -n "${FICHERO_RELEASE_VERSION:-}" ]; then
  echo "── Version: stamp FICHERO_RELEASE_VERSION=$FICHERO_RELEASE_VERSION ──"
  STAMP_ARGS+=("$FICHERO_RELEASE_VERSION")
else
  echo "── Version: auto-stamp dated release ──"
  [ "${FICHERO_RELEASE_BETA:-0}" = "1" ] && STAMP_ARGS+=(--beta)
fi
# A publish-only run keeps the build number of the DMG it goes with.
if [ "$SKIP_DMG" = true ] && [ -z "${FICHERO_BUILD_NUMBER:-}" ]; then
  export FICHERO_BUILD_NUMBER="$(project_setting CURRENT_PROJECT_VERSION)"
fi
WANT_VERSION="${FICHERO_RELEASE_VERSION:-}"
"$ROOT_DIR/scripts/set-release-version.sh" "${STAMP_ARGS[@]+"${STAMP_ARGS[@]}"}"
export FICHERO_RELEASE_VERSION="$(project_setting MARKETING_VERSION)"
# A requested version is checked as asked, never as stamped: a bare date that restamps as .N refuses.
guard check-stamp "${WANT_VERSION:-$FICHERO_RELEASE_VERSION}" || exit 1
REL_LABEL="Fichero $FICHERO_RELEASE_VERSION ($(project_setting CURRENT_PROJECT_VERSION))"
if [ "$SKIP_DMG" = false ]; then
  guard check-build "$(project_setting CURRENT_PROJECT_VERSION)" || exit 1
fi

echo
echo "── Preflight: release docs readiness ──"
# Release lane step 3 (release-and-versioning.md): a release cannot ship with
# stale or missing docs. Fails fast, before any signing/build work starts.
# The PROJECT python, not a bare `python3` (2026-09-17): the gate shells out to
# the docs guardrails via sys.executable, and the system interpreter has no
# pydantic — so check_capability_reference_current.py died with
# ModuleNotFoundError and the lane read it as "docs not ready". All three src
# trees are on the path because the capability check imports the CLI and MCP
# surfaces too, not just the server.
RELEASE_DOCS_PY="$("$ROOT_DIR/scripts/find_project_python.sh" "$ROOT_DIR")"
if ! PYTHONPATH="$ROOT_DIR/fichero-server/src:$ROOT_DIR/fichero-cli/src:$ROOT_DIR/fichero-mcp/src" \
     "$RELEASE_DOCS_PY" "$ROOT_DIR/scripts/check_release_docs_ready.py"; then
  echo "error: release docs are not ready — see failures above." >&2
  echo "       Fix RELEASE_NOTES.md / CHANGELOG.md / docs freshness, then re-run." >&2
  exit 1
fi

echo
echo "── Preflight: closed issues landed ──"
# --strict: a release stops when it cannot check (no origin/integration ref, no
# working gh), where dev machines and the M4 only print SKIP (exit 0). A release
# must never ship on a check that saw nothing.
if ! (cd "$ROOT_DIR" && "$RELEASE_DOCS_PY" "$ROOT_DIR/scripts/check_closed_issues_landed.py" --strict); then
  echo "error: closed issues are not all landed on origin/integration, or this machine cannot check." >&2
  echo "       Push, or fetch origin and sign gh in, then re-run." >&2
  exit 1
fi

echo
echo "── Preflight: codesign keychain access ──"
# Fail fast if codesign would hang on a keychain prompt mid-release. Only test
# the identities the active lanes will actually sign with.
PREFLIGHT_IDS=()
[ "$SKIP_DMG" = false ] && PREFLIGHT_IDS+=("$DEV_IDENTITY")
if [ "$RUN_MAC_TESTFLIGHT" = true ] || [ "$RUN_IOS_TESTFLIGHT" = true ]; then
  PREFLIGHT_IDS+=("$MAC_APP_STORE_SIGNING_CERT")
fi
if [ "${#PREFLIGHT_IDS[@]}" -gt 0 ]; then
  preflight_codesign_access "${PREFLIGHT_IDS[@]}"
fi

# Every OTHER credential the enabled lanes need, checked here for the same
# reason codesign is: a release that dies 40 minutes in on a missing
# credential has already spent the build.
#
# 2026-08-05: the notarytool profile failed AFTER the DMG had been built and
# signed, and the GitHub token was invalid on a run that had already
# notarized. Both were knowable in the first second.
#
# Each failure prints the ONE command that fixes it. And note what these
# failures actually look like: `notarytool` reports an item it cannot READ as
# "No Keychain password item found" — absent, when it is present and
# unauthorised. Non-interactive keychain access has now bitten four separate
# credentials here, always with an error that says missing rather than denied.
preflight_failed=0

if [ "$SKIP_DMG" = false ] && [ "$SKIP_NOTARIZE" = false ]; then
  if xcrun notarytool history --keychain-profile "${FICHERO_NOTARIZE_PROFILE:-notarytool}" >/dev/null 2>&1; then
    echo "  notarytool OK: profile '${FICHERO_NOTARIZE_PROFILE:-notarytool}'"
  elif [ -f "$APP_STORE_CONNECT_KEY_PATH" ] \
    && xcrun notarytool history --key "$APP_STORE_CONNECT_KEY_PATH" \
         --key-id "$APP_STORE_CONNECT_KEY_ID" \
         --issuer "$APP_STORE_CONNECT_ISSUER_ID" >/dev/null 2>&1; then
    # The SAME fallback notarize.sh already performs at submit time
    # (2026-08-15: a background session validated store-credentials
    # successfully and STILL could not read the item back — non-interactive
    # keychain access, fifth credential bitten). The direct-key path is
    # validated here end-to-end against Apple, so passing preflight means
    # the submit step's fallback will work, not might.
    echo "  notarytool OK: keychain profile unreadable; direct App Store Connect key validated ($APP_STORE_CONNECT_KEY_ID)"
  else
    # notarytool says "No Keychain password item found" for BOTH an absent
    # profile and one that exists but this process may not read — and it does
    # not store the item where `security` can see it, so nothing here can tell
    # the two apart. Say so, and give both remedies, rather than sending the
    # user down one road when the other is the problem. Guessing here is what
    # cost hours on 2026-08-05.
    echo "error: notarytool cannot USE the credential profile" >&2
    echo "       '${FICHERO_NOTARIZE_PROFILE:-notarytool}'. Notarization would fail" >&2
    echo "       AFTER the DMG is built and signed." >&2
    echo "" >&2
    echo "       Its message does not distinguish ABSENT from PRESENT-BUT-DENIED," >&2
    echo "       so try them in this order:" >&2
    echo "" >&2
    echo "       1. Grant this process access to the keychain (fixes DENIED):" >&2
    echo "            security unlock-keychain ~/Library/Keychains/login.keychain-db" >&2
    echo "            security set-key-partition-list -S apple-tool:,apple:,codesign: \\" >&2
    echo "              -s ~/Library/Keychains/login.keychain-db" >&2
    echo "" >&2
    echo "       2. If it still fails, the profile is genuinely absent — store it:" >&2
    echo "            xcrun notarytool store-credentials ${FICHERO_NOTARIZE_PROFILE:-notarytool} \\" >&2
    echo "              --key \"$APP_STORE_CONNECT_KEY_PATH\" \\" >&2
    echo "              --key-id $APP_STORE_CONNECT_KEY_ID --issuer $APP_STORE_CONNECT_ISSUER_ID" >&2
    echo "" >&2
    echo "       (Or re-run with --skip-notarize for a local-testing DMG.)" >&2
    preflight_failed=1
  fi
fi

if [ "$RUN_GITHUB" = true ]; then
  if gh auth status >/dev/null 2>&1; then
    echo "  gh OK: authenticated"
  else
    # Same ambiguity as notarytool: an invalid token and an unreadable one both
    # present as "not logged in". `gh auth login` re-mints either way, and
    # `setup-git` is what makes `git push` work too — the credential helper is a
    # separate step people forget, and its absence surfaces much later as
    # "could not read Username for https://github.com".
    echo "error: gh cannot authenticate — the GitHub release would fail at the" >&2
    echo "       very end, after notarization and both TestFlight uploads." >&2
    echo "       The token may be absent, expired, or unreadable from a" >&2
    echo "       non-interactive shell; this re-mints it in every case:" >&2
    echo "         gh auth login -h github.com" >&2
    echo "         gh auth setup-git      # also fixes git push" >&2
    preflight_failed=1
  fi
fi

if [ "$RUN_MAC_TESTFLIGHT" = true ] || [ "$RUN_IOS_TESTFLIGHT" = true ]; then
  # The key lives in iCloud Drive; a full disk evicts it to a dataless
  # placeholder and the export fails "couldn't be opened" hours in. The guard
  # reads it once to download it, then re-checks.
  if guard asc-key "$APP_STORE_CONNECT_KEY_PATH"; then
    echo "  App Store Connect key OK: $APP_STORE_CONNECT_KEY_ID"
  else
    echo "       Set APP_STORE_CONNECT_KEY_PATH, or use --skip-testflight." >&2
    preflight_failed=1
  fi
fi

# A compile error only iOS sees (`.buttonStyle(.link)` is macOS-only) used to
# surface at the iOS archive, hours in. An unsigned generic-iOS build here
# fails in minutes instead.
if [ "$RUN_IOS_TESTFLIGHT" = true ] && [ "$preflight_failed" = 0 ]; then
  echo
  echo "── Preflight: iOS compile ($IOS_SCHEME, $IOS_CONFIG, unsigned) ──"
  guard ios-preflight "$ROOT_DIR/fichero/fichero.xcodeproj" "$IOS_SCHEME" "$IOS_CONFIG" \
    "$IOS_ARCHIVE_FEATURE_TIER" || preflight_failed=1
fi

[ "$preflight_failed" = 0 ] || {
  echo "" >&2
  echo "Refusing to start: fix the above, then re-run. Failing now costs seconds;" >&2
  echo "failing mid-release costs the whole build." >&2
  exit 1
}
mark Preflight OK
CURRENT_PART=""

# Publishing only (no DMG, no TestFlight: publish-release.sh) needs no engine; rebuilding it cost
# ~20 minutes and nothing used it (2026-10-10).
if [ "$SKIP_DMG" = false ] || [ "$RUN_MAC_TESTFLIGHT" = true ] || [ "$RUN_IOS_TESTFLIGHT" = true ]; then
echo
echo "── Engine: rebuild current Briefcase stage ──"
CURRENT_PART="Engine"
need_disk "the engine build"
"$ROOT_DIR/scripts/preflight-embedded-engine.sh" --rebuild
# pdfium must sit BESIDE kreuzberg's binding, which resolves it by
# @loader_path. `pypdfium2` (briefcase requires) puts a real, signable
# libpdfium.dylib in the bundle — but under pypdfium2_raw/, which is NOT
# @loader_path, so the binding still extracts a copy into a temp dir at first
# use. macOS quarantines that copy, Gatekeeper refuses to dlopen it, and PDF
# text extraction fails on every machine: PDFs import as page images with no
# searchable text (the #2430 fitz fallback splits the pages, so nothing looks
# broken).
#
# Placed HERE, not inside the TestFlight block below and not in
# build_backend_bundle.sh, because neither reaches every lane: the 2026.08.04
# DMG shipped pypdfium2_raw/libpdfium.dylib with kreuzberg/libpdfium.dylib
# absent — the wheel shipped and the placement never ran. Whatever builds the
# engine, this runs after it and before signing, for DMG and TestFlight alike.
#
# Fails the release rather than warning: a missing dylib produces no error at
# runtime, just PDFs with no text, which is exactly the silent-wrongness this
# whole change exists to remove.
# The path literally, not $ENGINE_APP: that variable is defined further down,
# with the TestFlight setup, and this step has to run up here — before the DMG
# consumes the bundle. Referencing it here is how the 07:2x run died under
# `set -u` ("ENGINE_APP: unbound variable").
ENGINE_APP_STAGE="$ROOT_DIR/fichero-server/build/fichero_server/macos/app/Fichero Server.app"
if [ -d "$ENGINE_APP_STAGE" ]; then
  "$ROOT_DIR/scripts/place_pdfium_for_kreuzberg.py" \
    "$ENGINE_APP_STAGE/Contents/Resources/app_packages" || {
      echo "error: could not place libpdfium.dylib beside kreuzberg's binding." >&2
      echo "       PDFs would import with no searchable text. Refusing to ship that." >&2
      exit 1
    }
  "$ROOT_DIR/scripts/place_kreuzberg_own_pdfium.py" \
    "$ENGINE_APP_STAGE/Contents/Resources/app_packages" || {
      echo "error: could not place Kreuzberg's own pdfium in the bundle." >&2
      echo "       Kreuzberg's PDF extraction would fail in the sandboxed app. Refusing to ship that." >&2
      exit 1
    }
  # Kraken (#4959) is installed by preflight-embedded-engine.sh --rebuild, the
  # one place every staged engine comes through. Absence must never read as
  # success: verify it is really there before signing.
  if ! ls "$ENGINE_APP_STAGE/Contents/Resources/app_packages"/kraken-*.dist-info >/dev/null 2>&1; then
    echo "error: the staged engine carries no Kraken (no kraken-*.dist-info in app_packages)." >&2
    echo "       Kraken segmentation and recognition would be unusable. Refusing to ship that." >&2
    exit 1
  fi
else
  echo "error: no engine bundle at $ENGINE_APP_STAGE after the rebuild" >&2
  exit 1
fi

CURRENT_PART=""
fi  # engine rebuild

if [ "$SKIP_DMG" = false ]; then
  CURRENT_PART="DMG"
  # One loop, both DMGs (dev first, beta last — see DMG_TIERS above). Each
  # iteration re-sources tier_build_map.sh so scheme/config follow the tier,
  # and FICHERO_DMG_PATH names the artifact (Fichero.dmg vs Fichero-dev.dmg).
  #
  # #4491: the APP is notarized and stapled INSIDE build-release-dmg.sh,
  # between signing and image creation, because steps 3-6 there seal the
  # staged directory into a read-only image — a ticket added afterwards would
  # not be inside it. Two notarization round trips per DMG, and both are
  # needed: the DMG's ticket vouches for the download, the app's ticket
  # vouches for the copy in /Applications after the DMG is thrown away.
  #
  # Threaded through --notarize-app rather than read from the environment so a
  # direct `build-release-dmg.sh` still just builds a DMG and never blocks on
  # Apple, and so --skip-notarize means the same thing at both stages.
  # A one-DMG run must not ship an older run's Fichero-dev.dmg beside it.
  [ "${#DMG_TIERS[@]}" -eq 1 ] && rm -f "$DEV_DMG_PATH"
  # The tier each DMG was built as sits beside it (<dmg>.tier); create-github-release.sh reads it, so the
  # dev channel follows the artifact however the publish is started (release.lane.daily-builds-dev-dmg-only).
  rm -f "$DMG_PATH.tier" "$DEV_DMG_PATH.tier"
  for DMG_TIER in "${DMG_TIERS[@]}"; do
    export FICHERO_RELEASE_TIER="$DMG_TIER"
    source "$ROOT_DIR/scripts/tier_build_map.sh"
    # A single-tier run (--dev/--tier) names its one DMG Fichero.dmg whatever the tier
    # (release.lane.daily-builds-dev-dmg-only); only the two-DMG default keeps Fichero-dev.dmg.
    case "$DMG_TIER:${#DMG_TIERS[@]}" in
      dev:2) TIER_DMG_PATH="$DEV_DMG_PATH" ;;
      *)     TIER_DMG_PATH="$DMG_PATH" ;;
    esac
    echo
    echo "── DMG [$DMG_TIER → $(basename "$TIER_DMG_PATH")]: build + Developer ID sign ──"
    DMG_ARGS=(--skip-backend)
    if [ "$SKIP_APP_BUILD" = true ]; then DMG_ARGS+=(--skip-app-build); fi
    # `if`, not `[ … ] && …`. This script is `set -euo pipefail`, so a bare
    # test-and-append whose test fails IS a failing statement and would abort
    # the release the moment somebody passed --skip-notarize.
    if [ "$SKIP_NOTARIZE" = false ]; then
      DMG_ARGS+=(--notarize-app)
    fi
    need_disk "the $DMG_TIER DMG"
    FICHERO_DEV_IDENTITY="$DEV_IDENTITY" FICHERO_DMG_PATH="$TIER_DMG_PATH" "$ROOT_DIR/scripts/build-release-dmg.sh" "${DMG_ARGS[@]}"
    printf '%s\n' "$DMG_TIER" > "$TIER_DMG_PATH.tier"
    if [ "$SKIP_NOTARIZE" = false ]; then
      echo
      echo "── DMG [$DMG_TIER]: notarize + staple ──"
      "$ROOT_DIR/scripts/notarize.sh" "$TIER_DMG_PATH"
    fi
  done
elif [ "$SKIP_NOTARIZE" = false ]; then
  echo
  echo "── DMG: notarize + staple ──"
  "$ROOT_DIR/scripts/notarize.sh" "$DMG_PATH"
fi

# ── Size ratchet: the app binary, .app bundle, and DMG may never grow (#4444) ──
# Right here, and nowhere else: this is the one point the real, final,
# stapled artifact exists, and it is BEFORE the TestFlight archive/upload
# steps below — the expensive, slow part of a release (each is minutes of
# xcodebuild + upload). A size blowup must abort HERE, not after burning that
# time. Held EXACTLY, no tolerance — a byte count does not vary with machine
# load, so any growth is real (same reasoning as the query-count ratchet,
# #4443). Runs only when this invocation actually built+stapled a fresh DMG
# (skipped release legs have nothing new to measure).
# ponytail: the ratchet holds the BETA DMG only — it is the public download
# whose growth matters; the dev DMG's size is printed, not held. Add dev
# baselines to release_size_baseline.json if the dev artifact starts mattering.
BUILT_BETA_DMG=false
case " ${DMG_TIERS[*]} " in *" beta "*|*" release "*) BUILT_BETA_DMG=true ;; esac
if [ "$SKIP_DMG" = false ] && [ -f "$DEV_DMG_PATH" ]; then
  echo "  dev DMG size (informational): $(du -h "$DEV_DMG_PATH" | cut -f1)"
fi
if [ "$SKIP_DMG" = false ] && [ "$SKIP_NOTARIZE" = false ] && [ "$BUILT_BETA_DMG" = true ]; then
  echo
  echo "── DMG: size ratchet ──"
  # build-release-dmg.sh's APP_NAME ("Fichero.app") is local to that script,
  # not sourced here — matching the literal it stages into dmg-stage/.
  STAGED_APP_PATH="$RELEASE_DIR/dmg-stage/Fichero.app"
  set +e
  "$ROOT_DIR/scripts/check_release_size_ratchet.py" --app "$STAGED_APP_PATH" --dmg "$DMG_PATH"
  SIZE_RATCHET_RC=$?
  set -e
  if [ "$SIZE_RATCHET_RC" -ne 0 ]; then
    if [ "$SIZE_RATCHET_RC" -eq 2 ]; then
      echo "error: release-size ratchet is BLIND — could not measure the build. Fix the check before trusting this release; the release is stopped rather than shipped unmeasured." >&2
    else
      echo "error: release-size ratchet FAILED — see above for which artifact grew past its best-ever size." >&2
      echo "       If accepted (new dependency, embedded model), say what it bought and rerun:" >&2
      echo "         scripts/check_release_size_ratchet.py --app \"$STAGED_APP_PATH\" --dmg \"$DMG_PATH\" --update-baseline" >&2
    fi
    exit "$SIZE_RATCHET_RC"
  fi
fi
if [ "$SKIP_DMG" = false ]; then
  mark DMG OK "${DMG_TIERS[*]} built$([ "$SKIP_NOTARIZE" = true ] && echo ', NOT notarized')"
fi
CURRENT_PART=""

# ── Upgrade-launch gate (release.upgrade-launch, #8041; kill-and-reopen, #8049) ──
# Before anything is published: the staged engine opens an older app.duckdb (made without the newest columns, with
# a WAL left by a killed process) and must answer /api/health, and a SIGKILL during that open must still leave a
# launchable database with its rows. A red names app.duckdb.wal and the migration.
# >>> gated-dmgs
# The DMGs that passed the gate are recorded by sha256 in $GATED_DMGS. A publish-only run (`--skip-dmg --github`) does
# not run the gate, so it publishes only DMGs whose sha256 is in that record: a DMG left in build/releases by an
# older run, or rebuilt since, is refused.
GATED_DMGS="$RELEASE_DIR/gated-dmgs.sha256"
record_gated_dmgs() {
  local f
  : > "$GATED_DMGS"
  for f in "$DMG_PATH" "$DEV_DMG_PATH"; do
    [ -f "$f" ] && echo "$(shasum -a 256 "$f" | cut -d' ' -f1)  $(basename "$f")" >> "$GATED_DMGS"
  done
  return 0
}
dmgs_were_gated() {
  local f line
  [ -s "$GATED_DMGS" ] || { echo "error: no upgrade-launch gate record at $GATED_DMGS: build the DMG with release-all.sh first" >&2; return 1; }
  for f in "$DMG_PATH" "$DEV_DMG_PATH"; do
    [ -f "$f" ] || continue
    line="$(shasum -a 256 "$f" | cut -d' ' -f1)  $(basename "$f")"
    grep -qxF "$line" "$GATED_DMGS" || {
      echo "error: $(basename "$f") was not built and gated by a release-all.sh run (sha256 not in $GATED_DMGS); refusing to publish it" >&2
      return 1
    }
  done
}
# <<< gated-dmgs
# Only where this run staged the engine (SKIP_DMG=false): a publish-only run (`--skip-dmg --github`) skips the
# rebuild that assigns ENGINE_APP_STAGE, and its stage may be older than the DMG it publishes; the run that built
# the DMG already passed this gate.
if [ "$SKIP_DMG" = false ]; then
  rm -f "$GATED_DMGS"
  echo
  echo "── Upgrade-launch gate (the staged engine opens an older app-support folder) ──"
  if [ ! -d "$ENGINE_APP_STAGE" ]; then
    echo "error: upgrade-launch gate: no staged engine at $ENGINE_APP_STAGE" >&2
    mark Publish FAILED "upgrade-launch gate: no staged engine"
    exit 1
  fi
  if ! "$RELEASE_DOCS_PY" "$ROOT_DIR/fichero-server/scripts/upgrade_launch_gate.py" \
        --engine "$ENGINE_APP_STAGE" --mode both; then
    echo "error: upgrade-launch gate FAILED (see UPGRADE-LAUNCH GATE lines above); nothing is published." >&2
    mark Publish FAILED "upgrade-launch gate red"
    exit 1
  fi
  record_gated_dmgs
fi

# fail_part REASON: end this TestFlight part (it runs in a subshell) with a
# reason for the summary; the run goes on to the next part (#4 of 2026.11.14:
# a stalled Mac upload must not cost iOS and the publish).
fail_part() { printf '%s' "$1" > "$PART_REASON"; exit 1; }
# run_part NAME FUNC: FUNC in a subshell under set -e; record OK or FAILED.
run_part() {
  local name="$1" fn="$2" ok_note="${3:-uploaded; Apple emails when processing ends}" rc
  rm -f "$PART_REASON"
  CURRENT_PART="$name"
  set +e
  ( set -e; "$fn" )
  rc=$?
  set -e
  CURRENT_PART=""
  if [ "$rc" -eq 0 ]; then
    mark "$name" OK "$ok_note"
  else
    mark "$name" FAILED "$(cat "$PART_REASON" 2>/dev/null || echo "exit $rc; see the log above")"
  fi
}
# upload_with_watchdog LOG LABEL DIR CMD...: kill an export/upload whose output stops; a progress line a minute names the
# busy child and the package's size under DIR (owner 2026-11-27: the export should not sit silent)
# (Apple's productutil sat at "Preparing to upload 0%" > 45 min, 2026-11-13/14).
upload_with_watchdog() {
  local log="$1" label="$2" dir="$3" rc=0; shift 3
  guard watchdog --log "$log" --label "$label" --watch "$dir" -- "$@" || rc=$?
  if [ "$rc" -eq 124 ]; then
    fail_part "export/upload stalled: no output, no busy child and no bytes sent for ${FICHERO_UPLOAD_IDLE_MINUTES:-30} min, killed (log: $log)"
  fi
  return "$rc"
}

if [ "$RUN_MAC_TESTFLIGHT" = true ] || [ "$RUN_IOS_TESTFLIGHT" = true ]; then
  echo
  echo "── TestFlight: codesign keychain already preflighted above ──"
  echo "  (if a codesign hang ever appears here, the preflight at the top caught it first)"
fi

AUTH_ARGS=()
if [ -f "$APP_STORE_CONNECT_KEY_PATH" ]; then
  echo "  Using App Store Connect API key: $APP_STORE_CONNECT_KEY_ID"
  AUTH_ARGS=(
    -authenticationKeyPath "$APP_STORE_CONNECT_KEY_PATH"
    -authenticationKeyID "$APP_STORE_CONNECT_KEY_ID"
    -authenticationKeyIssuerID "$APP_STORE_CONNECT_ISSUER_ID"
  )
else
  echo "  App Store Connect API key not found; falling back to Xcode account credentials"
fi

PROJECT_MARKETING_VERSION="$(project_setting MARKETING_VERSION)"
PROJECT_BUILD_VERSION="$(project_setting CURRENT_PROJECT_VERSION)"
TESTFLIGHT_MARKETING_VERSION="${TESTFLIGHT_MARKETING_VERSION:-$(app_store_version "$PROJECT_MARKETING_VERSION")}"
TESTFLIGHT_BUILD_VERSION="${TESTFLIGHT_BUILD_VERSION:-${PROJECT_BUILD_VERSION:-$(date +%Y%m%d)}}"
ENGINE_APP="$ROOT_DIR/fichero-server/build/fichero_server/macos/app/Fichero Server.app"

# BUILD the server we are about to ship, rather than shipping whatever is on
# disk.
#
# This script consumed $ENGINE_APP and never built it, so whether the embedded
# engine matched the source being released depended entirely on what someone
# ran beforehand. That is how a "successful" release embeds a stale server —
# and it is why the pdfium placement kept missing: the hook lived in
# build_backend_bundle.sh, which the release never called.
#
# One owner for the server build, and the release calls it. Slower by the
# briefcase build when the bundle is already current; the alternative is a
# release whose contents nobody can state with confidence.
if [ "$RUN_MAC_TESTFLIGHT" = true ] || [ "$RUN_IOS_TESTFLIGHT" = true ]; then
  if [ -d "$ENGINE_APP" ]; then
    # App Store Connect rejects an UNDERSCORE in a bundle identifier: only
    # alphanumerics, hyphen and period are legal (error 90277, "not a valid
    # bundle identifier"). Briefcase derives the helper id from its app KEY,
    # `fichero_server`, giving app.fichero.fichero.fichero_server.
    #
    # Renaming that key would move build/fichero_server/ and break six scripts
    # plus the Xcode project's embedded-engine build phase, so the id is
    # rewritten here instead — AFTER briefcase builds, BEFORE any signing, so
    # the signature covers the corrected identity.
    #
    # The DMG path never checks this; only App Store Connect does, which is why
    # the wrong id shipped happily for as long as we only cut DMGs.
    ENGINE_PLIST="$ENGINE_APP/Contents/Info.plist"
    if [ -f "$ENGINE_PLIST" ]; then
      CURRENT_ID="$(/usr/libexec/PlistBuddy -c 'Print :CFBundleIdentifier' "$ENGINE_PLIST" 2>/dev/null || echo "")"
      LEGAL_ID="$(printf '%s' "$CURRENT_ID" | tr '_' '-')"
      if [ -n "$LEGAL_ID" ] && [ "$CURRENT_ID" != "$LEGAL_ID" ]; then
        /usr/libexec/PlistBuddy -c "Set :CFBundleIdentifier $LEGAL_ID" "$ENGINE_PLIST"
        echo "  engine bundle id: $CURRENT_ID -> $LEGAL_ID (underscores are illegal in a bundle id)"
      fi
    fi
    echo "  Cleaning embedded engine bundle for App Store distribution"
    if [ "$RUN_MAC_TESTFLIGHT" = true ]; then
      FICHERO_CODESIGN_IDENTITY="$MAC_APP_STORE_SIGNING_CERT" \
      "$ROOT_DIR/scripts/clean-embedded-engine.sh" "$ENGINE_APP"
    else
      "$ROOT_DIR/scripts/clean-embedded-engine.sh" "$ENGINE_APP"
    fi
  fi
fi

mac_testflight() {
  echo
  echo "── Mac TestFlight: archive, export, upload ──"

  echo "  TestFlight version: $TESTFLIGHT_MARKETING_VERSION ($TESTFLIGHT_BUILD_VERSION)"
  install_mac_app_store_profile

  need_disk "the Mac archive" || fail_part "not enough disk for the Mac archive"
  rm -rf "$MAC_ARCHIVE_PATH"
  if ! xcodebuild -project "$ROOT_DIR/fichero/fichero.xcodeproj" \
    -scheme "$MAC_APP_STORE_SCHEME" \
    -configuration "$MAC_APP_STORE_CONFIG" \
    -destination "platform=macOS,arch=arm64" \
    -archivePath "$MAC_ARCHIVE_PATH" \
    -skipPackagePluginValidation \
    -allowProvisioningUpdates \
    "${AUTH_ARGS[@]}" \
    ARCHS=arm64 \
    ONLY_ACTIVE_ARCH=YES \
    SWIFT_COMPILATION_MODE=singlefile \
    SWIFT_ENABLE_BATCH_MODE=NO \
    SWIFT_OPTIMIZATION_LEVEL=-Onone \
    MARKETING_VERSION="$TESTFLIGHT_MARKETING_VERSION" \
    CURRENT_PROJECT_VERSION="$TESTFLIGHT_BUILD_VERSION" \
    SPARKLE_FEED_URL="$SPARKLE_FEED_URL" \
    FICHERO_FEATURE_TIER="$MAC_ARCHIVE_FEATURE_TIER" \
    archive; then
    echo "error: macOS archive failed; check Xcode signing, sandbox, and embedded engine build phase" >&2
    fail_part "macOS archive failed"
  fi

  # Re-sign the embedded engine in the archive with the DISTRIBUTION identity
  # and the two-key entitlements BEFORE export (#3952). The engine is embedded
  # by a shell-script phase, not the standard "Embed Helper Tools" phase, so
  # `xcodebuild -exportArchive` for TestFlight can re-sign it with the parent's
  # distribution entitlements — which include get-task-allow for TestFlight —
  # and get-task-allow is incompatible with com.apple.security.inherit, aborting
  # the engine child on launch. Pre-signing with distribution + the two-key set
  # makes the export's re-sign preserve the clean entitlements. The script
  # fails the release if get-task-allow is present after re-signing.
  if ! "$ROOT_DIR/scripts/resign_engine_in_archive.sh" \
    "$MAC_ARCHIVE_PATH" \
    "$MAC_APP_STORE_SIGNING_CERT" \
    "$ROOT_DIR/fichero/fichero/FicheroEngineAppStore.entitlements"; then
    echo "error: pre-export engine re-sign failed — the TestFlight build would abort the engine child (#3952)" >&2
    fail_part "engine re-sign in the archive failed (#3952)"
  fi

  # #7106: the App Store bundle has no Sparkle.framework, so the binary must not load it strongly.
  if ! python3 "$ROOT_DIR/scripts/check_app_store_binary.py" --app "$MAC_ARCHIVE_PATH"; then
    echo "error: the archived App Store app would crash at launch (dyld: Sparkle not loaded, #7106)" >&2
    fail_part "App Store binary links Sparkle strongly or ships it (#7106)"
  fi

  cat > "$MAC_EXPORT_OPTIONS" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>method</key>
  <string>app-store-connect</string>
  <key>destination</key>
  <string>export</string>
  <key>teamID</key>
  <string>QAPB6CWYR6</string>
  <key>signingStyle</key>
  <string>manual</string>
  <key>signingCertificate</key>
  <string>$MAC_APP_STORE_SIGNING_CERT</string>
  <key>installerSigningCertificate</key>
  <string>$MAC_APP_STORE_INSTALLER_CERT</string>
  <key>provisioningProfiles</key>
  <dict>
    <key>app.fichero.fichero</key>
    <string>${MAC_APP_STORE_PROFILE_UUID:-$MAC_APP_STORE_PROFILE_NAME}</string>
  </dict>
  <key>testFlightInternalTestingOnly</key>
  <true/>
  <!-- uploadSymbols=false skips IDEDistributionSymbolsStep. The embedded Python
       engine bundles a Mach-O the dSYM symbol extractor rejects with
       "unexpected Mach-O header code: 0xb17c0de"; the app itself packages/signs
       fine. Skipping symbol upload sidesteps that non-blocking step (we forgo
       crash symbolication, acceptable for a beta). -->
  <key>uploadSymbols</key>
  <false/>
  <key>manageAppVersionAndBuildNumber</key>
  <false/>
</dict>
</plist>
PLIST

  rm -rf "$MAC_EXPORT_DIR"
  need_disk "the Mac export" || fail_part "not enough disk for the Mac export"
  # Two steps, each with its own log: `exportArchive` with destination upload stalled three times on the 1.16 GB pkg
  # (2026-12-05); a local export (about 12 min, mostly codesign) then `altool` (about 13 min) finished.
  if ! upload_with_watchdog "$RELEASE_DIR/mac-export.log" mac-export "$MAC_EXPORT_DIR" xcodebuild -exportArchive \
    -archivePath "$MAC_ARCHIVE_PATH" \
    -exportPath "$MAC_EXPORT_DIR" \
    -exportOptionsPlist "$MAC_EXPORT_OPTIONS" \
    -allowProvisioningUpdates \
    "${AUTH_ARGS[@]}"; then
    echo "error: Mac TestFlight export failed" >&2
    echo "       Check Mac App Distribution/Mac Installer Distribution signing assets." >&2
    fail_part "export failed (log: $RELEASE_DIR/mac-export.log)"
  fi
  MAC_PKG="$MAC_EXPORT_DIR/Fichero.pkg"
  [ -f "$MAC_PKG" ] || fail_part "export wrote no $MAC_PKG (log: $RELEASE_DIR/mac-export.log)"
  [ -f "$APP_STORE_CONNECT_KEY_PATH" ] || fail_part "Mac upload needs the App Store Connect key at APP_STORE_CONNECT_KEY_PATH"
  if ! upload_with_watchdog "$RELEASE_DIR/mac-upload.log" mac-upload "$MAC_EXPORT_DIR" xcrun altool --upload-package "$MAC_PKG" -t macos \
    --api-key "$APP_STORE_CONNECT_KEY_ID" \
    --api-issuer "$APP_STORE_CONNECT_ISSUER_ID" \
    --p8-file-path "$APP_STORE_CONNECT_KEY_PATH" \
    --show-progress; then
    echo "error: Mac TestFlight upload failed" >&2
    fail_part "upload failed (log: $RELEASE_DIR/mac-upload.log)"
  fi
  grep -q "UPLOAD SUCCEEDED" "$RELEASE_DIR/mac-upload.log" \
    || fail_part "altool printed no UPLOAD SUCCEEDED (log: $RELEASE_DIR/mac-upload.log)"
  rm -f "$MAC_PKG"

  # altool returns on upload completion, NOT when Apple finishes
  # processing the build into TestFlight. By default we stop here and let Apple
  # email the team when processing completes/fails — no polling, no JWT, no
  # ASC-key dependency. --wait-for-processing opts into polling the ASC REST
  # API until processingState=VALID (like fastlane/pilot); non-fatal on failure.
  if [ "$WAIT_FOR_PROCESSING" = true ] && [ -f "$APP_STORE_CONNECT_KEY_PATH" ]; then
    echo
    echo "  Mac TestFlight: waiting for Apple processing (until build is in TestFlight)…"
    if "$ROOT_DIR/scripts/wait-testflight-processing.py" \
      --key "$APP_STORE_CONNECT_KEY_PATH" \
      --key-id "$APP_STORE_CONNECT_KEY_ID" \
      --issuer-id "$APP_STORE_CONNECT_ISSUER_ID" \
      --bundle-id "$APP_BUNDLE_ID" \
      --version "$TESTFLIGHT_MARKETING_VERSION" \
      --build "$TESTFLIGHT_BUILD_VERSION" \
      --platform macos; then
      echo "  Mac TestFlight: confirmed in TestFlight"
    else
      echo "  warning: Mac TestFlight processing-wait exited non-zero — upload succeeded" >&2
      echo "           but processing was NOT confirmed. Check App Store Connect manually;" >&2
      echo "           the build will still process server-side." >&2
    fi
  else
    echo "  Mac TestFlight: uploaded — Apple will email when processing completes (or fails)."
  fi
}
# Publish right after the DMG is built (release.lane.github-before-testflight): GitHub release,
# and appcast first (the docs site is its own part after Publish, #7754), then the TestFlight parts. A failed publish is FAILED, and they still run.
publish_part() {
  dmgs_were_gated || fail_part "the DMG in build/releases was not built and gated by release-all.sh"
  # Smoke what is about to ship (release.lane.smoke-before-publish): stapled,
  # mounts read-only, codesign --deep --strict, Gatekeeper, and the stamp.
  for SMOKE_DMG in "$DMG_PATH" "$DEV_DMG_PATH"; do
    if [ "$SMOKE_DMG" = "$DMG_PATH" ] || [ -f "$SMOKE_DMG" ]; then
      guard smoke "$SMOKE_DMG" "$(project_setting MARKETING_VERSION)" "$(project_setting CURRENT_PROJECT_VERSION)" \
        || fail_part "smoke failed for $(basename "$SMOKE_DMG")"
    fi
  done
  # Default: the dev DMG on the dev channel only (never the channel-less public item), a GitHub
  # pre-release (never Latest), and the site (owner 2026-11-27: the Fichero page shows every release). --public: the same dev DMG as the public item, Latest, and the
  # site (FICHERO_RELEASE_PUBLIC tells create-github-release.sh to ignore the dev .tier file).
  if [ "${PUBLIC_RELEASE:-false}" = true ]; then
    export FICHERO_RELEASE_PUBLIC=1
    unset FICHERO_RELEASE_CHANNEL
  else
    export FICHERO_RELEASE_CHANNEL=dev
    case " ${GITHUB_ARGS[*]-} " in *" --prerelease "*) ;; *) GITHUB_ARGS+=("--prerelease") ;; esac
  fi
  "$ROOT_DIR/scripts/create-github-release.sh" "${GITHUB_ARGS[@]+"${GITHUB_ARGS[@]}"}" \
    || fail_part "create-github-release.sh failed"
  # The appcast goes live by a Netlify CLI deploy, on every channel: Netlify ignores git pushes on this account,
  # so the committed appcast.xml alone never reached tubb.ca (2026-11-27). FICHERO_SKIP_SITE skips only the docs site.
  echo
  echo "── Appcast (tubb.ca, Netlify CLI deploy) ──"
  "$ROOT_DIR/scripts/deploy-appcast.sh" || fail_part "deploy-appcast.sh failed"
  # Success is texted only once the live appcast carries this build (release.lane.live-appcast-verified).
  guard verify-appcast "$(project_setting CURRENT_PROJECT_VERSION)" || fail_part "the live appcast does not carry this build"
}
# The UX gate (#8044): the XCUITests, the crash-path tests and ux_smoke.py over the built app, in the fichero-ux Aqua session.
# Report-only until it has run green on the iMac: scripts/ux_gate_soft.sh prints SKIPPED when FICHERO_UX_GATE_CMD is unset or the
# gate exits 2 (not the fichero-ux user), reports a red (exit 1), and never blocks Publish.
ux_gate_part() {
  "$ROOT_DIR/scripts/ux_gate_soft.sh" || fail_part "the UX gate wrapper failed (scripts/ux_gate_soft.sh)"
}
if [ "$RUN_GITHUB" = true ]; then
  echo
  echo "── UX gate ──"
  run_part "UX gate" ux_gate_part "XCUITests, crash paths, ux_smoke.py green; no new crash report"
  if grep -q "^UX gate	OK	" "$FICHERO_RELEASE_SUMMARY"; then
    echo
    echo "── GitHub/Sparkle release ──"
    run_part Publish publish_part "GitHub release, appcast, live appcast verified"
  else
    CURRENT_PART=Publish
    mark Publish FAILED "not published: the UX gate is red"
    CURRENT_PART=""
  fi
fi

# The docs site is its own part after Publish (#7754): a failed deploy-site.sh is a FAILED "Site" row, named and texted, but
# Publish stays OK and update-main runs. create-github-release.sh wrote appcast.xml into the same tubb.ca/apps/fichero/
# directory and deploy-site.sh rsyncs with --delete but excludes appcast.xml, so running after Publish leaves the feed alone.
# FICHERO_SKIP_SITE=1 to opt out.
site_part() {
  echo
  echo "── Website (docs site → tubb.ca) ──"
  "$ROOT_DIR/scripts/deploy-site.sh" || fail_part "deploy-site.sh failed"
  # Live only when the page names this release (#8106), like verify-appcast.
  guard verify-site "$(project_setting MARKETING_VERSION)" || fail_part "the live site does not name this version"
}
if [ "$RUN_GITHUB" = true ] && [ "${FICHERO_SKIP_SITE:-0}" != "1" ] && grep -q "^Publish	OK	" "$FICHERO_RELEASE_SUMMARY"; then
  run_part Site site_part "docs site deployed"
fi

# Every release updates main (owner 2026-11-16, release.lane.release-updates-main): once Publish is OK,
# scripts/update-main.sh merges release/<version> at the released sha into main by a PR. Its own row;
# a FAILED one is shown and texted but never fails the release (the end-of-run check skips it).
if [ "$RUN_GITHUB" = true ] && grep -q "^Publish	OK	" "$FICHERO_RELEASE_SUMMARY"; then
  RELEASED_SHA="${RELEASE_TARGET:-$(git -C "$ROOT_DIR" rev-parse HEAD)}"
  set +e
  MAIN_OUT="$("$ROOT_DIR/scripts/update-main.sh" "$RELEASED_SHA" "$(project_setting MARKETING_VERSION)" "$(project_setting CURRENT_PROJECT_VERSION)" 2>&1)"
  MAIN_RC=$?
  set -e
  echo "$MAIN_OUT"
  case "$MAIN_RC" in
    0) mark "Main updated" OK "${RELEASED_SHA:0:10} in origin/main" ;;
    3) mark "Main updated" SKIPPED "${RELEASED_SHA:0:10} already in main" ;;
    *) mark "Main updated" FAILED "$(echo "$MAIN_OUT" | tail -1)" ;;
  esac
fi

if [ "$RUN_MAC_TESTFLIGHT" = true ]; then run_part "Mac TestFlight" mac_testflight; fi

ios_testflight() {
  echo
  echo "── iPhone/iPad TestFlight: archive + upload ──"
  echo "  TestFlight version: $TESTFLIGHT_MARKETING_VERSION ($TESTFLIGHT_BUILD_VERSION)"
  install_ios_app_store_profile

  # release.ios-launches-before-upload (#7764): the app must launch in a simulator before it is archived and uploaded.
  # A crash report or a missing simulator runtime is a red that stops this part; nothing reaches TestFlight.
  echo "  Launching the iOS build ($IOS_SCHEME, $IOS_CONFIG) in a simulator (alive for 20 s, no crash report)…"
  need_disk "the iOS launch check" || fail_part "not enough disk for the iOS launch check"
  rc=0
  "$GUARD_PY" "$ROOT_DIR/scripts/ios_launch_check.py" \
    --project "$ROOT_DIR/fichero/fichero.xcodeproj" \
    --scheme "$IOS_SCHEME" --configuration "$IOS_CONFIG" --tier "$IOS_ARCHIVE_FEATURE_TIER" \
    --derived "$RELEASE_DIR/ios-launch-derived" \
    --attach-dir "$RELEASE_DIR/ios-launch-crash" || rc=$?
  case "$rc" in
    0) ;;
    3) fail_part "iOS launch check: no iOS simulator runtime on this Mac (xcodebuild -downloadPlatform iOS); nothing uploaded" ;;
    *) fail_part "iOS launch check red (exit $rc); crash reports in $RELEASE_DIR/ios-launch-crash; nothing uploaded" ;;
  esac

  need_disk "the iOS archive" || fail_part "not enough disk for the iOS archive"
  rm -rf "$IOS_ARCHIVE_PATH"
  if ! xcodebuild -project "$ROOT_DIR/fichero/fichero.xcodeproj" \
    -scheme "$IOS_SCHEME" \
    -configuration "$IOS_CONFIG" \
    -destination "generic/platform=iOS" \
    -archivePath "$IOS_ARCHIVE_PATH" \
    -skipPackagePluginValidation \
    -allowProvisioningUpdates \
    "${AUTH_ARGS[@]}" \
    MARKETING_VERSION="$TESTFLIGHT_MARKETING_VERSION" \
    CURRENT_PROJECT_VERSION="$TESTFLIGHT_BUILD_VERSION" \
    FICHERO_FEATURE_TIER="$IOS_ARCHIVE_FEATURE_TIER" \
    archive; then
    echo "error: iOS archive failed; check Xcode signing and remote-client release settings" >&2
    fail_part "iOS archive failed"
  fi

  cat > "$IOS_EXPORT_OPTIONS" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>method</key>
  <string>app-store-connect</string>
  <key>destination</key>
  <string>upload</string>
  <key>teamID</key>
  <string>QAPB6CWYR6</string>
  <key>signingStyle</key>
  <string>manual</string>
  <key>signingCertificate</key>
  <string>$IOS_APP_STORE_SIGNING_CERT</string>
  <key>provisioningProfiles</key>
  <dict>
    <key>app.fichero.fichero</key>
    <string>${IOS_APP_STORE_PROFILE_UUID:-$IOS_APP_STORE_PROFILE_NAME}</string>
  </dict>
  <key>uploadSymbols</key>
  <true/>
  <key>manageAppVersionAndBuildNumber</key>
  <false/>
</dict>
</plist>
PLIST

  rm -rf "$IOS_EXPORT_DIR"
  need_disk "the iOS export" || fail_part "not enough disk for the iOS export"
  if ! upload_with_watchdog "$RELEASE_DIR/ios-export.log" ios-export "$IOS_EXPORT_DIR" xcodebuild -exportArchive \
    -archivePath "$IOS_ARCHIVE_PATH" \
    -exportPath "$IOS_EXPORT_DIR" \
    -exportOptionsPlist "$IOS_EXPORT_OPTIONS" \
    "${AUTH_ARGS[@]}"; then
    echo "error: iOS TestFlight export/upload failed" >&2
    echo "       Check the installed iOS App Store profile, Apple Distribution identity, and keychain access for codesign." >&2
    fail_part "export/upload failed (log: $RELEASE_DIR/ios-export.log)"
  fi

  # By default: stop here, Apple emails on processing completion. Opt into
  # polling with --wait-for-processing (see the Mac TestFlight block above).
  if [ "$WAIT_FOR_PROCESSING" = true ] && [ -f "$APP_STORE_CONNECT_KEY_PATH" ]; then
    echo
    echo "  iPhone/iPad TestFlight: waiting for Apple processing (until build is in TestFlight)…"
    if "$ROOT_DIR/scripts/wait-testflight-processing.py" \
      --key "$APP_STORE_CONNECT_KEY_PATH" \
      --key-id "$APP_STORE_CONNECT_KEY_ID" \
      --issuer-id "$APP_STORE_CONNECT_ISSUER_ID" \
      --bundle-id "$APP_BUNDLE_ID" \
      --version "$TESTFLIGHT_MARKETING_VERSION" \
      --build "$TESTFLIGHT_BUILD_VERSION" \
      --platform ios; then
      echo "  iPhone/iPad TestFlight: confirmed in TestFlight"
    else
      echo "  warning: iPhone/iPad TestFlight processing-wait exited non-zero — upload succeeded" >&2
      echo "           but processing was NOT confirmed. Check App Store Connect manually;" >&2
      echo "           the build will still process server-side." >&2
    fi
  else
    echo "  iPhone/iPad TestFlight: uploaded — Apple will email when processing completes (or fails)."
  fi
}
if [ "$RUN_IOS_TESTFLIGHT" = true ]; then run_part "iOS TestFlight" ios_testflight; fi

echo
echo "Done."
echo "DMG (beta): $DMG_PATH"
if [ -f "$DEV_DMG_PATH" ]; then echo "DMG (dev):  $DEV_DMG_PATH"; fi
echo "Mac archive: $MAC_ARCHIVE_PATH"
echo "iOS archive: $IOS_ARCHIVE_PATH"

# Back-merge the stamp into the integration lane (2026-09-02): the build
# counter increments from the PREVIOUS stamped value, so the stamp must flow
# back or integration's dev builds wear a stale version and the next stamp
# read from a stale tree miscounts. Best-effort: a missing or dirty worktree
# warns instead of failing a finished release.
INTEGRATION_WT="${FICHERO_INTEGRATION_WORKTREE:-$HOME/code/fichero-worktrees/integration}"
if [ -e "$INTEGRATION_WT/.git" ]; then
  if [ -n "$(git -C "$INTEGRATION_WT" status --porcelain)" ]; then
    echo "warning: $INTEGRATION_WT is dirty — merge main back into integration by hand" >&2
  elif git -C "$INTEGRATION_WT" merge --no-edit main >/dev/null 2>&1 \
      || git -C "$INTEGRATION_WT" merge --no-edit origin/main >/dev/null 2>&1; then
    echo "Stamp back-merged into integration ($INTEGRATION_WT)."
  else
    git -C "$INTEGRATION_WT" merge --abort >/dev/null 2>&1 || true
    echo "warning: back-merge into integration did not apply cleanly — do it by hand" >&2
  fi
fi

# Any FAILED part fails the run; the EXIT trap prints the summary table.
if grep -v "^Main updated	" "$FICHERO_RELEASE_SUMMARY" | grep -q "	FAILED	"; then
  exit 1
fi
