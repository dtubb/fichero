#!/usr/bin/env bash
set -euo pipefail

# Ensure a manual Xcode embedded-macOS build has its Briefcase engine input.
# Normal use is a fast no-op; pass --rebuild after changing engine sources.

# The engine is embedded only in the Mac app. An iOS build runs this same build phase (one multiplatform
# target), where Xcode's PATH reaches only /usr/bin/python3 (3.9, no tomllib), and failed the iOS
# TestFlight preflight (2026-11-18): nothing to stage for iOS, so it stops here.
if [ -n "${PLATFORM_NAME:-}" ] && [ "$PLATFORM_NAME" != "macosx" ]; then
  echo "No embedded engine for $PLATFORM_NAME: nothing to stage"
  exit 0
fi

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENGINE_DIR="$ROOT_DIR/fichero-server"
ENGINE_APP="$ENGINE_DIR/build/fichero_server/macos/app/Fichero Server.app"

case "${1:-}" in
  "") ;;
  --rebuild) rebuild=true ;;
  --check) check_only=true ;;
  *)
    echo "usage: $0 [--check|--rebuild]" >&2
    exit 2
    ;;
esac

# "Ready" must mean CURRENT, not merely present. This used to be `[ -d
# "$ENGINE_APP" ]` alone: a staging directory created once was "ready" forever,
# so the script printed success and re-staged nothing. That is the mechanism
# behind #3956 — an engine staged at 14:21 shipped inside an app built at 22:02,
# eight hours stale, past a fully green test suite. Xcode's Embed phase is a
# plain `cp -R` of whatever is here, and `briefcase build`/`package` do not
# re-copy source (only `briefcase update` does), so nothing else would catch it.
#
# Now: present AND staged source byte-identical to src AND bytecode
# present. Any of those failing falls through to a real rebuild.
engine_is_current() {
  [ -d "$ENGINE_APP" ] || return 1
  local staged="$ENGINE_APP/Contents/Resources/app/fichero_server/api/main.py"
  [ -f "$staged" ] || return 1
  if ! "$ROOT_DIR/scripts/clean-embedded-engine.sh" --check-version "$ENGINE_APP"; then
    echo "Embedded engine has STALE version metadata — rebuilding"
    return 1
  fi
  # Content, not mtime: git checkouts/merges bump mtimes without changing bytes.
  # The App Store signer changes fm-bridge's signature bytes, so compare its
  # stable Mach-O UUID separately instead of forcing a rebuild after signing.
  #
  # A MISSING fm-bridge is its own message, never folded into "STALE (engine
  # sources are newer)" — that wording is untrue for an absence and cost real
  # debugging time: the binary is gitignored, so every fresh worktree lacks it
  # and read "sources are newer" for a file that did not exist.
  local source_bridge="$ENGINE_DIR/src/fichero_server/resources/bin/fm-bridge"
  local staged_bridge="$ENGINE_APP/Contents/Resources/app/fichero_server/resources/bin/fm-bridge"
  if [ ! -f "$source_bridge" ]; then
    echo "Embedded engine check: fm-bridge is MISSING from engine sources ($source_bridge)." \
         "It is gitignored, so fresh worktrees lack it — build it (or copy it from a" \
         "checkout that has it) before staging can be verified; rebuilding will not create it."
    return 1
  fi
  if [ ! -f "$staged_bridge" ]; then
    echo "Embedded engine is INCOMPLETE: the staged copy lacks fm-bridge ($staged_bridge) — rebuilding"
    return 1
  fi
  if ! diff -rq --exclude=__pycache__ --exclude=.DS_Store --exclude=fm-bridge \
      "$ENGINE_DIR/src/fichero_server" "$ENGINE_APP/Contents/Resources/app/fichero_server" >/dev/null 2>&1 \
      || [ "$(dwarfdump --uuid "$source_bridge" | awk 'NR == 1 { print $2 }')" \
           != "$(dwarfdump --uuid "$staged_bridge" | awk 'NR == 1 { print $2 }')" ]; then
    echo "Embedded engine is STALE (engine sources are newer than the staged copy) — rebuilding"
    return 1
  fi
  # Kraken goes in by its own step, never `requires` (#4959): a stage built by a hand-run
  # `briefcase update -r` has none, and the app then says "Kraken is not bundled" on every Kraken
  # step (2026-10-09). An engine without it is not current; rebuilding puts it back.
  if [ ! -d "$ENGINE_APP/Contents/Resources/app_packages/kraken" ]; then
    echo "Embedded engine is INCOMPLETE: the staged copy has no Kraken (app_packages/kraken) — rebuilding"
    return 1
  fi
  if [ ! -d "$ENGINE_APP/Contents/Resources/app_packages/mlx_vlm" ] || [ ! -d "$ENGINE_APP/Contents/Resources/app_packages/ultralytics" ]; then
    echo "Embedded engine is INCOMPLETE: the staged copy has no MLX or YOLO (app_packages/mlx_vlm, ultralytics) — rebuilding"
    return 1
  fi
  # A staged engine with no bytecode is a 3-5x slower engine (#3940).
  if [ -z "$(find "$ENGINE_APP/Contents/Resources" -name '*.pyc' -print -quit 2>/dev/null)" ]; then
    echo "Embedded engine has NO bytecode — precompiling"
    "$ROOT_DIR/scripts/clean-embedded-engine.sh" "$ENGINE_APP"
  fi
  return 0
}

# What the app bundles, with versions and licences, for the About window (#5639,
# `about.acknowledgements.generated`): read from the staged bundle's dist-info and the Swift pins, never by
# hand. Fails naming any component whose licence it cannot find, so a new dependency is credited before it
# ships. Cheap, so it is written for an engine already current too (a bundle staged before this step existed).
write_acknowledgements() {
  python3 "$ROOT_DIR/scripts/write_acknowledgements.py" \
    --python "$ENGINE_APP/Contents/Resources/app_packages" \
    --swift "$ROOT_DIR/fichero/fichero.xcodeproj/project.xcworkspace/xcshareddata/swiftpm/Package.resolved" \
    --swift "$ROOT_DIR/fichero/fichero-api-client/Package.resolved" \
    --out "$ENGINE_APP/Contents/Resources/acknowledgements.json"
}

if [ "${check_only:-false}" = true ]; then
  if engine_is_current; then
    echo "Embedded engine ready: $ENGINE_APP"
    exit 0
  fi
  echo "error: embedded engine is missing or stale: $ENGINE_APP" >&2
  exit 1
fi

if [ "${rebuild:-false}" = false ] && engine_is_current; then
  write_acknowledgements || exit 1
  echo "Embedded engine ready: $ENGINE_APP"
  exit 0
fi

if [ -x "$ENGINE_DIR/.briefcase-venv/bin/briefcase" ]; then
  BRIEFCASE="$ENGINE_DIR/.briefcase-venv/bin/briefcase"
elif [ -x "$ROOT_DIR/.venv/bin/briefcase" ]; then
  BRIEFCASE="$ROOT_DIR/.venv/bin/briefcase"
elif BRIEFCASE="$(command -v briefcase 2>/dev/null)"; then
  :
else
  echo "error: briefcase is not installed; activate the project virtualenv first" >&2
  exit 1
fi

BRIEFCASE_PIN="$(sed -n 's/^BRIEFCASE_VERSION=//p' "$ROOT_DIR/scripts/setup_venv.sh")"
BRIEFCASE_FOUND="$("$BRIEFCASE" --version 2>/dev/null | tail -n 1 | tr -d '[:space:]')"
echo "Building embedded engine with Briefcase $BRIEFCASE_FOUND (pinned $BRIEFCASE_PIN)"
if [ "$BRIEFCASE_FOUND" != "$BRIEFCASE_PIN" ]; then
  echo "warning: briefcase $BRIEFCASE_FOUND is not the pinned $BRIEFCASE_PIN; run scripts/setup_venv.sh" >&2
fi

# fm-bridge FIRST — before briefcase stages the source tree, because briefcase
# copies whatever is on disk at that moment. This step used to live only in
# fichero-server/scripts/build_backend_bundle.sh, which the release never
# calls, so the release path staged an empty resources/bin/ and the shipped app
# answered "fm-bridge binary not found" for every Apple Intelligence call.
"$ENGINE_DIR/scripts/build_fm_bridge.sh"

# Briefcase update refreshes code and dependencies, but not the generated app
# template (including Info.plist). Recreate only when the stamped version has
# changed; otherwise keep the much faster update/build path.
if [ -d "$ENGINE_APP" ] && ! "$ROOT_DIR/scripts/clean-embedded-engine.sh" --check-version "$ENGINE_APP" >/dev/null 2>&1; then
  echo "Recreating Briefcase app template for the stamped engine version"
  # rm -rf can hit a transient "Directory not empty" race when a concurrent
  # indexer or Briefcase subprocess has a handle open in the Python.xcframework
  # tree. A 1s pause lets the handle release; retry before treating it as a real
  # failure (a genuinely stuck file is rare, and aborting a 40-min release on a
  # one-off FS race is the kind of babysit this script exists to avoid).
  _rm_ok=0
  for _ in 1 2 3; do
    if rm -rf "$ENGINE_DIR/build/fichero_server/macos/app"; then _rm_ok=1; break; fi
    [ "$_" = 3 ] || sleep 1
  done
  [ "$_rm_ok" = 1 ] || { echo "error: could not remove $ENGINE_DIR/build/fichero_server/macos/app after 3 tries" >&2; exit 1; }
fi
(
  cd "$ENGINE_DIR"
  # When this preflight runs as an xcodebuild BUILD PHASE (a direct
  # `xcodebuild -scheme "Fichero (App Store)"`, vs release-all.sh which runs it
  # standalone), xcodebuild injects SWIFT_* build settings into the environment.
  # Briefcase's dylib arch-detection subprocess then emits
  # "Warning: unknown environment variable SWIFT_DEBUG_INFORMATION_FORMAT" onto
  # stdout, which Briefcase mis-parses as arch output → "Unable to determine
  # architectures in …/libmupdf.dylib". Briefcase's own Python build needs none
  # of these, so clear them.
  for _v in $(env | sed -n 's/^\(SWIFT_[A-Z0-9_]*\)=.*/\1/p'); do unset "$_v"; done
  # The bundle installs with uv.lock's versions as constraints, so it equals the
  # venv the tests ran against (2026-10-19: unconstrained, it took PyMuPDF 2.0
  # and five other major jumps). pyproject's requirement_installer_args reads
  # this file (create installs requirements too, so it comes first); bundle_matches_lock.py below fails on any drift.
  mkdir -p build
  uv export --frozen --all-extras --no-hashes --no-emit-project --no-emit-workspace \
    --format requirements-txt -o build/lock-constraints.txt >/dev/null
  # Briefcase installs wheels only (--only-binary :all:). A lock pin that ships only an sdist
  # (pymeeus) cannot be met, and pip once quietly downgraded convertdate to dodge it. Build
  # those pins into wheels here; requirement_installer_args finds them with --find-links.
  rm -rf build/lock-wheels && mkdir -p build/lock-wheels
  "$(dirname "$BRIEFCASE")/python" "$ROOT_DIR/scripts/bundle_matches_lock.py" --sdist-only uv.lock \
    | while read -r _pin; do
        "$(dirname "$BRIEFCASE")/python" -m pip wheel --quiet --disable-pip-version-check --no-deps -w build/lock-wheels "$_pin"
      done
  if [ ! -d "$ENGINE_DIR/build/fichero_server/macos/app" ]; then
    "$BRIEFCASE" create macOS --app fichero_server
  fi
  # -r: refresh REQUIREMENTS too. Without it a dependency added to pyproject.toml
  # never reaches the release bundle: on 2026-09-20 rdflib was added to the
  # briefcase `requires`, this script rebuilt "successfully", and the bundle
  # still had no rdflib. build_backend_bundle.sh has always passed -r; the
  # release path did not.
  "$BRIEFCASE" update macOS --app fichero_server -r
  "$BRIEFCASE" build macOS --app fichero_server
)

if [ ! -x "$ENGINE_APP/Contents/MacOS/Fichero Server" ]; then
  echo "error: Briefcase did not produce an executable engine at $ENGINE_APP" >&2
  exit 1
fi

# Absence must never read as success (2026-09-02). engine_is_current() checks
# for the staged fm-bridge, but --rebuild SKIPS engine_is_current entirely —
# which is exactly the path the release takes — so nothing verified the staged
# bundle after the build. An engine that cannot run Apple Intelligence is not a
# complete engine; say so here rather than shipping it and discovering it in
# the field.
STAGED_BRIDGE="$ENGINE_APP/Contents/Resources/app/fichero_server/resources/bin/fm-bridge"
if [ ! -x "$STAGED_BRIDGE" ]; then
  echo "error: the staged engine has no executable fm-bridge at $STAGED_BRIDGE." >&2
  echo "       Apple Intelligence and search refinement would be dead in this build." >&2
  exit 1
fi
echo "  Staged fm-bridge: $STAGED_BRIDGE"

# Kraken ships INSIDE the engine (#4959): nothing can be installed at run time
# in the sandbox. It goes in HERE, not only at release, because `briefcase
# update -r` above rebuilds app_packages from the `requires` list and so drops
# anything added afterwards; every staged engine (Dev Embedded, DMG, App Store)
# comes through this script. The step refuses a Python that does not match the
# bundle's, refuses to change a bundled distribution, and refuses a duplicate.
KRAKEN_INSTALL_PY="$("$ROOT_DIR/scripts/find_project_python.sh" "$ROOT_DIR")"
"$KRAKEN_INSTALL_PY" "$ROOT_DIR/scripts/install_kraken_into_engine_bundle.py" \
  "$ENGINE_APP/Contents/Resources/app_packages" || {
    echo "error: could not install Kraken into the staged engine." >&2
    echo "       Kraken segmentation and recognition would be unusable in this build." >&2
    exit 1
  }

# MLX ships inside the engine too (#4973, ruled 2026-10-09): local vision, OCR, text and Whisper
# models run on it, and the sandboxed app cannot build it after install. Same seam as Kraken.
# The lock's constraints too: what the lock also knows (Ultralytics' matplotlib, polars, #6675) lands at its version.
"$KRAKEN_INSTALL_PY" "$ROOT_DIR/scripts/install_mlx_into_engine_bundle.py" \
  "$ENGINE_APP/Contents/Resources/app_packages" "$ENGINE_DIR/build/lock-constraints.txt" || {
    echo "error: could not install MLX into the staged engine." >&2
    echo "       Local MLX models (vision, OCR, text, Whisper) would be unusable in this build." >&2
    exit 1
  }

# Every module the engine imports is in the bundle (2026-10-09): nothing the app runs may depend on a
# Python package, Homebrew tool or provisioning step outside it.
# The checker prints "not run:" and exits 0 for an absent bundle, which is right on a machine with none and wrong here.
[ -d "$ENGINE_APP/Contents/Resources/app_packages" ] || { echo "error: no staged bundle at $ENGINE_APP/Contents/Resources/app_packages" >&2; exit 1; }
"$KRAKEN_INSTALL_PY" "$ROOT_DIR/scripts/check_engine_imports_bundled.py" \
  "$ENGINE_APP/Contents/Resources/app_packages" || exit 1

"$KRAKEN_INSTALL_PY" "$ROOT_DIR/scripts/bundle_matches_lock.py" \
  "$ENGINE_APP/Contents/Resources/app_packages" "$ENGINE_DIR/uv.lock" || exit 1

write_acknowledgements || exit 1

# Briefcase ships .py with NO .pyc, so every import pays a full compile. This is
# not a micro-optimisation — measured on this exact bundle, same binary, only
# bytecode differing (#3940):
#
#              0 .pyc      14,530 .pyc
#   cold →     12.81s        4.37s      (-66%)
#   warm →      3.97s        0.80s      (-80%)
#
# clean-embedded-engine.sh already does the compileall AND hard-fails on zero
# .pyc; it simply was never called from here, so only build-release.sh got the
# fast engine and every preflight-built engine was 3-5x slower. Whether you got
# bytecode depended on which script you happened to run.
"$ROOT_DIR/scripts/clean-embedded-engine.sh" "$ENGINE_APP"

echo "Embedded engine ready: $ENGINE_APP"
