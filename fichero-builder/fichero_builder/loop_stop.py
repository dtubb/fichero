"""local.loop.stop-starts-nothing (#8562): the work a SIGTERMed loop still waits for, by name."""
from __future__ import annotations


def in_flight(trains, chains: dict) -> list[str]:
    """The train threads still alive and the chains not done: a stopping loop waits for these and starts nothing else."""
    return [t.name for t in trains if t is not None and t.is_alive()] + [f"check {k}" for k, f in chains.items() if k != "pool" and not f.done()]
