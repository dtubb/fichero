"""local.throughput.train-whole-tests-on-hosted-linux (#8091), report-only: with `[ci].hosted_whole = "report"` a merge train's
whole-tests rung also runs on GitHub's hosted Linux (python-check.yml, two lean ubuntu jobs) beside the Macs, and one `ci` row
`train-python-report` says whether the two agree. Nothing waits for it and nothing lands or goes back from it: the rung's result is
the Macs' own, returned at once. Once trains agree, a later step may let the hosted green stand for the Macs' run.

The candidate is not public: it holds step commits no one has pushed. It goes to GitHub only after a gitleaks-only scan of
base..candidate is clean (push_gate.gitleaks_scan, in a scratch tree of its own, on a runner); anything else is a `not-run` row with
the reason, and nothing is pushed. It goes to `builder/train-<id>`, a ref no workflow's push trigger names (actions.HEAD_PREFIX), and
python-check.yml is dispatched from builder/guards at the pinned sha, as a check's hosted Python rung is. A train reports once, for
its first whole-tests run: the step searches and bisects that follow are the Macs' alone."""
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


DECIDE_AFTER = 10  # ci.hosted-decides-after-agreement: agreeing report rows in a row before a hosted green stands for the Macs' run


def deciding() -> bool:
    """The last DECIDE_AFTER `train-python-report` rows that carry both verdicts all agree; one disagreement among them is report mode again."""
    seen = [r["agree"] for r in journal.read() if r.get("event") == "ci" and r.get("state") == "train-python-report" and r.get("agree") is not None]
    return len(seen) >= DECIDE_AFTER and all(seen[-DECIDE_AFTER:])


def _decide(local, tree, cand: str, files: list[str], *, repo, pinned, tid: str, base: str, cfg, paths: list[str]) -> tuple:
    """Deciding: the hosted run goes first and a green is the rung's answer, journaled as `train-python-decide` (no Mac verdict, so it
    neither counts nor breaks the streak). Anything else is checked on the Macs, and a hosted red against a Mac green is a disagreement:
    a report row with agree False ends deciding and alerts."""
    row: dict = {"train": tid, "sha": cand, "paths": paths}
    try:
        row.update(_hosted(repo, pinned, tid, base, cand, paths, cfg))
    except Exception as e:  # noqa: BLE001 - an error here is a not-run row and the Macs run
        row.update(hosted="not-run", why=f"{type(e).__name__}: {e}"[:300])
    if row["hosted"] == "green":
        journal.append("ci", state="train-python-decide", **row)
        return True, "hosted whole-tests green"
    res = local(tree, cand, files)
    row["local"] = "not-run" if res[0] is None else "green" if res[0] else "red"
    row["agree"] = None if "not-run" in (row["hosted"], row["local"]) else (row["hosted"] == "green") == (row["local"] == "green")
    journal.append("ci", state="train-python-report", decided=True, **row)
    if row["agree"] is False:
        from fichero_builder import queue
        queue.alert(tid, "hosted-whole", f"the hosted verdict stopped deciding: whole-tests was {row['hosted']} on GitHub (run {row.get('run', '')}) and {row['local']} on the Mac", str(journal.STATE / "journal.jsonl"), ["dismiss"])
    return res


def beside(local, tree, cand: str, files: list[str], *, repo, pinned, tid: str, base: str, cfg, dirs, start=threading.Thread) -> tuple:
    """`local(tree, cand, files)`, the Macs' whole-tests rung, unchanged and returned as it ends; in report mode, the first time for
    `tid`, the hosted run starts first in a thread (`start`) and journals the agreement once both have a verdict."""
    if mode(pinned) != "report" or tid in REPORTED or not cand:
        return local(tree, cand, files)
    REPORTED.add(tid)
    paths = sorted(dirs)
    if paths and all(p.startswith(PREFIXES) for p in paths) and deciding():
        return _decide(local, tree, cand, files, repo=repo, pinned=pinned, tid=tid, base=base, cfg=cfg, paths=paths)
    done, box = threading.Event(), {}
    if not paths or not all(p.startswith(PREFIXES) for p in paths):
        journal.append("ci", state="train-python-report", train=tid, sha=cand, hosted="not-run",
                       why=f"a whole-tests path outside {PREFIXES}: python-check.yml runs only those", paths=paths)
        return local(tree, cand, files)
    start(target=_report, args=(repo, pinned, tid, base, cand, paths, cfg, done, box), name=f"hosted-whole-{tid}", daemon=True).start()
    try:
        res = local(tree, cand, files)
        box["local"] = res
        return res
    finally:
        done.set()


def _report(repo, pinned, tid: str, base: str, cand: str, paths: list[str], cfg, done: threading.Event, box: dict) -> dict:
    """The hosted half: scan, push, dispatch, wait; then the one row. Never raises (a thread's error is the row's `why`)."""
    row: dict = {"train": tid, "sha": cand, "paths": paths}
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
