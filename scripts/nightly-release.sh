#!/usr/bin/env bash
# Usage: scripts/nightly-release.sh   (no arguments; run it again to resume a failed run)
#
# nightly-release.sh — the nightly dev release in one command (spec: release.nightly.* in
# docs/contributor_manual/specs/harness/release-and-versioning.md; #6665). It is `builder release` on integration:
# the stages, the journal and the resume live in fichero-builder/fichero_builder/release_run.py (one runner).
# Run it on the Pro, the only Mac with a Developer ID. Env: FICHERO_NIGHTLY_TEXT_TO (the owner's handle),
# FICHERO_NIGHTLY_* (free-list paths, see release_run.machine_list), FICHERO_BUILDER_STATE (the journal dir).
set -uo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
case "${1:-}" in
  --help|-h) sed -n '2,/^set -uo/p' "${BASH_SOURCE[0]}" | sed -e '$d' -e 's/^# \{0,1\}//'; exit 0 ;;
  "") ;;
  *) echo "error: unknown argument '$1' (this script takes none)" >&2; exit 2 ;;
esac
PY="$("$ROOT/scripts/find_project_python.sh" "$ROOT")" || exit 1
cd "$ROOT/fichero-builder" && PYTHONPATH=. exec "$PY" -m fichero_builder release --root "$ROOT" --branch integration --merge-branch integration \
  ${FICHERO_BUILDER_STATE:+--state "$FICHERO_BUILDER_STATE"} --run "${FICHERO_NIGHTLY_RUN:-$(date +%Y-%m-%d)}"
