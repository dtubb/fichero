#!/bin/bash
# Regenerate the Swift API client from the committed OpenAPI contract with the pinned generator.
#
#   tools/openapi-generator/regenerate.sh [OUTPUT_DIR]
#
# Reads  fichero/fichero-api-client/Sources/FicheroAPIClient/openapi.json and its openapi-generator-config.yaml,
# runs the swift-openapi-generator pinned in tools/openapi-generator/Package.swift, and writes Client.swift and
# Types.swift into OUTPUT_DIR (default: the committed Generated/ folder). scripts/check_swift_client_current.py
# calls it with a temp dir; fichero-server/scripts/sync_openapi_schema.sh calls it with none.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
SOURCES="$REPO_ROOT/fichero/fichero-api-client/Sources/FicheroAPIClient"
OUT="${1:-$SOURCES/Generated}"

mkdir -p "$OUT"
OUT="$(cd "$OUT" && pwd)"
# The generator rewrites exactly the files it emits, so a stale file from an older mode would survive: clear first.
rm -f "$OUT/Client.swift" "$OUT/Types.swift" "$OUT/Server.swift"

swift run --disable-sandbox -c release --package-path "$REPO_ROOT/tools/openapi-generator" swift-openapi-generator generate \
  --config "$SOURCES/openapi-generator-config.yaml" \
  --output-directory "$OUT" \
  "$SOURCES/openapi.json" >&2

# Generated code is not linted: the header makes a linter run on the changed files skip it.
for f in Client.swift Types.swift; do
  { printf '%s\n%s\n' '// swiftlint:disable:next blanket_disable_command' '// swiftlint:disable all'; cat "$OUT/$f"; } > "$OUT/$f.tmp" && mv "$OUT/$f.tmp" "$OUT/$f"
done
