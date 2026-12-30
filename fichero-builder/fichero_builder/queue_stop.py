"""The one way to stop a lane (`builder queue stop`, and #9174: a lane set aside for hours of writing with no landing)."""
from __future__ import annotations

import time
from pathlib import Path

from fichero_builder import journal, queue


def stop_lane(lane_id: str, grace: float, why: str = "") -> bool | None:
    """The one way to stop a lane: paused (kept by `store`), its session closed after `grace` s, one `stop` row. True when the worker was told; None: no such lane."""
    with journal.Lock("queue"):
        lanes = queue.load()
        lane = next((x for x in lanes if x["id"] == lane_id), None)
        if lane is None:
            journal.append("queue", lane=lane_id, step="-", state="stop-refused", detail="no such lane")
            return None
        lane["paused"], lane["stop_at"] = True, time.time() + grace
        if told := bool(lane.get("feed")):
            lane["seq"] += 1
            m = Path(lane["feed"]) / f"msg-{lane['seq']}.txt"
            m.write_text(queue.STOP_NOTE + "\n")
            m.chmod(0o644)
        queue.save(lanes)
    journal.append("queue", lane=lane_id, step="-", state="stop", detail=why or f"grace {grace:g} s" + ("; the worker was told" if told else "; no live session"))
    return told
