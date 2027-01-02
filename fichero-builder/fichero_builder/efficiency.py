"""Efficiency per step (#8671, Step 25.7 of building-fichero-locally; behaviours plan.efficiency.*): the builder records, from its own
journal rows alone, one row per step (times, tokens and USD by tier, bounces, outcome), rolls the rows up per wave, spec track and
milestone, prints the hourly line (`builder metrics [--hours N]`) and says how many workers the rows support.

Rows come from `throughput.rows`; nothing is read from GitHub. A step is (lane, step). A `step` row (its USD) and a `cost` row (its tokens) belong to the step of its lane
that was sent last before the row's time. A tier is `small` for a Haiku or Sonnet model and `frontier` for any other."""
from __future__ import annotations

import datetime as dt
import json
import statistics
from pathlib import Path

from fichero_builder import history, throughput

TIERS = ("small", "frontier")
STAMPS = {"queued": "queued", "sent": "sent", "done": "done", "checking": "first_check", "train": "boarded", "landed": "landed"}
PHASES = (("queued", "sent"), ("sent", "done"), ("done", "first_check"), ("first_check", "landed"))  # the waits a step spends its time in
# the worker count: add one while every limit holds, drop one when any slips (plan.efficiency.feeds-the-worker-count)
LIMITS = {"wait_pct": 20.0, "pace": 1.0, "swap_pct": 75.0, "bounces": 1.0}


def tier_of(model: str) -> str:
    return "small" if any(m in (model or "").lower() for m in ("haiku", "sonnet")) else "frontier"


def _t(ts: str) -> dt.datetime:
    return dt.datetime.fromisoformat(ts)


def _minutes(a: str, b: str) -> float:
    return round((_t(b) - _t(a)).total_seconds() / 60, 1)


def steps(rs: list[dict]) -> list[dict]:
    """One row per (lane, step) from rows in ts order: {lane, step, wave, queued, sent, done, first_check, boarded, landed (ts or ""),
    tokens {tier: n}, usd {tier: x}, send_backs, red_checks, red_trains, bounces, issues, outcome}."""
    out: dict[tuple, dict] = {}
    for r in rs:
        e, k = r.get("event"), (r.get("lane"), r.get("step"))
        if e == "queue" and k[0] and k[1] and k[1] != "-":
            s = out.setdefault(k, _blank(*k))
            st = r.get("state")
            if st == "sent":
                s["send_backs"] += bool(s["sent"])
            if st in STAMPS and (st in ("landed",) or not s[STAMPS[st]]):
                s[STAMPS[st]] = r["ts"]
            elif st == "red":
                s["red_checks"] += 1
            if st == "queued" and r.get("issues"):
                s["issues"] = sorted(set(s["issues"]) | {int(i) for i in r["issues"]})
        elif e == "train" and r.get("result") not in (None, "green"):
            for key in (r.get("back") or {}):  # "<lane>/<step>", as queue._board and health write it
                lane, _, step = key.partition("/")
                if (lane, step) in out:
                    out[(lane, step)]["red_trains"] += 1
        elif e in ("step", "cost") and (s := _last_sent(out, r)):
            t = tier_of(r.get("model", ""))
            if e == "step":  # the step's own USD, every generation's (local.report.cost-per-landing-by-step)
                s["usd"][t] = round(s["usd"][t] + float(r.get("usd") or 0), 4)
            else:  # only a session's `cost` row carries tokens; a step row has none
                s["tokens"][t] += int(r.get("tokens") or 0)
    for s in out.values():
        s["bounces"] = s["send_backs"] + s["red_checks"] + s["red_trains"]
        s["outcome"] = "landed" if s["landed"] else "open"
    return list(out.values())


def _last_sent(out: dict, r: dict) -> dict | None:
    """The step of the row's lane that was sent last before the row's time."""
    mine = [s for (lane, _), s in out.items() if lane == r.get("task") and s["sent"] and s["sent"] <= r["ts"]]
    return max(mine, key=lambda x: x["sent"]) if mine else None


def _blank(lane: str, step: str) -> dict:
    major = step.split(".")[0]
    return {"lane": lane, "step": step, "wave": int(major) if major.isdigit() else None, "queued": "", "sent": "", "done": "", "first_check": "",
            "boarded": "", "landed": "", "tokens": dict.fromkeys(TIERS, 0), "usd": dict.fromkeys(TIERS, 0.0), "send_backs": 0, "red_checks": 0,
            "red_trains": 0, "bounces": 0, "issues": [], "outcome": "open"}


def rollup(rows: list[dict], by: str, meta: dict | None = None) -> dict:
    """{group: {steps, landed, tokens {tier}, usd {tier}, bounces}} per `wave`, `track` or `milestone`. `meta` maps "lane/step" to
    {"track", "milestone"}; a step it does not name is in the group "" (its lane stands for the milestone)."""
    out: dict = {}
    for s in rows:
        m = (meta or {}).get(f"{s['lane']}/{s['step']}", {})
        g = {"wave": s["wave"], "track": m.get("track", ""), "milestone": m.get("milestone", s["lane"])}[by]
        a = out.setdefault(g, {"steps": 0, "landed": 0, "tokens": dict.fromkeys(TIERS, 0), "usd": dict.fromkeys(TIERS, 0.0), "bounces": 0})
        a["steps"] += 1
        a["landed"] += s["outcome"] == "landed"
        a["bounces"] += s["bounces"]
        for t in TIERS:
            a["tokens"][t] += s["tokens"][t]
            a["usd"][t] = round(a["usd"][t] + s["usd"][t], 4)
    return out


def phase_minutes(rows: list[dict]) -> dict[str, float]:
    """Total minutes the steps spent between each pair of stamps, by phase name `a>b`."""
    return {f"{a}>{b}": round(sum(_minutes(s[a], s[b]) for s in rows if s[a] and s[b] and s[a] <= s[b]), 1) for a, b in PHASES}


def hourly(rs: list[dict], hours: float = 1.0, since: str = "") -> dict:
    """Why this sits beside `throughput.compute` (which `builder health` reads): throughput scales the window's `cost` rows, with no
    tier and no step; this line counts the steps that landed and the USD of their own `step` rows, by tier, so a landing's cost is the
    cost of that step. The owner reads this line for cost per landing and `builder health` for the queue's state.
    The numbers of the hourly line: the steps that landed at or after `since` (the rows may reach back before it, for their queued time)."""
    landed = [s for s in steps(rs) if s["landed"] and s["landed"] >= since]
    closed = {i for s in landed for i in s["issues"]}
    usd = {t: sum(s["usd"][t] for s in landed) for t in TIERS}
    tokens = {t: sum(s["tokens"][t] for s in landed) for t in TIERS}
    n, c = len(landed), len(closed)
    lead = [_minutes(s["queued"], s["landed"]) for s in landed if s["queued"]]
    ph = phase_minutes(landed)
    return {"hours": hours, "landings_per_h": round(n / hours, 2), "closed_per_h": round(c / hours, 2), "landed": n, "closed": c,
            "usd_per_landing": {t: round(usd[t] / n, 2) for t in TIERS} if n else None, "tokens_per_landing": {t: round(tokens[t] / n) for t in TIERS} if n else None,
            "usd_per_closed": {t: round(usd[t] / c, 2) for t in TIERS} if c else None, "tokens_per_closed": {t: round(tokens[t] / c) for t in TIERS} if c else None,
            "median_queued_to_landed_min": round(statistics.median(lead), 1) if lead else None,
            "busiest_wait": max(ph, key=ph.get) if any(ph.values()) else None,
            "cache": history.caches(rs, since)}


def daily_by_role(rs: list[dict]) -> dict:
    """#9268: a session's `cost` rows summed per day (the row's local date) and per role (the row's `role`; a row with none is `-`,
    not filled in): tokens, USD and the number of sessions. The rows carry one total of tokens, so the cache and output split is not here yet."""
    out: dict = {}
    for (day, role), u in throughput.cost_totals(rs, lambda r: (str(r.get("ts", ""))[:10], r.get("role") or "-")).items():
        out.setdefault(day, {})[role] = u
    return out


def daily_lines(rs: list[dict]) -> list[str]:
    """#9268: the per-day per-role rollup as text, one line per day and role (days and roles in order). The split parts are named only
    for a row that carries them (throughput.SPLIT)."""
    out = []
    for day, roles in sorted(daily_by_role(rs).items()):
        for role in sorted(roles):
            u = roles[role]
            parts = ", ".join(f"{p.replace('_', '-')} {u[p]}" for p in throughput.SPLIT if p in u)
            out.append(f"{day} {role}: {u['sessions']} sessions, {u['tokens']} tokens, {u['usd']} USD" + (f" ({parts})" if parts else ""))
    return out


def whole_days(rs: list[dict], back: str) -> list[dict]:
    """#9268: the rows after the day `back` falls in. The read starts mid-day at `back`, so that day is partial and is left out."""
    return [r for r in rs if str(r.get("ts", ""))[:10] > back[:10]]


def daily_landings(rs: list[dict]) -> dict:
    """#9268: per day, the landings, USD and USD per landing are throughput.compute's (the one path; None when the day landed nothing);
    the escalations are an item's first raise (`seen` 1; a repeat check-in is not counted); `by_role_per_landing` is each role's cost
    rows' USD over all of the day's landings, that role's share of the cost of a landing."""
    days = {d: {"landings": int(x["landed"]), "usd": x["usd"], "usd_per_landing": x["usd_per_landing"], "escalations": 0, "by_role": {}}
            for d, x in throughput.compute(rs)["days"].items()}

    def day(d: str) -> dict:
        return days.setdefault(d, {"landings": 0, "usd": 0.0, "usd_per_landing": None, "escalations": 0, "by_role": {}})

    for r in rs:
        if r.get("event") == "escalation" and r.get("seen") == 1:
            day(str(r.get("ts", ""))[:10])["escalations"] += 1
    for d, roles in daily_by_role(rs).items():
        day(d)["by_role"] = {role: u["usd"] for role, u in roles.items()}
    for x in days.values():
        x["by_role_per_landing"] = {role: round(usd / x["landings"], 2) if x["landings"] else None for role, usd in x["by_role"].items()}
    return days


def daily_landing_lines(rs: list[dict]) -> list[str]:
    """#9268: one line per day: its landings, escalations, USD, and USD per landing with each role's in brackets; n/a where the day
    landed nothing."""
    def money(x):
        return "n/a" if x is None else str(x)
    out = []
    for d, x in sorted(daily_landings(rs).items()):
        roles = ", ".join(f"{role} {money(v)}" for role, v in sorted(x["by_role_per_landing"].items()))
        per = "n/a" if x["usd_per_landing"] is None else f"{x['usd_per_landing']} USD"
        out.append(f"{d} landings {x['landings']}, escalations {x['escalations']}, {x['usd']} USD, {per} per landing"
                   + (f" ({roles})" if roles else ""))
    return out


def line(h: dict) -> str:
    def by(x):
        return "-" if x is None else "/".join(f"{x[t]:g}" for t in TIERS)

    def cache(c):  # "0.5 (build 600 s)"; "-" with no rows
        if c["hit_rate"] is None:
            return "-"
        return f"{c['hit_rate']:g} (build {c['median_build_s']:g} s)" if c["median_build_s"] is not None else f"{c['hit_rate']:g}"
    return (f"last {h['hours']:g}h: landings {h['landings_per_h']}/h, closed {h['closed_per_h']}/h; per landing {by(h['usd_per_landing'])} USD "
            f"and {by(h['tokens_per_landing'])} tokens (small/frontier); per closed {by(h['usd_per_closed'])} USD; median queued-to-landed "
            f"{h['median_queued_to_landed_min']} min; busiest wait {h['busiest_wait'] or '-'}; cache swift {cache(h['cache']['swift'])}, "
            f"python {cache(h['cache']['python'])}")


def measures(rs: list[dict], swap_pct: float | None = None) -> dict:
    """What the worker count reads: wait_pct (share of step time spent waiting for a check, not writing), pace (landed over written),
    bounces per step, swap_pct (from the caller; None = unknown, no limit)."""
    ss = [s for s in steps(rs) if s["sent"]]
    ph = phase_minutes(ss)
    total = sum(ph.values())
    written = sum(bool(s["done"]) for s in ss)
    return {"wait_pct": round(100 * ph["done>first_check"] / total, 1) if total else 0.0,
            "pace": round(sum(bool(s["landed"]) for s in ss) / written, 2) if written else 1.0,
            "bounces": round(sum(s["bounces"] for s in ss) / len(ss), 2) if ss else 0.0, "swap_pct": swap_pct}


def advise(m: dict, current: int, cap: int = 12) -> tuple[int, str]:
    """(count, why): one more worker while every limit holds, one fewer when any slips, and the limit named either way
    (the one that held the count when a limit slipped at the floor or the cap is hit)."""
    slipped = [n for n, bad in (("wait_pct", m["wait_pct"] > LIMITS["wait_pct"]), ("pace", m["pace"] < LIMITS["pace"]),
                                ("swap_pct", m.get("swap_pct") is not None and m["swap_pct"] >= LIMITS["swap_pct"]),
                                ("bounces", m["bounces"] > LIMITS["bounces"])) if bad]
    if slipped:
        return max(1, current - 1), f"{slipped[0]} slipped ({m[slipped[0]]} against {LIMITS[slipped[0]]})"
    return min(cap, current + 1), "every limit holds" if current < cap else f"held at the cap {cap}"


def main(a) -> int:
    from fichero_builder import journal

    journal.STATE = Path(a.state) if getattr(a, "state", None) else journal.STATE
    now = dt.datetime.now(dt.timezone.utc).astimezone()
    since = (now - dt.timedelta(hours=a.hours)).isoformat(timespec="seconds")
    back = (now - dt.timedelta(hours=a.hours, days=2)).isoformat(timespec="seconds")  # a step queued before the window still lands in it
    rs = throughput.rows(back, (now + dt.timedelta(days=1)).isoformat(timespec="seconds"))
    h = hourly(rs, a.hours, since)
    days = whole_days(rs, back)  # #9268: the by-role figures are of whole days only
    if a.json:
        print(json.dumps({**h, "by_role": daily_by_role(days), "by_day": daily_landings(days)} if a.by_role else h, sort_keys=True))
        return 0
    print(line(h))
    for text in (daily_lines(days) + daily_landing_lines(days)) if a.by_role else ():  # #9268: the per-day lines follow the hourly line, which is unchanged
        print(text)
    return 0
