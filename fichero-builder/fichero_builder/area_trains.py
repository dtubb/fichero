"""local.train.areas-run-at-once: which areas have a train running, and which running train a landing restarts."""
from __future__ import annotations

from fichero_builder import journal, train

RESTARTED: dict = {}  # step key -> times a landing in another area cancelled its train


def on(cfg) -> bool:
    """The key is on and `by_area` makes it mean something."""
    return cfg.areas_at_once and cfg.by_area


def busy(cfg, live: set, started: dict) -> frozenset:
    """The areas with a train running now; none with the key off (it needs `by_area`)."""
    return frozenset(started[t][2] for t in live if t in started) if on(cfg) else frozenset()


def rebase(cfg, tid: str, area: str, res, live: set, started: dict, base_tid: str = "") -> None:
    """A landing in the app or other area moved the tip the other running train was built on, and its files may have changed: that
    train stops and its steps board again at once, on the new tip (its green rungs of the same tree are reused). A docs landing
    changes no file another area builds. A step is restarted this way once, so two areas cannot cancel each other for ever."""
    if base_tid or not (on(cfg) and res.landed) or area in ("", "docs"):
        return
    for other in live - {tid}:
        _t0, spec, oarea, *_ = started.get(other, (0, [], ""))
        keys = [x["key"] for x in spec]
        if oarea in ("", "docs", area) or not keys or other in train.CANCEL or any(RESTARTED.get(k, 0) for k in keys):
            continue
        RESTARTED.update({k: RESTARTED.get(k, 0) + 1 for k in keys})
        train.CANCEL[other] = lambda a=area, t=tid: f"the tip moved: {t} landed in the {a} area"
        journal.append("train", id=other, state="train-rebase", detail=f"{tid} landed in the {area} area: {other} ({oarea}) restarts on the new tip")
