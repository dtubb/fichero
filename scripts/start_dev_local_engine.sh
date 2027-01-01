#!/bin/zsh
# Start (or restart) the dev engine the "Fichero (Dev Local)" Xcode scheme dials, from THIS checkout.
# The Dev Local app runs this itself when nothing answers on the socket at launch (#7104), passing
# FICHERO_PARENT_PID so the engine exits with the app; by hand it is the same restart. UDS only, on the
# container socket.
#
#   scripts/start_dev_local_engine.sh                 # restart on the current checkout's code
#   scripts/start_dev_local_engine.sh --print-python  # print the Python it would use, start nothing
#   scripts/start_dev_local_engine.sh --stop          # stop the engine this script started, start nothing
#   scripts/start_dev_local_engine.sh --print-roots   # print the library roots it would allow, start nothing
#   curl -s --unix-socket "$SOCK" http://localhost/api/health
#
# Base state is a scratch folder (~/Fichero Dev Test/state), never the real libraries. Allowed project
# roots (#7104, the owner's ruling): Dev Test, the test corpus ($FICHERO_TEST_CORPUS, default ~/Fichero Test Corpus: #9504),
# ~/Fichero Projects and ~/Fichero, so Dev Local opens
# the real libraries; plus any FICHERO_LIBRARY_ALLOWED_ROOTS the caller has (a scheme or xcconfig widens, never
# narrows); plus each line of ROOTS_FILE, which the app's "Allow" on a refused library adds to. Every start (the app, dev_engine.sh, by hand) comes here,
# so all get the same roots. Model store is the shared ~/Library/Application Support/Fichero.
# The engine starts through `python -m fichero_server` (main()); its output is appended to the log, never truncated.
# Each run of this script appends one line there first: start or stop, the checkout, the caller's pid and program
# name (never its arguments), the app's pid and what became of the previous engine (#6532).
# Log: ~/code/fichero-worktrees/.devlogs/dev_engine.log
set -u
ROOT=${0:A:h:h}
SOCK="$HOME/Library/Containers/app.fichero.fichero/Data/tmp/fichero.sock"
LOG="$HOME/code/fichero-worktrees/.devlogs/dev_engine.log"; mkdir -p "${LOG:h}"
# Python, the first that runs: FICHERO_PYTHON_BIN, this checkout's venv, then the gate venv beside this
# checkout or beside the main one a worktree belongs to (on the M4, /Volumes/Fichero Dev Disk/fichero-gate).
MAIN=$(git -C "$ROOT" rev-parse --path-format=absolute --git-common-dir 2>/dev/null)
PY=""
for candidate in "${FICHERO_PYTHON_BIN:-}" "$ROOT/fichero-server/.venv/bin/python" \
    "$ROOT/../fichero-gate/venv/bin/python" "${MAIN:+${MAIN:h}/../fichero-gate/venv/bin/python}"; do
  [ -n "$candidate" ] && "$candidate" -c '' 2>/dev/null && { PY=$candidate; break; }
done
if [ -z "$PY" ]; then
  print -r -- "start_dev_local_engine.sh: no working Python (tried FICHERO_PYTHON_BIN, fichero-server/.venv," \
    "../fichero-gate/venv). Set FICHERO_PYTHON_BIN to the engine venv's python." | tee -a "$LOG" >&2
  exit 1
fi
[ "${1:-}" = "--print-python" ] && { print -r -- "$PY"; exit 0; }
BASE="$HOME/Fichero Dev Test/state"
# Added to, never replaced: ~/.zshenv on the owner's Macs exports FICHERO_LIBRARY_ALLOWED_ROOTS=$TMPDIR in every zsh.
CORPUS="${FICHERO_TEST_CORPUS:-$HOME/Fichero Test Corpus}"  # the test corpus root, the one setting the corpus readers share (#9504)
ROOTS="$HOME/Fichero Dev Test:$CORPUS:$HOME/Fichero Projects:$HOME/Fichero"
ROOTS="$ROOTS${FICHERO_LIBRARY_ALLOWED_ROOTS:+:$FICHERO_LIBRARY_ALLOWED_ROOTS}"
ROOTS_FILE="$HOME/Fichero Dev Test/allowed_library_roots"
[ -f "$ROOTS_FILE" ] && while IFS= read -r extra; do [ -n "$extra" ] && ROOTS="$ROOTS:$extra"; done < "$ROOTS_FILE"
[ "${1:-}" = "--print-roots" ] && { print -r -- "$ROOTS"; exit 0; }
PIDFILE="$SOCK.pid"  # the engine this script started on this socket, not other lanes' engines
old=$(cat "$PIDFILE" 2>/dev/null); previous="none"
# Only a process whose command line is a fichero_server engine is signalled: a stale pid file's number may belong to anything.
if [ -n "$old" ] && kill -0 "$old" 2>/dev/null && ps -o command= -p "$old" | grep -qF -- "-m fichero_server"; then
  kill "$old"; for i in {1..15}; do kill -0 "$old" 2>/dev/null || break; sleep 1; done
  kill -0 "$old" 2>/dev/null && { kill -9 "$old"; sleep 2; }   # SIGTERM can be ignored while it drains
  previous="pid $old, stopped by this run"
elif [ -n "$old" ]; then
  previous="pid $old, not running as an engine before this run"
fi
rm -f "$PIDFILE"
# One line per run, so a restart nobody remembers asking for names its caller (#6532).
[ "${1:-}" = "--stop" ] && act=stop || act=start
print -r -- "$(date '+%Y-%m-%d %H:%M:%S') start_dev_local_engine: $act from $ROOT; caller pid $PPID ($(ps -o comm= -p $PPID));" \
  "app pid ${FICHERO_PARENT_PID:-none}; previous engine: $previous" >> "$LOG"
[ "${1:-}" = "--stop" ] && exit 0
rm -f "$SOCK"; mkdir -p "${SOCK:h}"  # the container tmp exists only once a sandboxed build has run on this Mac
PYTHONPATH="$ROOT/fichero-server/src" "$PY" -m fichero_server.security.real_data_guard "$BASE" || exit 1  # never real data
cd "$ROOT" && env OBJC_DISABLE_INITIALIZE_FORK_SAFETY=YES FICHERO_APP_BUNDLE_ID=app.fichero.fichero FICHERO_DEBUG_APP_BUNDLE_ID=app.fichero.fichero \
  FICHERO_FEATURE_TIER=dev FICHERO_MULTIUSER=0 FICHERO_PYTHON_BIN="$PY" \
  FICHERO_BASE_PATH="$BASE" FICHERO_UDS_PATH="$SOCK" FICHERO_ENGINE_LOG_PATH="$LOG" \
  FICHERO_LIBRARY_ALLOWED_ROOTS="$ROOTS" \
  FICHERO_MODEL_STORE_ROOT="$HOME/Library/Application Support/Fichero" PYTHONPATH="$ROOT/fichero-server/src" \
  "$PY" -c 'import subprocess,sys; open(sys.argv[2], "w").write(str(subprocess.Popen(sys.argv[3:], stdout=open(sys.argv[1], "a"), stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True).pid))' \
  "$LOG" "$PIDFILE" "$PY" -m fichero_server
# Its own session: it outlives whatever started it (a terminal, or Xcode's Run pre-action via dev_engine.sh).
for i in {1..60}; do curl -s -o /dev/null --max-time 2 --unix-socket "$SOCK" http://localhost/api/health && break; sleep 1; done
curl -s --max-time 5 --unix-socket "$SOCK" http://localhost/api/health | cut -c1-160; echo
