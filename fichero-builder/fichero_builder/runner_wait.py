"""local.train.dead-runners-are-probed-again (#8552): a train run that may not fall back to this Mac waits for a check runner marked
dead to answer again before its rung ends NOT RUN, and the NOT RUN names each runner's own last down reason.

`check_tool._DOWN` is per ladder and `_drop_remote` clears it, so a train's NOT RUN once said only "no check runner answered: ";
`WHY` keeps the last reason per runner until that runner fails again. A train that ends `infra` re-boards after `REBOARD_S`."""
from __future__ import annotations

import time
from typing import Callable, Iterable

from fichero_builder import journal

WAIT_S = 300.0  # ponytail: one fixed wait per dispatch; a [train] key if a runner's usual reboot is longer
POLL_S = 30.0
REBOARD_S = 600.0  # a train that ended infra puts its steps on the next train only after this
WHY: dict = {}  # runner -> its last down reason, kept across ladders
CLOCK: Callable[[], float] = time.time
SLEEP: Callable[[float], None] = time.sleep


def note(runner: str, why: str) -> str:
    """Keep `why` as `runner`'s last down reason; returns `why` (for the ladder's own down list)."""
    if runner:
        WHY[runner] = why
    return why


def dead(marks: dict, runner: str, why: str) -> None:
    """Mark `runner` dead in `marks` (check_tool._DEAD) and keep `why` as its reason (#8559: a train's infra mark kept none, and its
    next rung's NOT RUN said "no reason was recorded")."""
    marks[runner] = time.time()
    note(runner, why)


def marked(runner: str) -> str:
    """check_tool.refusal's text for a runner marked dead, with its kept reason."""
    return "marked down" + (f": {WHY[runner]}" if runner in WHY else "")


def why(runners: Iterable[str], down: list, refused: Callable[[str], str] = lambda r: "") -> str:
    """Each runner's own last reason, else why it was refused now (`refused`, check_tool.refusal: load, marked down), else the
    ladder's last three down lines (#8559)."""
    return "; ".join([f"{r}: {WHY.get(r) or refused(r)}" for r in runners if r in WHY or refused(r)] or down[-3:]) or "no reason was recorded"


def revived(dead: Iterable[str], probe: Callable[[str], bool], marks: dict, at: float | None) -> str | None:
    """The first of the runners marked dead (`dead`) that answers `probe`, polled every POLL_S for up to WAIT_S and never past the
    train's deadline `at`: its mark is removed from `marks` (check_tool._DEAD) and one `runner-revived` row written. None when none
    answers (or there is none to wait for)."""
    dead = list(dead)
    if not dead:
        return None
    t0 = CLOCK()
    end = t0 + WAIT_S if at is None else min(t0 + WAIT_S, at)
    while True:
        if back := next((r for r in dead if probe(r)), None):
            marks.pop(back, None)
            journal.append("runner-revived", runner=back, waited_s=round(CLOCK() - t0, 1), detail="marked dead, answered a probe: the train's run goes there")
            return back
        if CLOCK() + POLL_S > end:
            journal.append("runner-wait", runners=dead, waited_s=round(CLOCK() - t0, 1), detail="no runner marked dead answered within the wait")
            return None
        SLEEP(POLL_S)
