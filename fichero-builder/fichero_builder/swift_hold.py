"""local.train.swift-down-probe-train: the last swift-tests row held before any build, read from the journal rows."""
from __future__ import annotations

import time


def held_reason(rows: list[dict], now: float, within: float, held: tuple) -> str:
    """The reason of the last swift-tests row when it is `not-run` for one of `held` and less than `within` seconds old, else "". A fit
    canary after a "no Swift runner passed its canary" hold ends that hold (#8422: 04:25 fit, 9 cases, Swift down until 04:51); route
    and bench holds stay until they age out."""
    checks = [x for x in rows if x.get("event") == "check" and x.get("rung") in ("swift-tests", "swift-canary")]
    i = max((i for i, x in enumerate(checks) if x["rung"] == "swift-tests"), default=-1)
    r = checks[i] if i >= 0 else {}
    if r.get("state") != "not-run" or not str(r.get("reason", "")).startswith(held):
        return ""
    if r["reason"].startswith("no Swift runner passed its canary") and any(x.get("fit") is True for x in checks[i + 1:]):
        return ""
    try:
        at = time.mktime(time.strptime(r.get("ts", "")[:19], "%Y-%m-%dT%H:%M:%S"))
    except ValueError:
        return ""
    return r["reason"] if now - at < within else ""
