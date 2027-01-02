"""local.queue.waiting-step-can-go-back: the manager sends back or parks a train step that has not boarded a train."""
from __future__ import annotations

import time

from fichero_builder import journal

LIVE_FILE = "live-trains.json"  # #8744: the loop's live train ids, written each tick
LIVE_TTL_S = 1200  # ponytail: two queue.TICK_MAX_S; a loop silent that long is gone, so its trains are not live


def publish_live(ids: set) -> None:
    """#8744: the loop writes the trains it runs each tick: a send-back runs in its own process, where no train thread is alive."""
    from fichero_builder import check_tool
    check_tool._state_json_write(LIVE_FILE, {"ids": sorted(ids), "at": time.time()})


def published_live() -> set:
    """The ids the loop wrote in its last tick, while that tick is fresh; none from a loop that stopped writing."""
    from fichero_builder import check_tool
    rec = check_tool._state_json_read(LIVE_FILE, {})
    return set(rec.get("ids", [])) if rec and time.time() - rec.get("at", 0) < LIVE_TTL_S else set()


def withdraw(lanes: list, lane: dict, s: dict, action: str, why: str) -> str:
    """'' or why it was refused. Called by `queue.reorder` under the queue lock: the step's change and its one row are one save, the row after it."""
    from fichero_builder import queue
    if s["state"] != "train":
        return f"{lane['id']} {s['step']} is {s['state']}: only a train step that waits can be sent back this way"
    if s.get("train_id") and s["train_id"] in queue._live_train_ids(published=True):  # #8607: a train that ended decides nothing; #8744: a send-back runs in its own process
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


def release_ended_boardings() -> list[str]:
    """#8607 every tick: a step sent back by its train (`train_back`) that still names a train with no live thread is no longer boarded: it
    leaves the train and keeps its verdict, which the lane turns into its fix brief. One `train-unboarded` row each."""
    from fichero_builder import queue
    live, out = queue._live_train_ids(), []
    with journal.Lock("queue"):
        lanes = queue.load()
        for x in lanes:
            for st in x["steps"]:
                if st["state"] == "train" and "train_back" in st and (tid := st.get("train_id")) and tid not in live:
                    st.pop("train_id"), st.pop("train_pos", None)
                    out.append((x["id"], st["step"], tid))
        if out:
            queue.save(lanes)
    for lid, step, tid in out:
        journal.append("queue", lane=lid, step=step, state="train-unboarded", detail=f"sent back, but still boarded on {tid}, which has ended: it leaves the train")
    return [f"{lid}/{step}" for lid, step, _t in out]
