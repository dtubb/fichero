"""local.throughput.before-after-report (#7762): `builder throughput --since D --until D` prints, a day and for the window, the numbers
of the throughput plan's "Baseline and the numbers to compare" table from the journal files alone (and `gh` with --issues), then the
trains by result and cause and the table of "The arithmetic". Reads; writes nothing (the loop's midnight row is `daily_row`)."""
from __future__ import annotations

import collections
import datetime as dt
import gzip
import json
import re
import subprocess
from pathlib import Path

from fichero_builder import history, journal, train_areas

HOLD = ("WAITING", "silent-session", "parked: blocked", "fix rounds spent", "pinned", "red-on-base", "slow-step",
        "the brief asks", "the worktree has no comm", "NOT READY")
SKIP = (b'"event": "runner"',)
GAP_S = 600  # a loop gap (#9179): two `loop tick` rows further apart than this
AREAS = ("app", "docs", "other")
NUMBERS = ("landed", "trains", "steps_per_train", "green_pct", "wait50", "wait90", "check50", "check90", "train50", "train90",
           "sends", "checks", "lead50", "stalls", "restarts", "cut_checks", "drain_min", "faults", "parked_by_cap", "usd_per_landing", "usd_per_hour")
HEAD = "day        landed trains steps green% wait50 wait90 check50 check90 train50 train90 sends checks lead50 stalls restarts cut drain faults capped $/land $/hour"


SPLIT = ("input", "cache_write", "cache_read", "output")  # the token split a cost row may carry (session.split_of)


def cost_totals(rows: list[dict], key) -> dict:
    """#9268: the sessions, tokens and USD of the `cost` rows, summed per `key(row)`; a row whose key is None is left out. One helper
    under both the provider figures (cli_worker.provider_usage) and the per-day per-role figures (efficiency.daily_by_role)."""
    out: dict = {}
    for r in rows:
        k = key(r) if r.get("event") == "cost" else None
        if k is None:
            continue
        u = out.setdefault(k, {"sessions": 0, "tokens": 0, "usd": 0.0})
        u["sessions"] += 1
        u["tokens"] += int(r.get("tokens") or 0)
        u["usd"] = round(u["usd"] + float(r.get("usd") or 0), 4)
        for part in SPLIT:  # #9268: a row that carries the split adds each part; one that does not adds none
            if part in r:
                u[part] = u.get(part, 0) + int(r[part] or 0)
    return out


def files(state: Path | None = None) -> list[Path]:
    """The journal files of the state dir, oldest first: rotated `journal-<date>.jsonl[.gz]`, then the current `journal.jsonl`."""
    st = Path(state or journal.STATE)
    old = sorted(st.glob("journal-*.jsonl*"))
    return [*old, st / "journal.jsonl"]


def _open(p: Path):
    return gzip.open(p, "rb") if p.suffix == ".gz" else p.open("rb")


def rows(since: str, until: str, state: Path | None = None) -> list[dict]:
    """Every row with since <= ts < until (dates or timestamps), from every journal file whose date can hold one."""
    out = []
    for p in files(state):
        m = re.match(r"journal-(\d{4}-\d{2}-\d{2})", p.name)
        if m and not since[:10] <= m.group(1) <= until[:10]:
            continue  # a rotated file holds one local day: outside the window it is not opened
        if not p.exists():
            continue
        with _open(p) as f:
            for line in f:
                if any(s in line for s in SKIP) or (b'"event": "slots"' in line and b"refused" not in line):
                    continue
                try:
                    r = json.loads(line)
                except ValueError:
                    continue
                if isinstance(r, dict) and since <= str(r.get("ts", "")) < until:
                    out.append(r)
    return out


def _q(v: list, p: float):
    v = sorted(v)
    return round(v[min(len(v) - 1, int(p * len(v)))], 1) if v else None


def area(r: dict) -> str:
    return a if (a := train_areas.family(r.get("area"))) in AREAS else "app"  # a train row with no area is the app one (queue: area_of None = "app")


def _t(ts: str) -> dt.datetime:
    return dt.datetime.fromisoformat(ts)


def _share(start: str, end: str, since: str, until: str) -> tuple[str, float] | None:
    """local.report.window-carries-open-work: the day and the minutes of [start, end) inside [since, until); None when it does not overlap."""
    lo, hi = max(start, since), min(end, until)
    if not since or hi <= lo:
        return (start[:10], (_t(end) - _t(start)).total_seconds() / 60) if not since else None
    return lo[:10], (_t(hi if len(hi) > 10 else hi + "T00:00:00") - _t(lo if len(lo) > 10 else lo + "T00:00:00")).total_seconds() / 60


def _union_h(spans: list[tuple[str, str]]) -> float:
    """Hours covered by the [start, end) stamp pairs, overlaps counted once."""
    total, end = 0.0, None
    for a, b in sorted(spans):
        a = max(a, end) if end else a
        total += max(0.0, (_t(b) - _t(a)).total_seconds()) if b > a else 0.0
        end = max(end, b) if end else b
    return total / 3600


def compute(rs: list[dict], since: str = "", until: str = "") -> dict:
    """{"days": {date: numbers}, "window": numbers, "results": {...}, "causes": {...}, "arithmetic": {...}} from rows in ts order. With
    `since`/`until` the rows may reach past either edge: a row outside the window feeds only the in-window share of a check, train or
    session that overlaps it (local.report.window-carries-open-work); every count is of the rows inside."""
    D = collections.defaultdict
    train_min, spent, session_min = D(list), D(float), D(float)
    spent_role = D(float)  # #9268: the same USD as `spent`, kept per (day, role) so role shares sum to the day's usd
    landed, trains, sends, checks, per = D(int), D(list), D(int), D(int), D(list)
    done, first_done, wait, lead, alerts, stalls, faults = {}, {}, D(list), D(list), {}, D(int), D(int)
    check_open, check_dur, restarts, cut, drain, drain_from = {}, D(list), D(int), D(int), D(float), ""
    results, causes = collections.Counter(), collections.Counter()
    reds_at, autofixed, capped = D(collections.Counter), set(), D(int)
    last_tick, gap_s, by_area, green_area, green_min = None, D(float), D(collections.Counter), D(collections.Counter), D(lambda: D(list))  # #9179
    app_spans, steps_green, n_green, lane_min, landed_lanes = D(list), D(int), D(int), D(float), D(set)
    for r in rs:
        ts = str(r.get("ts", ""))
        d, e, k = ts[:10], r.get("event"), (r.get("lane"), r.get("step"))
        if e == "loop" and r.get("state") == "tick":
            if last_tick and (gap := (_t(ts) - _t(last_tick)).total_seconds()) > GAP_S and (not since or since <= ts < until):
                gap_s[d] += gap  # a gap belongs to the day its end tick is in
            last_tick = ts
        if e == "train" and r.get("seconds") and (sh := _share((_t(ts) - dt.timedelta(seconds=r["seconds"])).isoformat(), ts, since, until)):
            train_min[sh[0]].append(sh[1])
            if r.get("result") == "green":
                green_min[area(r)][sh[0]].append(sh[1])
        elif e == "cost" and r.get("seconds") and (sh := _share((_t(ts) - dt.timedelta(seconds=r["seconds"])).isoformat(), ts, since, until)):
            session_min[sh[0]] += sh[1]
            lane_min[(sh[0], r.get("task"))] += sh[1]
            spent[sh[0]] += float(r.get("usd") or 0) * sh[1] * 60 / r["seconds"]
            spent_role[(sh[0], r.get("role") or "-")] += float(r.get("usd") or 0) * sh[1] * 60 / r["seconds"]
        if e == "activity" and r.get("kind") == "check":  # a check's start or end is read at any time, for its share of the window
            key = r.get("key") or k
            if r.get("state") == "start":
                check_open[key] = ts
            elif r.get("state") == "end" and key in check_open and (sh := _share(check_open.pop(key), ts, since, until)):
                check_dur[sh[0]].append(sh[1])
        if since and not since <= ts < until:  # outside the window nothing else is counted
            if e == "loop" and r.get("state") == "restarted" and ts < since:
                check_open.clear()  # the cut checks never write an end row: they did not run into the window
            continue
        if e == "queue":
            s = r.get("state")
            if s == "sent":
                sends[k] += 1
            elif s == "done":
                done[k] = ts
                first_done.setdefault(k, ts)
            elif s == "checking":
                checks[k] += 1
                if k in done:
                    wait[d].append((_t(ts) - _t(done.pop(k))).total_seconds() / 60)
            elif s == "landed":
                landed[d] += 1
                landed_lanes[d].add(r.get("lane"))
                per[d].append((sends.pop(k, 0), checks.pop(k, 0)))
                if k in first_done:
                    lead[d].append((_t(ts) - _t(first_done.pop(k))).total_seconds() / 60)
            elif s == "drain-held" and not drain_from:
                drain_from = ts
            elif s == "red":
                reds_at[k][red_key(str(r.get("detail") or ""))] += 1
        elif e == "autofix":
            autofixed.add(k)
        elif e == "auto" and r.get("rule") == "fix-rounds-spent-parks":
            capped[d] += 1
        elif e == "train" and "result" in r:
            n = max(len(r.get("steps") or []), len(r.get("landed") or []) + len(r.get("again") or []) + len(r.get("back") or {}))
            trains[d].append((r["result"], n, bool(r.get("landed"))))
            results[r["result"]] += 1
            by_area[d][area(r)] += 1
            if r["result"] == "green":
                green_area[d][area(r)] += 1
                n_green[d] += 1
                steps_green[d] += len(r.get("landed") or [])
            if area(r) == "app" and r.get("seconds"):
                app_spans[d].append(((_t(ts) - dt.timedelta(seconds=r["seconds"])).isoformat(), ts))
            causes[r.get("cause") or "-"] += 1
        elif e == "alert" and any(h in str(r.get("what") or "")[:200] for h in HOLD):
            alerts[r.get("id")] = ts
        elif e == "alert-answer" and r.get("id") in alerts:
            t0 = alerts.pop(r["id"])
            stalls[t0[:10]] += (_t(ts) - _t(t0)).total_seconds() > 3600
        elif e == "loop" and r.get("state") == "restarted":
            restarts[d] += 1
            cut[d] += len(r.get("cut") or check_open)
            check_open.clear()  # the cut checks never write an end row
            if drain_from:
                drain[d] += (_t(ts) - _t(drain_from)).total_seconds() / 60
                drain_from = ""
        if e == "loop" and r.get("state") == "lane-error" or e == "slots" and r.get("state") == "slots-cfg-refused":
            faults[d] += 1

    for start in check_open.values():  # a check still open at the end of the rows: its share runs to the window's end
        if since and (sh := _share(start, until, since, until)):
            check_dur[sh[0]].append(sh[1])

    def numbers(days: list[str], n_days: int) -> dict:
        t = [x for d in days for x in trains[d]]
        v = [x for d in days for x in per[d]] or [(0, 0)]
        land = sum(landed[d] for d in days)
        return {
            "landed": round(land / max(1, n_days), 1), "trains": round(len(t) / max(1, n_days), 1),
            "steps_per_train": round(sum(x[1] for x in t) / max(1, len(t)), 2),
            "green_pct": round(100 * sum(x[0] == "green" for x in t) / max(1, len(t))),
            "wait50": _q([w for d in days for w in wait[d]], .5), "wait90": _q([w for d in days for w in wait[d]], .9),
            "check50": _q([w for d in days for w in check_dur[d]], .5), "check90": _q([w for d in days for w in check_dur[d]], .9),
            "train50": _q([m for d in days for m in train_min[d]], .5), "train90": _q([m for d in days for m in train_min[d]], .9),
            "sends": round(sum(x[0] for x in v) / len(v), 2), "checks": round(sum(x[1] for x in v) / len(v), 2),
            "lead50": _q([w for d in days for w in lead[d]], .5),
            "stalls": round(sum(stalls[d] for d in days) / max(1, n_days), 1),
            "restarts": sum(restarts[d] for d in days), "cut_checks": sum(cut[d] for d in days),
            "drain_min": round(sum(drain[d] for d in days)), "faults": sum(faults[d] for d in days),
            "parked_by_cap": sum(capped[d] for d in days),
            "loop_gap_h": round(sum(gap_s[d] for d in days) / 3600, 2),
            "trains_by_area": {a: sum(by_area[d][a] for d in days) for a in AREAS}, "green_by_area": {a: sum(green_area[d][a] for d in days) for a in AREAS},
            "green_min50_by_area": {a: _q([m for d in days for m in green_min[a][d]], .5) for a in AREAS},
            "app_busy_h": round(sum(_union_h(app_spans[d]) for d in days), 2),
            "steps_per_green": round(sum(steps_green[d] for d in days) / sum(n_green[d] for d in days), 2) if sum(n_green[d] for d in days) else None,
            "first_pass": round(sum(x[1] <= 1 for x in v) / len(v), 2) if land else None,
            "zero_landing_session_h": round(sum(m for (d, lane), m in lane_min.items() if d in days and lane not in landed_lanes[d]) / 60, 1),
            "session_h": round(sum(session_min[d] for d in days) / 60, 1), "usd": round(sum(spent[d] for d in days), 2),
            "usd_per_landing": round(sum(spent[d] for d in days) / land, 2) if land else None,
            "usd_by_role": {role: round(v, 4) for (d, role), v in sorted(spent_role.items()) if d in days},
            "usd_per_hour": round(sum(spent[d] for d in days) / max(1, n_days) / 24, 2),
            "_trains": len(t), "_landed_trains": sum(x[2] for x in t), "_landings": land,
        }
    all_days = sorted(set(landed) | set(trains) | set(wait) | set(stalls) | set(faults) | set(restarts) | set(capped) | set(train_min) | set(spent) | set(check_dur) | set(gap_s) | set(session_min))
    repeat = collections.Counter(key for k, c in reds_at.items() if k not in autofixed for key, n in c.items() if n >= 2)
    return {"days": {d: numbers([d], 1) for d in all_days}, "results": dict(results), "causes": dict(causes), "_all": all_days, "_numbers": numbers,
            "repeat_reds": repeat.most_common(15)}


def red_key(detail: str) -> str:
    """local.rework.two-rounds-then-set-aside: what a red row is about, for the list of reds that reached a check twice: the failed
    rung of a check (`failed: guards`), or the first words of a review's NOT READY."""
    if m := re.search(r"\(failed: ([^)]+)\)", detail):
        return f"rung {m.group(1)}"
    if "NOT READY" in detail:
        return "review: " + detail.split("NOT READY", 1)[1].lstrip(": ")[:70]
    return detail[:70]


def window(since: str, until: str, state: Path | None = None, rs: list[dict] | None = None) -> dict:
    """The report of one window: per day, the window (its day count from the dates), results, causes and the arithmetic."""
    day = dt.timedelta(days=1)  # rows a day either side: the checks, trains and sessions that straddle an edge
    margin = (str(dt.date.fromisoformat(since[:10]) - day), str(dt.date.fromisoformat(until[:10]) + day))
    c = compute(rows(*margin, state) if rs is None else rs, since, until)
    n_days = max(1, (dt.date.fromisoformat(until[:10]) - dt.date.fromisoformat(since[:10])).days)
    w = c.pop("_numbers")(c.pop("_all"), n_days)
    share = w["_landed_trains"] / max(1, w["_trains"])
    c["window"] = {k: v for k, v in w.items() if not k.startswith("_")}
    c["arithmetic"] = {"trains_a_day": w["trains"], "steps_a_train": w["steps_per_train"], "share_landing": round(share, 2),
                       "product": round(w["trains"] * w["steps_per_train"] * share, 1), "measured": w["landed"]}
    c["days"] = {d: {k: v for k, v in x.items() if not k.startswith("_")} for d, x in c["days"].items()}
    c["since"], c["until"] = since, until
    return c


def issues(since: str, until: str, gh: str = "gh") -> dict:
    """Issues opened and closed in the window (`gh issue list --search`); {} when gh does not answer."""
    out = {}
    for what, q in (("opened", f"created:{since[:10]}..{until[:10]}"), ("closed", f"closed:{since[:10]}..{until[:10]}")):
        try:
            r = subprocess.run([gh, "issue", "list", "--state", "all", "--search", q, "--limit", "2000", "--json", "number"],
                               capture_output=True, text=True, timeout=120)
            out[what] = len(json.loads(r.stdout or "[]")) if r.returncode == 0 else None
        except (OSError, ValueError, subprocess.TimeoutExpired):
            out[what] = None
    return out


def _line(label: str, x: dict) -> str:
    return f"{label:<10} " + " ".join(f"{'-' if x.get(k) is None else x[k]!s:>6}" for k in NUMBERS)


def text(c: dict) -> str:
    out = [f"builder throughput {c['since']} .. {c['until']} (until not included)", HEAD]
    out += [_line(d, x) for d, x in c["days"].items()]
    out.append(_line("window", c["window"]))
    out.append("trains by result: " + ", ".join(f"{k} {v}" for k, v in sorted(c["results"].items(), key=lambda kv: -kv[1])))
    out.append("trains by cause: " + ", ".join(f"{k} {v}" for k, v in sorted(c["causes"].items(), key=lambda kv: -kv[1])))
    a = c["arithmetic"]
    out.append(f"arithmetic: {a['trains_a_day']} trains a day x {a['steps_a_train']} steps a train x {a['share_landing']} share landing = "
               f"{a['product']} (measured {a['measured']} landings a day)")
    if c.get("reds"):
        r = c["reds"]
        out.append(f"known reds now: {r['count']}, the oldest {r['oldest_h']} h; with no fix step: {', '.join(r['no_fix'][:10]) or 'none'}")
    if c.get("issues"):
        out.append(f"issues: opened {c['issues'].get('opened')}, closed {c['issues'].get('closed')}")
    if c.get("repeat_reds"):
        out.append("reds that reached a check twice with no autofix class and no hint (the queue for new classes):")
        out += [f"  {n:>3}  {what}" for what, n in c["repeat_reds"]]
    return "\n".join(out)


def against(a: dict, b: dict) -> str:
    out = [f"{'number':<16} {a['since'][:10]}..{a['until'][:10]:<12} {b['since'][:10]}..{b['until'][:10]:<12} change"]
    for k in NUMBERS:
        x, y = a["window"].get(k), b["window"].get(k)
        ch = "-" if x is None or y is None else f"{y - x:+.2f}".rstrip("0").rstrip(".")
        out.append(f"{k:<16} {'-' if x is None else x!s:<24} {'-' if y is None else y!s:<24} {ch}")
    return "\n".join(out)


def reds_summary(now: float | None = None) -> dict:
    """local.reds.each-entry-has-a-fix-step-a-cap-and-an-end: the one list's count, its oldest entry's age (hours) and the entries
    with no fix step; {} when the list was never migrated (the key off)."""
    import time
    try:
        d = json.loads((Path(journal.STATE) / "base-reds.json").read_text())
    except (OSError, ValueError):
        return {}
    if "_migrated" not in d:
        return {}
    now = time.time() if now is None else now
    e = {c: v for c, v in d.items() if not c.startswith("_") and isinstance(v, dict)}
    ages = [now - float(v.get("first_seen") or now) for v in e.values()]
    return {"count": len(e), "oldest_h": round(max(ages, default=0) / 3600, 1), "no_fix": sorted(c for c, v in e.items() if not v.get("fix"))}


def main(a) -> int:
    c = window(a.since, a.until)
    if r := reds_summary():
        c["reds"] = r
    if getattr(a, "issues", False):
        c["issues"] = issues(a.since, a.until)
    if getattr(a, "against", None):
        b = window(a.against[0], a.against[1])
        if a.json:
            print(json.dumps({"first": c, "second": b}, sort_keys=True))
        else:
            print(text(c) + "\n\n" + text(b) + "\n\n" + against(c, b))
        return 0
    print(json.dumps(c, sort_keys=True) if a.json else text(c))
    return 0


def daily_row(day: str, state: Path | None = None) -> dict:
    """The loop's one `throughput` row for a finished local day (written by queue at local midnight)."""
    nxt = (dt.date.fromisoformat(day) + dt.timedelta(days=1)).isoformat()
    c = window(day, nxt, state)
    return journal.append("throughput", day=day, **c["window"], results=c["results"], causes=c["causes"], cache=history.caches(rows(day, nxt, state), day, nxt))  # #9315
