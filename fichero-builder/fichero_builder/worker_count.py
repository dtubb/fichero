"""[queue].workers and [loop].lanes of harness.toml (#8702): the loop reads them on every tick, so a changed count takes effect at the next
tick with no restart. `live` and `live_lanes` are those reads for the loop: a file that does not parse keeps the count the loop had and is
one `loop` row. `tick` sets the chain pool's cap: growing starts new slots at the next tick; shrinking lets running chains finish and
starts none above the cap (the chain gate counts `cap - running`)."""
from __future__ import annotations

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
