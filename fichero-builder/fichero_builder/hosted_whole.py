"""local.throughput.train-whole-tests-on-hosted-linux (#8091), report-only: with `[ci].hosted_whole = "report"` a merge train's
whole-tests rung also runs on GitHub's hosted Linux (python-check.yml, two lean ubuntu jobs) beside the Macs, and one `ci` row
`train-python-report` says whether the two agree. Nothing waits for it and nothing lands or goes back from it: the rung's result is
the Macs' own, returned at once. Once trains agree, a later step may let the hosted green stand for the Macs' run.

The candidate is not public: it holds step commits no one has pushed. It goes to GitHub only after a gitleaks-only scan of
base..candidate is clean (push_gate.gitleaks_scan, in a scratch tree of its own, on a runner); anything else is a `not-run` row with
the reason, and nothing is pushed. It goes to `builder/train-<id>`, a ref no workflow's push trigger names (actions.HEAD_PREFIX), and
python-check.yml is dispatched from builder/guards at the pinned sha, as a check's hosted Python rung is. A train reports once, for
its first whole-tests run: the step searches and bisects that follow are the Macs' alone. In `rung` mode (#9171) every whole-tests
run of the train that reaches `beside` (its first, and each later one; not the step search) races GitHub against the Macs; the Macs' run stays on the train's own thread."""
from __future__ import annotations

import threading
import tomllib
from pathlib import Path

from fichero_builder import journal

REPORTED: set = set()  # train ids already reported in this process
LOCAL_WAIT_S = 3 * 3600.0  # the report row waits this long for the Macs' verdict, then says local "none"
PREFIXES = ("fichero-server/", "fichero-builder/")  # what python-check.yml runs (check_tool.HOSTED_PY_PREFIXES)


def mode(pinned) -> str:
    """`[ci].hosted_whole` of the pinned rules: "off" when unset or unreadable."""
    from fichero_builder import ci
    try:
        return ci.load(tomllib.loads((Path(pinned) / "harness.toml").read_text())).hosted_whole
    except (OSError, ValueError):
        return "off"


def deciding() -> bool:
    """ci.hosted-decides-after-agreement: ten `train-python-report` rows in a row with both verdicts, all agreeing."""
    return journal.deciding("train-python-report", "agree")


def alone(pinned, area: str) -> bool:
    """#9183: GitHub's Linux is a full tester for `area` (its `[train.<area>].testers` names "hosted-linux" and "mac") and its verdicts agreed
    with the Macs' on 18 of the last 20 trains of that area: the hosted green answers alone."""
    from fichero_builder import train, train_areas
    try:
        cfg = train_areas.overlay(train.load(tomllib.loads((Path(pinned) / "harness.toml").read_text())), area)
    except (OSError, ValueError):
        return False
    return bool(area) and {"hosted-linux", "mac"} <= set(cfg.testers) and journal.agreement("train-python-report", "agree", area)


def _decide(local, tree, cand: str, files: list[str], *, repo, pinned, tid: str, base: str, cfg, paths: list[str], area: str = "", facts=None) -> tuple:
    """Deciding: the hosted run goes first and a green is the rung's answer, journaled as `train-python-decide` (no Mac verdict, so it
    neither counts nor breaks the streak). Anything else is checked on the Macs, and a hosted red against a Mac green is a disagreement:
    a report row with agree False ends deciding and alerts."""
    row: dict = {"train": tid, "sha": cand, "paths": paths, "area": area}
    try:
        row.update(_hosted(repo, pinned, tid, base, cand, paths, cfg))
    except Exception as e:  # noqa: BLE001 - an error here is a not-run row and the Macs run
        row.update(hosted="not-run", why=f"{type(e).__name__}: {e}"[:300])
    if row["hosted"] == "green":
        journal.append("ci", state="train-python-decide", **row)
        if facts is not None:  # the hosted run covered every dir the steps owe, as in _first_green: no owed-not-run hold
            facts.last = {**getattr(facts, "last", {}), "dirs": list(paths)}
        return True, "hosted whole-tests green"
    res = local(tree, cand, files)
    row["local"] = "not-run" if res[0] is None else "green" if res[0] else "red"
    row["agree"] = None if "not-run" in (row["hosted"], row["local"]) else (row["hosted"] == "green") == (row["local"] == "green")
    journal.append("ci", state="train-python-report", decided=True, **row)
    if row["agree"] is False:
        from fichero_builder import queue
        queue.alert(tid, "hosted-whole", f"the hosted verdict stopped deciding: whole-tests was {row['hosted']} on GitHub (run {row.get('run', '')}) and {row['local']} on the Mac", str(journal.STATE / "journal.jsonl"), ["dismiss"])
    return res


def race(hosted, local, *, key: str) -> tuple[str, tuple]:
    """local.train.whole-tests-first-green-wins (#9171): `hosted()` runs on a worker thread and `local()` on the calling thread, so the
    Macs' run keeps the train's per-thread state (limits, key, judge, facts) and the tree and jail outlive it. Each returns (ok, why)
    with ok True, False (red) or None (no verdict). A hosted verdict puts `key` in check_tool.CANCELLED: the Macs' commands end at their
    next poll (check_tool.cancel_requested, which marks the key hit) and, when one did stop for that reason, the hosted verdict answers. A Mac red that was not a
    stop, and a hosted red, hold the train. With no verdict from the Macs, the hosted answer is waited for. Returns (winner, (ok, why))."""
    from fichero_builder import check_tool
    got, done, lock, closed = {}, threading.Event(), threading.Lock(), []

    def run_hosted():
        try:
            r = hosted()
        except Exception as e:  # noqa: BLE001 - a runner that raised proved nothing: no verdict, never a green
            r = (None, f"github: NOT RUN: {type(e).__name__}: {e}"[:300])
        got["r"] = r
        with lock:  # a verdict after the race closed must not cancel the train's later runs under the same key
            if r[0] is not None and key and not closed:  # no key, no cancel: the Macs' run then ends on its own
                check_tool.CANCELLED[key] = False
        done.set()

    threading.Thread(target=run_hosted, name="whole-tests-github", daemon=True).start()
    try:
        r = local()
    except Exception as e:  # noqa: BLE001
        r = (None, f"mac: NOT RUN: {type(e).__name__}: {e}"[:300])
    with lock:
        closed.append(1)
        stopped = check_tool.CANCELLED.pop(key, False)
    if stopped and got.get("r", (None,))[0] is not None:
        return "github", got["r"]
    if r[0] is False or (r[0] is True and got.get("r", (None,))[0] is not False):
        return "mac", r
    if r[0] is True:  # the Macs are green and GitHub already said red: a red from any is a red
        return "github", got["r"]
    done.wait(LOCAL_WAIT_S)  # the Macs had no verdict: GitHub's own bounded wait decides
    return ("github", got["r"]) if "r" in got else ("mac", r)


def _first_green(local, tree, cand: str, files: list[str], *, repo, pinned, tid: str, base: str, cfg, dirs, facts) -> tuple:
    """`[ci].hosted_whole = "rung"`: the hosted run and the Macs' rung race; the first green answers (a hosted green sets the dirs it
    covered on `facts`, so an owed step is not held back as not run). Journals which runner answered and what GitHub said."""
    paths = sorted(dirs)
    if not paths or not all(p.startswith(PREFIXES) for p in paths):  # python-check.yml runs only those: the Macs' rung alone
        journal.append("ci", state="train-python-rung", train=tid, sha=cand, hosted="not-run",
                       why=f"a whole-tests path outside {PREFIXES}: python-check.yml runs only those", paths=paths)
        return local(tree, cand, files)
    hosted_row: dict = {}

    def github():
        row = {"train": tid, "sha": cand, "paths": paths}
        try:
            row.update(_hosted(repo, pinned, tid, base, cand, paths, cfg))
        except Exception as e:  # noqa: BLE001 - an error here is a not-run answer; the Macs still run
            row.update(hosted="not-run", why=f"{type(e).__name__}: {e}"[:300])
        hosted_row.update(row)
        verdict = {"green": True, "red": False}.get(row["hosted"])
        return verdict, f"hosted whole-tests {row['hosted']} on GitHub (run {row.get('run', '')})"

    from fichero_builder import check_tool
    name, res = race(github, lambda: local(tree, cand, files), key=check_tool._KEY[0] or "")
    journal.append("ci", state="train-python-rung", train=tid, sha=cand, paths=paths, winner=name, hosted=hosted_row.get("hosted", "none"),
                   run=hosted_row.get("run", ""), ok=res[0])
    if res[0] is True and name == "github" and facts is not None:
        facts.last = {**getattr(facts, "last", {}), "dirs": list(dirs)}  # the hosted run covered every dir the steps owe
    return res


def beside(local, tree, cand: str, files: list[str], *, repo, pinned, tid: str, base: str, cfg, dirs, start=threading.Thread, facts=None, area: str = "") -> tuple:
    """`local(tree, cand, files)`, the Macs' whole-tests rung, unchanged and returned as it ends; in report mode, the first time for
    `tid`, the hosted run starts first in a thread (`start`) and journals the agreement once both have a verdict. In rung mode the
    hosted run and the Macs race and the first green answers (`_first_green`)."""
    paths = sorted(dirs)
    if cand and mode(pinned) in ("rung", "report") and paths and all(p.startswith(PREFIXES) for p in paths) and alone(pinned, area):
        return _decide(local, tree, cand, files, repo=repo, pinned=pinned, tid=tid, base=base, cfg=cfg, paths=paths, area=area, facts=facts)
    if mode(pinned) == "rung" and cand:
        return _first_green(local, tree, cand, files, repo=repo, pinned=pinned, tid=tid, base=base, cfg=cfg, dirs=dirs, facts=facts)
    if mode(pinned) != "report" or tid in REPORTED or not cand:
        return local(tree, cand, files)
    REPORTED.add(tid)
    if paths and all(p.startswith(PREFIXES) for p in paths) and deciding():
        return _decide(local, tree, cand, files, repo=repo, pinned=pinned, tid=tid, base=base, cfg=cfg, paths=paths, area=area, facts=facts)
    done, box = threading.Event(), {}
    if not paths or not all(p.startswith(PREFIXES) for p in paths):
        journal.append("ci", state="train-python-report", train=tid, sha=cand, hosted="not-run",
                       why=f"a whole-tests path outside {PREFIXES}: python-check.yml runs only those", paths=paths)
        return local(tree, cand, files)
    start(target=_report, args=(repo, pinned, tid, base, cand, paths, cfg, done, box, area), name=f"hosted-whole-{tid}", daemon=True).start()
    try:
        res = local(tree, cand, files)
        box["local"] = res
        return res
    finally:
        done.set()


def _report(repo, pinned, tid: str, base: str, cand: str, paths: list[str], cfg, done: threading.Event, box: dict, area: str = "") -> dict:
    """The hosted half: scan, push, dispatch, wait; then the one row. Never raises (a thread's error is the row's `why`)."""
    row: dict = {"train": tid, "sha": cand, "paths": paths, "area": area}
    try:
        row.update(_hosted(repo, pinned, tid, base, cand, paths, cfg))
    except Exception as e:  # noqa: BLE001 - report-only: an error here is a not-run row, never the train's
        row.update(hosted="not-run", why=f"{type(e).__name__}: {e}"[:300])
    done.wait(LOCAL_WAIT_S)
    res = box.get("local")
    local_ok = None if res is None else res[0]
    row["local"] = "none" if res is None else "green" if local_ok is True else "red" if local_ok is False else "not-run"
    row["agree"] = None if "not-run" in (row["hosted"], row["local"]) or row["local"] == "none" else (row["hosted"] == "green") == (row["local"] == "green")
    journal.append("ci", state="train-python-report", **row)
    return row


def _hosted(repo, pinned, tid: str, base: str, cand: str, paths: list[str], cfg) -> dict:
    from fichero_builder import actions, ci, check_tool, push_gate
    tree = check_tool._scratch_tree(repo, cand, pinned, cfg, overlay=False)
    try:  # the same gate as a check's guards and Python rung (#8091): the public boundary and a clean gitleaks scan, or no push
        scan = push_gate.gitleaks_scan(tree, base, cand, cfg)
        blocked = check_tool.push_blocker(tree, pinned, base, cand, scan)
    finally:
        check_tool.drop_tree(repo, tree)
    if blocked or scan.get("skipped") or scan.get("not_run") or scan.get("gitleaks_clean") is not True:
        return {"hosted": "not-run", "why": "not pushed: " + (blocked or "no clean gitleaks scan of the candidate: " + (scan.get("stdout_tail") or ""))[:200]}
    ccfg = ci.load(tomllib.loads((Path(pinned) / "harness.toml").read_text()))
    pin = (check_tool._lines(pinned, "rev-parse", "HEAD") or [""])[0]
    res = actions.fetch_python(repo, cand, f"train-{tid}", pin, base, paths, [], ccfg.start_min, ccfg.wait_min, shards=ccfg.python_shards)
    hosted = {"green": "green", "red": "red"}.get(res["state"], "not-run")
    return {"hosted": hosted, "run": res.get("run", ""), **({"why": res["why"]} if hosted == "not-run" and res.get("why") else {})}


def shard_verdict(of: int, jobs: list[dict]) -> str:
    """ci.python-sharded-on-linux: the verdict of a run split into `of` head shards from its jobs ({name: "python (head i/of)", conclusion}).
    "green" only when every shard reports success; "red" when a shard failed; "not-run" when a shard is missing or ended any other way
    (cancelled, timed out, skipped): that proves nothing, so it is never a green or a red."""
    if of < 1:
        return "not-run"  # no shard was planned or none reported: nothing to be green about
    by = {j.get("name"): j.get("conclusion") for j in jobs}
    got = [by.get(f"python (head {i}/{of})") for i in range(1, of + 1)]
    if "failure" in got:
        return "red"
    return "green" if all(c == "success" for c in got) else "not-run"
