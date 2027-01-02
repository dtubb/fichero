"""[queue].workers and [loop].lanes of harness.toml (#8702): the loop reads them on every tick, so a changed count takes effect at the next
tick with no restart. `live` and `live_lanes` are those reads for the loop: a file that does not parse keeps the count the loop had and is
one `loop` row. `tick` sets the chain pool's cap: growing starts new slots at the next tick; shrinking lets running chains finish and
starts none above the cap (the chain gate counts `cap - running`)."""
from __future__ import annotations

import os
import tomllib
from pathlib import Path

from fichero_builder import journal


def workers(root) -> int:
    f = Path(root) / "harness.toml"
    return int(tomllib.loads(f.read_text()).get("queue", {}).get("workers", 1)) if f.is_file() else 1


def slots(root, lanes_n: int) -> int:
    """How many sessions the loop may run at once: one per lane at least, but `[queue].workers = 0` is no new start at all."""
    w = workers(root)
    return 0 if w == 0 else max(w, lanes_n)


def _read(root, table: str, key: str, current: int, state: str, parse) -> int:
    """The harness.toml value through `parse`, or `current` with one `loop` row when the file does not parse (a wrong type too)."""
    try:
        return parse(root)
    except (OSError, ValueError, TypeError, AttributeError, tomllib.TOMLDecodeError) as e:
        journal.append("loop", state=state, detail=f"[{table}].{key}: {e}"[:300])
        return current


def live(root, lanes_n: int, current: int) -> int:
    return _read(root, "queue", "workers", current, "workers-refused", lambda r: slots(r, lanes_n))


def live_lanes(root, current: int) -> int:
    f = Path(root) / "harness.toml"
    return _read(root, "loop", "lanes", current, "lanes-refused",
                 lambda r: max(1, int(tomllib.loads(f.read_text()).get("loop", {}).get("lanes", current))) if f.is_file() else current)


def tick(root, chains: dict | None, lanes_n: int, workers_n: int, lanes_flag: bool = False) -> tuple[int, int]:
    """`lanes_flag`: `--lanes` was given on the command line; it wins over [loop].lanes for the life of the loop (#8702 review)."""
    if not lanes_flag:
        lanes_n = live_lanes(root, lanes_n)
    if chains is not None:
        chains["pool"]._max_workers = lanes_n
    return lanes_n, live(root, lanes_n, workers_n)


# #9403: the writer count follows the machine. With `[queue].workers_max` set, `queue.follow_capacity` also takes one writer off when the
# 15-minute load is over the land machine's ceiling, swap is over SWAP_PCT_MAX or a runner is unreachable, and puts one on only when the
# 15-minute load average (already the last 15 minutes) is under half the ceiling; it never goes under MIN_WORKERS or over `workers_max`
# (when `[loop].lanes_max` is set, that is the cap instead), and these two rules move it at most once per STEP_GAP_S. harness.toml is never written.
MIN_WORKERS = 2
STEP_GAP_S = 600
LOAD_CEILING = 30.0  # the 15-minute load ceiling when the land machine sets no `load_ceiling` (the iMac's)
SWAP_PCT_MAX = 85.0
LAST = [0.0]         # when follow_capacity last moved the count for one of these rules (set by `stepped`)
LABELS = ("load15", "swap85", "unreachable", "room")  # not `swap`: that label is the older swap-tight rule, which leaves the gap alone


def load15() -> float:
    return os.getloadavg()[2]


def pressure() -> dict:
    """{swap_pct (None when unread), down: names of runners whose latest row is unreachable}; read only when a step is allowed."""
    from fichero_builder import budget, check_tool
    return {"swap_pct": budget.swap_pct(), "down": sorted(k for k, r in check_tool.runner_rows().items() if r.get("reachable") is False)}


def workers_max(root) -> int:
    """`[queue].workers_max`; 0 (these rules off) when absent, no harness.toml, or `[queue].workers` is 0 (0 means no new start: no floor)."""
    f = Path(root) / "harness.toml"
    q = tomllib.loads(f.read_text()).get("queue", {}) if f.is_file() else {}
    return 0 if q.get("workers", 1) == 0 else int(q.get("workers_max", 0))


def _ceiling(root) -> float:
    """The land machine's `load_ceiling` (machines.declared, the one `[machines]` reader); LOAD_CEILING when none declares role land."""
    from fichero_builder import machines
    land = next((m for m in machines.declared(tomllib.loads((Path(root) / "harness.toml").read_text())) if m.role == "land"), None)
    return land.load_ceiling if land else LOAD_CEILING


def pressure_why(root, now: float) -> str:
    """Why one writer comes off ("" when none): the 15-minute load over the ceiling, swap over SWAP_PCT_MAX or an unreachable runner.
    "" too when `workers_max` is unset or the last step was under STEP_GAP_S ago (swap and runners are not read then). Pure: `stepped` records a step.
    These stay beside follow_capacity's own rules because they answer other questions: `load15` is the machine's absolute 15-minute load against
    the land machine's declared ceiling, where `per_core` is the 1-minute load per core against LOAD_PER_CORE_MAX; the 85% is swap as a share of
    its total, where `budget.swap_tight` reads MB in use against SWAP_MB_MAX with memory pressure."""
    if not workers_max(root) or now - LAST[0] < STEP_GAP_S:
        return ""
    ceiling, l15 = _ceiling(root), load15()
    p = pressure() if l15 <= ceiling else {}
    why = (f"load15: {l15:g} over the ceiling {ceiling:g}" if l15 > ceiling else
           f"swap85: {p['swap_pct']:g}% over {SWAP_PCT_MAX:g}%" if (p.get("swap_pct") or 0) > SWAP_PCT_MAX else
           f"unreachable: {', '.join(p['down'])}" if p.get("down") else "")
    return why


def calm(root, now: float) -> bool:
    """True when one writer may go on: `workers_max` is unset (no extra rule), or the 15-minute load is under half the ceiling and the last
    step was STEP_GAP_S or more ago (pure: `stepped` records a step)."""
    if not workers_max(root):
        return True
    return now - LAST[0] >= STEP_GAP_S and load15() < _ceiling(root) / 2


def stepped(reason: str, now: float) -> None:
    """follow_capacity moved the count for `reason` (its label or the text with its detail): the gap of these rules starts when it is one of
    LABELS (a `room` step is one of them, the others' own rules leave the gap alone)."""
    if reason.split(":")[0] in LABELS:
        LAST[0] = now
