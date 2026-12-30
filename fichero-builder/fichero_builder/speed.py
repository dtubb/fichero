"""#9179: the five measures that explain a slow day, from the journal rows alone: loop gap hours, trains and green by area, the app track's
busy hours, the first-pass rate and the writer-hours on lanes that landed nothing. `row` is the numbers of a window; `builder speed --day`
writes one `speed` row a day, and the velocity check an hourly rolling one (`rolling`). `rules` are the velocity rules over them."""
from __future__ import annotations

import functools
import statistics
import time

GAP_S = 600  # a loop gap: two `loop tick` rows further apart than this
APP_GREEN_MIN, APP_GREEN_OVER = 0.5, 10  # app green share under this over the last 10 app trains
FIRST_PASS_MIN, FIRST_PASS_OVER = 0.4, 20  # first-pass share under this over the last 20 landings
ZERO_WRITER_MAX = 0.3  # share of writer-hours on lanes with no landing, over
AREAS = ("app", "docs", "other")
RULES = {
    "loop-gap": "the builder loop did not tick for over 10 minutes in the last hour",
    "app-green": "under 50% of the last 10 app trains were green",
    "first-pass": "under 40% of the last 20 landed steps passed their first check",
    "zero-landing-writers": "over 30% of the last 24 h of writer-hours ran on lanes with no landing",
}


@functools.lru_cache(maxsize=1 << 18)  # a row is read by several of the passes below and by the next velocity check: parse its stamp once
def ts(s: str) -> float:
    return time.mktime(time.strptime(str(s)[:19], "%Y-%m-%dT%H:%M:%S"))


def _iso(x: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(x))


def _area(r: dict) -> str:
    return r.get("area") if r.get("area") in AREAS else "app"  # a train row with no area is the app one (queue: area_of None = "app")


def _gaps(rows: list[dict], lo: float, hi: float) -> list[float]:
    t = [x for x in (ts(r["ts"]) for r in rows if r.get("event") == "loop" and r.get("state") == "tick") if x < hi]
    return [b - a for a, b in zip(t, t[1:]) if b - a > GAP_S and b >= lo]  # a gap belongs to the window its end tick is in


def _landings(rows: list[dict], hi: float) -> list[tuple[float, int]]:
    """[(landed at, checks the step had)] in time order, from every row before `hi`."""
    checks: dict = {}
    out = []
    for r in rows:
        if r.get("event") != "queue" or (t := ts(r["ts"])) >= hi:
            continue
        k = (r.get("lane"), r.get("step"))
        if r.get("state") == "checking":
            checks[k] = checks.get(k, 0) + 1
        elif r.get("state") == "landed":
            out.append((t, checks.pop(k, 0)))
    return out


def _busy_s(spans: list[tuple[float, float]]) -> float:
    total, end = 0.0, 0.0
    for a, b in sorted(spans):
        total += max(0.0, b - max(a, end))
        end = max(end, b)
    return total


def row(rows: list[dict], lo: float, hi: float) -> dict:
    """The speed numbers of the window [lo, hi) (epoch seconds) from rows in time order (rows before `lo` only feed a step's check count)."""
    a, b = _iso(lo), _iso(hi)  # the window is cut by comparing stamps as text, so no row outside it is parsed
    inside = [r for r in rows if a <= str(r["ts"])[:19] < b]
    land = [(t, c) for t, c in _landings(rows, hi) if t >= lo]
    trains = [r for r in inside if r.get("event") == "train" and "result" in r]
    by = {a: [r for r in trains if _area(r) == a] for a in AREAS}
    green = {a: [r for r in by[a] if r["result"] == "green"] for a in AREAS}
    greens = [r for a in AREAS for r in green[a]]
    landed_lanes = {r.get("lane") for r in inside if r.get("event") == "queue" and r.get("state") == "landed"}
    writer = [(r.get("task"), float(r.get("seconds") or 0)) for r in inside if r.get("event") == "cost" and r.get("seconds")]
    writer_s = sum(s for _, s in writer)
    zero_s = sum(s for lane, s in writer if lane not in landed_lanes)
    spans = [(ts(r["ts"]) - float(r.get("seconds") or 0), ts(r["ts"])) for r in by["app"] if r.get("seconds")]
    return {
        "landed": len(land), "loop_gap_h": round(sum(_gaps(rows, lo, hi)) / 3600, 2),
        "trains": {a: len(by[a]) for a in AREAS}, "green": {a: len(green[a]) for a in AREAS},
        "green_min50": {a: round(statistics.median(float(r.get("seconds") or 0) for r in green[a]) / 60, 1) if green[a] else None for a in AREAS},
        "app_busy_h": round(_busy_s(spans) / 3600, 2),
        "steps_per_green": round(sum(len(r.get("landed") or []) for r in greens) / len(greens), 2) if greens else None,
        "first_pass": round(sum(c <= 1 for _, c in land) / len(land), 2) if land else None,
        "checks_per_landed": round(sum(c for _, c in land) / len(land), 2) if land else None,
        "writer_h": round(writer_s / 3600, 2), "zero_landing_writer_h": round(zero_s / 3600, 2),
    }


def day(rows: list[dict], date: str) -> dict:
    """The row of one local day, `date` = YYYY-MM-DD."""
    import datetime as dt
    nxt = str(dt.date.fromisoformat(date) + dt.timedelta(days=1))  # the next midnight, not lo + 86400 (a daylight-saving day is 23 or 25 h)
    return row(rows, ts(date + "T00:00:00"), ts(nxt + "T00:00:00"))


def rolling(rows: list[dict], now: float) -> dict:
    """The row of the 24 h before `now`."""
    return row(rows, now - 86400, now + 1)


def rules(rows: list[dict], now: float) -> list[dict]:
    """The speed rules broken now: [{metric, number, rule}] (the shape watchdog.velocity returns)."""
    hits = []

    def hit(metric: str, number) -> None:
        hits.append({"metric": metric, "number": number, "rule": RULES[metric]})
    if gaps := _gaps(rows, now - 3600, now + 1):
        hit("loop-gap", round(max(gaps) / 60))
    app = [r for r in rows if r.get("event") == "train" and "result" in r and _area(r) == "app"][-APP_GREEN_OVER:]
    if len(app) >= APP_GREEN_OVER and (g := sum(r["result"] == "green" for r in app) / len(app)) < APP_GREEN_MIN:
        hit("app-green", round(g, 2))
    last = _landings(rows, now + 1)[-FIRST_PASS_OVER:]
    if len(last) >= FIRST_PASS_OVER and (p := sum(c <= 1 for _, c in last) / len(last)) < FIRST_PASS_MIN:
        hit("first-pass", round(p, 2))
    r24 = rolling(rows, now)
    if r24["writer_h"] and (z := r24["zero_landing_writer_h"] / r24["writer_h"]) > ZERO_WRITER_MAX:
        hit("zero-landing-writers", round(z, 2))
    return hits


def main(a) -> int:
    """`builder speed --day [DATE]`: the day's `speed` row once (a second call for the same day writes nothing) and printed."""
    import datetime as dt
    import json

    from fichero_builder import journal, throughput
    date = a.day or str(dt.date.today() - dt.timedelta(days=1))
    d = dt.date.fromisoformat(date)
    noise, nxt = (b'"event": "runner"',), str(d + dt.timedelta(days=1))
    if any(r.get("kind") == "day" and r.get("day") == date for r in journal.read_cached(markers=(b'"event": "speed"',))):
        print(f"speed: {date} already has its row")
        return 0
    r = day(throughput.rows(str(d - dt.timedelta(days=1)), nxt, skip=noise), date)
    journal.append("speed", kind="day", day=date, **r)
    print(json.dumps({"day": date, **r}, indent=2))
    return 0
