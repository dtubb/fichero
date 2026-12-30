"""local.train.lone-step-leaves-early (#8217): which waiting steps ride together, and when a lone one leaves."""
from __future__ import annotations


from typing import TYPE_CHECKING, Callable

from fichero_builder import train_areas

if TYPE_CHECKING:
    from fichero_builder.train import Cfg

GATHERING = ("checking", "reviewing")  # a step in its check now: minutes from waiting for a train


def near(waiting: list, lanes: list, ours: Callable[[dict], bool], by_area: bool) -> list:
    """The steps of other lanes in their check or review now that would ride with `waiting`: by area, only a same or unclassified one."""
    have = {x["id"] for x, _s in waiting}
    areas = {w.get("train_area") for _l, w in waiting}
    return [f"{x['id']}/{s['step']}" for x in lanes if ours(x) and x["id"] not in have and not x.get("paused") for s in x["steps"]
            if s["state"] in GATHERING and (not by_area or s.get("train_area") in (None, *areas))]


def left(cfg: Cfg, waiting: list, now: float, base_tid: str, need: int, near_steps: Callable[[], list], rival: bool = False) -> bool:
    """With `[train].lone_wait_min`: fewer steps than min_steps wait, none is an app step (Swift batches stay), no train runs (a busy
    runner keeps batching) and no same-area step is in its check (`near_steps()`: it rides along): the oldest leaves after lone_wait_min.
    Never while `rival`: another area has a full batch (min_steps) waiting for the one train slot (#8354)."""
    if rival or cfg.lone_wait_min <= 0 or base_tid or need or not waiting or len(waiting) >= cfg.min_steps:
        return False
    if any(s.get("train_area") not in ("docs", *train_areas.PY) for _l, s in waiting):
        return False
    return now - min(s.get("train_since", 0) for _l, s in waiting) >= cfg.lone_wait_min * 60 and not near_steps()
