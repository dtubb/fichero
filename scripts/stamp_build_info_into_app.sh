#!/usr/bin/env bash
set -euo pipefail

# Stamp the build's identity into the app's Info.plist (#7107), so About, Save Logs for Support and Settings
# can say which build ran even when Version.xcconfig is stale:
#   FicheroBuildSHA            short commit of HEAD ("unknown" outside a git checkout)
#   FicheroBuildBranch         branch name ("HEAD" when detached)
#   FicheroBuildDate           UTC build time, ISO 8601
#   FicheroBuildDirty          YES when tracked files differ from HEAD, else NO
#   FicheroBuildConfiguration  the Xcode configuration (Dev Local, Dev Embedded, App Store, Release, ...)
#
# Usage: stamp_build_info_into_app.sh <Info.plist> <configuration>

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
APP_PLIST="${1:?usage: $0 <Info.plist> <configuration>}"
CONFIGURATION="${2:?usage: $0 <Info.plist> <configuration>}"

if [ ! -f "$APP_PLIST" ]; then
  echo "error: no Info.plist at $APP_PLIST — build info not stamped" >&2
  exit 1
fi

set_key() {
  /usr/libexec/PlistBuddy -c "Set :$1 $2" "$APP_PLIST" 2>/dev/null \
    || /usr/libexec/PlistBuddy -c "Add :$1 string $2" "$APP_PLIST"
}

SHA="$(git -C "$ROOT_DIR" rev-parse --short=10 HEAD 2>/dev/null || echo unknown)"
BRANCH="$(git -C "$ROOT_DIR" rev-parse --abbrev-ref HEAD 2>/dev/null || echo unknown)"
if git -C "$ROOT_DIR" diff-index --quiet HEAD -- 2>/dev/null; then DIRTY=NO; else DIRTY=YES; fi

set_key FicheroBuildSHA "$SHA"
set_key FicheroBuildBranch "$BRANCH"
set_key FicheroBuildDate "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
set_key FicheroBuildDirty "$DIRTY"
set_key FicheroBuildConfiguration "$CONFIGURATION"
echo "  Build info stamp: $SHA on $BRANCH, dirty=$DIRTY, $CONFIGURATION"
