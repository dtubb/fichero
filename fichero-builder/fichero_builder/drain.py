"""The drain-stalled alert of a loop that waits for a re-exec (moved out of queue.py, #9189: a module for the drain, not a line count)."""
from __future__ import annotations

from fichero_builder import journal, queue


def alert(chains: dict | None) -> None:
    """A drain past DRAIN_MAX_S raises one `drain-stalled` alert (2026-12-04: a rules edit held every check for 106 minutes behind
    back-to-back trains, with journal rows only): what changed and what is still alive, so it is seen in one tick."""
    if queue.DRAIN_ALERTED[0] == queue.DRAIN_SINCE[0]:
        return
    queue.DRAIN_ALERTED[0] = queue.DRAIN_SINCE[0]
    live = sorted(k for k, f in (chains or {}).items() if k != "pool" and not f.done())
    train = queue.FIRST_TID[0] if queue.TRAIN_THREAD[0] is not None and queue.TRAIN_THREAD[0].is_alive() else ""
    alive = f"chains {', '.join(live) or 'none'}; train {train or ('second' if queue.train_running() else 'none')}; builds {sum(t.is_alive() for t in queue.BUILDS)}"
    queue.alert("-", "drain-stalled", f"the loop waited {queue.DRAIN_MAX_S // 60} min for a re-exec after the code or [check]/[jail] rules on disk changed; still alive: {alive}",
                str(journal.STATE / "journal.jsonl"), [])
