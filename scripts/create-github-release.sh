#!/usr/bin/env bash
set -euo pipefail

# Create a GitHub release on dtubb/fichero and upload the DMG. Then update
# the appcast in the tubb.ca site repo (served at
# https://tubb.ca/apps/fichero/appcast.xml) so Sparkle can pick up the new
# version. The site's 11ty build passes **/*.xml straight through; deploying
# the site publishes the feed.
#
# Sparkle EdDSA signs the DMG via sign_update from ~/code/sparkle-tools/.
# The Ed25519 private key is read from the macOS Keychain (account "ed25519",
# service "https://sparkle-project.org") — sign_update does this by default
# when no -f/--ed-key-file is passed. The matching public key is baked into
# the app via SPARKLE_PUBLIC_ED_KEY in project.pbxproj -> Info.plist SUPublicEDKey.
#
# Usage: scripts/create-github-release.sh [--draft] [--prerelease] [--dry-run|-n]

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# Fichero.dmg = alpha (default Sparkle channel, the public download);
# Fichero-dev.dmg = dev (<sparkle:channel>dev</sparkle:channel> — only dev
# builds see it, via SparkleChannelDelegate). Both ship per release.
DMG_PATH="$ROOT_DIR/build/releases/Fichero.dmg"
DEV_DMG_PATH="$ROOT_DIR/build/releases/Fichero-dev.dmg"
source "$ROOT_DIR/scripts/tier_build_map.sh"
APP_PATH="$FICHERO_PRODUCTS_DIR/Release/Fichero.app"
STAGED_APP_PATH="$ROOT_DIR/build/releases/dmg-stage/Fichero.app"

RELEASE_REPO="dtubb/fichero"
# The appcast lives in the tubb.ca site repo, NOT in this repo (Daniel's
# 2026-08-25 ruling: tubb.ca/apps/fichero is the permanent product home).
SITE_DIR="${FICHERO_SITE_DIR:-$HOME/code/sites/tubb.ca}"
APPCAST_PATH="$SITE_DIR/apps/fichero/appcast.xml"
APPCAST_URL="https://tubb.ca/apps/fichero/appcast.xml"

# Sparkle CLI tools (downloaded tarball at ~/code/sparkle-tools/, not brew cask)
SPARKLE_BIN="${SPARKLE_BIN:-$HOME/code/sparkle-tools/bin}"
SPARKLE_KEYCHAIN_ACCOUNT=ed25519
# Private key lives in the Keychain (account "ed25519"); sign_update gets it through
# --ed-key-file <(security ...), so no key file is written and no Keychain prompt waits.

DRAFT_FLAG=""
PRERELEASE_FLAG=""
DRY_RUN=false
for arg in "$@"; do
  case $arg in
    --draft) DRAFT_FLAG="--draft" ;;
    --prerelease) PRERELEASE_FLAG="--prerelease" ;;
    --dry-run|-n) DRY_RUN=true ;;
    --help|-h) echo "Usage: $0 [--draft] [--prerelease] [--dry-run|-n]"; exit 0 ;;
  esac
done

# run_or_dry: execute a command or print it in dry-run mode.
run_or_dry() {
  if [ "$DRY_RUN" = true ]; then
    echo "[DRY RUN] would run: $*"
  else
    "$@"
  fi
}

if [ "$DRY_RUN" = true ]; then
  echo "[DRY RUN] create-github-release.sh — printing steps only, no commands executed"
  echo "[DRY RUN] DMG: $DMG_PATH"
  echo "[DRY RUN] Release repo: $RELEASE_REPO"
  echo "[DRY RUN] Appcast: $APPCAST_PATH"
fi

# ── Preflight ───────────────────────────────────────────────────────────────
if [ "$DRY_RUN" = false ]; then
  if [ ! -f "$DMG_PATH" ]; then
    echo "error: DMG not found at $DMG_PATH" >&2
    echo "Run scripts/notarize.sh first (which depends on build-release-dmg.sh)." >&2
    exit 1
  fi

  if [ -f "$DEV_DMG_PATH" ]; then
    HAVE_DEV_DMG=true
  else
    HAVE_DEV_DMG=false
    echo "warning: no dev DMG at $DEV_DMG_PATH — releasing the public DMG only." >&2
    echo "         (the dual-DMG default of release-all.sh builds both)" >&2
  fi

  if [ ! -d "$APP_PATH" ] && [ ! -d "$STAGED_APP_PATH" ]; then
    echo "error: Release app not found at $APP_PATH or $STAGED_APP_PATH" >&2
    exit 1
  fi

  CHECK_APP_PATH="$APP_PATH"
  [ -d "$STAGED_APP_PATH" ] && CHECK_APP_PATH="$STAGED_APP_PATH"
  FEED_URL=$(/usr/libexec/PlistBuddy -c 'Print :SUFeedURL' "$CHECK_APP_PATH/Contents/Info.plist")
  if [ "$FEED_URL" != "$APPCAST_URL" ]; then
    echo "error: built app SUFeedURL does not match release appcast" >&2
    echo "  built:    $FEED_URL" >&2
    echo "  expected: $APPCAST_URL" >&2
    echo "Rebuild the release app/DMG after updating SPARKLE_FEED_URL." >&2
    exit 1
  fi

  if ! command -v gh >/dev/null 2>&1; then
    echo "error: gh CLI not found — install with: brew install gh" >&2
    exit 1
  fi

  if [ ! -x "$SPARKLE_BIN/sign_update" ]; then
    echo "error: sign_update not found at $SPARKLE_BIN/sign_update" >&2
    echo "Sparkle 2.9.1 tarball should be extracted to ~/code/sparkle-tools/" >&2
    exit 1
  fi

  # Keychain key presence (metadata read only — no secret extraction, no GUI prompt).
  if ! security find-generic-password -a "$SPARKLE_KEYCHAIN_ACCOUNT" -s "https://sparkle-project.org" >/dev/null 2>&1; then
    echo "error: Sparkle Ed25519 private key not found in Keychain" >&2
    echo "  (expected generic-password: account='ed25519', service='https://sparkle-project.org')" >&2
    echo "  Generate with: $SPARKLE_BIN/generate_keys" >&2
    exit 1
  fi

  # The appcast is written into the site repo — its absence means the feed
  # update would silently go nowhere. Fail before the release, not after.
  if [ ! -d "$SITE_DIR/apps/fichero" ]; then
    echo "error: site repo not found at $SITE_DIR/apps/fichero" >&2
    echo "  (set FICHERO_SITE_DIR if the tubb.ca checkout lives elsewhere)" >&2
    exit 1
  fi
else
  echo "[DRY RUN] would check: DMG, app, gh CLI, sign_update, Sparkle keychain key"
fi

# ── Read version + sizes from built app (or use placeholders in dry-run) ────
if [ "$DRY_RUN" = false ]; then
  VERSION_APP_PATH="$APP_PATH"
  [ -d "$STAGED_APP_PATH" ] && VERSION_APP_PATH="$STAGED_APP_PATH"
  VERSION=$(/usr/libexec/PlistBuddy -c 'Print :CFBundleShortVersionString' "$VERSION_APP_PATH/Contents/Info.plist")
  BUILD=$(/usr/libexec/PlistBuddy -c 'Print :CFBundleVersion' "$VERSION_APP_PATH/Contents/Info.plist")
  DMG_SIZE=$(stat -f%z "$DMG_PATH")
  DMG_SIZE_HUMAN=$(du -h "$DMG_PATH" | cut -f1)
  if [ "$HAVE_DEV_DMG" = true ]; then
    DEV_DMG_SIZE=$(stat -f%z "$DEV_DMG_PATH")
    DEV_DMG_SIZE_HUMAN=$(du -h "$DEV_DMG_PATH" | cut -f1)
  fi
else
  # Rehearse with the version actually stamped in the project, not a placeholder,
  # so the release-notes lookup below is genuinely exercised by --dry-run.
  # #3234: the version lives ONLY in Version.xcconfig (pbxproj has no literals).
  VERSION=$(sed -nE 's/^MARKETING_VERSION = (.+)$/\1/p' \
    "$ROOT_DIR/fichero/Configs/Version.xcconfig" | head -1)
  BUILD="0"
  DMG_SIZE="0"
  DMG_SIZE_HUMAN="0B"
  # Rehearse the dual-DMG path when the dev artifact is on disk.
  if [ -f "$DEV_DMG_PATH" ]; then HAVE_DEV_DMG=true; else HAVE_DEV_DMG=false; fi
  DEV_DMG_SIZE="0"
  DEV_DMG_SIZE_HUMAN="0B"
fi
TAG="v${VERSION}"

# The channel comes from the BUILT artifact, not from how this publish was started: release-all.sh writes
# <dmg>.tier beside each DMG it builds. A dev-tier Fichero.dmg is never a channel-less public item, even on
# the two-step hand route (release-all.sh --dev, then publish-release.sh). No tier file: the env var decides.
# FICHERO_RELEASE_PUBLIC=1 (release-all.sh --public): the dev DMG IS the public download (owner 2026-11-17).
if [ "${FICHERO_RELEASE_PUBLIC:-0}" != 1 ] && [ -f "$DMG_PATH.tier" ] && [ "$(tr -d '[:space:]' < "$DMG_PATH.tier")" = "dev" ]; then
  export FICHERO_RELEASE_CHANNEL=dev
fi
# A dev-channel or --public release ships its one DMG only: drop a stray Fichero-dev.dmg BEFORE any upload.
if [ "${FICHERO_RELEASE_CHANNEL:-}" = "dev" ] || [ "${FICHERO_RELEASE_PUBLIC:-0}" = 1 ]; then HAVE_DEV_DMG=false; fi
# Only the dev build is posted, and it is posted as Fichero-dev.dmg (owner 2026-11-18): the one dev-tier DMG is
# uploaded under that name, and the appcast, the release text and the site links name it. A non-dev DMG keeps its name.
ASSET_NAME="Fichero.dmg"
if [ "${FICHERO_RELEASE_CHANNEL:-}" = "dev" ] || [ "${FICHERO_RELEASE_PUBLIC:-0}" = 1 ] \
   || { [ -f "$DMG_PATH.tier" ] && [ "$(tr -d '[:space:]' < "$DMG_PATH.tier")" = "dev" ]; }; then
  ASSET_NAME="Fichero-dev.dmg"
fi

# ── Sparkle update pre-publish readiness (#4901) ─────────────────────────────
# Fails the release (set -e) before signing/publishing anything if the new
# build can't actually reach a user: not strictly greater than the live
# feed's current maximum, already present in the feed, or a feed-URL
# mismatch. Historical facts already in the feed (duplicate listings, past
# collisions) are printed as warnings and do not fail this step.
if [ "$DRY_RUN" = false ]; then
  echo "Sparkle update pre-publish readiness check (#4901)"
  "$ROOT_DIR/scripts/check_sparkle_update_ready.py" \
    --app "$VERSION_APP_PATH" \
    --dmg "$DMG_PATH" \
    --feed-url "$APPCAST_URL"
fi

# ── Release notes for this version (Sparkle "What's New") ───────────────────
# One source of truth: the `## <VERSION>` section of RELEASE_NOTES.md, rendered
# to HTML and inlined into the appcast <description>. Inline rather than
# sparkle:releaseNotesLink so the update dialog needs no second fetch and no
# hosted URL to keep alive.
#
# A notarized build with no release-notes entry is a bug, not a convenience:
# it ships users an empty "What's New". Fail rather than paper over it.
# `markdown` ships as a transitive dep of mkdocs-material (requirements-docs.txt).
# It lives in the repo-root .venv, which a git worktree does not have — so probe
# for an interpreter that can actually import it rather than guessing a path.
PYBIN=""
for _py in "${FICHERO_PYTHON:-}" "$ROOT_DIR/.venv/bin/python" \
           "$(git -C "$ROOT_DIR" rev-parse --path-format=absolute --git-common-dir 2>/dev/null | sed 's|/\.git$||')/.venv/bin/python" \
           python3; do
  [ -n "$_py" ] || continue
  command -v "$_py" >/dev/null 2>&1 || [ -x "$_py" ] || continue
  if "$_py" -c 'import markdown' >/dev/null 2>&1; then PYBIN="$_py"; break; fi
done
if [ -z "$PYBIN" ]; then
  echo "error: no python with the 'markdown' module (needed to render Sparkle release notes)." >&2
  echo "       tried: \$FICHERO_PYTHON, \$ROOT/.venv, main-checkout .venv, python3" >&2
  echo "       fix:   pip install -r requirements-docs.txt   (or set FICHERO_PYTHON)" >&2
  [ "$DRY_RUN" = true ] || exit 1
fi

set +e
NOTES_BUNDLE="$(
  RN_VERSION="$VERSION" "${PYBIN:-python3}" - "$ROOT_DIR/RELEASE_NOTES.md" <<'PY' 2>&1
import os, re, sys
import markdown
version = os.environ["RN_VERSION"]
src = open(sys.argv[1], encoding="utf-8").read()
m = re.search(r"^## %s\s*$(.*?)(?=^## |\Z)" % re.escape(version), src, re.M | re.S)
if not m:
    sys.exit("error: RELEASE_NOTES.md has no '## %s' section — write the release "
             "entry before publishing." % version)
body = m.group(1).strip()
if not body:
    sys.exit("error: RELEASE_NOTES.md section '## %s' is empty." % version)
html = markdown.markdown(body, extensions=["extra", "sane_lists"])
print("===MARKDOWN===")
print(body)
print("===HTML===")
print(html.replace("]]>", "]]&gt;"))  # never terminate the CDATA early
PY
)"
NOTES_RC=$?
set -e

if [ "$NOTES_RC" -ne 0 ]; then
  if [ "$DRY_RUN" = true ]; then
    echo "[DRY RUN] release notes: $NOTES_BUNDLE"
    echo "[DRY RUN] a real run would ABORT here."
    NOTES_MARKDOWN="(dry run — no notes rendered)"
    NOTES_HTML="<p>(dry run — no notes rendered)</p>"
  else
    echo "$NOTES_BUNDLE" >&2
    exit 1
  fi
else
  NOTES_MARKDOWN="$(printf '%s\n' "$NOTES_BUNDLE" | awk '
    /^===MARKDOWN===$/ { capture=1; next }
    /^===HTML===$/ { capture=0 }
    capture
  ')"
  NOTES_HTML="$(printf '%s\n' "$NOTES_BUNDLE" | awk '
    /^===HTML===$/ { capture=1; next }
    capture
  ')"
  echo "Release notes: rendered '## $VERSION' from RELEASE_NOTES.md (${#NOTES_HTML} bytes of HTML)"
fi
export NOTES_HTML

echo "[1/5] Sparkle-sign DMG(s) (Ed25519 key from Keychain)"
# sign_update with no key file reads the Keychain itself and waits forever on a GUI prompt when unattended
# (#8040). The key is read here with `security` and handed over as a pipe (--ed-key-file <(...)), so no key
# file is written, and a watchdog ends a sign_update that is still waiting after SPARKLE_SIGN_TIMEOUT seconds.
sparkle_sign() {
  local out pid watchdog rc=0
  out="$(mktemp)"
  "$SPARKLE_BIN/sign_update" \
    --ed-key-file <(security find-generic-password -s https://sparkle-project.org -a "$SPARKLE_KEYCHAIN_ACCOUNT" -w) \
    "$1" >"$out" 2>&1 &
  pid=$!
  ( sleep "${SPARKLE_SIGN_TIMEOUT:-60}"; touch "$out.timeout"; kill "$pid" 2>/dev/null ) >/dev/null 2>&1 &
  watchdog=$!
  wait "$pid" || rc=$?
  kill "$watchdog" 2>/dev/null || true
  if [ -e "$out.timeout" ]; then
    echo "error: sign_update did not finish in ${SPARKLE_SIGN_TIMEOUT:-60}s: the Keychain item (service https://sparkle-project.org, account $SPARKLE_KEYCHAIN_ACCOUNT) is probably waiting on a GUI prompt nobody can answer, or is locked; unlock the Keychain or allow sign_update/security to read it, then re-run" >&2
    rm -f "$out" "$out.timeout"
    return 1
  fi
  if [ "$rc" -ne 0 ]; then
    echo "error: sign_update failed (exit $rc): $(tail -n 3 "$out")" >&2
    rm -f "$out"
    return 1
  fi
  grep -oE 'sparkle:edSignature="[^"]+"' "$out" | sed -E 's/sparkle:edSignature="([^"]+)"/\1/'
  rm -f "$out"
}
if [ "$DRY_RUN" = false ]; then
  ED_SIGNATURE=$(sparkle_sign "$DMG_PATH")
  if [ -z "$ED_SIGNATURE" ]; then
    echo "error: sign_update did not produce a signature" >&2
    exit 1
  fi
  echo "  public signature: ${ED_SIGNATURE:0:20}…"
  DEV_ED_SIGNATURE=""
  if [ "$HAVE_DEV_DMG" = true ]; then
    DEV_ED_SIGNATURE=$(sparkle_sign "$DEV_DMG_PATH")
    if [ -z "$DEV_ED_SIGNATURE" ]; then
      echo "error: sign_update did not produce a signature for the dev DMG" >&2
      exit 1
    fi
    echo "  dev signature:  ${DEV_ED_SIGNATURE:0:20}…"
  fi
else
  echo "[DRY RUN] would run: $SPARKLE_BIN/sign_update --ed-key-file <(security ...) on each DMG"
  ED_SIGNATURE="dry-run-placeholder-signature"
  DEV_ED_SIGNATURE="dry-run-placeholder-signature"
fi

# ── Create release on GitHub ────────────────────────────────────────────────
echo "[2/5] Create GitHub release on $RELEASE_REPO ($TAG, build $BUILD, $DMG_SIZE_HUMAN)"
if [ "$DRY_RUN" = true ]; then
  # A dry run only prints; a copy of the tree with no .git (the gate's) must still get to the end of it.
  RELEASE_TARGET="${RELEASE_TARGET:-$(git -C "$ROOT_DIR" rev-parse HEAD 2>/dev/null || echo "(no git checkout)")}"
else
  RELEASE_TARGET="${RELEASE_TARGET:-$(git -C "$ROOT_DIR" rev-parse HEAD)}"
fi
# GitHub rejects a target_commitish it has never seen (2026-09-01: the whole
# 2026.09.01.2 release leg died with HTTP 422 "tag_name is not a valid tag /
# target_commitish is invalid" because release-merge's stamp commit was only
# local). Fail with the fix in hand rather than let gh translate it badly.
if [ "$DRY_RUN" = false ] \
   && ! git -C "$ROOT_DIR" branch -r --contains "$RELEASE_TARGET" 2>/dev/null | grep -q .; then
  echo "error: release target $RELEASE_TARGET is not on any remote branch." >&2
  echo "       GitHub rejects unknown commits (HTTP 422). Push first:" >&2
  echo "         git push origin HEAD:main   (from the release-merge worktree)" >&2
  echo "       or set RELEASE_TARGET to a pushed commit." >&2
  exit 1
fi

# The text follows what is attached: with no Fichero-dev.dmg (the one-DMG dev run and every --public run) the dev
# build is Fichero.dmg; only a run that attaches both DMGs names Fichero-dev.dmg.
if [ "$HAVE_DEV_DMG" != true ]; then
  DOWNLOAD_LINE="Download \`$ASSET_NAME\` below (the dev build, with every feature on — expect rough edges)"
else
  DOWNLOAD_LINE="Download \`Fichero.dmg\` below (\`Fichero-dev.dmg\` is the internal build with ALL features on — expect rough edges)"
fi
RELEASE_BODY="## Installation

1. $DOWNLOAD_LINE
2. Open the DMG and drag Fichero to Applications
3. Launch Fichero

The app keeps itself up to date via Sparkle — you'll be prompted in-app when a new build is available.

## TestFlight

Mac TestFlight and the universal iPhone/iPad TestFlight build are distributed separately.
For access, contact Daniel for the current TestFlight invite.

## Release Notes

$NOTES_MARKDOWN"

if [ "$DRY_RUN" = false ]; then
  # Idempotent + retried (2026-08-20: a 541MB asset upload 400'd repeatedly
  # through gh, killing the whole step after the release row was created).
  # Create WITHOUT the asset if absent, update notes if present, then upload
  # the asset separately with retries — a re-run finishes a half-done step.
  if gh release view "$TAG" --repo "$RELEASE_REPO" >/dev/null 2>&1; then
    echo "  Release $TAG exists — updating notes"
    gh release edit "$TAG" --repo "$RELEASE_REPO" \
      --title "Fichero $VERSION" --notes "$RELEASE_BODY"
  else
    gh release create "$TAG" \
      --repo "$RELEASE_REPO" \
      --title "Fichero $VERSION" \
      --notes "$RELEASE_BODY" \
      --target "$RELEASE_TARGET" \
      $DRAFT_FLAG \
      $PRERELEASE_FLAG
  fi
  upload_asset() {
    # Idempotent + retried per asset (see comment above).
    local path="$1" name="${2:-$(basename "$1")}"
    if [ "$name" != "$(basename "$path")" ]; then  # posted under another name: a clone (no copy of the bytes) beside it
      mkdir -p "$(dirname "$path")/upload"
      rm -f "$(dirname "$path")/upload/$name"
      cp -c "$path" "$(dirname "$path")/upload/$name" 2>/dev/null || cp "$path" "$(dirname "$path")/upload/$name"
      path="$(dirname "$path")/upload/$name"
    fi
    if gh release view "$TAG" --repo "$RELEASE_REPO" --json assets \
        --jq '.assets[].name' 2>/dev/null | grep -qx "$name"; then
      echo "  $name asset already present"
      return 0
    fi
    local upload_attempt
    for upload_attempt in 1 2 3 4 5; do
      if gh release upload "$TAG" "$path" --repo "$RELEASE_REPO" --clobber; then
        return 0
      fi
      echo "  $name upload attempt $upload_attempt failed; retrying in $((upload_attempt * 60))s" >&2
      sleep $((upload_attempt * 60))
    done
    echo "error: $name asset upload failed after 5 attempts" >&2
    exit 1
  }
  upload_asset "$DMG_PATH" "$ASSET_NAME"
  if [ "$HAVE_DEV_DMG" = true ]; then
    upload_asset "$DEV_DMG_PATH"
  fi
else
  echo "[DRY RUN] would run: gh release create $TAG --repo $RELEASE_REPO --target $RELEASE_TARGET --title \"Fichero $VERSION\" $DRAFT_FLAG $PRERELEASE_FLAG"
fi

# FICHERO_RELEASE_CHANNEL=dev: the one DMG is dev-tier (the daily --dev release), so its item goes on the
# dev channel and no channel-less public item is written; a stray Fichero-dev.dmg is not shipped beside it
# (HAVE_DEV_DMG is cleared above, before the upload).
MAIN_ITEM_ARGS=()
MAIN_TITLE_SUFFIX=""
if [ "${FICHERO_RELEASE_CHANNEL:-}" = "dev" ]; then
  MAIN_ITEM_ARGS=(--channel dev)
  MAIN_TITLE_SUFFIX=" (dev)"
  HAVE_DEV_DMG=false
fi
RELEASE_URL="https://github.com/$RELEASE_REPO/releases/download/${TAG}/$ASSET_NAME"
if [ "$DRY_RUN" = true ]; then echo "[DRY RUN] would post the DMG as $ASSET_NAME: $RELEASE_URL"; fi
DEV_RELEASE_URL="https://github.com/$RELEASE_REPO/releases/download/${TAG}/Fichero-dev.dmg"
PUB_DATE=$(date -R)

# ── Update appcast.xml (in the tubb.ca site repo) ───────────────────────────
echo "[3/5] Update appcast.xml"

# The feed is never written from a behind checkout (#8040: a stale checkout dropped the 2026.12.14 item).
sync_site_checkout() {
  if git -C "$SITE_DIR" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    if ! git -C "$SITE_DIR" pull --ff-only; then
      echo "error: $SITE_DIR cannot fast-forward to its upstream (behind with local commits, diverged, or no upstream); fix the checkout, then re-run: the appcast is not written from a behind checkout" >&2
      return 1
    fi
  fi
}

if [ "$DRY_RUN" = false ]; then
  sync_site_checkout || exit 1
  # Ensure the channel skeleton exists, then insert this release's <item>(s)
  # as the first children — one insert path for seed and update alike. The
  # public (alpha) item is channel-less (every install sees it); the dev item carries
  # <sparkle:channel>dev</sparkle:channel>, which only dev builds accept
  # (SparkleChannelDelegate).
  if ! grep -q "<channel>" "$APPCAST_PATH" 2>/dev/null; then
    cat > "$APPCAST_PATH" <<APPCAST
<?xml version="1.0" encoding="utf-8"?>
<rss version="2.0" xmlns:sparkle="http://www.andymatuschak.org/xml-namespaces/sparkle">
    <channel>
        <title>Fichero Updates</title>
        <link>https://tubb.ca/apps/fichero/</link>
        <description>Appcast feed for Fichero Sparkle updates.</description>
        <language>en</language>
    </channel>
</rss>
APPCAST
  fi

  # Idempotent upsert (#4901, release.update.appcast-item-insert-is-idempotent):
  # an item matching sparkle:version, shortVersionString, AND channel with
  # this release is REPLACED in place, so a retried/re-run of ONE of these
  # two calls converges instead of appending a duplicate <item>. Channel is
  # part of that identity on purpose: the public and dev calls below share
  # the SAME $BUILD/$VERSION by design (one release, two channels) and
  # differ only by --channel — matching on version+short-version alone
  # would make the second (dev) call replace the item the first (public)
  # call just wrote. Extracted to a pure, unit-tested function in
  # appcast_upsert.py — see fichero-server/tests/unit/scripts/
  # test_appcast_upsert.py — since this script itself is never run in CI.
  # NOTES_HTML is read from the environment inside appcast_upsert.py (already
  # exported above): multi-line HTML has no clean CLI-arg form.
  "$ROOT_DIR/scripts/appcast_upsert.py" "$APPCAST_PATH" \
    --title "Fichero $VERSION$MAIN_TITLE_SUFFIX" \
    --pub-date "$PUB_DATE" \
    --version "$BUILD" \
    --short-version "$VERSION" \
    --enclosure-url "$RELEASE_URL" \
    --enclosure-length "$DMG_SIZE" \
    --ed-signature "$ED_SIGNATURE" \
    ${MAIN_ITEM_ARGS[@]+"${MAIN_ITEM_ARGS[@]}"}
  if [ "$HAVE_DEV_DMG" = true ]; then
    "$ROOT_DIR/scripts/appcast_upsert.py" "$APPCAST_PATH" \
      --title "Fichero $VERSION (dev)" \
      --pub-date "$PUB_DATE" \
      --channel dev \
      --version "$BUILD" \
      --short-version "$VERSION" \
      --enclosure-url "$DEV_RELEASE_URL" \
      --enclosure-length "$DEV_DMG_SIZE" \
      --ed-signature "$DEV_ED_SIGNATURE"
  fi

  echo "  Updated: $APPCAST_PATH"

  # Commit the feed in the site repo (COMMIT-ONLY — deploying/pushing the site
  # is Daniel's step; the feed is not live until the site deploys).
  if git -C "$SITE_DIR" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    git -C "$SITE_DIR" add "apps/fichero/appcast.xml"
    if ! git -C "$SITE_DIR" diff --cached --quiet; then
      git -C "$SITE_DIR" commit -m "appcast: Fichero $VERSION (build $BUILD)"
      echo "  Committed in site repo — DEPLOY tubb.ca to publish the feed."
    fi
  else
    echo "  warning: $SITE_DIR is not a git repo — appcast written but not committed" >&2
  fi
else
  echo "[DRY RUN] would: update $APPCAST_PATH and commit it in $SITE_DIR"
fi

cd "$ROOT_DIR"

echo "[4/5] Tag source repo"
if [ "$DRY_RUN" = false ]; then
  if git ls-remote --exit-code --tags origin "refs/tags/$TAG" >/dev/null 2>&1; then
    echo "  Remote tag $TAG already exists, skipping"
  elif git rev-parse "$TAG" >/dev/null 2>&1; then
    echo "  Tag $TAG already exists in source repo, skipping"
  else
    git tag -a "$TAG" -m "Fichero $VERSION (build $BUILD)"
    git push origin "$TAG"
  fi
else
  echo "[DRY RUN] would run: git tag -a $TAG + git push origin $TAG"
fi

echo "[5/5] Done"
echo
echo "Release:  https://github.com/$RELEASE_REPO/releases/tag/$TAG"
echo "Appcast:  $APPCAST_URL"
echo "DMG (alpha): $DMG_PATH ($DMG_SIZE_HUMAN)"
if [ "$HAVE_DEV_DMG" = true ]; then
  echo "DMG (dev):  $DEV_DMG_PATH ($DEV_DMG_SIZE_HUMAN)"
fi
