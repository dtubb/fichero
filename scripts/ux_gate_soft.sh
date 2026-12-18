#!/bin/bash
# The UX gate, report-only (#8044) until it has run green on the iMac. FICHERO_UX_GATE_CMD is an argument list (split on spaces, no
# quoting) that runs scripts/ux_gate.sh in the fichero-ux session. Unset, or exit 2 (not the fichero-ux user): "SKIPPED". Exit 1: reported, not
# blocking. Always exits 0.
cmd="${FICHERO_UX_GATE_CMD:-}"
if [ -z "$cmd" ]; then
  echo "UX gate: SKIPPED (no fichero-ux session)"; exit 0
fi
# shellcheck disable=SC2086
$cmd; rc=$?
case "$rc" in
  0) echo "UX gate: GREEN" ;;
  2) echo "UX gate: SKIPPED (no fichero-ux session)" ;;
  *) echo "UX gate: RED (exit $rc), reported and not blocking yet" >&2 ;;
esac
exit 0
