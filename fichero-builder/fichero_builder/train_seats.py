"""local.train.paused-lane-never-boards (#8756): the seats a train takes. The decision reads the waiting steps before the queue lock, so
the seats are written only for the steps that still wait under the lock: a lane paused in between does not board. queue._board calls this."""
from __future__ import annotations

import time

from fichero_builder import journal


def board(waiting: list, base_tid: str, tag: str, now, load, save, still_waiting) -> tuple[str, list]:
    """A new train id; the steps `waiting` that still wait take its seats (`train_id`, `train_pos`). (tid, the train's spec), or
    ("", []) when none still waits. `now`, `load`, `save`, `still_waiting` are the queue's own: its clock, queue reads and the rule of
    what waits (a paused lane's step does not)."""
    tid = "train-" + time.strftime("%Y%m%d-%H%M%S", time.localtime(now())) + (tag if base_tid else "")
    with journal.Lock("queue"):
        lanes = load()
        live = {(x["id"], s["step"]) for x, s in still_waiting()}
        waiting = [(x, s) for x, s in waiting if (x["id"], s["step"]) in live]
        spec = [{"key": f"{x['id']}/{s['step']}", "head": s["head"], "owed": list(s.get("owed") or [])} for x, s in waiting]  # the owed tests board with the step
        for i, (x, s) in enumerate(waiting):
            st = next(y for z in lanes if z["id"] == x["id"] for y in z["steps"] if y["step"] == s["step"])
            st["train_id"], st["train_pos"] = tid, i
            for k in ("train_due", "waits_for", "waits_why"):
                st.pop(k, None)
            if base_tid:
                st["train_base"] = base_tid  # it lands only after every step of that train
            else:
                st.pop("train_base", None)
        if spec:
            save(lanes)
    return (tid, spec) if spec else ("", [])
