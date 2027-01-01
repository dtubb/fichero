"""[queue].workers and [loop].lanes of harness.toml (#8702): the loop reads them on every tick, so a changed count takes effect at the next
tick with no restart. `live` and `live_lanes` are those reads for the loop: a file that does not parse keeps the count the loop had and is
one `loop` row. `tick` sets the chain pool's cap: growing starts new slots at the next tick; shrinking lets running chains finish and
starts none above the cap (the chain gate counts `cap - running`).

#9403: with `[queue].workers_max` set, `scaled` moves the writer count itself, at most one step per STEP_GAP_S, between MIN_WORKERS and
`workers_max`: one down when the 15-minute load is over the ceiling (the land Mac's `[machines]` `load_ceiling`, LOAD_CEILING by default) or swap is over
SWAP_PCT_MAX, or a runner is unreachable; one up after CALM_S under half the ceiling. The count lives in SCALE (memory); harness.toml is
never written, and editing its `workers` starts the scale again from the file. Without `workers_max` the file's count is used as is."""
from __future__ import annotations

import os
import time
import tomllib
from pathlib import Path

from fichero_builder import journal


def workers(root) -> int:
    f = Path(root) / "harness.toml"
    return int(tomllib.loads(f.read_text()).get("queue", {}).get("workers", 1)) if f.is_file() else 1


MIN_WORKERS = 2
STEP_GAP_S = 600        # one step in either direction per this long
CALM_S = 900            # the load stays under half the ceiling this long before one more writer
LOAD_CEILING = 30.0     # the 15-minute load ceiling when the land machine sets no `load_ceiling` (the iMac's)
SWAP_PCT_MAX = 85.0
SCALE: dict = {}        # the loop's own count: {"file": the file's count when it began, "n", "last": time of the last step, "calm": since when calm}


def load15() -> float:
    return os.getloadavg()[2]


def pressure() -> dict:
    """{swap_pct (None when unread), down: names of runners whose latest row is unreachable}; read only when a step is allowed."""
    from fichero_builder import budget, check_tool
    return {"swap_pct": budget.swap_pct(), "down": sorted(k for k, r in check_tool.runner_rows().items() if r.get("reachable") is False)}


def scaled(root, now: float, load=load15, press=pressure) -> int | None:
    """The writer count the loop has set itself, or None when `[queue].workers_max` is absent, the file is absent or its `workers` is 0
    (no new start). Each change is one `loop` row `workers-scaled` with its reason."""
    f = Path(root) / "harness.toml"
    if not f.is_file():
        SCALE.clear()
        return None
    doc = tomllib.loads(f.read_text())
    q, file_n = doc.get("queue", {}), int(doc.get("queue", {}).get("workers", 1))
    if "workers_max" not in q or file_n == 0:
        SCALE.clear()
        return None
    top = max(MIN_WORKERS, int(q["workers_max"]))
    land = next((m for m in doc.get("machines", {}).values() if isinstance(m, dict) and m.get("role") == "land"), {})
    ceiling = float(land.get("load_ceiling", LOAD_CEILING))  # the land Mac's, whose load is read
    if SCALE.get("file") != file_n:
        SCALE.clear()
        SCALE.update(file=file_n, n=min(top, max(MIN_WORKERS, file_n)), last=None, calm=None)
    n, l15 = SCALE["n"], load()
    calm = l15 < ceiling / 2
    SCALE["calm"] = (SCALE["calm"] if SCALE["calm"] is not None else now) if calm else None
    if SCALE["last"] is not None and now - SCALE["last"] < STEP_GAP_S:
        return n  # swap and runners are not read inside the hold
    p = press()
    why = (f"load15 {l15:g} over the ceiling {ceiling:g}" if l15 > ceiling else
           f"swap {p['swap_pct']:g}% over {SWAP_PCT_MAX:g}%" if (p.get("swap_pct") or 0) > SWAP_PCT_MAX else
           f"{', '.join(p['down'])} unreachable" if p.get("down") else "")
    if why and n > MIN_WORKERS:
        new = n - 1
    elif not why and calm and now - SCALE["calm"] >= CALM_S and n < top:
        new, why = n + 1, f"load15 {l15:g} under half the ceiling for {CALM_S // 60} min"
    else:
        return n
    SCALE.update(n=new, last=now)
    journal.append("loop", state="workers-scaled", detail=f"{n} -> {new}: {why}")
    return new


def slots(root, lanes_n: int, override: int | None = None) -> int:
    """How many sessions the loop may run at once: one per lane at least, but `[queue].workers = 0` is no new start at all.
    `override`: the count `scaled` set in place of the file's."""
    w = workers(root) if override is None else override
    return 0 if w == 0 else max(w, lanes_n)


def _read(root, table: str, key: str, current: int, state: str, parse) -> int:
    """The harness.toml value through `parse`, or `current` with one `loop` row when the file does not parse (a wrong type too)."""
    try:
        return parse(root)
    except (OSError, ValueError, TypeError, AttributeError, tomllib.TOMLDecodeError) as e:
        journal.append("loop", state=state, detail=f"[{table}].{key}: {e}"[:300])
        return current


def live(root, lanes_n: int, current: int, now: float | None = None, follow: bool = False) -> int:
    """`follow`: queue.follow_capacity owns the count (`[loop].lanes_max` is set), so `scaled` does not also move it."""
    return _read(root, "queue", "workers", current, "workers-refused",
                 lambda r: slots(r, lanes_n, None if follow else scaled(r, time.time() if now is None else now)))


def live_lanes(root, current: int) -> int:
    f = Path(root) / "harness.toml"
    return _read(root, "loop", "lanes", current, "lanes-refused",
                 lambda r: max(1, int(tomllib.loads(f.read_text()).get("loop", {}).get("lanes", current))) if f.is_file() else current)


def tick(root, chains: dict | None, lanes_n: int, workers_n: int, lanes_flag: bool = False, now: float | None = None, follow: bool = False) -> tuple[int, int]:
    """`lanes_flag`: `--lanes` was given on the command line; it wins over [loop].lanes for the life of the loop (#8702 review)."""
    if not lanes_flag:
        lanes_n = live_lanes(root, lanes_n)
    if chains is not None:
        chains["pool"]._max_workers = lanes_n
    return lanes_n, live(root, lanes_n, workers_n, now, follow)
