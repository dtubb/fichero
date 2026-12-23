#!/bin/bash
# Nightly local language bench (#8272): every ground-truth set, read by this Mac's own readers through Fichero's CLI, one history
# row per set appended beside the sets. Not a train rung: the scheduler that runs the nightly calls this, and a set that got worse
# makes it exit 1. GT_SETS and GT_HISTORY override the defaults.
set -euo pipefail
cd "$(dirname "$0")/.."
sets="${GT_SETS:-/Volumes/FicheroDev/fichero-gate/kraken-exp/gt/sets}"
history="${GT_HISTORY:-$(dirname "$sets")/language_bench_history.jsonl}"
exec "${PYTHON:-python3}" -m fichero_server.evaluation.language_bench --sets "$sets" --history "$history" --mode local "$@"
