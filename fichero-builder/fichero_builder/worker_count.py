"""[queue].workers of harness.toml (#8702): the loop reads it on every tick, so a raised count starts its slots at the next tick with no
restart. `live` is that read for the loop: a file that does not parse keeps the count the loop had and is one `loop` row."""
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


def live(root, lanes_n: int, current: int) -> int:
    try:
        return slots(root, lanes_n)
    except (OSError, ValueError, tomllib.TOMLDecodeError) as e:
        journal.append("loop", state="workers-refused", detail=str(e)[:300])
        return current
