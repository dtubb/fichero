#!/usr/bin/env bash
# Fails when the project python cannot run mkdocs, which the release's Site row (deploy-site.sh) needs (#8495).
# Usage: scripts/check_site_mkdocs.sh <project python>
set -euo pipefail
PY="${1:?usage: check_site_mkdocs.sh <project python>}"
if ! "$PY" -m mkdocs --version >/dev/null 2>&1; then
  echo "error: mkdocs is missing from $PY, so the Site row would fail." >&2
  echo "       Run scripts/setup_venv.sh (it installs requirements-docs.txt), then re-run." >&2
  exit 1
fi
