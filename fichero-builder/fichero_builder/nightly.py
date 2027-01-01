"""dev-workflows.run.nightly-build (#6665): one dev build a night, of one frozen sha.

Each part's whole output is kept as a log file per night (keep_log); its journal row names the path.
Pure rules first (the night's window, a lane's median land time, the order of the parts), then the real runners that the loop
hands to `run_night`; the tests give it fakes and a fake clock. Nothing here builds in the loop's own checkout."""
from __future__ import annotations

import json
import os
import shlex
import shutil
import statistics
import subprocess
import sys
import threading
from pathlib import Path
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from typing import Callable

from fichero_builder import actions, check_tool, client, journal, perf_rung, perf_series, steps, tip_full, ui_nightly

LOG_DAYS = 7  # a night's whole part logs (state/nightly/logs/NIGHT/PART.log) are kept this many days
BUILD_LOG_LINES = (" error: ", "failed", ".xcresult")  # the lines of the app build's log that a red row keeps beside its tail
KEYS = ("no_new_steps_at", "freeze_at", "check_runner", "build_machine", "smoke_machine", "publish", "check_footprint_mb")
OPTIONAL = {"notarize_timeout_min": 90, "smoke_fallbacks": ()}  # local.nightly.notarize-own-timeout
BUILD_S = 7200  # the DMG part's build budget; notarization (the app and the DMG, two round trips) gets its own on top (notarize_budget_s)
PERF_MILESTONE = "performance-sweep"
PERF_S = 1800  # the engine perf run's own timeout (#8256); a timeout is a red perf row, never a red night
TIP_S = 10800  # one plan of the tip run's budget
NOTARY_POLL_S = 20  # scripts/notarize.sh polls `notarytool info` this often (FICHERO_NOTARY_POLL_SECONDS)


def notarize_budget_s(cfg: "Cfg") -> int:
    """Seconds the DMG part allows for notarization: two submit-then-poll round trips (the app, then the DMG) of the configured minutes."""
    return 2 * cfg.notarize_timeout_min * 60
GRACE = timedelta(hours=6)  # a loop that is down over the freeze starts that night's nightly only until six hours after it
GREEN_MAX_AGE = timedelta(hours=24)  # a tip-green.json older than this is no candidate
RECHECK = timedelta(minutes=30)  # a night with no green tip looks again this often
GIVE_UP_AT = 8  # ... until this hour (local), then gives up for the day
MEDIAN_OF = 10  # a lane's median land time is over its last ten landed steps


@dataclass(frozen=True)
class Cfg:
    no_new_steps_at: tuple[int, int]
    freeze_at: tuple[int, int]
    check_runner: str
    build_machine: str
    smoke_machine: str
    publish: str
    check_footprint_mb: int
    notarize_timeout_min: int = 90  # [nightly].notarize_timeout_min: each notarization's own submit-then-poll budget, beside the build's
    smoke_fallbacks: tuple = ()  # [nightly].smoke_fallbacks: machines with a GUI session the smoke falls to, in order, when smoke_machine is down (then "local")


def _hm(key: str, text: str) -> tuple[int, int]:
    try:
        h, m = text.split(":")
        if not (0 <= int(h) < 24 and 0 <= int(m) < 60):
            raise ValueError
        return int(h), int(m)
    except ValueError:
        raise ValueError(f"[nightly].{key} = {text!r} is not HH:MM") from None


def load(rules: dict) -> Cfg | None:
    """The `[nightly]` table of harness.toml; None when the project has none. A missing key is an error, never a default."""
    n = rules.get("nightly")
    if n is None:
        return None
    if missing := [k for k in KEYS if not n.get(k)]:
        raise ValueError(f"[nightly] lacks {', '.join(missing)}")
    if unknown := sorted(set(n) - set(KEYS) - set(OPTIONAL)):
        raise ValueError(f"[nightly]: unknown keys {unknown}")
    nt = n.get("notarize_timeout_min", OPTIONAL["notarize_timeout_min"])
    if not isinstance(nt, int) or nt <= 0:
        raise ValueError("[nightly].notarize_timeout_min must be a whole number of minutes above 0")
    fb = n.get("smoke_fallbacks", OPTIONAL["smoke_fallbacks"])
    if not isinstance(fb, (list, tuple)) or not all(isinstance(m, str) and m for m in fb):
        raise ValueError("[nightly].smoke_fallbacks must be a list of machines")
    return Cfg(_hm("no_new_steps_at", n["no_new_steps_at"]), _hm("freeze_at", n["freeze_at"]), n["check_runner"], n["build_machine"],
               n["smoke_machine"], n["publish"], int(n["check_footprint_mb"]), nt, tuple(fb))


def resolve_smoke(cfg: Cfg, reach: Callable[[str], bool]) -> Cfg:
    """`cfg` with the smoke on the first of smoke_machine, smoke_fallbacks that `reach` answers, else "local". Only a smoke on another
    machine than the build's moves (the build machine being down is its own problem); a build here is the one that lets it move.
    Without `[nightly].smoke_fallbacks` nothing moves: a down smoke machine is the preflight's problem, as before."""
    if cfg.smoke_machine in ("local", cfg.build_machine) or cfg.build_machine != "local" or not cfg.smoke_fallbacks:
        return cfg
    for m in (cfg.smoke_machine, *cfg.smoke_fallbacks, "local"):
        if m == "local" or reach(m):
            return replace(cfg, smoke_machine=m)
    return cfg


def window(now: datetime, cfg: Cfg) -> tuple[datetime, datetime]:
    """(the latest no_new_steps_at at or before now, the freeze_at after it): the night `now` is in or has just left."""
    start = now.replace(hour=cfg.no_new_steps_at[0], minute=cfg.no_new_steps_at[1], second=0, microsecond=0)
    if start > now:
        start -= timedelta(days=1)
    freeze = start.replace(hour=cfg.freeze_at[0], minute=cfg.freeze_at[1])
    if freeze <= start:
        freeze += timedelta(days=1)
    return start, freeze


def median_land_s(rows: list[dict], lane: str) -> float | None:
    """The median seconds from a step's first `sent` row to its `landed` row over the lane's last MEDIAN_OF landed steps; None with none."""
    sent: dict = {}
    took: list[float] = []
    for r in rows:
        if r.get("event") != "queue" or r.get("lane") != lane:
            continue
        if r.get("state") == "sent":
            sent.setdefault(r.get("step"), r["ts"])
        elif r.get("state") == "landed" and r.get("step") in sent:
            t = datetime.fromisoformat(r["ts"]) - datetime.fromisoformat(sent.pop(r["step"]))
            took.append(t.total_seconds())
    return statistics.median(took[-MEDIAN_OF:]) if took else None


def hold_why(now: datetime, cfg: Cfg, median: Callable[[], float | None]) -> str:
    """'' when a lane's next step may start; else why not. Before no_new_steps_at, and from freeze_at on, every step may start."""
    start, freeze = window(now, cfg)
    if now < start or now >= freeze:
        return ""
    median_s = median()  # the journal is read only inside the night window
    if median_s is None:
        return "after the cutoff, and the lane has no landed step to take a median land time from"
    if now + timedelta(seconds=median_s) > freeze:
        return f"after the cutoff: the lane's median land time {median_s / 60:.0f} min does not fit before the freeze at {freeze:%H:%M}"
    return ""


def give_up_at(freeze: datetime) -> datetime:
    """When a night with no green tip stops waiting: the first 08:00 after its freeze, and never earlier than GRACE after it."""
    at = freeze.replace(hour=GIVE_UP_AT, minute=0, second=0, microsecond=0)
    if at <= freeze:
        at += timedelta(days=1)
    return max(at, freeze + GRACE)


def _night_of(now: datetime, cfg: Cfg) -> tuple[str, datetime]:
    """(the key of the night `now` is in or has just left, its freeze)."""
    start, freeze = window(now, cfg)
    if now < freeze:  # inside the window, or before the first: the night that just ended is the previous one
        start, freeze = window(start - timedelta(seconds=1), cfg)
    return f"{start:%Y-%m-%d}", freeze


def _has(rows: list[dict], night: str, *states: str) -> bool:
    return any(r.get("event") == "nightly" and r.get("state") in states and r.get("night") == night for r in rows)


_SETTLED: set = set()  # (state dir, night) pairs that have a candidate or gave-up row: no later tick reads the journal for them


def green_candidate(now: datetime, rows: list[dict]) -> str:
    """local.nightly.release-from-green-tip: the sha in tip-green.json when it is younger than GREEN_MAX_AGE and newer than the last published
    release (another sha, greened later); "" when there is none."""
    from fichero_builder import tip_watch
    g = tip_watch.green()
    if not g.get("sha") or not 0 <= now.timestamp() - g.get("time", 0) <= GREEN_MAX_AGE.total_seconds():
        return ""
    last = next((r for r in reversed(rows) if r.get("event") == "nightly" and r.get("state") == "published"), None)
    if last and (last.get("sha") == g["sha"] or g.get("time", 0) <= datetime.fromisoformat(last["ts"]).timestamp()):
        return ""
    return g["sha"]


def candidate_sha(now: datetime, cfg: Cfg, alert: Callable[[str], None]) -> tuple[str, str]:
    """(the night's key, the sha to freeze) when a night is due and a green tip is there; ("", "") otherwise. Due: past the freeze, no `candidate`
    or `gave-up` row for the night. With no green tip: no candidate row, one alert naming the tip's reds on the first look, a `waiting` row each
    RECHECK, and one `gave-up` alert once past `give_up_at`. The journal is read (its nightly rows only, incrementally) only past the freeze."""
    key, freeze = _night_of(now, cfg)
    if now < freeze or (str(journal.STATE), key) in _SETTLED:
        return "", ""
    rows = journal.read_cached(markers=(b'"nightly"',))
    if _has(rows, key, "candidate", "gave-up"):
        _SETTLED.add((str(journal.STATE), key))  # decided: later ticks read nothing
        return "", ""
    if now > give_up_at(freeze):
        if now - give_up_at(freeze) < GREEN_MAX_AGE:  # an old night the loop slept through is not alerted
            journal.append("nightly", state="gave-up", night=key, sha="", detail="no green tip before the deadline")
            alert(f"the nightly of {key} did not start: no green tip by {give_up_at(freeze):%H:%M}; it is skipped for the day")
        _SETTLED.add((str(journal.STATE), key))
        return "", ""
    if sha := green_candidate(now, rows):
        return key, sha
    waits = [r for r in rows if r.get("event") == "nightly" and r.get("state") == "waiting" and r.get("night") == key]
    if waits and now - datetime.fromisoformat(waits[-1]["at"]) < RECHECK:
        return "", ""
    from fichero_builder import tip_watch
    reds = tip_watch.read().get("reds", [])
    journal.append("nightly", state="waiting", night=key, sha="", at=now.isoformat(), detail="no green tip in 24 h")
    if not waits:
        alert(f"the nightly of {key} waits for a green tip (none in 24 h); the tip's reds: {', '.join(reds)[:300] or 'none named'}; "
              f"it looks again every {RECHECK.seconds // 60} min until {GIVE_UP_AT:02d}:00")
    return "", ""


def logs_dir(night: str) -> Path:
    return Path(journal.STATE) / "nightly" / "logs" / night


def keep_log(night: str, name: str, output: str) -> Path:
    """Write a part's whole output to its log file under logs_dir(night) and delete the night folders older than LOG_DAYS."""
    f = logs_dir(night) / f"{name}.log"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(output)
    try:
        cutoff = datetime.strptime(night, "%Y-%m-%d") - timedelta(days=LOG_DAYS - 1)
    except ValueError:
        return f
    for d in f.parent.parent.iterdir():
        try:
            old = d.is_dir() and datetime.strptime(d.name, "%Y-%m-%d") < cutoff
        except ValueError:
            continue
        if old:
            shutil.rmtree(d, ignore_errors=True)  # the check, dmg and ci parts prune in parallel threads: one may remove it first
    return f


def red_detail(output: str) -> str:
    """What a red row keeps of a part: the lines naming an error, a failure or an .xcresult, then the tail of the output."""
    keys = [ln.strip() for ln in output.splitlines() if any(k in ln for k in BUILD_LOG_LINES)]
    return ("\n".join(dict.fromkeys(keys))[:1500] + "\n--\n" if keys else "") + output[-300:]


@dataclass
class Runners:
    """What the nightly does to the world; each takes the frozen sha and returns (rc, output). The tests replace them."""
    head: Callable[[], str]               # the integration head now
    check: Callable[..., tuple]           # (sha, part='check') verify-all --full in a clean tree at sha on check_runner
    dmg: Callable[[str], tuple]           # a clean tree at sha, auto-notes, then the dev DMG on build_machine
    smoke: Callable[[str], tuple]         # the smoke of that DMG on smoke_machine
    publish: Callable[[str], tuple]       # the GitHub dev prerelease and TestFlight
    text: Callable[[str], None]           # a text to the owner
    test_list: Callable[[str], str]       # sha -> what to try, one text
    cleanup: Callable[[str], tuple] | None = None  # after a green publish: the local DMGs, archives and staging of that and older releases are deleted
    sizes: Callable[[], str] | None = None         # the build folders' sizes, one line each, for the report
    tip: Callable[[str, str, str], tuple] | None = None  # (plan, sha, night) -> one plan of tip_full.PLANS on the frozen sha; None = off
    probe: Callable[[str, str], bool] | None = None  # (sha, pytest id) -> the test fails at that sha, in its own clone (the tip watch's bisect)
    hosted_swift: Callable[[str, str], tuple] | None = None  # (sha, night) -> (green|red|none, run id, failed log): the whole Swift plan on a hosted runner; None = off
    tree: str = ""                                 # the worktree of the base-reds-now lane, where the tip run's steps are queued
    perf: Callable[[str], tuple] | None = None     # sha -> the engine perf run on check_runner, after the night's other work (#8256); None = off
    bench: Callable[[str], tuple] | None = None    # sha -> the engine benchmark, 1 cold + 3 warm runs in one process, one PERF-RESULT line, on check_runner when idle (#8263); None = off
    ui: Callable[[str], tuple] | None = None       # sha -> the UX gate (XCUITests + ux_smoke) in the fichero-ux session (#9257); None = off
    ci: Callable[[str, str], tuple] | None = None  # (sha, night) -> hosted CI on the frozen sha (local.ci.nightly-gate-on-the-frozen-sha); None = off


def run_night(cfg: Cfg, r: Runners, sha: str, night: str, alert: Callable[[str], None]) -> bool:
    """The nightly's parts (`_run_parts`) with the tip run (tip_full) beside them: it starts on its own thread, nothing in the parts waits
    for it, and the night's process ends only after it (a red case is a base red and a step, never a red night)."""
    tip = threading.Thread(target=tip_full.run, args=(r.tip, sha, night, r.tree), name="tip-full") if r.tip else None
    gh = threading.Thread(target=tip_full.run_hosted, args=(r.hosted_swift, sha, night, r.tree), name="hosted-swift") if r.hosted_swift else None
    for t in (tip, gh):
        if t:
            t.start()
    try:
        published = _run_parts(cfg, r, sha, night, alert)
    finally:
        for t in (tip, gh):
            if t:
                t.join()
    if r.perf:  # perf needs an idle machine (it is VOID under load): it runs last, when the parts and the tip run are done; a red is a row, never a red night
        _perf_part(r, sha, night)
    if r.bench:  # the benchmark follows perf on the same idle machine: busy is a void row, only a genuine regression alerts
        _bench_part(r, sha, night, alert)
    if r.ui:  # the XCUITests and ux_smoke: a red is a row and one issue per red test, never a red night
        _ui_part(r, sha, night)
    return published


def _row_part(runner: Callable[[str], tuple], name: str, sha: str, night: str) -> tuple[int, str, str]:
    """(rc, output, kept log path) of one of the night's row parts: a runner that cannot run is red with its reason, a log that cannot be kept is said."""
    try:
        rc, out = runner(sha)
    except (RuntimeError, OSError, ValueError) as e:
        rc, out = 1, f"{type(e).__name__}: {e}"
    try:
        log = str(keep_log(night, name, out))
    except OSError as e:
        log, out = "", f"{out}\nlog not kept: {e}"
    return rc, out, log


def _ui_part(r: Runners, sha: str, night: str) -> None:
    rc, out, log = _row_part(r.ui, "ui", sha, night)
    journal.append("nightly", state=f"ui-{'red' if rc else 'green'}", night=night, sha=sha, detail=red_detail(out) if rc else out[-300:], log=log)
    if rc:
        reds, results = ui_nightly.parse(out)
        try:
            ui_nightly.file_reds(reds, night, sha, results, lambda *a: steps._gh("gh", *a))
        except (RuntimeError, OSError, ValueError, KeyError, steps.Refused) as e:  # a filing that fails is a row; the reds stay in the row above
            journal.append("nightly", state="ui-filing-failed", night=night, sha=sha, detail=f"{type(e).__name__}: {e}"[:300])


def _perf_part(r: Runners, sha: str, night: str) -> None:
    rc, out, log = _row_part(r.perf, "perf", sha, night)
    verdict = "red" if rc else perf_rung.verdict(perf_rung.read(out))
    journal.append("nightly", state=f"perf-{verdict}", night=night, sha=sha, detail=out[-300:] if verdict == "green" else red_detail(out), log=log)
    if verdict in ("green", "red") and not rc:
        _perf_series(perf_rung.read(out), sha, night)


def _gh_filer() -> Callable[..., str]:
    return lambda *a: steps._gh("gh", *a)


def _perf_series(res: dict | None, sha: str, night: str) -> None:
    """Append the night's figures to the series; each one over its tolerance files (or comments on) one issue (#9259). A filing that fails is a row."""
    now = perf_series.metrics(res)
    if not now:
        return
    past = perf_series.read(perf_series.path())
    found = perf_series.regressions(past, now)
    perf_series.record(perf_series.path(), night=night, sha=sha, metrics=now)
    journal.append("nightly", state="perf-series", night=night, sha=sha, regressed=[f["metric"] for f in found], metrics=len(now))
    try:
        gh = _gh_filer()
        issues = json.loads(gh("issue", "list", "--label", ui_nightly.LABEL, "--state", "open", "--json", "number,body,state", "--limit", "1000") or "[]")
        for f in found:
            body = perf_series.issue_body(f, night, sha, perf_series.commits_between(f["since"], sha))
            n, new = steps.file_by_key(gh, PERF_MILESTONE, f"perf-regression:{f['metric']}", f"Perf regression: {f['metric']}", body, issues, ui_nightly.LABEL)
            if not new:
                gh("issue", "comment", str(n), "--body", body)
    except (RuntimeError, OSError, ValueError, KeyError, steps.Refused) as e:
        journal.append("nightly", state="perf-series-filing-failed", night=night, sha=sha, detail=f"{type(e).__name__}: {e}"[:300])


BENCH_S = 7200
UI_S = 10800  # the UX gate's own timeout (#9257)


def bench_verdict(out: str) -> str:
    """green / red / void / refused of a bench run's one PERF-RESULT line (the driver discards its cold run and judges the median of the warm
    ones): no line, a garbled one or more than one is refused."""
    lines = perf_rung.PERF_LINE.findall(out)
    try:
        res = json.loads(lines[0]) if len(lines) == 1 else None
    except ValueError:
        res = None
    return perf_rung.verdict(res)


def _bench_part(r: Runners, sha: str, night: str, alert: Callable[[str], None]) -> None:
    rc, out, log = _row_part(r.bench, "bench", sha, night)
    verdict = "red" if rc else bench_verdict(out)
    journal.append("nightly", state=f"bench-{verdict}", night=night, sha=sha, detail=out[-300:] if verdict == "green" else red_detail(out), log=log)
    if verdict == "red" and not rc:  # a regression the trials found; a failed run is a row (like perf's), never an alert
        alert(f"the nightly bench of {sha[:9]} found a regression: {(out.strip().splitlines() or [''])[-1][:200]}")


def _run_parts(cfg: Cfg, r: Runners, sha: str, night: str, alert: Callable[[str], None]) -> bool:
    """The nightly of one frozen sha: check and DMG together, then the smoke, then the publish and the text, only if all green.
    A red part: nothing is published and ONE alert names the part. Returns whether it published."""
    def row(state, detail=""):
        journal.append("nightly", state=state, night=night, sha=sha, detail=detail[-300:])
    results: dict = {}

    def part(name, fn):
        try:
            results[name] = fn(sha)
        except (RuntimeError, OSError, ValueError) as e:  # a runner that cannot run is red with its reason
            results[name] = (1, f"{type(e).__name__}: {e}")
        rc, out = results[name]
        try:
            log = str(keep_log(night, name, out))
        except OSError as e:  # a log that cannot be kept is said in the row, never silently dropped
            log, out = "", f"{out}\nlog not kept: {e}"
        journal.append("nightly", state=f"{name}-{'green' if rc == 0 else 'red'}", night=night, sha=sha, detail=red_detail(out) if rc else out[-300:], log=log)
    first = (("check", r.check), ("dmg", r.dmg)) + ((("ci", lambda s: r.ci(s, night)),) if r.ci else ())  # hosted CI beside the local verify
    ts = [threading.Thread(target=part, args=(n, f)) for n, f in first]
    [t.start() for t in ts]
    [t.join() for t in ts]
    if any(rc for rc, _ in results.values()):
        bad = [n for n in ("check", "dmg", "ci") if n in results and results[n][0]]
        alert(f"the nightly of {sha[:9]} is red at {' and '.join(bad)}: {(results[bad[0]][1].strip().splitlines() or [''])[-1]}")
        return False
    part("smoke", r.smoke)
    if results["smoke"][0]:
        alert(f"the nightly of {sha[:9]} is red at smoke: {(results['smoke'][1].strip().splitlines() or [''])[-1]}")
        return False
    part("publish", r.publish)
    if results["publish"][0]:
        alert(f"the nightly of {sha[:9]} is red at publish: {(results['publish'][1].strip().splitlines() or [''])[-1]}")
        return False
    if r.cleanup:  # the release is on GitHub: its local copies and the older ones go; a failed clear is a row, the night stays published
        part("cleanup", r.cleanup)
    row("published")  # the release is out: a text that cannot go never makes the night read as unfinished
    try:
        r.text(r.test_list(sha) + (f"\nBuild folders:\n{r.sizes()}" if r.sizes else "") + (f"\n{results['ci'][1]}" if "ci" in results else ""))
    except Exception as e:  # noqa: BLE001 - one alert, so a person sends it
        row("text-red", f"{type(e).__name__}: {e}")
        alert(f"the nightly of {sha[:9]} is published but the owner's text failed: {e}")
    return True


def when_due(cfg: Cfg | None, r: Runners | None, now: datetime, alert: Callable[[str], None], chains, threads: list,
             spawn: Callable[[str, str], object] | None = None) -> None:
    """At each tick: past the freeze with no candidate row for the night, journal the integration head as the candidate and start the
    nightly: inline when `chains` is None (the tests, a one-shot loop), else through `spawn` (local.nightly.detached: its own process,
    which a loop re-exec neither waits for nor kills), else in a thread as before."""
    if cfg is None or r is None:
        return
    night, sha = candidate_sha(now, cfg, alert)
    if not night:
        return
    if spawn is not None and chains is not None:
        # 2026-11-25 03:23: the candidate row was written and the loop restarted before its thread ran the night; the night was lost.
        # The detached process starts FIRST: a restart before the row below starts it again, and a live pid refuses a second one
        spawn(sha, night)
        journal.append("nightly", state="candidate", night=night, sha=sha, detail="the green tip at the freeze")
        return
    journal.append("nightly", state="candidate", night=night, sha=sha, detail="the green tip at the freeze")
    if chains is None:
        run_night(cfg, r, sha, night, alert)
    else:
        t = threading.Thread(target=run_night, args=(cfg, r, sha, night, alert), name="nightly", daemon=True)
        threads.append(t)
        t.start()


# --- the real runners -------------------------------------------------------------------------------------------------------

def _on(machine: str, script: str, timeout_s: float, tail: int | None = 2000) -> tuple:
    """Run a shell script on `machine`: 'local' here, else `host[:dir]` over ssh (the dir is where `_tree` puts the part's clone).
    (rc, output: its last `tail` characters, all of it with None). ponytail: no placement or lock logic."""
    if machine == "local":
        argv = ["bash", "-ec", script]
    else:
        argv = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", machine.split(":")[0], script]
    try:
        p = subprocess.run(argv, capture_output=True, text=True, timeout=timeout_s)
    except (subprocess.TimeoutExpired, OSError) as e:
        return 1, str(e)
    out = p.stdout + p.stderr
    return p.returncode, out if tail is None else out[-tail:]


def _q(path: str) -> str:
    """A path as one shell word; a leading ~/ is the remote's home."""
    return '"$HOME"/' + shlex.quote(path[2:]) if path.startswith("~/") else shlex.quote(path)


def _tree(machine: str, state, part: str) -> str:
    """The part's one fixed clone dir on `machine`: under the state dir here, under the machine's `:dir` (default ~/fichero-nightly) over
    ssh. A fixed path, so a night's clone replaces the last one's: nothing piles up and no name is guessable per process."""
    if machine == "local":
        return str(Path(state) / "nightly" / part)
    return f"{machine.split(':', 1)[1] if ':' in machine else '~/fichero-nightly'}/{part}"


DEV_APP = "fichero/build/xcode/Products/Dev Embedded/Fichero.app"  # scripts/tier_build_map.sh: dev = the "Dev Embedded" configuration


def _clean_tree(origin: str, sha: str, tree: str) -> str:
    """Shell: a fresh clone of `origin` checked out at `sha` in `tree` (never the loop's checkout)."""
    t = _q(tree)
    # ponytail: borrow objects from the Mac's own checkout when it has one (2026-12-12: GitHub full clones stalled 3 times at freeze);
    # --reference-if-able is a no-op on a machine without ~/code/fichero
    return (f"rm -rf {t} && git clone -q --no-checkout {shlex.quote(origin)} {t} --reference-if-able ~/code/fichero"
            f" && git -C {t} checkout -q {shlex.quote(sha)}")


def real_runners(root, cfg: Cfg, branch: str, state, texter: Callable[[str], None] | None = None) -> Runners:
    """Runners over clean clones of `origin` at the frozen sha. The check runs `builder verify-all --full` in its tree; the DMG runs
    `release_guard.py auto-notes <version>` and then `release-all.sh --dev --skip-testflight` in its own. Each part has one fixed clone
    dir (`_tree`), replaced by the next night's. The smoke runs in the DMG's tree, or, on another machine, in a clone of the sha with the
    built app copied over. ponytail: one machine per part, no placement."""
    u = subprocess.run(["git", "-C", str(root), "remote", "get-url", "origin"], capture_output=True, text=True)
    if u.returncode:
        raise RuntimeError(f"no origin remote in {root}: the nightly clones it")
    origin = u.stdout.strip()
    app = DEV_APP  # the nightly builds `release-all.sh --dev`, whose app is the Dev Embedded configuration's (03:53: Release was not there)
    if cfg.smoke_machine != cfg.build_machine and cfg.build_machine != "local":
        raise ValueError("[nightly]: a smoke_machine other than the build_machine needs a local build_machine (the app is copied from here)")

    def tree(machine: str, part: str) -> str:
        return _tree(machine, state, part)

    venv = project_venv(root)

    def env(machine: str) -> str:
        """A part on this machine runs with the project venv first on PATH (2026-11-25 03:40: a bare `python3` found no tomllib)."""
        return f"export PATH={_q(venv)}/bin:\"$PATH\" && " if machine == "local" and venv else ""

    def link_venv(machine: str, t: str) -> str:
        """The DMG clone is a plain clone, so find_project_python.sh finds no .venv in it (03:40: "project Python not found")."""
        # excluded: .gitignore's `.venv/` matches a directory, not a link, so the link would make the clone read as dirty
        return f" && ln -sfn {_q(venv)} {_q(t)}/.venv && echo .venv >> {_q(t)}/.git/info/exclude" if machine == "local" and venv else ""

    def check(sha, part="check"):  # the tip watch's whole-suite run passes its own part: a clone of its own, never the nightly's mid-run
        t = tree(cfg.check_runner, part)
        # a remote Mac has no jail user: the check runs as the ssh login user, its journal beside the tree (not the loop's state path)
        where = f"--no-jail --state {_q(t + '-state')}" if cfg.check_runner != "local" else f"--state {shlex.quote(str(state))}"
        return _on(cfg.check_runner, f"{env(cfg.check_runner)}{_clean_tree(origin, sha, t)} && cd {_q(t)}/fichero-builder && GATE_FOOTPRINT_MB={cfg.check_footprint_mb} PYTHONPATH=. python3 -m fichero_builder verify-all --full --root {_q(t)} {where}", 14400, tail=None)

    def probe(sha, case):
        t = tree(cfg.check_runner, "tip-probe")
        f = case.partition("::")[0]
        script = (f"{env(cfg.check_runner)}{_clean_tree(origin, sha, t)} && cd {_q(t)} && {{ [ -e {shlex.quote(f)} ] || cd fichero-server; }} && "
                  f"python3 -m pytest {shlex.quote(case)} -q -p no:cacheprovider")
        return _on(cfg.check_runner, script, 3600)[0] == 1  # pytest's 1 = the test failed; any other code (no such test, not run) is no red

    def dmg(sha):
        t = tree(cfg.build_machine, "dmg")
        version = f"$(sed -n 's/^MARKETING_VERSION = //p' {_q(t)}/fichero/Configs/Version.xcconfig | head -1)"
        polls = cfg.notarize_timeout_min * 60 // NOTARY_POLL_S  # scripts/notarize.sh submits, then polls this many times (never --wait)
        return _on(cfg.build_machine, f"{env(cfg.build_machine)}{_clean_tree(origin, sha, t)}{link_venv(cfg.build_machine, t)} && cd {_q(t)} && python3 scripts/release_guard.py auto-notes {version} && "
                   f"FICHERO_NOTARY_POLL_SECONDS={NOTARY_POLL_S} FICHERO_NOTARY_MAX_POLLS={polls} scripts/release-all.sh --dev --skip-testflight",
                   BUILD_S + notarize_budget_s(cfg), tail=None)

    def smoke(sha):
        built, here = tree(cfg.build_machine, "dmg"), tree(cfg.smoke_machine, "smoke")
        if cfg.smoke_machine == cfg.build_machine:
            return _on(cfg.smoke_machine, f"{env(cfg.smoke_machine)}cd {_q(built)} && APP_SRC={_q(built)}/{shlex.quote(app)} "
                       "scripts/smoke-release-embedded-backend.sh", 3600, tail=None)
        host = cfg.smoke_machine.split(":")[0]  # the app is only in the build tree: clone the sha there, copy the app over, smoke it
        rc, out = _on(cfg.smoke_machine, f"{_clean_tree(origin, sha, here)} && mkdir -p {_q(here)}-app/Fichero.app", 1800)
        if rc:
            return rc, out
        # the copy lives BESIDE the clone, which `_clean_tree` wipes each night: rsync then sends only what changed since the last
        # night (2026-11-26: 3.7 GB again after the wipe, past the hour); and its path has no space for the remote shell to split
        there = f"{here[2:] if here.startswith('~/') else here}-app/Fichero.app"  # a remote path with no ~/ is relative to its home
        rc, out = _on("local", f"rsync -a --delete {_q(built)}/{shlex.quote(app)}/ {shlex.quote(f'{host}:{there}/')}", 3600)
        if rc:
            return rc, out
        return _on(cfg.smoke_machine, f"cd {_q(here)} && APP_SRC={_q(here)}-app/Fichero.app scripts/smoke-release-embedded-backend.sh", 3600, tail=None)

    def gate_py() -> str:
        """The Python of the check runner's gate: `python3` here, else the venv of the gate [check].remote names for that host (a remote bare
        python3 has no fichero-server dependencies); no such gate -> "" (the caller says REFUSED)."""
        if cfg.check_runner == "local":
            return "python3"
        ccfg = check_tool.load(root)
        gate = next((g.partition(":")[2] for g in check_tool._runners(ccfg) if g.partition(":")[0] == cfg.check_runner.partition(":")[0] and ":" in g), "")
        return _q(check_tool._gate_python(ccfg, gate)) if gate else ""

    def no_gate() -> tuple:
        return 0, 'PERF-RESULT {"ok": false, "reds": ["REFUSED: no [check].remote gate dir for ' + cfg.check_runner.partition(":")[0] + '"]}'

    def perf(sha):  # a clone of its own on the check runner's Python gate: never the build lock, never the build tree
        t = tree(cfg.check_runner, "perf")
        py = gate_py()
        if not py:
            return no_gate()
        return _on(cfg.check_runner, f"{env(cfg.check_runner)}{_clean_tree(origin, sha, t)} && cd {_q(t)} && {py} scripts/perf_engine_run.py --baseline scripts/perf_baseline.json", PERF_S, tail=None)

    def bench(sha):  # the same clone rule; the corpus is generated in it, the history and baseline live beside the clones so they outlive them
        t = tree(cfg.check_runner, "bench")
        py = gate_py()
        if not py:
            return no_gate()
        keep = '"$HOME"/fichero-bench'
        run = f"PYTHONPATH=fichero-server/src {py} -m fichero_server.evaluation.engine_bench --corpus bench-corpus --baseline {keep}/baseline.json --history {keep}/history.jsonl"
        return _on(cfg.check_runner, f"{env(cfg.check_runner)}{_clean_tree(origin, sha, t)} && cd {_q(t)} && mkdir -p {keep} && {{ [ -e {keep}/baseline.json ] || cp fichero-server/scripts/bench_baseline.json {keep}/baseline.json; }} && {py} fichero-server/scripts/bench_corpus.py bench-corpus && {run}", BENCH_S, tail=None)

    def ui(sha):  # the UX gate in the fichero-ux session that FICHERO_UX_GATE_CMD reaches (as ux_gate_soft.sh); a clone of its own
        t = tree(cfg.smoke_machine, "ui")
        return _on(cfg.smoke_machine, f"{env(cfg.smoke_machine)}{_clean_tree(origin, sha, t)} && cd {_q(t)} && {os.environ['FICHERO_UX_GATE_CMD']}", UI_S, tail=None)

    def publish(sha):
        return _on(cfg.build_machine, f"{env(cfg.build_machine)}cd {_q(tree(cfg.build_machine, 'dmg'))} && scripts/release-all.sh --{cfg.publish} --skip-dmg --github --prerelease", 7200, tail=None)

    def test_list(sha):
        rel = client.release_branch(root)  # "" = no release branch: the last 30 commits
        p = subprocess.run(["git", "-C", str(root), "log", "--format=- %s", f"origin/{rel}..{sha}" if rel else sha], capture_output=True, text=True)
        return f"Fichero dev build {sha[:9]} is published. To try:\n" + "\n".join(p.stdout.splitlines()[:30])

    def cleanup(sha):
        t = tree(cfg.build_machine, "dmg")
        loop_releases = f" && rm -rf {_q(str(root))}/build/releases/*.dmg {_q(str(root))}/build/releases/*.xcarchive {_q(str(root))}/build/releases/dmg-stage" if cfg.build_machine == "local" else ""
        return _on(cfg.build_machine, f"rm -rf {_q(t)}/build/releases{loop_releases}", 1800)

    def sizes():
        t = tree(cfg.build_machine, "dmg")
        dirs = " ".join(f"{_q(t)}/{d}" for d in ("build", "fichero/build", "fichero-server/build"))
        return _on(cfg.build_machine, f"du -sh {dirs} 2>/dev/null; true", 600)[1].strip()

    def tip(plan, sha, night):
        t = tree(cfg.build_machine, "tip")
        results = f"{t}-results/tip-{plan}.xcresult"
        keep = f"if [ -d {_q(results)} ]; then cp -R {_q(results)} {_q(str(logs_dir(night)))}/ 2>/dev/null; fi"
        return _on(cfg.build_machine, f"{env(cfg.build_machine)}{_clean_tree(origin, sha, t)} && mkdir -p {_q(t)}-results && "
                   f"({tip_full.shell(plan, _q(t), _q(results))}); rc=$?; {keep}; exit $rc", TIP_S, tail=None)

    def hosted_swift(sha, night):
        h = ci.Hosted(replace(cic, wait_min=100, start_min=100), str(root))  # one client: push, dispatch, jobs and logs all use the loaded [ci] repo and remote
        got = actions.fetch_swift(root, sha, "nightly", client.land_branch(root), "tests", [], 100 * 60, h=h)
        if got["state"] != "red":
            return got["state"], str(got.get("run", "")), got.get("why", "")
        return "red", str(got["run"]), "\n".join(h.failed_log(got["run"], j["id"]) for j in h.jobs(str(got["run"])) if j.get("conclusion") == "failure")

    def head():
        out = subprocess.run(["git", "-C", str(root), "rev-parse", f"origin/{branch}"], capture_output=True, text=True)
        if out.returncode:
            raise RuntimeError(f"no origin/{branch}: {out.stderr.strip()}")
        return out.stdout.strip()
    import tomllib
    from fichero_builder import ci
    try:
        cic = ci.load(tomllib.loads((Path(root) / "harness.toml").read_text()))
    except (OSError, ValueError):
        cic = ci.Cfg()
    hosted = ci.Hosted(cic, str(root)) if cic.nightly else None
    ci_part = (lambda sha, night: ci.nightly_part(cic, hosted, sha, night, lambda m: (texter or text_owner)(m))) if hosted else None
    return Runners(head=head, check=check, dmg=dmg, smoke=smoke, publish=publish, text=texter or text_owner, test_list=test_list, cleanup=cleanup, sizes=sizes,
                   tip=tip, probe=probe, ui=ui if os.environ.get("FICHERO_UX_GATE_CMD") else None, perf=perf, bench=bench, hosted_swift=hosted_swift if cic.nightly else None, tree=str(Path(root).parent / f"wt-{tip_full.LANE}"), ci=ci_part)


def project_venv(root) -> str:
    """The project's venv dir, as scripts/find_project_python.sh finds it from the loop's checkout ('' when it finds none)."""
    f = Path(root) / "scripts" / "find_project_python.sh"
    if not f.is_file():
        return ""
    p = subprocess.run(["bash", str(f), str(root)], capture_output=True, text=True)
    return str(Path(p.stdout.strip()).parent.parent) if p.returncode == 0 and p.stdout.strip() else ""


_MISSING_REQUIRES = ("import importlib.metadata as m, sys; "
                     "bad = []\nfor n in NAMES:\n    try: m.version(n)\n    except m.PackageNotFoundError: bad.append(n)\n"
                     "print('missing: ' + ' '.join(bad)); sys.exit(1 if bad else 0)")


def briefcase_requires(root) -> list[str]:
    """#6444 item 3: the distribution names every `[tool.briefcase...] requires` list of fichero-server/pyproject.toml names ([] when there is no such file)."""
    import re
    import tomllib
    f = Path(root) / "fichero-server" / "pyproject.toml"
    if not f.is_file():
        return []
    names: list[str] = []
    def walk(d):
        for k, v in d.items():
            if k == "requires" and isinstance(v, list):
                names.extend(m.group(0) for x in v if isinstance(x, str) and (m := re.match(r"[A-Za-z0-9][A-Za-z0-9._-]*", x.strip())))
            elif isinstance(v, dict):
                walk(v)
    walk(tomllib.loads(f.read_text()).get("tool", {}).get("briefcase", {}))
    return sorted(set(names))


def preflight(root, cfg: Cfg, rules: dict, which: Callable[[str], tuple] | None = None) -> list[str]:
    """What would make tonight's nightly red before any build: each one cheap to read (local.nightly.preflight, 2026-11-25: three
    reds, each found hours into the night). [] = go. `which(script)` runs a shell line on 'local' (the tests fake it)."""
    run = which or (lambda script: _on("local", script, 60))
    cfg = resolve_smoke(cfg, lambda m: not (_on(m, "true", 30) if which is None else run(f"ssh {m.split(':')[0]} true"))[0])
    out = []
    venv = project_venv(root)
    if any(m == "local" for m in (cfg.check_runner, cfg.build_machine, cfg.smoke_machine)):
        if not venv:
            out.append("no project venv: scripts/find_project_python.sh finds none from the loop's checkout, so the DMG part's "
                       "release scripts would stop at 'project Python not found'")
        else:
            rc, said = run(f"{_q(venv)}/bin/python -c 'import sys, tomllib; print(sys.version.split()[0])'")
            if rc:
                out.append(f"the project venv's python ({venv}) cannot import tomllib: {said.strip()[-120:]}")
            elif names := briefcase_requires(root):
                rc, said = run(f"{_q(venv)}/bin/python -c {shlex.quote(_MISSING_REQUIRES.replace('NAMES', repr(names)))}")
                if rc:
                    out.append(f"the project venv ({venv}) lacks briefcase requires, so a test fails an hour into the check: {said.strip()[-200:]}")
    for m in {cfg.check_runner, cfg.smoke_machine, cfg.build_machine} - {"local"}:
        rc, said = _on(m, "true", 30) if which is None else run(f"ssh {m.split(':')[0]} true")
        if rc:
            out.append(f"{m.split(':')[0]} is not reachable over ssh: {said.strip()[-120:]}")
    if not os.environ.get("FICHERO_NIGHTLY_TEXT_TO"):
        out.append("FICHERO_NIGHTLY_TEXT_TO is unset in the loop's environment: the published text would fail")
    return out


def text_owner(msg: str) -> None:
    """An iMessage to FICHERO_NIGHTLY_TEXT_TO; an unset variable is an error, not a silent skip."""
    to = os.environ.get("FICHERO_NIGHTLY_TEXT_TO")
    if not to:
        raise RuntimeError("FICHERO_NIGHTLY_TEXT_TO names nobody to text")
    script = f'tell application "Messages" to send {_as(msg)} to participant {_as(to)} of (1st account whose service type = iMessage)'
    subprocess.run(["osascript", "-e", script], check=True, capture_output=True, text=True)


def _as(s: str) -> str:
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'



# --- the detached nightly (local.nightly.detached, #6589: the loop's re-exec killed the nightly thread seconds after its candidate row) ---

PID = "nightly.pid"  # under the state dir: {"pid", "night", "sha", "started"} of the running nightly process; the lock and the adoption key


def _alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def running(state, alive: Callable[[int], bool] = _alive) -> dict:
    """The pid file's record when that process is alive, else {}."""
    try:
        doc = json.loads((Path(state) / PID).read_text())
    except (OSError, ValueError):
        return {}
    return doc if isinstance(doc.get("pid"), int) and alive(doc["pid"]) else {}


def start_detached(root, state, sha: str, night: str, popen=subprocess.Popen, alive: Callable[[int], bool] = _alive) -> int:
    """`builder nightly-run` as its own session (setsid): no loop thread holds it, so a re-exec neither waits for it nor ends it. One at a
    time: a live pid file refuses a second (a row says so). Returns the pid, or 0 when one already runs."""
    state = Path(state)
    if cur := running(state, alive):
        journal.append("nightly", state="already-running", night=night, sha=sha, detail=f"pid {cur['pid']} runs the night of {cur.get('night')}")
        return 0
    state.mkdir(parents=True, exist_ok=True)
    pkg = Path(__file__).resolve().parents[1]
    env = {**os.environ, "PYTHONPATH": str(pkg)}
    with open(state / "nightly.log", "a") as log:
        p = popen([sys.executable, "-m", "fichero_builder", "nightly-run", "--root", str(root), "--state", str(state), "--sha", sha, "--night", night],
                  stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT, start_new_session=True, cwd=str(pkg), env=env)
    tmp = state / f"{PID}.tmp"
    tmp.write_text(json.dumps({"pid": p.pid, "night": night, "sha": sha, "started": datetime.now().isoformat(timespec="seconds")}))
    tmp.replace(state / PID)
    journal.append("nightly", state="detached", night=night, sha=sha, detail=f"pid {p.pid}: its own process, adopted by pid after a restart")
    return p.pid


ADOPTED: set = set()  # the pids this loop process has said it adopted (one row each)


def adopt(state, alert: Callable[[str], None], alive: Callable[[int], bool] = _alive) -> None:
    """Each tick: a live nightly process from the pid file is adopted (one row per loop process); a dead one whose night has no
    `published` and no red row ended without its result: one alert, and the pid file goes."""
    f = Path(state) / PID
    try:
        doc = json.loads(f.read_text())
    except (OSError, ValueError):
        return
    pid, night = doc.get("pid"), doc.get("night", "")
    if isinstance(pid, int) and alive(pid):
        if pid not in ADOPTED:
            ADOPTED.add(pid)
            journal.append("nightly", state="adopted", night=night, sha=doc.get("sha", ""), detail=f"pid {pid} still runs: watched by pid")
        return
    f.unlink(missing_ok=True)
    ended = any(r.get("event") == "nightly" and r.get("night") == night and (r.get("state") == "published" or str(r.get("state", "")).endswith("-red"))
                for r in journal.read())
    if not ended:
        alert(f"the nightly of {str(doc.get('sha', ''))[:9]} (night {night}) ended with no result: pid {pid} is gone")


def run_detached(root, state, sha: str, night: str, alert: Callable[[str], None], runners: Runners | None = None) -> bool:
    """The body of `builder nightly-run`: the night's parts with the real runners; the pid file goes when it ends, if it is still this one."""
    import tomllib
    cfg = load(tomllib.loads((Path(root) / "harness.toml").read_text()))
    if cfg is None:
        raise ValueError("harness.toml has no [nightly]")
    rules = tomllib.loads((Path(root) / "harness.toml").read_text())
    if runners is None:
        was, cfg = cfg.smoke_machine, resolve_smoke(cfg, lambda m: not _on(m, "true", 30)[0])
        if cfg.smoke_machine != was:
            journal.append("nightly", state="smoke-fallback", night=night, sha=sha, detail=f"{was} is down: the smoke runs on {cfg.smoke_machine}")
    if runners is None and (bad := preflight(root, cfg, rules)):  # said at the freeze, not hours in; the night still runs
        journal.append("nightly", state="preflight-red", night=night, sha=sha, detail="; ".join(bad)[-300:])
        alert(f"the nightly of {sha[:9]} starts with a problem: {bad[0]}")
    try:
        return run_night(cfg, runners or real_runners(root, cfg, client.land_branch(root), state), sha, night, alert)
    finally:
        f = Path(state) / PID
        try:
            if json.loads(f.read_text()).get("pid") == os.getpid():
                f.unlink()
        except (OSError, ValueError):
            pass


def status(rows: list[dict], nights: int = 3) -> list[str]:
    """`builder nightly-status`: the last `nights` nights' part rows, a red part with the path of its whole log."""
    from fichero_builder import console
    keys = sorted({r["night"] for r in rows if r.get("event") == "nightly" and r.get("night")})[-nights:]
    out = []
    for n in keys:
        out.append(f"night {n}")
        pl = console.per_landing([r for r in rows if str(r.get("ts", "")).startswith(n)])  # the night's calendar day; target 0.5 (#6893)
        out.append(f"  alerts per landing {pl['alerts_per_landing']} ({pl['alerts']} alerts, {pl['landings']} landings; {pl['auto']} answered by a rule)"
                   if pl["landings"] else "  alerts per landing: none landed")
        for r in (r for r in rows if r.get("event") == "nightly" and r.get("night") == n):
            red = str(r.get("state", "")).endswith("-red")
            out.append(f"  {r['ts']} {r['state']}" + (f"  log: {r['log']}" if red and r.get("log") else ""))
        out += [f"  {tip_full.line(r)}" for r in rows if r.get("event") == "tip-full" and r.get("night") == n]
    return out
