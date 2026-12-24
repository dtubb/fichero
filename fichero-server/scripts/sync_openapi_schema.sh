#!/bin/bash
set -e

# Sync OpenAPI schema from fichero-server into the Swift package imported by the SwiftUI app.
# Run from repo root: ./fichero-server/scripts/sync_openapi_schema.sh
#
# INTERPRETER: set FICHERO_PYTHON_BIN to the venv that has the engine
# editable-installed, or activate it first. Otherwise the fallback chain below
# may pick a partially-installed env, whose placeholder version silently
# rewrites info.version across all four committed openapi.json copies (#4199):
#
#   FICHERO_PYTHON_BIN=/path/to/.venv/bin/python ./fichero-server/scripts/sync_openapi_schema.sh
#
# A backwards version move now ABORTS the sync before anything is copied.

if [ "${1:-}" = "-h" ] || [ "${1:-}" = "--help" ]; then
  sed -n '4,15p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
  exit 0
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
API_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
REPO_ROOT="$(cd "$API_ROOT/.." && pwd)"

if [ -n "${FICHERO_PYTHON_BIN:-}" ] && [ -x "${FICHERO_PYTHON_BIN}" ]; then
  PYTHON_BIN="${FICHERO_PYTHON_BIN}"
elif [ -n "${VIRTUAL_ENV:-}" ] && [ -x "${VIRTUAL_ENV}/bin/python" ]; then
  PYTHON_BIN="${VIRTUAL_ENV}/bin/python"
elif [ -x "$API_ROOT/.venv/bin/python" ]; then
  # #4199: this env is routinely a partial install whose placeholder version
  # poisons info.version. Kept in the chain (it is correct on some machines)
  # but never silently — the version guard below is the actual gate.
  PYTHON_BIN="$API_ROOT/.venv/bin/python"
  echo "⚠️  Using fichero-server/.venv — if the engine is not installed there," >&2
  echo "   set FICHERO_PYTHON_BIN to the venv holding the editable install." >&2
elif [ -x "$REPO_ROOT/.venv/bin/python" ]; then
  PYTHON_BIN="$REPO_ROOT/.venv/bin/python"
else
  PYTHON_BIN="python3"
fi

cd "$REPO_ROOT"

NEW_SCHEMA="$API_ROOT/tests/contracts/openapi.json"
NEW_ENDPOINTS="$API_ROOT/tests/contracts/endpoints.json"

# The export rewrites NEW_SCHEMA in place, so the committed version has to be
# captured BEFORE it runs — and restored if the guard trips, or the abort
# would leave behind exactly the corruption it exists to prevent.
PREV_SCHEMA=""
PREV_ENDPOINTS=""
if [ -f "$NEW_SCHEMA" ]; then
  PREV_SCHEMA="$(mktemp "${TMPDIR:-/tmp}/openapi-prev.XXXXXX")"  # a template with X's: GNU mktemp refuses `-t openapi-prev`
  cp "$NEW_SCHEMA" "$PREV_SCHEMA"
  # The export writes a SECOND artifact beside the schema: `endpoints.json`,
  # the simplified list Swift validates against. The abort path restored the
  # schema and re-baked the identity but left this one holding the REJECTED
  # export -- so "nothing was copied downstream" was still not quite true, one
  # file over. Same #5047 shape, one artifact later.
  if [ -f "$NEW_ENDPOINTS" ]; then
    PREV_ENDPOINTS="$(mktemp "${TMPDIR:-/tmp}/endpoints-prev.XXXXXX")"
    cp "$NEW_ENDPOINTS" "$PREV_ENDPOINTS"
  fi
  trap 'rm -f "$PREV_SCHEMA" "$PREV_ENDPOINTS"' EXIT
fi

PYTHONPATH="$API_ROOT/src" FICHERO_FEATURE_TIER=dev "$PYTHON_BIN" "$API_ROOT/scripts/export_openapi_schema.py"

if [ -n "$PREV_SCHEMA" ]; then
  if ! "$PYTHON_BIN" "$SCRIPT_DIR/check_openapi_version_regression.py" \
      --previous "$PREV_SCHEMA" --current "$NEW_SCHEMA"; then
    # #5047: the export already baked both contract identities from the REJECTED
    # bytes. Restoring the schema without re-baking would leave the engine and the
    # client both claiming a contract that was just rolled back — and every
    # remaining guard would still report green, which is the #5046 shape.
    #
    # Order matters, and got this wrong once. Re-bake FROM THE SAVED COPY, and
    # restore the schema LAST. Baking from "$NEW_SCHEMA" after restoring it meant
    # the abort path re-invoked the exporter with the file it had just repaired as
    # both input and output — safe only because the real exporter happens to
    # return early on --bake-identity-from without writing. That is a promise the
    # exporter never made. Restoring last needs no such promise: whatever the
    # exporter does, the committed contract is the saved bytes when this exits.
    PYTHONPATH="$API_ROOT/src" "$PYTHON_BIN" "$API_ROOT/scripts/export_openapi_schema.py" \
      --bake-identity-from "$PREV_SCHEMA" >&2 \
      || echo "⚠️  Could not re-bake the contract identity; it may describe the rejected schema." >&2
    cp "$PREV_SCHEMA" "$NEW_SCHEMA"
    [ -n "$PREV_ENDPOINTS" ] && cp "$PREV_ENDPOINTS" "$NEW_ENDPOINTS"
    echo "↩︎  Restored the previous schema and endpoint list; nothing was copied downstream." >&2
    exit 1
  fi
fi

PYTHONPATH="$API_ROOT/src" "$PYTHON_BIN" "$API_ROOT/scripts/generate_openapi_cli.py"
# The MCP tools come from the same contract (#5453); scripts/check_mcp_generated_current.py fails if skipped.
PYTHONPATH="$API_ROOT/src" "$PYTHON_BIN" "$API_ROOT/scripts/generate_openapi_mcp.py"
DEST_SCHEMA="$REPO_ROOT/fichero/fichero-api-client/Sources/FicheroAPIClient/openapi.json"
DOCS_SCHEMA="$REPO_ROOT/docs/contributor_manual/api-reference/openapi.json"

# Keep the PUBLISHED API-reference schema fresh, independently of the Swift
# fast path below. The docs copy has no generator/build step, so nothing else
# refreshes it — and the Swift bindings can be current while it has silently
# drifted (it was ~11 KB stale before this). Do it unconditionally, before the
# fast-path exit, so a no-op Swift sync still refreshes the docs copy.
# ponytail: plain cmp+cp, no build.
if [ ! -f "$DOCS_SCHEMA" ] || ! cmp -s "$NEW_SCHEMA" "$DOCS_SCHEMA"; then
  cp "$NEW_SCHEMA" "$DOCS_SCHEMA"
  echo "↻ Refreshed published API-reference schema (docs/contributor_manual/api-reference/openapi.json)"
fi

# Fast path: if the freshly-exported schema is byte-identical to what the
# Swift package already has, the committed generated client is current too —
# no copy, no regeneration. Saves the generator run on the common no-op case.
# Slow path runs only when the engine routes actually changed.
#
# This makes the sync safe to run on EVERY build (no --skip-openapi-sync
# flag needed), eliminating the silent-stale-bindings class of bug that
# 31fc4141 and the page_content decode bug (today) both stemmed from.
dest_changed=0
GENERATED_CLIENT="$REPO_ROOT/fichero/fichero-api-client/Sources/FicheroAPIClient/Generated"
if [ ! -f "$DEST_SCHEMA" ] || ! cmp -s "$NEW_SCHEMA" "$DEST_SCHEMA" \
    || [ ! -f "$GENERATED_CLIENT/Client.swift" ] || [ ! -f "$GENERATED_CLIENT/Types.swift" ]; then
  dest_changed=1
fi

if [ "$dest_changed" -eq 0 ]; then
  echo "✅ OpenAPI schema unchanged — Swift bindings already current (fast path)"
  exit 0
fi

if [ "$dest_changed" -eq 1 ]; then
  echo "↻ OpenAPI schema changed — regenerating the Swift client"
  cp "$NEW_SCHEMA" "$DEST_SCHEMA"
fi

# The Swift client is committed output of the pinned generator (tools/openapi-generator): rewrite it in this run,
# next to the CLI and MCP surfaces. scripts/check_swift_client_current.py fails when it is skipped.
"$REPO_ROOT/tools/openapi-generator/regenerate.sh"

echo "✅ Synced backend OpenAPI schema and regenerated the Swift client (fichero-api-client/Generated)"
