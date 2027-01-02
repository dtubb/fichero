"""The builder's history index (owner 2026-11-28: the console shows the builder's history over all time): every journal row, the
owner's and the worker's run rows, in one DuckDB table `rows` with its common fields and the whole row as JSON, plus one view per
kind. Built incrementally: each pass reads only the bytes appended to each source file since the last one (a file replaced, shorter,
or with other first bytes is indexed again from the start). Nothing is ever dropped. One process writes it (the console); a CLI
reader asks the console's API or opens the file read-only. duckdb is imported lazily: the builder itself stays stdlib-only."""
from __future__ import annotations

import json
import os
import statistics
import tempfile
import threading
import time
import tomllib
from pathlib import Path

from fichero_builder import journal

WORKER_ROWS = ("worker", "cost", "reading")  # from the worker's shared journal only these count (as console.rows_of)
_LOCK = threading.Lock()
_CONN: dict = {}  # path -> connection (one writer, this process)

SCHEMA = """
CREATE TABLE IF NOT EXISTS rows (ts TIMESTAMP, day DATE, event VARCHAR, lane VARCHAR, step VARCHAR, state VARCHAR, id VARCHAR,
  sha VARCHAR, ok BOOLEAN, usd DOUBLE, seconds DOUBLE, runner VARCHAR, model VARCHAR, source VARCHAR, file VARCHAR, raw JSON);
CREATE TABLE IF NOT EXISTS meta (file VARCHAR PRIMARY KEY, ino BIGINT, off BIGINT, head BLOB);
CREATE OR REPLACE VIEW landed AS SELECT * FROM rows WHERE event = 'landed';
CREATE OR REPLACE VIEW checks AS SELECT * FROM rows WHERE event = 'check';
CREATE OR REPLACE VIEW trains AS SELECT * FROM rows WHERE event = 'train';
CREATE OR REPLACE VIEW costs AS SELECT * FROM rows WHERE event = 'cost';
CREATE OR REPLACE VIEW alerts AS SELECT * FROM rows WHERE event = 'alert';
CREATE OR REPLACE VIEW alert_answers AS SELECT * FROM rows WHERE event = 'alert-answer';
CREATE OR REPLACE VIEW queue_states AS SELECT * FROM rows WHERE event = 'queue';
"""

# the common fields, read from each row's JSON; `task` is a worker row's lane
FIELDS = """TRY_CAST(json->>'ts' AS TIMESTAMP), TRY_CAST(TRY_CAST(json->>'ts' AS TIMESTAMP) AS DATE), json->>'event',
  COALESCE(json->>'lane', json->>'task'), json->>'step', json->>'state', json->>'id', json->>'sha', TRY_CAST(json->>'ok' AS BOOLEAN),
  TRY_CAST(json->>'usd' AS DOUBLE), TRY_CAST(json->>'seconds' AS DOUBLE), json->>'runner', json->>'model'"""


def db_path() -> Path:
    return journal.STATE / "history.duckdb"


def connect(read_only: bool = False):
    import duckdb
    p = db_path()
    if read_only:
        return duckdb.connect(str(p), read_only=True)
    c = _CONN.get(str(p))
    if c is None:
        p.parent.mkdir(parents=True, exist_ok=True)
        c = _CONN[str(p)] = duckdb.connect(str(p))
        c.execute(SCHEMA)
    return c


def sources(root=None) -> list[tuple[Path, str]]:
    """(file, source) to index: the archive months (a rotation's), the owner's journal, and the worker's shared one."""
    out = [(f, "owner") for f in sorted((journal.STATE / "archive").glob("journal-[0-9][0-9][0-9][0-9]-[0-9][0-9].jsonl"))]
    out.append((journal.path(), "owner"))
    if shared := journal.worker_journal(root):
        out.append((shared, "worker"))
    return out


def update(root=None) -> int:
    """One incremental pass over every source; the rows added."""
    added = 0
    with _LOCK:
        c = connect()
        for f, source in sources(root):
            try:
                st = f.stat()
            except OSError:
                continue
            m = c.execute("SELECT ino, off, head FROM meta WHERE file = ?", [str(f)]).fetchone()
            with f.open("rb") as fh:
                head = fh.read(256)
                if m is None or m[0] != st.st_ino or st.st_size < m[1] or not head.startswith(bytes(m[2])[: len(head)]) or len(head) < len(m[2]):
                    c.execute("DELETE FROM rows WHERE file = ?", [str(f)])
                    m = (st.st_ino, 0, head)
                if st.st_size <= m[1]:
                    continue
                fh.seek(m[1])
                chunk = fh.read(st.st_size - m[1])
            end = chunk.rfind(b"\n") + 1  # whole lines only: a line being written waits for the next pass
            if not end:
                continue
            with tempfile.NamedTemporaryFile("wb", suffix=".jsonl", delete=False) as t:
                t.write(chunk[:end])
            try:
                where = f"WHERE json->>'event' IN ({', '.join(repr(e) for e in WORKER_ROWS)})" if source == "worker" else ""
                n0 = c.execute("SELECT count(*) FROM rows").fetchone()[0]
                c.execute("BEGIN")
                c.execute(f"INSERT INTO rows SELECT {FIELDS}, ?, ?, json FROM read_ndjson_objects(?, ignore_errors = true) "
                          f"{'WHERE' if not where else where + ' AND'} json_valid(json) AND json_type(json) = 'OBJECT'",
                          [source, str(f), t.name])
                c.execute("INSERT OR REPLACE INTO meta VALUES (?, ?, ?, ?)", [str(f), st.st_ino, m[1] + end, head])
                c.execute("COMMIT")
                added += c.execute("SELECT count(*) FROM rows").fetchone()[0] - n0
            except Exception:
                c.execute("ROLLBACK")
                raise
            finally:
                os.unlink(t.name)
    return added


def query(sql: str, params: list | None = None) -> list[dict]:
    """A read of the index as dicts (the console's history endpoints)."""
    with _LOCK:
        cur = connect().execute(sql, params or [])
        cols = [d[0] for d in cur.description]
        return [dict(zip(cols, r)) for r in cur.fetchall()]


RANGES = {"30": 30, "90": 90, "all": None}  # the history pages: 30 days by default, 90 days and All a click away (manager 2026-11-28)


def views(rng: str = "30", today: str = "") -> dict:
    """The console's History page over a range: a day a bucket for 30 and 90 days, a week a bucket for All. Landings, cost (by
    model), checks (green and red), alerts by kind (the text before its first `;`, numbers masked, as the Alerts page groups them),
    per-rung times, per-lane totals, and the trains' hosted Swift verdicts against the local ones (`ci_swift`)."""
    days = RANGES.get(rng, 30)
    unit = "week" if days is None else "day"
    since = "TIMESTAMP '1970-01-01'" if days is None else (f"(DATE '{today}' - INTERVAL {days - 1} DAY)" if today else f"(current_date - INTERVAL {days - 1} DAY)")
    b = f"strftime(date_trunc('{unit}', ts), '%Y-%m-%d')"
    w = f"ts >= {since}"
    first = query(f"SELECT {b} b FROM rows WHERE {w} AND ts IS NOT NULL ORDER BY ts LIMIT 1")
    last = query(f"SELECT {b} b FROM rows WHERE {w} AND ts IS NOT NULL ORDER BY ts DESC LIMIT 1")
    if not first:
        return {"range": rng, "unit": unit, "buckets": [], "landings": [], "cost": {}, "checks": {}, "alerts": {}, "rungs": [], "lanes": [], "phases": [], "runners": [], "hand_landings": 0, "code_commits": [], "commits_uncounted": 0,
                "ci_swift": {"agreed": 0, "disagreed": 0, "not_compared": 0}}
    buckets = [r["b"] for r in query(f"SELECT strftime(g, '%Y-%m-%d') b FROM generate_series(date_trunc('{unit}', TIMESTAMP '{first[0]['b']}'), "
                                     f"TIMESTAMP '{last[0]['b']}', INTERVAL 1 {unit}) t(g)")]

    def series(sql: str, key: str = "") -> dict | list:
        got = query(sql)
        if not key:
            m = {r["b"]: r["v"] for r in got}
            return [round(m.get(x) or 0, 2) for x in buckets]
        out: dict = {}
        for r in got:
            out.setdefault(r[key] or "?", {})[r["b"]] = r["v"]
        return {k: [round(v.get(x) or 0, 2) for x in buckets] for k, v in out.items()}
    kind = "regexp_replace(split_part(json_extract_string(raw, '$.what'), ';', 1), '[0-9]+', 'N', 'g')"
    top_kinds = [r["k"] for r in query(f"SELECT {kind} k, count(*) n FROM alerts WHERE {w} GROUP BY k ORDER BY n DESC LIMIT 6")]
    # a step's phases: each `queue` row's state holds from its ts to the step's next row; only steps with a `landed` row count
    phase = ("CASE state WHEN 'queued' THEN 'queued' WHEN 'sent' THEN 'writing' WHEN 'said-done' THEN 'said-done' WHEN 'done' THEN 'said-done' "
             "WHEN 'checking' THEN 'checking' WHEN 'reviewing' THEN 'checking' WHEN 'fixing' THEN 'fixing' WHEN 'red' THEN 'fixing' "
             "WHEN 'train' THEN 'train' WHEN 'done-not-landed' THEN 'landing' END")
    phases = query(f"WITH q AS (SELECT lane, step, ts, {phase} p, lead(ts) OVER (PARTITION BY lane, step ORDER BY ts) nxt FROM rows "
                   f"WHERE event = 'queue' AND step IS NOT NULL AND step <> '-' AND ts IS NOT NULL), "
                   f"won AS (SELECT DISTINCT lane, step FROM q WHERE EXISTS (SELECT 1 FROM rows r WHERE r.event = 'queue' AND r.state = 'landed' AND r.lane = q.lane AND r.step = q.step AND r.ts >= {since})), "
                   f"per AS (SELECT p, sum(epoch(nxt) - epoch(ts)) s FROM q JOIN won USING (lane, step) WHERE p IS NOT NULL AND nxt IS NOT NULL AND ts >= {since} GROUP BY lane, step, p) "
                   f"SELECT p phase, count(*) n, round(median(s), 1) median_s, round(quantile_cont(s, 0.9), 1) p90_s FROM per GROUP BY p")
    order = ("queued", "writing", "said-done", "checking", "fixing", "train", "landing")
    secs = "COALESCE(seconds, TRY_CAST(json_extract(raw, '$.wall_s') AS DOUBLE))"
    return {
        "range": rng, "unit": unit, "buckets": buckets,
        "landings": series(f"SELECT {b} b, count(*) v FROM landed WHERE {w} AND step = 'done' GROUP BY b"),
        # the headline beside the steps: the code commits they carried (`builder landed` counts them on its done row since 2026-12-03)
        "code_commits": series(f"SELECT {b} b, sum(TRY_CAST(json_extract(raw, '$.code_commits') AS BIGINT)) v FROM landed WHERE {w} AND step = 'done' GROUP BY b"),
        "commits_uncounted": query(f"SELECT count(*) n FROM landed WHERE {w} AND step = 'done' AND json_extract(raw, '$.code_commits') IS NULL")[0]["n"],
        "cost": series(f"SELECT {b} b, model, sum(usd) v FROM costs WHERE {w} GROUP BY b, model", "model"),
        "checks": series(f"SELECT {b} b, CASE WHEN ok THEN 'green' ELSE 'red' END r, count(*) v FROM checks WHERE {w} AND ok IS NOT NULL GROUP BY b, r", "r"),
        "alerts": {k: v for k, v in series(f"SELECT {b} b, {kind} k, count(*) v FROM alerts WHERE {w} GROUP BY b, k", "k").items() if k in top_kinds},
        "rungs": query(f"SELECT json_extract_string(raw, '$.rung') rung, count(*) n, round(avg({secs}), 1) mean, round(quantile_cont({secs}, 0.9), 1) p90, "
                       f"round(100.0 * avg(CASE WHEN ok = false THEN 1 ELSE 0 END), 1) red_pct FROM rows "
                       f"WHERE {w} AND event = 'activity' AND state = 'rung' GROUP BY rung ORDER BY sum({secs}) DESC NULLS LAST"),
        "phases": sorted(phases, key=lambda r: order.index(r["phase"])),
        "runners": query(f"SELECT runner, count(*) rungs, round(sum({secs}), 1) AS seconds FROM rows WHERE {w} AND event = 'activity' AND state = 'rung' "
                         f"AND runner IS NOT NULL GROUP BY runner ORDER BY seconds DESC NULLS LAST"),
        "ci_swift": query(f"SELECT count(*) FILTER (WHERE a = 'true') agreed, count(*) FILTER (WHERE a = 'false') disagreed, "
                          f"count(*) FILTER (WHERE a IS NULL) not_compared FROM (SELECT json_extract_string(raw, '$.ci.swift.agreed') a FROM rows "
                          f"WHERE {w} AND event = 'train' AND json_extract(raw, '$.ci.swift') IS NOT NULL)")[0],
        "hand_landings": query(f"SELECT count(*) n FROM landed l WHERE l.ts >= {since} AND NOT EXISTS (SELECT 1 FROM checks c WHERE json_extract_string(c.raw, '$.head') = l.sha)")[0]["n"],
        "lanes": query(f"SELECT lane, count(*) FILTER (WHERE event = 'queue' AND state = 'landed') landings, round(sum(usd) FILTER (WHERE event = 'cost'), 2) usd, "
                       f"count(*) FILTER (WHERE event = 'queue' AND state = 'red') reds FROM rows WHERE {w} AND lane IS NOT NULL AND lane <> '-' "
                       f"GROUP BY lane HAVING landings > 0 OR usd > 0 ORDER BY landings DESC, usd DESC NULLS LAST"),
    }


def cache_rates(rows: list[dict]) -> dict:
    """#9315: hits and misses of a cache (rows whose `cache` is "hit" or "miss"), the hit rate, and the median seconds of the misses (the builds)."""
    hits = sum(1 for r in rows if r.get("cache") == "hit")
    builds = [r["seconds"] for r in rows if r.get("cache") == "miss"]
    return {"hit": hits, "miss": len(builds), "hit_rate": round(hits / (hits + len(builds)), 2) if hits + len(builds) else None,
            "median_build_s": statistics.median(builds) if builds else None}


def caches(rs: list[dict], since: str = "", until: str = "") -> dict:
    """#9315: the Swift and Python cache rates of the `ci` rows in [since, until) (until "" = no end): a hosted Swift build's `cache_hit`
    (its `seconds` are the build) and a remote lock venv's `cache`."""
    cis = [r for r in rs if r.get("event") == "ci" and since <= str(r.get("ts", "")) and (not until or str(r.get("ts", "")) < until)]
    swift = [{"cache": "hit" if r["cache_hit"] else "miss", "seconds": r.get("seconds")} for r in cis if r.get("state") == "hosted-swift" and r.get("cache_hit") is not None]
    return {"swift": cache_rates(swift), "python": cache_rates([r for r in cis if r.get("state") == "lock-venv"])}


def github_panel(today: str, allowance: float = 0.0) -> dict:
    """#9193 the console's GitHub panel for the day `today` (YYYY-MM-DD), from the indexed journal's `ci` and `alert` rows: jobs acquired and
    "not acquired" alerts per hour, the median queue wait (`queued_s` of the `job` rows), each hosted Swift build marked cold or warm
    (`cache_hit`) with its shards, the Swift and Python verdicts agreed, disagreed and not compared with whether GitHub decides
    (`journal.deciding`: read from the journal file, as the train decides, not from the index), which runner answered each train first, and the day's billed minutes against `allowance`."""
    day = "CAST(ts AS DATE) = CAST(? AS DATE)"

    def ci(state: str) -> list[dict]:  # each row's journal object, parsed once
        return [json.loads(r["raw"]) | {"_ts": r["ts"]} for r in query(f"SELECT ts, raw FROM rows WHERE event = 'ci' AND state = ? AND {day} ORDER BY ts", [state, today])]
    jobs, swift = ci("job"), ci("hosted-swift")
    hours: dict = {}
    for r in jobs:
        hours.setdefault(r["_ts"].strftime("%H"), {"acquired": 0, "not_acquired": 0})["acquired"] += 1
    for r in query(f"SELECT ts FROM rows WHERE event = 'alert' AND {day} AND lower(json_extract_string(raw, '$.what')) LIKE '%not acquired%'", [today]):
        hours.setdefault(r["ts"].strftime("%H"), {"acquired": 0, "not_acquired": 0})["not_acquired"] += 1
    waits = sorted(r["queued_s"] for r in jobs if r.get("queued_s") is not None)

    def verdicts(rows: list[dict], state: str, key: str) -> dict:
        v = [r.get(key) for r in rows]
        return {"agreed": v.count(True), "disagreed": v.count(False), "not_compared": v.count(None), "decides": journal.deciding(state, key)}
    first: dict = {}
    for r in ci("train-python-rung"):
        if r.get("winner"):  # a skipped hosted run journals no winner
            first.setdefault(r.get("train"), r["winner"])
    for r in swift:
        if r.get("mode") in ("decide", "down"):
            first.setdefault(r.get("train"), "github")
    return {"acquire": [{"hour": h, **c} for h, c in sorted(hours.items())],
            "queue_wait_median_s": statistics.median_low(waits) if waits else None,
            "builds": [{"train": r.get("train"), "seconds": r.get("seconds"), "cache": {True: "warm", False: "cold"}.get(r["cache_hit"], "unknown"), "shards": r.get("shards")}
                       for r in swift if r.get("cache_hit") is not None],
            "swift": verdicts(swift, "hosted-swift", "agreed"), "python": verdicts(ci("train-python-report"), "train-python-report", "agree"), "first": first,
            "lock_venv": cache_rates(ci("lock-venv")),
            "minutes": {"used": sum(r.get("minutes") or 0 for r in jobs), "allowance": allowance}}


def github_today(root: str | Path) -> dict:
    """The GitHub tab's data: today's panel from the index the console's loop keeps current, against `[ci].actions_minutes_month` of the root's harness.toml."""
    from fichero_builder import ci
    toml = Path(root) / "harness.toml"
    return github_panel(time.strftime("%Y-%m-%d"), ci.load(tomllib.loads(toml.read_text()) if toml.is_file() else {}).actions_minutes_month)
