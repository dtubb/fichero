"""velocity-fix tip-full-swift-nightly: every night, every Swift test plan and the whole Fichero Server Python suite run on the integration
tip, so code that landed before trains ran real Swift tests is tested too. Each plan's whole output (and its .xcresult) is kept as the
nightly logs are, its failing cases go into base-reds.json (Swift) or pytest-base-reds.json (server) with the plan and the tip sha, a case
not listed before gets one `base-reds-now` step per plan and suite, and each plan is one `tip-full` journal row. The runner and the clock
are arguments, as in nightly.py: the tests give fakes."""
from __future__ import annotations

import re
import time
from typing import Callable

from fichero_builder import check_tool, journal, train

LANE = "base-reds-now"
SERVER = "server"
# (plan name in the journal, the Xcode test plan, the destination); the server suite has no Xcode plan
SWIFT_PLANS = (
    ("mac-unit", "fichero", "platform=macOS"),
    ("mac-ui", "fichero-ui-mac", "platform=macOS"),
    ("ios-unit", "fichero-ios", "platform=iOS Simulator,name=iPhone 16"),
    ("ios-ui", "fichero-ui-ios", "platform=iOS Simulator,name=iPhone 16"),
)
PLANS = tuple(n for n, _p, _d in SWIFT_PLANS) + (SERVER,)


def summarize(plan: str, rc: int, out: str) -> tuple[int, list[str]]:
    """(tests run, failing cases) read from a plan's whole output. A run that fails with no case named is one case `<plan>: no result`."""
    if plan == SERVER:
        from fichero_builder import ci
        n = sum(int(m) for m in re.findall(r"\b(\d+) (?:passed|failed|errors?)\b", out.splitlines()[-1] if out.strip() else ""))
        failed = ci.failing(out)
    else:
        n = sum(int(m) for m in re.findall(r"Executed (\d+) tests?", out)[-1:]) or len(re.findall(r"Test [Cc]ase '[^']+' passed", out))
        failed = check_tool.failing_cases(out)
    return n, failed or ([f"{plan}: no result"] if rc else [])


def suite_of(plan: str, case: str) -> str:
    return case.partition("::")[0] if plan == SERVER else train._suite_name(case)


def _brief(plan: str, sha: str, suite: str, cases: list[str]) -> str:
    return (f"Fix the {plan} tests of the suite `{suite}` that fail on the integration tip (first failed at {sha[:9]}, found by the nightly tip run).\n"
            "Make each pass, or fix the code it tests; never skip or delete a test.\n\n" + "\n".join(f"- `{c}`" for c in cases) + "\n")


def queue_steps(plan: str, sha: str, new: list[str], tree: str, night: str) -> list[str]:
    """One `base-reds-now` step per suite of the cases that were not on the list before; returns the steps."""
    from fichero_builder import queue
    suites: dict[str, list[str]] = {}
    for c in new:
        suites.setdefault(suite_of(plan, c), []).append(c)
    steps = []
    for suite, cases in sorted(suites.items()):
        step = queue.slug(f"base-reds-now-{plan}-{suite}-{night}")
        brief = journal.STATE / "base-reds-now" / f"{step}.md"
        brief.parent.mkdir(parents=True, exist_ok=True)
        brief.write_text(_brief(plan, sha, suite, sorted(cases)))
        queue.add(LANE, tree, step, str(brief), [])
        steps.append(step)
    return steps


def run(runner: Callable[[str, str, str], tuple], sha: str, night: str, tree: str, clock: Callable[[], float] = time.monotonic) -> dict:
    """Each plan on `sha` in order; a runner that cannot run is a red row with its reason, never a skipped plan. Returns {plan: row}."""
    from fichero_builder import nightly
    rows = {}
    for plan in PLANS:
        t0 = clock()
        try:
            rc, out = runner(plan, sha, night)
        except (RuntimeError, OSError, ValueError) as e:
            rc, out = 1, f"{type(e).__name__}: {e}"
        seconds = round(clock() - t0)
        try:
            log = str(nightly.keep_log(night, f"tip-{plan}", out))
        except OSError as e:
            log, out = "", f"{out}\nlog not kept: {e}"
        tests, failed = summarize(plan, rc, out)
        new: list[str] = []
        if failed:
            keep = (lambda ids: check_tool._keep_base_reds(ids, sha, "", plan, check_tool.BASE_REDS_FILE)) if plan == SERVER else \
                   (lambda ids: check_tool._keep_base_reds(ids, sha, lambda c: train._failure_line(c, out), plan, train.BASE_REDS))
            new = keep(failed)
        steps = queue_steps(plan, sha, new, tree, night) if new else []
        rows[plan] = journal.append("tip-full", plan=plan, sha=sha, night=night, tests=tests, failed=len(failed), seconds=seconds, rc=rc,
                                    log=log, steps=steps, detail=", ".join(failed)[:300])
    return rows


def line(r: dict) -> str:
    """One journal row as the events feed prints it."""
    return f"{r['ts']} tip-full {r['plan']} {r['sha'][:9]}: {r['tests']} tests, {r['failed']} failed, {r['seconds']} s" + (f" log: {r['log']}" if r.get("failed") and r.get("log") else "")


def shell(plan: str, sha_tree: str, result: str, server_dir: str = "fichero-server") -> str:
    """The shell line that runs one plan in the clean tree `sha_tree`; a Swift plan keeps its .xcresult at `result`."""
    by = {n: (p, d) for n, p, d in SWIFT_PLANS}
    if plan == SERVER:
        return f"cd {sha_tree}/{server_dir} && python3 -m pytest tests -q -p no:cacheprovider 2>&1"
    p, d = by[plan]
    return (f"cd {sha_tree} && rm -rf {result} && xcodebuild -project fichero/fichero.xcodeproj -scheme 'Fichero (Dev Local)' "
            f"-destination '{d}' -testPlan {p} -jobs 10 -skipPackagePluginValidation -resultBundlePath {result} CODE_SIGNING_ALLOWED=NO test 2>&1")
