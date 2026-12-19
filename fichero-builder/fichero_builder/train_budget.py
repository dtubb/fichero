"""local.train.whole-tests-search-budget (#8306): the whole-tests culprit search has a time budget inside `[train].max_run_min`; past it the
proven greens land, the step the search was closing on is sent back (parked by its second red, #8091) and the rest wait. It never ends
the train `timeout` with greens unlanded."""
from __future__ import annotations

import math

FRAC = 0.5  # of the time left to the train's deadline when the whole-tests search starts


def budget(n: int) -> int:
    """The most extra runs a train of n steps may spend."""
    return math.ceil(math.log2(n)) + 1 if n > 1 else 0


def over(res, name: str, clock, deadline) -> bool:
    """Is the whole-tests search of this train past its budget? The first call starts the clock."""
    if name != "whole-tests" or deadline is None:
        return False
    if not hasattr(res, "search_until"):
        res.search_until = clock() + FRAC * max(0.0, deadline - clock())
    return clock() > res.search_until


def cut(green: list, suspect: dict | None) -> tuple:
    """What `bisect` and `find` return when the budget ran out: (kind, {green, suspect}, same, rerun)."""
    return "cut", {"green": green, "suspect": suspect}, None, False


def settle(res, remaining: list, got: dict, pending: list, tid: str, kind: str = "cut"):
    """End the train after a cut. With another chain's red standing nothing lands; else the greens land, the suspect goes back, the rest wait."""
    if kind == "none":
        res.again, res.result = [s["key"] for s in remaining], "unresolved"
        return res
    green, suspect = got["green"], got["suspect"]
    res.bisect.append(f"whole-tests search: past its budget ({FRAC:.0%} of the time left): "
                      f"{len(green)} step(s) proven green, {suspect['key'] if suspect else 'no step'} sent back, the rest wait")
    if len(pending) > 1 or not (green or suspect):
        res.again, res.result = [s["key"] for s in remaining], "unresolved"
        return res
    if suspect:
        res.back[suspect["key"]] = {"kind": "red", "why": f"the merge train {tid}'s whole-tests search ran out of time with this step the likeliest",
                                    "findings": f"The merge train {tid} is red at whole-tests and its search ran out of time: this step is the one it was closing on.\n"
                                                + "\n".join(res.bisect)}
    res.landed = [s["key"] for s in green]
    res.again = [s["key"] for s in remaining if s not in green and s is not suspect]
    res.result = "red" if res.back else "green"
    return res
