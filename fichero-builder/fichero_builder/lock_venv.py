"""#7766: a runner's pytest rungs run in a venv synced from the commit's own uv.lock, so a step that adds a dependency imports it in red-on-base.

One venv per lock hash under `<gate>/lockvenv`: the gate venv's packages (its test plugins stay), then `uv export --frozen --extra dev`
of the lock on top, never the project itself. Built IN PLACE under a per-hash lock file (created exclusively) (two rungs of one ladder ask for the same
venv at once; the second waits and reuses it), marked `.ok` last, and only the newest KEEP are kept. Guard rungs still use the gate venv."""
from __future__ import annotations

import shlex
import time

from fichero_builder import journal

KEEP = 3
WAIT_S = 3
WAIT_TRIES = 600  # 30 min; a lock file older than STALE_MIN is a killed build's and is taken over
STALE_MIN = 40


def script(py: str, gate: str, lock: str) -> str:
    """Shell that prints the python of the venv for `lock`; any failed step exits non-zero with its output."""
    q = shlex.quote
    return f"""set -e; L={q(lock)}; D={q(gate)}/lockvenv; V=$D/$(shasum "$L" | cut -c1-12); export PATH="$HOME/.local/bin:/opt/homebrew/bin:$PATH"
H=miss; [ -f "$V/.ok" ] && H=hit
mkdir -p "$D"; G=0; n=0
while [ ! -f "$V/.ok" ]; do
  if (set -C; : > "$V.lock") 2>/dev/null; then G=1; break; fi
  find "$V.lock" -maxdepth 0 -mmin +{STALE_MIN} -exec rm -rf {{}} + 2>/dev/null || true
  n=$((n+1)); if [ $n -gt {WAIT_TRIES} ]; then echo "timed out waiting for $V.lock" >&2; exit 1; fi; sleep {WAIT_S}
done
if [ $G = 1 ]; then
  trap 'rm -rf "$V.lock"' EXIT
  if [ ! -f "$V/.ok" ]; then
    rm -rf "$V"; uv venv -q --python {q(py)} "$V"
    uv pip freeze --python {q(py)} > "$V.pins"; uv pip install -q --python "$V/bin/python" -r "$V.pins"
    (cd "$(dirname "$L")" && uv export --frozen --extra dev --no-emit-project --no-hashes -q -o "$V.req")
    uv pip install -q --python "$V/bin/python" -r "$V.req"; rm -f "$V.pins" "$V.req"; touch "$V/.ok"
    ls -t "$D" | grep -v '[.]lock$' | tail -n +{KEEP + 1} | while read -r old; do rm -rf "$D/$old"; done
  fi
fi
echo "LOCKVENV=$H"
echo "$V/bin/python"
"""


def python_status(ssh, host: str, py: str, gate: str, lock: str) -> tuple[str, str]:
    """(python, status) for `lock` on `host`: status is "hit" (the venv was already built), "miss" (this sync built it) or "off" (no lock: `py` as it is).
    OSError with the reason when the sync fails (an outage, never a red)."""
    if not lock:
        return py, "off"
    r = ssh(host, script(py, gate, lock), 1800 + WAIT_S * WAIT_TRIES)
    out = r.stdout.decode().strip().splitlines()
    if r.returncode or len(out) < 2 or not out[-1].startswith("/") or out[-2] not in ("LOCKVENV=hit", "LOCKVENV=miss"):
        raise OSError(f"{host}: the lock venv could not be synced from {lock}: {r.stderr.decode(errors='replace').strip()[-300:]}")
    return out[-1], out[-2].removeprefix("LOCKVENV=")


def python(ssh, host: str, py: str, gate: str, lock: str) -> str:
    """The venv python for `lock` on `host` (built there if new); see python_status."""
    return python_status(ssh, host, py, gate, lock)[0]


def python_journaled(ssh, host: str, py: str, gate: str, lock: str, train: str) -> str:
    """python_status, and one `lock-venv` ci row per sync (cache hit or miss, the wall time it took): the Python hit rate the metrics count (#9315)."""
    t0 = time.monotonic()
    path, status = python_status(ssh, host, py, gate, lock)
    if status != "off":
        journal.append("ci", state="lock-venv", train=train, host=host, cache=status, seconds=round(time.monotonic() - t0, 1))
    return path
