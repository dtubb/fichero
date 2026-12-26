"""dev-workflows.run.loop-tell, local.queue.tell-names-its-step: `builder queue tell`, a message addressed to one step of a lane."""
from __future__ import annotations

from pathlib import Path

from fichero_builder import journal


def _append(step: dict, text: str, head: str) -> None:
    for f in filter(None, (step["brief"], step.get("resume_brief"))):  # #7166: a restarted session reads only its brief; the brief first, so the retry brief stays the newer file
        with Path(f).open("a", encoding="utf-8") as fh:
            fh.write(f"\n\n{head}:\n{text.rstrip(chr(10))}\n")


def tell(a) -> int:
    """A finding into the lane's live session as its next message, and into the step's brief. With `--step S` for a step other than the
    lane's current one nothing is typed into the session: the text joins S's brief and waits for S (#8484)."""
    from fichero_builder import queue
    text = Path(a.file).read_text() if getattr(a, "file", None) else (a.text or "")
    with journal.Lock("queue"):
        lanes = queue.load()
        lane = next((x for x in lanes if x["id"] == a.lane), None)
        if lane is None or not text:
            why = f"no lane {a.lane!r}" if lane is None else "no text"
            print(f"REFUSED: {why}")
            journal.append("queue", lane=a.lane, step="-", state="tell-refused", detail=why)
            return 1
        cur = lane["steps"][lane["cursor"]] if lane["cursor"] < len(lane["steps"]) else None
        want = getattr(a, "step", None)
        if want and (cur is None or cur["step"] != want):
            idx = next((i for i, x in enumerate(lane["steps"]) if x["step"] == want), None)
            if idx is None or idx < lane["cursor"]:
                why = "no such step" if idx is None else "step already done"
                print(f"REFUSED: {why} {want!r} in lane {a.lane}")
                journal.append("queue", lane=a.lane, step=want, state="tell-refused", detail=why)
                return 1
            _append(lane["steps"][idx], text, "Queued for this step")
            journal.append("queue", lane=a.lane, step=want, state="tell-queued", detail=text[:300])
            return 0
        if not lane.get("feed"):
            why = "no live session: the finding goes in the next fix brief"
            print(f"REFUSED: {why}")
            journal.append("queue", lane=a.lane, step="-", state="tell-refused", detail=why)
            return 1
        lane["seq"] += 1
        p = Path(lane["feed"]) / f"msg-{lane['seq']}.txt"
        p.write_text(text.rstrip("\n") + "\n")
        p.chmod(0o644)
        if cur:
            _append(cur, text, f"Told to the running session ({p.name})")
        queue.save(lanes)
    journal.append("queue", lane=a.lane, step="-", state="told", detail=text[:300])
    return 0
