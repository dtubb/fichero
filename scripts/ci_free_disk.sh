#!/bin/bash
# Free disk on a hosted macOS runner before a Swift build restores its cache (#8489).
# Usage: scripts/ci_free_disk.sh [keep-simulators]
# Removes every Xcode but the selected one (a symlink is never followed; the selected one is compared by its real path),
# Android, .NET, GHCup, the tool cache's CodeQL/Go/PyPy, the Homebrew and CoreSimulator caches, and, unless the first
# argument is `keep-simulators` (an iOS Simulator build), every simulator device and runtime: a macOS build and its tests
# never boot one. Best effort: it never fails the job. Prints the free GB before and after, appends them to the job summary,
# and writes `free=<GB>` to $GITHUB_OUTPUT when set.
set -u
free_gb() { df -g / | awk 'NR==2 {print $4}'; }
before="$(free_gb)"
# #9184: the cleanup costs 2-3 minutes; a runner that already has room (the xcode-27 image starts near 42 GB) skips it
min="${CI_FREE_DISK_MIN_GB:-30}"
if [ "${before:-0}" -ge "$min" ]; then
  echo "free disk: ${before} GB, at least ${min} GB: no cleanup"
  [ -n "${GITHUB_STEP_SUMMARY:-}" ] && echo "- free disk: ${before} GB (no cleanup, at least ${min} GB)" >> "$GITHUB_STEP_SUMMARY"
  [ -n "${GITHUB_OUTPUT:-}" ] && echo "free=${before}" >> "$GITHUB_OUTPUT"
  exit 0
fi
keep="$(cd "$(xcode-select -p)/../.." 2>/dev/null && pwd -P)"
for app in /Applications/Xcode*.app; do
  [ -d "$app" ] && [ ! -L "$app" ] && [ -n "$keep" ] && [ "$(cd "$app" && pwd -P)" != "$keep" ] && sudo rm -rf "$app" &
done
tools="${RUNNER_TOOL_CACHE:-$HOME/hostedtoolcache}"
for d in "$HOME/Library/Android" "$HOME/.android" /usr/local/share/dotnet "$HOME/.dotnet" "$HOME/.ghcup" \
         "$tools/CodeQL" "$tools/go" "$tools/PyPy" "$HOME/Library/Caches/Homebrew" \
         "$HOME/Library/Developer/CoreSimulator/Caches"; do
  [ -e "$d" ] && sudo rm -rf "$d" &
done
if [ "${1:-}" != "keep-simulators" ]; then
  xcrun simctl shutdown all >/dev/null 2>&1 || true
  xcrun simctl delete all >/dev/null 2>&1 || true
  xcrun simctl runtime delete all >/dev/null 2>&1 || true
fi
wait || true
after="$(free_gb)"
echo "free disk: ${before} GB -> ${after} GB"
[ -z "${GITHUB_STEP_SUMMARY:-}" ] || echo "- free disk: ${before} GB at the start, ${after} GB after the clean-up" >> "$GITHUB_STEP_SUMMARY"
[ -z "${GITHUB_OUTPUT:-}" ] || echo "free=$after" >> "$GITHUB_OUTPUT"
exit 0
