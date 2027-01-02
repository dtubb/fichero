"""The briefs a lane keeps, checked by `queue add` (moved out of queue.py for its size, #8754; queue re-exports `repeated_brief`).

`repeated_brief` (local.queue.add-refuses-a-repeated-brief): another step of the lane already holds this text. `refused_with_other_brief`
(#8754): the step id is the lane's already with another text, so the add is refused before its kept brief is written."""
from __future__ import annotations

from pathlib import Path

from fichero_builder import journal


def repeated_brief(lane_id: str, step: str, text: str) -> str:
    """local.queue.add-refuses-a-repeated-brief: the step of the lane (landed or not, not `step` itself) whose kept brief has this
    text, '' when none; whitespace at the ends does not count."""
    from fichero_builder import queue  # queue imports this module: the loader is reached at call time
    want = text.strip()
    lane = next((x for x in queue.load() if x["id"] == lane_id), None)
    for s in (lane or {}).get("steps", []):
        try:
            if s["step"] != step and Path(s.get("brief", "")).read_text().strip() == want:
                return s["step"]
        except OSError:
            continue
    return ""


def refused_with_other_brief(lane_id: str, step: str, text: str) -> bool:
    """#8754: the lane already has this step id with another brief: REFUSED is printed, one add-refused row is journaled, True.
    A kept brief that cannot be read counts as another brief (no overwrite of what cannot be checked)."""
    from fichero_builder import queue
    held = next((s for x in queue.load() if x["id"] == lane_id for s in x["steps"] if s["step"] == step), None)
    if held is None or (Path(held["brief"]).read_text() if Path(held["brief"]).is_file() else None) == text:
        return False
    print(f"REFUSED: {lane_id} {step} already exists with another brief; its kept brief is unchanged")
    journal.append("queue", lane=lane_id, step=step, state="add-refused", detail="the step exists with another brief")
    return True
