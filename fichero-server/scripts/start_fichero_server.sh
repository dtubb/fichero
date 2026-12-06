#!/bin/bash
set -e

# Start backend with optional OpenAPI sync/validation.
# Run from repo root: ./fichero-server/scripts/start_fichero_server.sh [--no-sync|--fast|--reload]

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
API_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
REPO_ROOT="$(cd "$API_ROOT/.." && pwd)"

if [ -n "${FICHERO_PYTHON_BIN:-}" ] && [ -x "${FICHERO_PYTHON_BIN}" ]; then
  PYTHON_BIN="${FICHERO_PYTHON_BIN}"
elif [ -x "$API_ROOT/.venv/bin/python" ]; then
  # Prefer project-local venv over any externally activated environment.
  PYTHON_BIN="$API_ROOT/.venv/bin/python"
elif [ -x "$REPO_ROOT/.venv/bin/python" ]; then
  PYTHON_BIN="$REPO_ROOT/.venv/bin/python"
elif [ -n "${VIRTUAL_ENV:-}" ] && [ -x "${VIRTUAL_ENV}/bin/python" ]; then
  PYTHON_BIN="${VIRTUAL_ENV}/bin/python"
else
  PYTHON_BIN="python3"
fi

print_help() {
  echo "Usage: $0 [--no-sync] [--fast] [--reload] [--uds[=/path]]"
  echo
  echo "Refuses to start without FICHERO_BASE_PATH (a scratch folder). The owner alone runs on the real app"
  echo "state on purpose, with FICHERO_ALLOW_REAL_STATE=1 set by hand."
  echo "Default starts uvicorn without reload so the real app DuckDB is opened"
  echo "by one process only. Use --reload only with an isolated/test database."
  echo "--uds serves the engine on a Unix-domain socket (dev fast loop)."
  echo "  Default socket = the app container's tmp/fichero.sock — the SAME"
  echo "  path the 'Fichero (Dev Local)' scheme dials via"
  echo "  FICHERO_FORCE_UDS_PATH (#4222). Override with --uds=/path or"
  echo "  FICHERO_UDS_PATH. A Dev Embedded app spawns its OWN engine on this"
  echo "  socket — quit it first (pgrep -fl 'Fichero Server')."
}

# --help answers before anything runs: it needs no Python, so it works wherever the script can be read.
for arg in "$@"; do
  case $arg in --help|-h) print_help; exit 0 ;; esac
done

# A dev engine never takes the owner's real libraries for its state (runtime.dev-engine-refuses-real-data).
PYTHONPATH="$API_ROOT/src" "$PYTHON_BIN" -m fichero_server.security.real_data_guard "${FICHERO_BASE_PATH:-}" || exit 1

SYNC_OPENAPI=true
SKIP_VALIDATION=false
RELOAD=false
UDS_MODE=false

for arg in "$@"; do
  case $arg in
    --no-sync) SYNC_OPENAPI=false ;;
    --fast) SYNC_OPENAPI=false; SKIP_VALIDATION=true ;;
    --reload) RELOAD=true ;;
    # Dev fast loop: serve the engine on a plaintext AF_UNIX socket (no TCP,
    # no TLS) that a Debug app adopts via FICHERO_FORCE_UDS_PATH. Skips the
    # remote-access/TLS prep below. `--uds=/path` overrides the socket path.
    --uds) UDS_MODE=true ;;
    --uds=*) UDS_MODE=true; FICHERO_UDS_PATH="${arg#--uds=}" ;;
    --help|-h) print_help; exit 0 ;;
  esac
done

# #5493: never start an engine that will fail its jobs. A stale per-worktree
# fichero-server/.venv (picked before the canonical ~/code/fichero/.venv) lacked
# kraken, spaCy + its models and iso639, so recipe runs failed while the engine
# looked healthy. One python call checks every distribution requirements.txt
# names, plus the dev-only runtime the canonical dev venv also carries (kraken;
# see requirements.txt's DEV NOTE), and refuses with the fixes. CI only:
# FICHERO_SKIP_VENV_CHECK=1.
if [ "${FICHERO_SKIP_VENV_CHECK:-}" != "1" ]; then
  if ! "$PYTHON_BIN" "$SCRIPT_DIR/dev_venv_preflight.py" "$API_ROOT/requirements.txt" kraken; then
    exit 1
  fi
fi

# Default dev UDS socket = the app container's tmp/fichero.sock, i.e. the path
# the Dev Local scheme's FICHERO_FORCE_UDS_PATH dials (CD 2026-09-18: the old
# /tmp/fichero.sock default meant "backend running but app won't connect",
# #4222). Still under the AF_UNIX sun_path (~104B) limit for normal home
# paths; override with FICHERO_UDS_PATH or --uds=/path if yours is longer.
FICHERO_UDS_PATH="${FICHERO_UDS_PATH:-$HOME/Library/Containers/app.fichero.fichero/Data/tmp/fichero.sock}"
# Same rule as EngineConfig.udsSocketPath: over 104 BYTES falls back to fichero.sock in our own 0700 /tmp/fichero-<uid>.
if [ "$(printf %s "$FICHERO_UDS_PATH" | wc -c | tr -d ' ')" -gt 104 ] && [ "$FICHERO_UDS_PATH" = "$HOME/Library/Containers/app.fichero.fichero/Data/tmp/fichero.sock" ]; then
  FALLBACK_DIR="/tmp/fichero-$(id -u)"
  FICHERO_UDS_PATH="$FALLBACK_DIR/fichero.sock"
  mkdir -p -m 700 "$FALLBACK_DIR"
  if [ -L "$FALLBACK_DIR" ] || [ "$(stat -f '%u %Lp' "$FALLBACK_DIR")" != "$(id -u) 700" ]; then
    echo "error: $FALLBACK_DIR must be a 0700 directory owned by you" >&2; exit 1
  fi
fi
if [ "${UDS_MODE:-false}" = true ]; then mkdir -p "$(dirname "$FICHERO_UDS_PATH")"; fi

DEFAULTS_REMOTE_ENABLED=false
DEFAULTS_PUBLIC_BASE_URL=""
DEFAULTS_TAILNET_URL=""
DEFAULTS_BONJOUR_ENABLED=false
DEFAULTS_MULTIUSER_ENABLED=""
if command -v defaults >/dev/null 2>&1; then
  if [ "$(defaults read app.fichero.fichero fichero.remote_access.enabled 2>/dev/null || echo 0)" = "1" ]; then
    DEFAULTS_REMOTE_ENABLED=true
  fi
  DEFAULTS_PUBLIC_BASE_URL="$(defaults read app.fichero.fichero fichero.remote_access.public_base_url 2>/dev/null || true)"
  DEFAULTS_TAILNET_URL="$(defaults read app.fichero.fichero fichero.remote_access.tailnet_url 2>/dev/null || true)"
  if [ "$(defaults read app.fichero.fichero fichero.remote_access.bonjour_enabled 2>/dev/null || echo 0)" = "1" ]; then
    DEFAULTS_BONJOUR_ENABLED=true
  fi
  DEFAULTS_MULTIUSER_ENABLED="$(defaults read app.fichero.fichero fichero.multiuser.enabled 2>/dev/null || true)"
fi

if [ -z "${FICHERO_MULTIUSER:-}" ] && [ -n "$DEFAULTS_MULTIUSER_ENABLED" ]; then
  case "$(printf '%s' "$DEFAULTS_MULTIUSER_ENABLED" | tr '[:upper:]' '[:lower:]')" in
    1|true|yes|on) FICHERO_MULTIUSER=1 ;;
    0|false|no|off) FICHERO_MULTIUSER=0 ;;
  esac
fi

if [ "$UDS_MODE" != true ] && [ -z "${FICHERO_TLS_CERTFILE:-}" ] && [ -z "${FICHERO_TLS_KEYFILE:-}" ]; then
  # Restore persisted Share/remote-access URL when no env override is set.
  if [ -z "${FICHERO_PUBLIC_BASE_URL:-}" ] && [ "$DEFAULTS_REMOTE_ENABLED" = true ] && [ -n "$DEFAULTS_PUBLIC_BASE_URL" ]; then
    FICHERO_PUBLIC_BASE_URL="$DEFAULTS_PUBLIC_BASE_URL"
  fi
  if [ -z "${FICHERO_TAILNET_URL:-}" ] && [ -n "$DEFAULTS_TAILNET_URL" ]; then
    FICHERO_TAILNET_URL="$DEFAULTS_TAILNET_URL"
    export FICHERO_TAILNET_URL
  fi

  # PHASE 1 (#2603): default to loopback binding. The legacy raw-LAN bind via
  # macOS defaults (macbook-pro-m1.local) is no longer the default; remote
  # access remains available when FICHERO_PUBLIC_BASE_URL is passed explicitly
  # (Phase 2 will wire Tailscale serve here instead of raw LAN).
  if [ -n "${FICHERO_PUBLIC_BASE_URL:-}" ]; then
    PREPARE_URL="$FICHERO_PUBLIC_BASE_URL"
    PREPARE_ALLOW_LOOPBACK=false
  else
    PREPARE_URL="https://127.0.0.1:8765"
    PREPARE_ALLOW_LOOPBACK=true
  fi
  TLS_MANIFEST="$(
    PYTHONPATH="$API_ROOT/src" "$PYTHON_BIN" - "$PREPARE_URL" "$PREPARE_ALLOW_LOOPBACK" "${FICHERO_LAN_HOST:-}" <<'PY'
import sys
from fichero_server.security.remote_access_tls import material_manifest_json, prepare_remote_access_tls

public_base_url = sys.argv[1]
allow_loopback = sys.argv[2] == "true"
lan_host = sys.argv[3].strip()
material = prepare_remote_access_tls(
    public_base_url,
    allow_loopback=allow_loopback,
    # Name loopback too, as the app's --prepare-remote-access does: the host's own CLI and MCP
    # dial 127.0.0.1 and verify by hostname (#5320).
    subject_alt_hosts=[*([lan_host] if lan_host else []), *([] if allow_loopback else ["127.0.0.1", "localhost"])],
)
print(material_manifest_json(material))
PY
  )"
  FICHERO_TLS_CERTFILE="$(
    "$PYTHON_BIN" -c 'import json, sys; print(json.loads(sys.stdin.read())["certificate_path"])' <<<"$TLS_MANIFEST"
  )"
  FICHERO_TLS_KEYFILE="$(
    "$PYTHON_BIN" -c 'import json, sys; print(json.loads(sys.stdin.read())["key_path"])' <<<"$TLS_MANIFEST"
  )"
  FICHERO_TLS_SPKI_HASH="$(
    "$PYTHON_BIN" -c 'import json, sys; print(json.loads(sys.stdin.read())["spki_pin"])' <<<"$TLS_MANIFEST"
  )"
  export FICHERO_TLS_CERTFILE FICHERO_TLS_KEYFILE FICHERO_TLS_SPKI_HASH
  if [ -n "${FICHERO_PUBLIC_BASE_URL:-}" ]; then
    export FICHERO_MULTIUSER="${FICHERO_MULTIUSER:-1}" FICHERO_PUBLIC_BASE_URL
    if [ "$DEFAULTS_BONJOUR_ENABLED" = true ]; then
      export FICHERO_ENABLE_BONJOUR="${FICHERO_ENABLE_BONJOUR:-1}"
    fi
  else
    export FICHERO_MULTIUSER="${FICHERO_MULTIUSER:-0}"
  fi
  if command -v defaults >/dev/null 2>&1; then
    # #4227: the canonical key is fichero.server.host; the app still falls back
    # to the pre-rename fichero.engine.host, so scrub BOTH (deleting only one
    # would let the fallback resurrect the stale plain-HTTP host).
    for HOST_KEY in fichero.server.host fichero.engine.host; do
      EXISTING_ENGINE_HOST="$(defaults read app.fichero.fichero "$HOST_KEY" 2>/dev/null || true)"
      if [[ "$EXISTING_ENGINE_HOST" == http://127.* ]] ||
         [[ "$EXISTING_ENGINE_HOST" == http://localhost:* ]] ||
         [[ "$EXISTING_ENGINE_HOST" == "http://[::1]"* ]] ||
         [[ "$EXISTING_ENGINE_HOST" == "http://[0:0:0:0:0:0:0:1]"* ]]; then
        defaults delete app.fichero.fichero "$HOST_KEY" 2>/dev/null || true
      fi
    done
    # PHASE 1 (#2603): clear every stored SPKI pin key before writing fresh
    # ones. A regenerated cert must not leave stale advertised vs client
    # pins behind for any previously used bind URL.
    "$PYTHON_BIN" - <<'PY'
import plistlib
import subprocess
import sys

try:
    xml = subprocess.check_output(
        ["defaults", "export", "app.fichero.fichero", "-"],
        text=True,
        stderr=subprocess.DEVNULL,
    )
    plist = plistlib.loads(xml.encode("utf-8"))
except Exception:
    plist = {}

prefixes = (
    "fichero.remote_access.advertised_spki_pin|",
    "fichero.remote_access.client_spki_pin|",
)
for key in list(plist.keys()):
    if any(key.startswith(prefix) for prefix in prefixes):
        subprocess.run(
            ["defaults", "delete", "app.fichero.fichero", key],
            check=False,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
PY
    defaults write app.fichero.fichero "fichero.remote_access.client_spki_pin|https://127.0.0.1:8765" \
      -string "$FICHERO_TLS_SPKI_HASH"
    defaults write app.fichero.fichero "fichero.remote_access.advertised_spki_pin|https://127.0.0.1:8765" \
      -string "$FICHERO_TLS_SPKI_HASH"
    if [ -n "${FICHERO_LAN_HOST:-}" ]; then
      defaults write app.fichero.fichero "fichero.remote_access.client_spki_pin|https://$FICHERO_LAN_HOST:8765" \
        -string "$FICHERO_TLS_SPKI_HASH"
      defaults write app.fichero.fichero "fichero.remote_access.advertised_spki_pin|https://$FICHERO_LAN_HOST:8765" \
        -string "$FICHERO_TLS_SPKI_HASH"
    fi
    if [ "$PREPARE_URL" != "https://127.0.0.1:8765" ]; then
      defaults write app.fichero.fichero "fichero.remote_access.client_spki_pin|$PREPARE_URL" \
        -string "$FICHERO_TLS_SPKI_HASH"
      defaults write app.fichero.fichero "fichero.remote_access.advertised_spki_pin|$PREPARE_URL" \
        -string "$FICHERO_TLS_SPKI_HASH"
    fi
  fi
fi

if [ -n "${FICHERO_TLS_CERTFILE:-}" ] || [ -n "${FICHERO_TLS_KEYFILE:-}" ]; then
  if [ -z "${FICHERO_TLS_CERTFILE:-}" ] || [ -z "${FICHERO_TLS_KEYFILE:-}" ]; then
    echo "FICHERO_TLS_CERTFILE and FICHERO_TLS_KEYFILE must both be set."
    exit 1
  fi
fi

FICHERO_DEBUG_APP_BUNDLE_ID="${FICHERO_DEBUG_APP_BUNDLE_ID:-app.fichero.fichero}"
FICHERO_APP_BUNDLE_ID="${FICHERO_APP_BUNDLE_ID:-${FICHERO_DEBUG_APP_BUNDLE_ID}}"
export FICHERO_APP_BUNDLE_ID
export FICHERO_DEBUG_APP_BUNDLE_ID
# #4400: every engine is accountable to an owner. A script-launched engine
# watches the shell that invoked this script ($PPID — NOT $$, which after the
# UDS branch's `exec` would be the engine itself), so closing that terminal
# takes the engine with it instead of leaving an immortal process holding the
# socket and serving hours-old code. An explicit FICHERO_PARENT_PID wins.
#
# FICHERO_PARENT_PID=none opts out, for a launcher that detaches on purpose (the
# Xcode pre-action, dev-uds-engine.sh, #5298): its subshell exits at once, so
# watching it killed the engine within 5 s and left a dead socket behind. The
# engine then logs its UNSUPERVISED warning; that dev engine runs with --reload.
if [ "${FICHERO_PARENT_PID:-}" = "none" ]; then
  unset FICHERO_PARENT_PID
else
  export FICHERO_PARENT_PID="${FICHERO_PARENT_PID:-$PPID}"
fi
PYTHONPATH="$API_ROOT/src" "$PYTHON_BIN" - <<'PY'
import os

from fichero_server.api.auth import prepare_app_bootstrap_token_for_launch

prepare_app_bootstrap_token_for_launch(
    app_id=os.environ.get("FICHERO_APP_BUNDLE_ID", "app.fichero.fichero"),
)
PY

# Dev UDS fast loop: serve on the Unix-domain socket via the uvicorn CLI so
# `--reload` (backend hot-reload) works — it watches only the engine src. No
# TCP, no TLS; a Debug app adopts it over FICHERO_FORCE_UDS_PATH. UDS requests
# are trusted as owner, so no bootstrap-token dance. Skips openapi sync +
# model validation for a fast inner loop.
if [ "$UDS_MODE" = true ]; then
  export FICHERO_UDS_PATH
  export FICHERO_MULTIUSER="${FICHERO_MULTIUSER:-0}"
  export FICHERO_FEATURE_TIER="${FICHERO_FEATURE_TIER:-dev}"
  rm -f "$FICHERO_UDS_PATH"
  RELOAD_ARGS=()
  if [ "$RELOAD" = true ]; then
    RELOAD_ARGS=(--reload --reload-dir "$API_ROOT/src")
  fi
  # This branch execs uvicorn directly, so it never reaches start_backend.py's
  # banner. Print the same three facts here — what bound, where, and what a
  # client must be set to — because the app's "Failed to connect" cannot say
  # which transport it tried (#4222).
  echo "Starting Fichero engine on unix:$FICHERO_UDS_PATH (reload=$RELOAD, no TCP, no TLS)"
  PYTHONPATH="$API_ROOT/src" "$PYTHON_BIN" -c '
import sys
from fichero_server.api.transport_diagnostics import describe_transport, transport_banner
path = sys.argv[1]
print(transport_banner(describe_transport(uds_path=path), uds_path=path))
' "$FICHERO_UDS_PATH"
  exec env PYTHONPATH="$API_ROOT/src" "$PYTHON_BIN" -m uvicorn \
    fichero_server.api.uds_transport:app --uds "$FICHERO_UDS_PATH" \
    --ws websockets-sansio "${RELOAD_ARGS[@]}"
fi

if [ "$SYNC_OPENAPI" = true ]; then
  "$API_ROOT/scripts/sync_openapi_schema.sh"
fi

if [ "$SKIP_VALIDATION" = false ]; then
  "$PYTHON_BIN" "$API_ROOT/scripts/validate_model_sync.py"
fi

export FICHERO_FEATURE_TIER="${FICHERO_FEATURE_TIER:-dev}"
export FICHERO_VALIDATE_MODELS=1
if [ "$RELOAD" = true ]; then
  PYTHONPATH="$API_ROOT/src" "$PYTHON_BIN" "$API_ROOT/scripts/start_backend.py" --reload
else
  PYTHONPATH="$API_ROOT/src" "$PYTHON_BIN" "$API_ROOT/scripts/start_backend.py"
fi
