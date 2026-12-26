"""local.loop.stop-starts-nothing (#8562): the work a SIGTERMed loop still waits for, by name."""
from __future__ import annotations

import time

from fichero_builder import journal


def in_flight(trains, chains: dict) -> list[str]:
    """The train threads still alive and the chains not done: a stopping loop waits for these and starts nothing else."""
    return [t.name for t in trains if t is not None and t.is_alive()] + [f"check {k}" for k, f in chains.items() if k != "pool" and not f.done()]


def wait(trains, chains: dict, bound: float = 600.0) -> None:
    """Write the one `stopping` row naming what is waited for, then wait until nothing is in flight or `bound` seconds pass."""
    chains["pool"].shutdown(wait=False, cancel_futures=True)  # a check queued behind a busy worker never starts; a running one is waited for
    names = in_flight(trains(), chains)
    journal.append("loop", state="stopping", detail=f"SIGTERM: starts nothing new; waits for {', '.join(names) or 'nothing in flight'}")
    deadline = time.monotonic() + bound
    while in_flight(trains(), chains) and time.monotonic() < deadline:
        time.sleep(0.2)
