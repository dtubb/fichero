"""local.flow.placement-row (#8288): one `placement` journal row per dispatched Python rung that says where the router PROPOSED it,
where it ACTUALLY ran, which runners were tried and failed, which were refused as ineligible (and why), and the heavy-lock wait
the run reported, each in its own field, so a proposed M4 that ran on the iMac is readable from the journal."""
from __future__ import annotations

from collections.abc import Callable, Iterable

from fichero_builder import journal


def record(rung: str, proposed: str, used: str, tried: Iterable[str], runners: Iterable[str], refusal: Callable[[str], str], res: dict) -> dict:
    """`proposed` the router's pick ("" when none), `used` the runner that ran it ("" = this Mac), `tried` the runners sent the command, `runners`
    every candidate, `refusal(runner)` its eligibility refusal ("" = eligible); `res` the run's result (`lock_wait_s`), returned unchanged."""
    journal.append("placement", rung=rung, proposed=proposed, actual=used or "here", moved=bool(proposed) and (used or "here") != proposed,
                   tried=sorted(tried), refused={r: w for r in runners if (w := refusal(r))}, lock_wait_s=res.get("lock_wait_s") or 0)
    return res
