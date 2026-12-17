"""When the backlog reaches zero (roadmap step 1, master plan 2026-11-28 section 10): for each milestone, phase and the whole
backlog, the open issues divided by the net close rate (closed minus opened a day) over the trailing 7 and 14 days. The rate
is bootstrapped by resampling those days, so the answer is a range (the 20th, 50th and 80th percentile dates), never one date.
A net rate at or below zero is "not converging". The issues come from one `gh issue list` call; each issue counts under the
milestone it has now (a moved issue counts as opened there when it was made)."""
from __future__ import annotations

import datetime as dt
import json
import random
import subprocess

WINDOWS = (7, 14)
DRAWS = 1000
ALL = "all"  # the whole backlog, to zero


def fetch(root, gh: str = "gh") -> list[dict]:
    """Every issue's milestone, created and closed day (one gh call, about 40 s for 7,000 issues)."""
    r = subprocess.run([gh, "issue", "list", "--state", "all", "--limit", "50000", "--json", "number,milestone,createdAt,closedAt"],
                       capture_output=True, text=True, timeout=600, cwd=str(root))
    if r.returncode != 0:
        raise RuntimeError(f"gh issue list failed: {(r.stderr or r.stdout).strip()[-300:]}")
    return [{"milestone": (i.get("milestone") or {}).get("title") or "", "created": i["createdAt"][:10],
             "closed": (i.get("closedAt") or "")[:10]} for i in json.loads(r.stdout or "[]")]


def _days_back(today: str, n: int) -> list[str]:
    t = dt.date.fromisoformat(today)
    return [(t - dt.timedelta(days=k)).isoformat() for k in range(n, 0, -1)]  # the n whole days before today


def _range(open_n: int, nets: list[int], today: str, seed: int) -> dict:
    mean = sum(nets) / len(nets)
    out = {"net_per_day": round(mean, 2)}
    if open_n == 0:
        return {**out, "p20": today, "p50": today, "p80": today}
    if mean <= 0:
        return {**out, "not_converging": True, "p20": None, "p50": None, "p80": None}
    rnd = random.Random(seed)
    days = sorted(open_n / r if (r := sum(rnd.choices(nets, k=len(nets))) / len(nets)) > 0 else float("inf") for _ in range(DRAWS))
    t = dt.date.fromisoformat(today)
    pick = lambda q: None if days[int(q * (DRAWS - 1))] == float("inf") else (t + dt.timedelta(days=round(days[int(q * (DRAWS - 1))]))).isoformat()  # noqa: E731
    return {**out, "p20": pick(0.2), "p50": pick(0.5), "p80": pick(0.8)}


def estimate(issues: list[dict], today: str, groups: dict[str, set[str]] | None = None, seed: int = 0) -> dict:
    """{group: {open, opened_per_day, closed_per_day, "7": range, "14": range}} for each milestone, each of `groups` (a phase:
    its milestones), and ALL. A range is {net_per_day, p20, p50, p80} (dates; None past the draws' reach) or not_converging."""
    names = {i["milestone"] for i in issues if i["milestone"]}
    sets = {**{m: {m} for m in names}, **(groups or {}), ALL: None}
    out = {}
    for g, ms in sets.items():
        mine = [i for i in issues if ms is None or i["milestone"] in ms]
        open_n = sum(1 for i in mine if not i["closed"])
        row: dict = {"open": open_n}
        for n in WINDOWS:
            back = _days_back(today, n)
            opened = [sum(1 for i in mine if i["created"] == d) for d in back]
            closed = [sum(1 for i in mine if i["closed"] == d) for d in back]
            row[str(n)] = {**_range(open_n, [c - o for o, c in zip(opened, closed)], today, seed),
                           "opened_per_day": round(sum(opened) / n, 2), "closed_per_day": round(sum(closed) / n, 2)}
        out[g] = row
    return out


def open_history(issues: list[dict], today: str, days: int = 90, groups: dict[str, set[str]] | None = None) -> dict:
    """{"days": [...], group: [open count at the end of each day]} for ALL and each of `groups`."""
    back = _days_back(today, days)
    out: dict = {"days": back}
    for g, ms in {ALL: None, **(groups or {})}.items():
        mine = [i for i in issues if ms is None or i["milestone"] in ms]
        out[g] = [sum(1 for i in mine if i["created"] <= d and not (i["closed"] and i["closed"] <= d)) for d in back]
    return out


def flow(issues: list[dict], today: str) -> str:
    """#8090: the issues opened and closed yesterday and over the 7 whole days before today, and the open count now, so growth shows daily."""
    def n(days: list[str]) -> str:
        return f"{sum(i['created'] in days for i in issues)} opened, {sum(i['closed'] in days for i in issues)} closed"
    back = _days_back(today, 7)
    open_now = sum(1 for i in issues if not i["closed"])
    return f"issues yesterday {n(back[-1:])}; 7 d {n(back)}; {open_now} open"


def line(est: dict, flow_text: str = "") -> str:
    """The one line for the status text: the whole backlog's 14-day range, then (when given) the opened/closed counts."""
    text = _eta_line(est)
    return f"{text}; {flow_text}" if flow_text else text


def _eta_line(est: dict) -> str:
    a = est.get(ALL) or {}
    r = a.get("14") or {}
    if not a:
        return "ETA: no estimate yet"
    if r.get("not_converging"):
        return f"ETA to zero: not converging ({a['open']} open; {r['opened_per_day']} opened, {r['closed_per_day']} closed a day, 14 d)"
    return f"ETA to zero: {r['p50']} (20-80%: {r['p20']} to {r['p80'] or 'later'}; {a['open']} open, net {r['net_per_day']}/day, 14 d)"


def kind_of(lane: str) -> str:
    """A landing's kind for the history: spec, builder or product (by the lane's name; builder work runs in builder-/harness- lanes)."""
    return "spec" if lane.startswith("spec-") else "builder" if lane.startswith(("builder-", "harness-", "maintainer-")) else "product"


def view(issues: list[dict], today: str, rows: list[dict], groups: dict[str, set[str]] | None = None, days: int = 90) -> dict:
    """The Roadmap page: the estimates, the open count a day, landings a day by kind (the journal's queue rows of state landed,
    which name the lane), and each earlier day's estimate (the `eta` rows), so a slipping date shows as a line moving right."""
    back = _days_back(today, days)
    land = {k: [0] * days for k in ("product", "builder", "spec")}
    at = {d: n for n, d in enumerate(back)}
    for r in rows:
        if r.get("event") == "queue" and r.get("state") == "landed" and (n := at.get(str(r.get("ts", ""))[:10])) is not None:
            land[kind_of(str(r.get("lane") or ""))][n] += 1
    made = {str(r["ts"])[:10]: r.get("p50") or {} for r in rows if r.get("event") == "eta"}
    return {"today": today, "estimates": estimate(issues, today, groups), "open": open_history(issues, today, days, groups),
            "landings": {"days": back, **land}, "made": [{"day": d, "p50": made[d]} for d in sorted(made)][-days:],
            "groups": sorted(groups or {})}


if __name__ == "__main__":  # a quick self-check
    t = "2026-11-28"
    iss = [{"milestone": "m", "created": "2026-10-01", "closed": ""} for _ in range(20)]
    iss += [{"milestone": "m", "created": "2026-10-01", "closed": d} for d in _days_back(t, 14) for _ in range(2)]
    e = estimate(iss, t)
    assert e["m"]["14"]["p50"] == "2026-12-08" and e[ALL]["open"] == 20, e
    print(line(e))
