"""local.queue.waiting-step-can-go-back: the manager sends back or parks a train step that has not boarded a train."""
from __future__ import annotations

from fichero_builder import journal


def withdraw(lanes: list, lane: dict, s: dict, action: str, why: str) -> str:
    """'' or why it was refused. Called by `queue.reorder` under the queue lock: the step's change and its one row are one save, the row after it."""
    from fichero_builder import queue
    if s["state"] != "train":
        return f"{lane['id']} {s['step']} is {s['state']}: only a train step that waits can be sent back this way"
    if s.get("train_id") and s["train_id"] in queue._live_train_ids():  # #8607: a train that ended decides nothing
        return f"{lane['id']} {s['step']} has boarded {s['train_id']}: the train's own verdict decides it"
    if not (why := why.strip()):
        return f"{action} needs --text: why the step goes back"
    queue._release_held(s)
    for k in [k for k in s if k.startswith("train_")]:
        del s[k]
    if action == "send-back":
        s["train_back"] = {"ok": False, "kind": "red", "why": why[:300], "findings": why}
    else:
        queue._park(lane, s, why, row=False)
    queue.save(lanes)
    journal.append("queue", lane=lane["id"], step=s["step"], state="train-withdrawn" if action == "send-back" else "parked", detail=why[:300])
    return ""
