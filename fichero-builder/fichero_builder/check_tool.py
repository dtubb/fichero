"""The check tool: plain argv commands, each with a cwd and a timeout, typed results.

(dev-workflows.tool.check, #6116.) No shell, no route yet. Nothing here names a project: what to run comes from the
project's `harness.toml` `[check]` table (`load`), Fichero being the first project. Rungs: `ready`, `pytest_rung`,
`guards`, `contract_current`, `diff_bound`, `red_on_base`, composed by `run_ladder`. A red or missing program is a
result, never a raise.
"""

from __future__ import annotations

import ast
import contextlib
import contextvars
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
import difflib
import fcntl
import fnmatch
import functools
import hashlib
import importlib.util
import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import uuid
import tomllib
from dataclasses import dataclass, field, fields, replace
from pathlib import Path

from fichero_builder import actions, budget, client, daily_lock, daily_window, git_locks, train_slots, guard_driver, guard_not_run, hosted_compile, hung_test, journal, lock_venv, swift_reach, lock_wait, machines as machines_, perf_rung, push_gate, runner_prep, runner_wait, spec_tool, steps, stuck_why, swift_core_timing, pytest_slots, xcode_baseline


@dataclass(frozen=True)
class Config:
    """One project's rules; the all-default Config runs nothing project-specific."""
    python: str = ""                    # interpreter for pytest and guards; "" = the engine's own
    path: str = ""                      # PATH for every rung ("" = the caller's); the jail user needs its own tools, not the owner's
    python_path: tuple = ()             # folders (relative to the repo) put on PYTHONPATH
    test_env: dict = field(default_factory=dict)  # env for every test and guard run
    base_path_env: str = ""             # env var given a fresh scratch dir per pytest run ("" = none)
    ready: tuple = ()                   # argv of the project's readiness check ("" = none)
    base_ref: str = ""                  # e.g. "origin/main": the ref the ready check diffs against; set in a remote-less clone ("" = leave alone)
    guard_glob: str = ""                # e.g. "scripts/check_*.py"; "" = no guards rung
    guard_skip: frozenset = frozenset()  # guard names the nightly gate runs instead
    guard_timeout_s: float = 60
    min_guards: int = 0                 # fewer guards found than this = blind = not green
    contract_paths: tuple = ()          # a diff touching these runs the contract guards
    contract_guards: tuple = ()         # guard script paths (relative)
    since_guards: dict = field(default_factory=dict)  # {guard path: path prefix, or a list of prefixes}: a diff under the prefix runs the guard with `--since <base>`
    spec_dir: str = ""                  # folder of the specs whose item acceptance a worker may not rewrite ("" = none)
    check_paths: tuple = ()             # files/folders that judge a diff: run from the pinned copy, never the worker's
    red_paths: tuple = ()               # a diff touching these (prefixes) needs a failing-on-base test; () = any file
    whole_tests: dict = field(default_factory=dict)  # {path prefix: tests dir | [dirs or test files]}: a diff under the prefix runs them in the green run
    test_globs: tuple = ("test_*.py", "*_test.py")
    auto: tuple = ()                    # rule classes the ladder decides by itself, each named here (AUTO_RULES) and journalled as an `auto` row
    pytest_config: str = ""             # the pinned pytest config file (relative to the tree), passed as `-c`; "" = pytest's own search
    pytest_plugins: tuple = ()          # plugins loaded by -p; autoload is OFF, so a dist-info entry point in the tree loads nothing
    max_files: int = 25
    max_lines: int = 1500
    max_commits: int = 100  # lane_ready_check.sh reads it from harness.toml: a hard-coded 60 had to be raised by hand in the pinned copy (2026-11-03)
    build_paths: tuple = ()             # a diff touching these (prefixes) runs the build rung; () = no build rung
    product_paths: tuple = ()           # a landed batch touching these (prefixes) earns the post-landing dev build; () = every landing builds
    build: tuple = ()                   # argv of a build-only compile (never a test run), run in the scratch tree
    build_ios: tuple = ()               # argv of the unsigned generic-iOS compile the build rung runs after the Mac one, same gate and lock (#7183); () = Mac only
    build_timeout_s: float = 1800
    swift_core_timeout_s: float = 2400  # the host-less Swift rung's own budget (a cold build is about ten minutes); 0 = build_timeout_s
    swift_client_dir: str = ""          # #8600: the generated API client's source dir: a changed file under it runs the suites that name its module (swift_reach)
    swift_tests_budget_s: float = 0     # #8596: the swift-tests rung's own budget for its test run; past it the rung is red `swift-tests over budget` naming the test; 0 = the train's limit
    build_lock: str = ""                # a lock file: one build at a time on the machine ("" = no lock)
    build_lock_wait_s: float = 3600.0; build_lock_per_runner: bool = False # noqa: E702 - [check].build_lock_wait_s (s; 0 = no limit): a build-lock caller with no limit of its own gives up then, with a wait-expired row. local.speed.swift-runs-side-by-side (#7762): one build at a time per build runner entry and stable tree, not per machine; off = one at a time
    build_tree: str = ""                # a STABLE worktree path the build runs in, so xcodebuild is incremental ("" = the scratch tree)
    daily_tests: tuple = ()  # test files run once a day on the loop's checkout (every tree-scanning guardrail test, 2026-11-08)
    daily_builds: dict = field(default_factory=dict)  # {name: xcodebuild argv}: once a day on build_remote, never here (#6390)
    build_remote: str = ""              # "host:dir": the build rung runs on that Mac (its own derived data under dir), off the owner's;
                                        # unreachable = the build here, as before ("" = here)
    build_remotes: tuple = ()           # "host:dir" entries or "local", tried in order for the Swift tests and the build rung; empty = (build_remote,)
    night_hours: tuple = ()             # (from, to) hours of the day (e.g. 22, 7): between them `night_build_remotes` replaces build_remotes
    night_build_remotes: tuple = ()     # the runners tried at night, e.g. ("local", "m4:~/g"): this Mac first while nobody works on it
    local_fallback: bool = False        # the "local" entry may build on this Mac (under the build lock and the disk floor)
    local_min_free_gb: float = 20       # less free than this on this Mac: the local fallback does not run
    routes_file: str = ""               # an OpenAPI JSON at head whose paths are the engine's routes (the guard-data-added-routes rule)
    bound_exclude: tuple = ()           # globs (fnmatch) of paths the diff bound does not count, e.g. contract snapshots; with `generated`, Generated/ folders and *.generated.*
    generated: tuple = ()               # generated files a rebase may re-bake itself (the contract identity): never hand-merged
    append_only: tuple = ()             # #8955: lists a rebase merges by keeping both sides' lines
    rebake: tuple = ()                  # argv run in the worktree to re-bake them from the merged sources ("{python}" = [check].python)
    rebake_issue: str = ""              # the issue a re-bake commit cites, e.g. "#4705"
    autofix: tuple = ()                 # rule classes the loop applies itself to a managed lane's red (autofix.CLASSES), each one `autofix` row
    regen: tuple = ()                   # shell lines that regenerate every generated file (contracts, embed list), run after each rebase that moved the lane, committed if they changed a file ("{python}" = [check].python)
    remote: str = ""                    # "host:dir": the engine pytest runs go over ssh to that machine ("" = here); unreachable = an alert, then the next in `remotes`, then here
    remotes: tuple = ()                 # [check].remote as a LIST ("imac:~/g", "air:~/g"): tried in order; one alert per runner that is down
    remote_python: str = ""             # the interpreter there ("" = <dir>/venv/bin/python)
    lock_venv: str = ""                 # #7766: the tree's uv.lock ("fichero-server/uv.lock"); a runner's pytest rungs run in a venv synced from it, cached by its hash ("" = off)
    pytest_workers: int = 0             # pytest-xdist workers for a test rung run HERE, at most this many (0 or 1 = one process)
    pytest_runner_spare: int = -1       # on a runner: pytest-xdist workers = its cores minus this (negative = one process)
    guard_inputs: dict = field(default_factory=dict)  # {guard stem: [path prefixes it reads]}: its cache key (speed 5); undeclared = the whole tree
    remote_guards: bool | str = False   # the guards too (they call git, and the shipped tree has no .git: off by default); "auto": a guard
                                        # that names git, subprocess, swiftlint or xcodebuild stays here, the rest go to the runners
    guards_by_diff: bool = False        # a lane's guards rung skips a guard whose [check.guard_inputs] the batch does not touch: the nightly
                                        # runs every guard (2026-11-26, owner: per step only what changed); off = every guard, as before
    run_keep_h: float = 8               # a gate dir's `run-*` older than this is swept when the runner is under [loop].disk_floor_gb
    remote_min_free_gb: float = 5       # less free on the remote = unreachable (an alert, the run here)
    parallel: int = 2                   # ladders at once (speed 3), never two whose batches share a file; 1 = one at a time
    reuse_train_greens: bool = False    # local.train.green-rungs-are-not-run-twice (#7762): a train's Python rung green on the same tree, base, steps and rules is not run again
    reuse_fix_verdicts: bool = False    # local.check.fix-round-reuses-verdicts: a fix commit keeps the green rungs it cannot change; off = every rung runs
    slots_from_runners: bool = False    # local.flow.check-slots-from-runners: count the ladder slots each tick from the runners' rows, `parallel` a ceiling; off = `parallel`
    slots_per_runner: int = 1           # the slots one [check].remote entry gives while it is fit
    slots_min: int = 1                  # with slots_from_runners the count never goes under this (#7762): a ladder is mostly light rungs, and each gate dir's heavy lock still runs one heavy command at a time
    runner_hours: dict = field(default_factory=dict)  # {ssh host: "HH:MM-HH:MM"} (#7762): outside its hours the runner takes no new check, build or Swift run; unlisted = always
    runner_max_load: float = 1.0        # 1-minute load per core above this: the runner gives no slot
    runner_min_free_ram_gb: float = 4   # less free memory than this: the runner gives no slot
    parallel_builds: bool = False       # local.speed.mac-and-ios-builds-side-by-side: the Mac build and `build_ios` run at once on the build runner, each under its own locks; off = one after the other
    parallel_swap_gb: float = 2.0       # the runner reports more swap in use than this: the two builds run in order
    perf: dict = field(default_factory=dict)      # [check.perf] (#6600): the engine perf rung: enforce, tests, timeout_s, dirs, declared
    security: dict = field(default_factory=dict)  # [check.security] (#6600): the security rung: enforce, where, pins, timeout_s, dirs
    always_tests: tuple = ()            # test files the unit rung always runs (contract tests, smoke set); () = no unit rung (speed-tests-1)
    preboard_affected: bool = False     # #6589: the unit rung also runs with no always_tests, and a change reachability cannot place runs its area's suite, not every suite
    tests_by_reach: bool = False        # local.check.tests-by-reach: the train's whole-tests dirs run only the tests the diff can reach; off = whole dirs
    ui_tests: tuple = ()                # -only-testing ids of the segment editor's UI tests; () = no ui rung
    ui_runner: str = ""                 # "host:dir" with a logged-in GUI session; "" = build_remote
    ui: dict = field(default_factory=dict)  # [check.ui]: enforce (report-only until three green runs)
    worker_test_remote: str = ""        # "host:dir": where `worker-swift-test` runs a worker's named Swift suites (the iMac's tester GUI session); "" = the command refuses
    measure_folder: str = ""            # a folder of public pages on `worker_test_remote`: what `worker-measure` runs scripts/soak_run.py on; "" = the command refuses
    swift_test_target: str = ""         # the Swift unit-test target ("" = the train runs the whole suite): with it, `swift_affected` picks
    swift_test_dir: str = ""            # the suites under this dir the train's Swift diff can affect, as -only-testing:<target>/<suite>
    swift_canary: tuple = ("AppSourceTests",)  # local.check.swift-canary: the small suite a runner runs, against its kept products, to prove its test host connects
    swift_canary_limit_s: int = 180     # the hard limit of that run: its process group is killed there
    swift_canary_max_age_min: int = 30  # a runner's canary older than this is run again before a train routes its Swift rung
    swift_smoke: tuple = ()             # the suite ids the train runs when a diff compiles Swift but no suite is affected (#6589)
    ui_smoke: tuple = ()                # -only-testing ids of the train's UI smoke set (#7205); () = no ui-smoke rung
    ui_smoke_budget_s: int = 600        # the ui-smoke rung's whole budget, its retry included
    swift_tests: tuple = ()             # the build tool's argv up to the action (project, scheme, destination, -testPlan fichero): `swift_tests()` appends build-for-testing, then test-without-building
    rungs: tuple = ()                   # [check].rungs: the rungs to run, in this order, by name (RUNGS and the [[check.rung]] names); () = every RUNGS rung
    rung: tuple = ()                    # [[check.rung]]: {name, argv, timeout_s}: a rung that runs argv in the scratch tree, green on exit 0
    actions: tuple = ()                 # [check].actions: rungs a GitHub Actions run of the batch head may supply ("unit", "guards"); () = all on the Macs
    actions_timeout_s: float = 1500     # how long to wait for that run before the rung runs on the Macs
    engine_repo: str = ""               # the engine-owned repository check and land judge from: outside every home dir, readable by the jailed user ("" = the caller names one)
    machines: tuple = ()                # [machines] entries that declare `role` (machines.declared): placement, slots, admission; () = routed as before


def newer_code_knows(root, keys: list[str]) -> str:
    """The cause, when the builder package that came with these rules declares every unknown [check] key as a Config field
    (2026-11-25 16:42, alerts 1902-1909: a landing added `[check].swift_tests`, the loop re-pinned the new rules, and its older
    code refused every check for 80 minutes as "unknown keys"): '' when it does not, or there is no such package."""
    f = Path(root) / client.package_dir(root) / "check_tool.py"
    try:
        text = f.read_text() if f.resolve() != Path(__file__).resolve() else ""
    except OSError:
        return ""
    if not text or not all(re.search(rf"^    {re.escape(k)}\s*:", text, re.M) for k in keys):
        return ""
    return (f": a NEWER builder knows them (the package beside these rules, {f.parent}, declares them), so this process runs older "
            "code than its pinned rules; update the loop's checkout to the landed commit and it re-execs")


_IGNORED_ROLLED_BACK: set = set()  # the [check] keys named once by a `rules` row `ignored-while-rolled-back` in this process


def load(root) -> Config:
    """`<root>/harness.toml` [check]; no file = the default Config."""
    f = Path(root) / "harness.toml"
    if not f.is_file():
        return Config()
    doc = tomllib.loads(f.read_text())
    c = doc.get("check", {})
    if unknown := sorted(set(c) - {x.name for x in fields(Config)} - {"test_env"} | ({"machines"} & set(c))):  # fail closed (review 3, spec item 2)
        from fichero_builder import safety
        if not safety.pinned() or "machines" in unknown:
            raise ValueError(f"harness.toml [check]: unknown keys {unknown}" + newer_code_knows(root, unknown))
        # local.safe.known-good-sha (#7762): while `builder rollback` pins older code, a key it does not know is left out, one row each
        safety.ignored_key_row(unknown, _IGNORED_ROLLED_BACK)
        c = {k: v for k, v in c.items() if k not in unknown}
    if unknown := sorted(set(doc) - KNOWN_TABLES):
        # forward compatible (manager 2026-11-02: a [machines] table stopped the running loop): the loop and the rules file can
        # differ by a batch, so a NEW table is ignored here and named once by `rules_warnings`; a table that is a near-miss of
        # a known one is a misspelling and still refuses, as an unknown key in [check] does
        if misspelt := [u for u in unknown if difflib.get_close_matches(u, KNOWN_TABLES, 1, 0.75)]:
            raise ValueError(f"harness.toml: unknown tables {misspelt}")
    brief = doc.get("brief", {})
    if unknown := sorted(set(brief) - {"rules", "template"}):
        raise ValueError(f"harness.toml [brief]: unknown keys {unknown}")
    if not isinstance(brief.get("rules", ""), str):
        raise ValueError("harness.toml [brief]: rules must be text")
    if c.get("regen") and not c.get("python"):  # review: a regen line must never run whatever python3 is on the PATH
        raise ValueError("harness.toml [check]: regen needs [check].python (the interpreter `{python}` names)")
    from fichero_builder import autofix
    if bad := [x for x in c.get("autofix", ()) if x not in autofix.CLASSES]:
        raise ValueError(f"harness.toml [check]: unknown autofix classes {bad}; known: {list(autofix.CLASSES)}")
    d = Config()
    return Config(
        python=c.get("python", d.python), python_path=tuple(c.get("python_path", d.python_path)),
        path=c.get("path", d.path), test_env=dict(c.get("test_env", {})), base_path_env=c.get("base_path_env", d.base_path_env),
        ready=tuple(c.get("ready", d.ready)), base_ref=c.get("base_ref", d.base_ref), guard_glob=c.get("guard_glob", d.guard_glob),
        guard_skip=frozenset(c.get("guard_skip", ())), guard_timeout_s=c.get("guard_timeout_s", d.guard_timeout_s),
        min_guards=c.get("min_guards", d.min_guards), contract_paths=tuple(c.get("contract_paths", d.contract_paths)),
        contract_guards=tuple(c.get("contract_guards", d.contract_guards)), since_guards=dict(c.get("since_guards", {})),
        whole_tests=dict(c.get("whole_tests", {})), spec_dir=c.get("spec_dir", d.spec_dir), check_paths=tuple(c.get("check_paths", d.check_paths)), red_paths=tuple(c.get("red_paths", d.red_paths)), test_globs=tuple(c.get("test_globs", d.test_globs)),
        pytest_config=c.get("pytest_config", d.pytest_config), pytest_plugins=tuple(c.get("pytest_plugins", d.pytest_plugins)), max_files=c.get("max_files", d.max_files),
        bound_exclude=tuple(c.get("bound_exclude", d.bound_exclude)), max_lines=c.get("max_lines", d.max_lines), max_commits=c.get("max_commits", d.max_commits), build_paths=tuple(c.get("build_paths", d.build_paths)), product_paths=tuple(c.get("product_paths", d.product_paths)),
        build=tuple(c.get("build", d.build)), build_ios=tuple(c.get("build_ios", d.build_ios)), build_timeout_s=c.get("build_timeout_s", d.build_timeout_s), swift_core_timeout_s=float(c.get("swift_core_timeout_s", d.swift_core_timeout_s)), swift_tests_budget_s=float(c.get("swift_tests_budget_s", d.swift_tests_budget_s)), swift_client_dir=c.get("swift_client_dir", d.swift_client_dir),
        build_lock=c.get("build_lock", d.build_lock), build_lock_wait_s=float(c.get("build_lock_wait_s", d.build_lock_wait_s)), build_lock_per_runner=bool(c.get("build_lock_per_runner", d.build_lock_per_runner)), build_tree=c.get("build_tree", d.build_tree), build_remote=c.get("build_remote", d.build_remote), worker_test_remote=c.get("worker_test_remote", d.worker_test_remote), measure_folder=c.get("measure_folder", d.measure_folder), build_remotes=tuple(c.get("build_remotes", d.build_remotes)), night_hours=tuple(c.get("night_hours", d.night_hours)), night_build_remotes=tuple(c.get("night_build_remotes", d.night_build_remotes)), local_fallback=bool(c.get("local_fallback", d.local_fallback)), local_min_free_gb=float(c.get("local_min_free_gb", d.local_min_free_gb)), daily_builds={k: tuple(v) for k, v in c.get("daily_builds", {}).items()}, daily_tests=tuple(c.get("daily_tests", ())), routes_file=c.get("routes_file", d.routes_file), generated=tuple(c.get("generated", d.generated)), append_only=tuple(c.get("append_only", d.append_only)), rebake=tuple(c.get("rebake", d.rebake)), rebake_issue=c.get("rebake_issue", d.rebake_issue), regen=tuple(c.get("regen", d.regen)), autofix=tuple(c.get("autofix", d.autofix)), engine_repo=c.get("engine_repo", d.engine_repo), actions=tuple(c.get("actions", d.actions)), actions_timeout_s=float(c.get("actions_timeout_s", d.actions_timeout_s)), perf=dict(c.get("perf", {})), security=dict(c.get("security", {})),
        always_tests=tuple(c.get("always_tests", ())), tests_by_reach=bool(c.get("tests_by_reach", False)), preboard_affected=bool(c.get("preboard_affected", False)), ui_tests=tuple(c.get("ui_tests", ())), ui_runner=c.get("ui_runner", d.ui_runner), ui=dict(c.get("ui", {})), swift_tests=tuple(c.get("swift_tests", ())), swift_test_target=c.get("swift_test_target", d.swift_test_target), swift_test_dir=c.get("swift_test_dir", d.swift_test_dir), swift_smoke=tuple(c.get("swift_smoke", ())), ui_smoke=tuple(c.get("ui_smoke", ())), ui_smoke_budget_s=int(c.get("ui_smoke_budget_s", d.ui_smoke_budget_s)),
        swift_canary=tuple(c.get("swift_canary", d.swift_canary)), swift_canary_limit_s=int(c.get("swift_canary_limit_s", d.swift_canary_limit_s)),
        swift_canary_max_age_min=int(c.get("swift_canary_max_age_min", d.swift_canary_max_age_min)),
        remote=(c["remote"][0] if c["remote"] else "") if isinstance(c.get("remote"), list) else c.get("remote", d.remote),
        remotes=tuple(c["remote"]) if isinstance(c.get("remote"), list) else d.remotes, remote_python=c.get("remote_python", d.remote_python), lock_venv=c.get("lock_venv", d.lock_venv),
        pytest_workers=int(c.get("pytest_workers", d.pytest_workers)), pytest_runner_spare=int(c.get("pytest_runner_spare", d.pytest_runner_spare)),
        remote_guards=c.get("remote_guards", d.remote_guards), guard_inputs=dict(c.get("guard_inputs", {})), guards_by_diff=bool(c.get("guards_by_diff", d.guards_by_diff)), remote_min_free_gb=c.get("remote_min_free_gb", d.remote_min_free_gb), run_keep_h=float(c.get("run_keep_h", d.run_keep_h)),
        rungs=tuple(c.get("rungs", d.rungs)), rung=tuple(dict(x) for x in c.get("rung", d.rung)),
        parallel=max(1, int(c.get("parallel", d.parallel))), auto=_auto_rules(c.get("auto", ())),
        reuse_fix_verdicts=bool(c.get("reuse_fix_verdicts", d.reuse_fix_verdicts)), reuse_train_greens=bool(c.get("reuse_train_greens", d.reuse_train_greens)), slots_from_runners=bool(c.get("slots_from_runners", d.slots_from_runners)), slots_per_runner=int(c.get("slots_per_runner", d.slots_per_runner)), slots_min=max(1, int(c.get("slots_min", d.slots_min))),
        runner_hours=_runner_hours(c.get("runner_hours", {})),
        runner_max_load=float(c.get("runner_max_load", d.runner_max_load)), runner_min_free_ram_gb=float(c.get("runner_min_free_ram_gb", d.runner_min_free_ram_gb)),
        parallel_builds=bool(c.get("parallel_builds", d.parallel_builds)), parallel_swap_gb=float(c.get("parallel_swap_gb", d.parallel_swap_gb)),
        machines=machines_.declared(doc))


# speed batch 1 (manager 2026-11-03): narrow rule classes the ladder resolves without a person, each opted in by name in
# [check].auto and journalled with that name, so the manager audits instead of approving
AUTO_RULES = {
    "red-on-base-pure-move": "a changed test file that is a pure rename (R100, content unchanged) of a file on base owes no red on base: its old copy already runs there; it still runs green on head, and a move with any edit keeps the red owed (manager 2026-11-25)",
    "red-on-base-timeout-only": "a changed test file whose diff touches ONLY timeout numbers (`timeout...=N`, `pytest.mark.timeout(N)`), "
                                "whole `pytest.mark.timeout` lines or comments owes no red on base: a time bound proves nothing there; any "
                                "other changed line keeps the red owed (manager 2026-11-05)",
    "red-on-base-tests-only": "a batch whose every changed path (a deletion or rename too) is a test file, a file in a tests directory or a "
                              "Markdown file, and none is under [check].red_paths, owes no red on base: there is no source change for a red to "
                              "prove, and every changed test still runs green on head; code outside red_paths is source, "
                              "and with red_paths unset the rule never applies",
    "red-on-base-swift-tests-to-train": "a batch whose every added test file is a Swift file under [check].swift_test_dir (a Python "
                                        "test file added keeps the rule off) is not refused for \"no test file changed\": the merge train's Swift "
                                        "tests judge it; a changed Python test still owes its red (NOT RED ON BASE) and runs green on head (#6589)",
    "red-on-base-trim-only": "a changed test file whose diff adds no assert and no new test function (a renamed one is a rename) "
                             "owes no red on base: it can only have lost checks, and it still runs green on head",
    "weakened-tests-of-a-deleted-module": "a changed test file whose head is its base with whole top-level tests removed, each of which "
                                          "called a module this diff deletes (`m.<attr>`, m imported), or a deleted test file whose every "
                                          "test called one, is not refused; nor is one whose every repo-imported symbol it uses and every "
                                          "route path it names this diff also deletes (at least one of them); anything else is",
    "approval-carry-same-file-diffs": "an approve (red-on-base, weakened tests, guard data) carries to the step's new head when each file it "
                                      "named has the same diff from its base (patch-id) at both heads: commits only added elsewhere, or a rebase "
                                      "whose range-diff of those files is empty; any other approval kind never carries",
    "allowlist-entries-only-removed": "a pinned guard's allowlist (a top-level literal named KNOWN/ALLOW/BASELINE/EXEMPT/DEBT, or a "
                                      "known-gaps/allowlist JSON) that only lost entries or had an entry's int count cut, every other statement identical, makes the guard "
                                      "stricter: not a pinned-file refusal, and the ladder judges with head's copy of that file (2026-11-14)",
    "baseline-ints-only-lowered": "a pinned guard's *_baseline.json, or a top-level literal named BASELINE in a pinned guard, whose only change "
                                  "is integer counts cut to a smaller non-negative int (no key added, removed or renamed, nothing else edited) "
                                  "makes the guard stricter: the ladder judges with head's copy of that file (#8030)",
    "guard-data-added-routes": "a guard-data stop on a *_known_gaps.json keyed by routes resolves itself when the batch only ADDS entries "
                               "(no key removed, no existing text changed), each added key is a route in [check].routes_file at head, and "
                               "each added reason names an issue (#N) or a step",
}


def _auto_rules(names) -> tuple:
    if unknown := sorted(set(names) - set(AUTO_RULES)):
        raise ValueError(f"harness.toml [check].auto: unknown rules {unknown} (known: {sorted(AUTO_RULES)})")
    return tuple(names)


KNOWN_TABLES = {"check", "jail", "policy", "land", "brief", "spend", "models", "triage", "queue", "loop", "machines", "perf", "harness", "nightly", "train", "flow", "review", "ci"}


def live_vs_pinned(root, base: str) -> list[str]:
    """local.rules.which-file: the loop reads [loop], [queue], [train], [nightly], [models] and [land] from its own checkout's
    harness.toml, but every ladder and train rung reads [check] from the pinned copy of the land branch's commit. Each [check] key
    whose live value differs from the pinned one at `base` (a hand edit the rungs never see), as one line; [] = none or no pinned copy.
    2026-11-26: swift_test_target was set live and every train still ran the whole Swift suite."""
    try:
        live = tomllib.loads((Path(root) / "harness.toml").read_text())
        pinned = Path(live["land"]["pinned_dir"]) / f"pinned-{base[:7]}" / "harness.toml"
        ours, theirs = live.get("check", {}), tomllib.loads(pinned.read_text()).get("check", {})
    except (OSError, ValueError, KeyError, TypeError):
        return []
    return [f"[check].{k} differs from the pinned {pinned.parent.name}: live {json.dumps(ours.get(k))[:120]}, pinned {json.dumps(theirs.get(k))[:120]}"
            " (the rungs read the pinned one: commit the change)" for k in sorted(set(ours) | set(theirs)) if ours.get(k) != theirs.get(k)]


def pinned_root(root) -> Path:
    """The pinned copy of the land branch's commit that the rungs read [check] from (local.rules.which-file); `root` when there is none."""
    from . import land_tool
    try:
        live = tomllib.loads((Path(root) / "harness.toml").read_text())
        base = land_tool.resolve_branch(live["check"]["engine_repo"], live["land"]["branch"])
        p = Path(live["land"]["pinned_dir"]) / f"pinned-{base[:7]}"
        return p if (p / "harness.toml").is_file() else Path(root)
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, subprocess.SubprocessError):
        return Path(root)


def rules_warnings(root) -> list[str]:
    """What this code ignores in the rules file: tables newer than it (a warning, never a refusal)."""
    f = Path(root) / "harness.toml"
    doc = tomllib.loads(f.read_text()) if f.is_file() else {}
    new = sorted(u for u in set(doc) - KNOWN_TABLES if not difflib.get_close_matches(u, KNOWN_TABLES, 1, 0.75))
    return [f"harness.toml: unknown tables {new} (newer than this code?)"] if new else []


EMPTY_OK = ("ready", "contract_guards", "check_paths", "contract_paths", "pytest_config")  # may be declared empty (builder.client.empty-rungs)


def not_configured(name: str, why: str) -> dict:
    """A rung a declared-empty key turns off: NOT RUN with the reason, never a green and never a crash (builder.client.empty-rungs)."""
    return {"name": name, "argv": [], "exit_code": 0, "ok": True, "timed_out": False, "seconds": 0, "skipped": True, "not_run": True,
            "stdout_tail": f"NOT RUN: {why}", "stderr_tail": "", "results": []}


def rules_problems(root) -> list[str]:
    """Every reason the rules file is not good enough to start, check or land on; empty = fine (review 4 B5).
    One function for start, the ladder and land: a file the start refuses never lands."""
    from . import jail as _j
    f = Path(root) / "harness.toml"
    if not f.is_file():
        return [f"{f} is missing"]
    try:
        c = load(root)
        tomllib.loads(f.read_text())
        j = _j.load(root)
    except (ValueError, tomllib.TOMLDecodeError) as e:
        return [f"harness.toml: {e}"]
    out: list[str] = []
    if j is None:  # an ABSENT [jail] refuses; only `[jail].enabled = false` runs unjailed (builder.client.jail-optional)
        out.append("harness.toml has no [jail]: nothing runs unjailed (set [jail].enabled = false to run as yourself)")
    elif not j.enabled:  # unjailed on purpose: no user, no deny_read, no probe; each run journals an `unjailed` row
        if not j.workroot:
            out.append("[jail].workroot is not set: unjailed runs still keep their worktrees, scratch and state there")
    elif not j.user:
        out.append("[jail].user is not set")
    elif not j.deny_read:
        out.append("[jail].deny_read is empty: the probe needs paths to prove unreadable")
    declared = tomllib.loads(f.read_text()).get("check", {})
    for name, val in (("python", c.python), ("ready", c.ready), ("guard_glob", c.guard_glob), ("min_guards", c.min_guards),
                      ("contract_guards", c.contract_guards), ("check_paths", c.check_paths), ("contract_paths", c.contract_paths),
                      ("pytest_config", c.pytest_config)):  # review-2 H10: an unlisted key must not fail open
        # builder.client.empty-rungs: these may be declared EMPTY (`ready = []`): the rung that needs one is then a NOT RUN row
        # naming why; left out of the file they still refuse
        if not val and not (name in EMPTY_OK and name in declared):
            out.append(f"harness.toml [check].{name} is not declared")
    if c.python and not Path(c.python).is_absolute():
        out.append(f"[check].python {c.python!r} must be an absolute path (no PATH lookup, no shim)")
    if c.engine_repo and not (Path(c.engine_repo) / ".git").exists():  # first real check 2026-11-01: a tree under ~ is unreadable to the jailed user
        out.append(f"[check].engine_repo {c.engine_repo!r} is not a git repository (clone the owner's repo there, readable by the jailed user)")
    land = tomllib.loads(f.read_text()).get("land", {})
    if unknown := sorted(set(land) - {"branch", "boundary", "pinned_dir", "worktree_grace_hours", "repo", "release_branch", "review_generated"}):
        out.append(f"harness.toml [land]: unknown keys {unknown}")
    if not land.get("branch"):
        out.append("harness.toml [land].branch is not declared")
    try:  # local.ci.caps-and-fallback: hosted CI with no Xcode Cloud cap, or `required` before report rows earned it
        from . import ci as _ci
        cic = _ci.load(tomllib.loads(f.read_text()))
        out += _ci.problems(cic, journal.read() if cic.train == "required" and journal.path().exists() else [])  # the journal only when it decides
    except ValueError as e:
        out.append(str(e))
    if "boundary" in land and not land["boundary"]:  # left out = today's patterns (land_tool.DEFAULT_BOUNDARY); declared empty = no boundary, refused
        out.append("harness.toml [land].boundary is empty: leave it out for the default patterns, never turn the boundary off")
    return out


SECURITY_RESULT_PREFIX = "SECURITY-RESULT "
PERF_RESULT_PREFIX = "PERF-RESULT "
FILE_RESULT_PREFIX = "FILE-RESULTS "  # a per-file base run's last line: {test file: "passed" | "failed"} (#6873)
SECURITY_RESULT_MAX = 16384  # a final SECURITY-RESULT line longer than this is cut like any other line
FAILURES = re.compile(r"^=+ (?:FAILURES|ERRORS) =+$")
ERRLINE = re.compile(r"^(?:Traceback \(most recent|E\s{2,}\S|\w*(?:Error|Exception)\b.*:)")


def tail(text: str, lines: int = 40, chars: int = 4000, line_chars: int = 300) -> str:
    """The last lines, bounded. A `PERF-RESULT {json}` line is kept whole under the same rule (#6600: a first run lists every figure,
    the line passed 300 characters, lost its closing brace and the rung read no result). A `SECURITY-RESULT {json}` line that is the output's final line is never cut to `line_chars`
    (#6589 item 15: a 326-byte line lost its closing brace and the rung read it as absent): it is the scan's one machine-read
    line. Only that one final line is kept so, once, and only up to SECURITY_RESULT_MAX; any rung can print such lines, so
    earlier ones and longer ones get the normal cut."""
    stripped = (text or "").strip().splitlines()
    if stripped and stripped[-1].startswith((SECURITY_RESULT_PREFIX, PERF_RESULT_PREFIX, FILE_RESULT_PREFIX)) and len(stripped[-1]) <= SECURITY_RESULT_MAX:
        head = _tail_lines("\n".join(stripped[:-1]), max(lines - 1, 1), chars, line_chars)
        return (head + "\n" if head else "") + stripped[-1]
    return _tail_lines(text, lines, chars, line_chars)


def _tail_lines(text: str, lines: int, chars: int, line_chars: int) -> str:
    """The bounded cut of `tail`: a pytest failure section is kept whatever follows it: its end (the `E` lines) plus the run's
    end, half the bound each; 40 lines of warnings once pushed the failure out of a red rung."""
    all_lines = [ln[:line_chars] for ln in (text or "").strip().splitlines()]
    start = next((i for i, ln in enumerate(all_lines) if FAILURES.match(ln)), None)
    last = all_lines[-lines:]
    if start is None and len(all_lines) > lines:  # no pytest failure section: keep the first exception lines the window drops (2026-11-02: an importlib stat error vanished)
        first = [ln for ln in all_lines[:-lines] if ERRLINE.match(ln)][:8]
        if first:
            return ("\n".join(first) + "\n...\n" + "\n".join(last[-(lines - len(first) - 1):]))[-chars:]
    if start is None or start >= len(all_lines) - lines:
        return "\n".join(last)[-chars:]
    stop = next((i for i in range(start + 1, len(all_lines)) if all_lines[i].startswith("=")), len(all_lines))
    failure = "\n".join(all_lines[start:stop][-(lines // 2):])[-(chars // 2):]
    return failure + "\n...\n" + "\n".join(all_lines[-(lines // 2 - 1):])[-(chars // 2):]


_JAIL = None  # module state set by run_ladder for the length of one ladder
_JAIL_USERS = [0]  # ladders using _JAIL now: two run at once (speed 3), and the first to end must not unjail the other
_JAIL_LOCK = threading.Lock()


def _jail_enter(j) -> None:
    global _JAIL
    with _JAIL_LOCK:
        _JAIL_USERS[0] += 1
        if j is not None:  # a ladder with no jail must not clear the neighbour's: it runs under the jail already in force (the safe side)
            _JAIL = j


def _jail_exit() -> None:
    global _JAIL
    with _JAIL_LOCK:
        _JAIL_USERS[0] -= 1
        if _JAIL_USERS[0] <= 0:
            _JAIL_USERS[0], _JAIL = 0, None


def _mkdtemp(prefix: str, readable: bool = False) -> str:
    if _JAIL is not None:
        d = _JAIL.mkdtemp(prefix)  # under the shared workroot, writable by the jailed user
    else:
        d = tempfile.mkdtemp(prefix=prefix)
    if readable:
        os.chmod(d, 0o755)  # a tree the jailed user reads (public repo content only)
    return d


def _kill_group(p, jailed) -> None:
    """Stop a rung's process group at its deadline or cancel. A jailed rung's group leader is root's `sudo`, so the manager's
    killpg is refused (2026-11-28 11:13, train-20261128-102821 ended "PermissionError: [Errno 1] Operation not permitted", no
    path): the jailed user then kills the group's processes it owns, and sudo exits with its child."""
    try:
        os.killpg(p.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    except PermissionError:
        if jailed is None:
            # macOS refuses killpg on a group left with only zombies (train-20261213-091544 ended in "error" at its deadline on
            # a manager-run git): our own child is killed directly, or is already gone
            if p.poll() is None:
                p.kill()
            return
        subprocess.run([jailed.sudo, "-n", "-u", jailed.user, "/bin/kill", "-KILL", "--", f"-{p.pid}"], capture_output=True, timeout=30)


CANCELLED: dict = {}  # in-process cancel (#9171): ladder key -> hit (cancel_requested answered True); the hosted whole-tests verdict sets it
TRAIN_LIMIT = threading.local()  # .at: a train rung's thread must end every command by this clock value ([train].max_run_min); .no_local: no engine test falls back to this Mac


def run_command(name: str, argv: list[str], cwd, timeout_s: float, env: dict | None = None, as_jail: bool = True, log=None) -> dict:
    """Run argv (own process group, killed whole on timeout) and return the typed result. While a ladder runs under a
    jail, everything but the engine's own git steps runs as the jailed user."""
    jailed = _JAIL if _JAIL is not None and as_jail and not _JAIL.is_self() else None  # sudo leads its group: see _kill_group
    if _JAIL is not None and as_jail:
        argv, env, cwd = _JAIL.argv(argv, cwd=cwd, env=env), {"PATH": os.environ.get("PATH", "")}, "/"
    t = time.time()
    out = err = ""
    code: int | None = None
    timed_out = False
    try:
        p = subprocess.Popen(argv, cwd=str(cwd), env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             text=True, start_new_session=True)
    except OSError as e:
        err = str(e)
    else:
        deadline = time.time() + timeout_s
        if (limit := getattr(TRAIN_LIMIT, "at", None)) is not None:  # the train's limit ends the rung's whole group, local or the ssh client
            deadline = min(deadline, limit)
        while True:
            try:
                out, err = p.communicate(timeout=max(0.1, min(2.0, deadline - time.time())))
                code = p.returncode
                break
            except subprocess.TimeoutExpired:
                cancelled = cancel_requested()  # a `builder done` at a newer head wrote cancel-<head> (the loop is another process)
                if not cancelled and time.time() < deadline:
                    continue
                timed_out = not cancelled
                _kill_group(p, jailed)
                try:
                    out, err = p.communicate(timeout=60)
                except subprocess.TimeoutExpired:  # it would not die: say so rather than wait for ever
                    out, err = "", f"could not stop process group {p.pid} after its deadline or cancel\n"
                if cancelled:
                    err = "cancelled: superseded by a newer head\n" + (err or "")
                break
    res = {"name": name, "argv": list(argv), "exit_code": code, "ok": code == 0 and not timed_out,
           "timed_out": timed_out, "seconds": round(time.time() - t, 1),
           "stdout_tail": tail(out), "stderr_tail": tail(err)}
    if log and not res["ok"]:  # a red one: every `error:` line in the row and the whole output on disk (a 3 KB tail lost xcodebuild's errors, manager 2026-11-03)
        res["errors"] = error_lines(f"{out or ''}\n{err or ''}")
        try:
            Path(log).parent.mkdir(parents=True, exist_ok=True)
            Path(log).write_text(f"$ {' '.join(map(str, argv))}\n{out or ''}\n--- stderr ---\n{err or ''}")
            res["log"] = str(log)
        except OSError as e:  # the rung's result stands; only the file is missing
            res["log"] = f"not written: {e}"
    return res


ERROR_LINE = re.compile(r"\berror:|\*\* BUILD FAILED \*\*|Killed: 9|Terminated|Segmentation fault|out of memory", re.I)


def error_lines(text: str, cap: int = 60) -> str:
    """Each distinct line naming an error (`path:line:col: error: ...`, BUILD FAILED, a kill or an OOM), in order, up to `cap`."""
    seen, out = set(), []
    for ln in text.splitlines():
        ln = ln.strip()[:400]
        if ERROR_LINE.search(ln) and ln not in seen:
            seen.add(ln), out.append(ln)
    return "\n".join(out[:cap]) + (f"\n... {len(out) - cap} more in the log" if len(out) > cap else "")


PYTEST_SUMMARY = re.compile(r"^=+ .*\b(?:failed|errors?)\b.* =+$", re.M)


def daily_red_why(text: str, cap: int = 400) -> str:
    """The first real failure of a red daily build's full output: the Xcode `error:` lines and `Failing tests:` block, a
    pytest's `FAILED path::test` lines and its summary line. Never the output's last line (2026-12-08: a simulator log line and a
    source line were shown as the reason). No such line says so."""
    parts = error_lines(text, cap=5).splitlines() + failing_cases(text)
    parts += [ln.strip() for ln in text.splitlines() if ln.startswith("FAILED ")][:10]
    if found := list(PYTEST_SUMMARY.finditer(text)):
        parts.append(found[-1].group(0))
    return ("; ".join(dict.fromkeys(parts)) or "no failure line in the log")[:cap]


def cancel_file(head: str) -> Path:
    return journal.STATE / f"cancel-{head[:9]}"


def sweep_cancels(max_age_s: float = 86400) -> None:
    """A cancel marker outlives its ladder when `builder done` wrote it after the old check had ended: drop the old ones."""
    for p in journal.STATE.glob("cancel-*"):
        with contextlib.suppress(OSError):
            if time.time() - p.stat().st_mtime > max_age_s:
                p.unlink()


def cancel_requested() -> bool:
    """The ladder's head (key ends `..<head9>`) has a cancel marker (superseded), or its key is in CANCELLED (#9171; True marks it hit)."""
    key = _KEY[0] or ""
    if key in CANCELLED:
        CANCELLED[key] = True
        return True
    return ".." in key and cancel_file(key.rsplit("..", 1)[1]).exists()


def _env(root, cfg: Config, extra: dict | None = None) -> dict:
    # a scratch HOME: no gh token, no ~/.gitconfig credential helper, no user settings reach a check or a worker's conftest
    env = {k: v for k, v in os.environ.items() if k in ("PATH", "TERM", "LANG")}
    if cfg.path:
        env["PATH"] = cfg.path
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"  # review 4 B6: only [check].pytest_plugins load, never a tree's entry points
    env[WORKERS_ENV] = str(cfg.pytest_workers)  # pytest_argv's code reads it where the run happens; _remote_run sets a runner's
    env["RUFF_NO_CACHE"] = "true"                 # the scratch tree is owner-made and read-only to the jailed user: no caches in it
    env["HOME"] = _mkdtemp("check-home-")  # jailed: a scratch dir in the workroot, which `Jail.argv` passes as HOME: the jail user's REAL home (its Library/Application Support/Fichero) is never a test's, so the real-state guard (#5530) has nothing to trip on (2026-11-03)
    if _JAIL is not None:  # the jail user's real ~/.gitconfig is not read any more (H, 2026-11-03): its trust of the owner-made check trees, and a committer for scratch commits, come from here
        gc = Path(env["HOME"]) / ".gitconfig"
        gc.write_text("[user]\n\tname = Claude\n\temail = noreply@anthropic.com\n[safe]\n\tdirectory = *\n")
        gc.chmod(0o644)
    if cfg.base_path_env:
        env[cfg.base_path_env] = _mkdtemp("check-base-")
    if cfg.python_path:
        env["PYTHONPATH"] = ":".join(str(Path(root) / p) for p in cfg.python_path)
    env.update(cfg.test_env)
    env.update(extra or {})
    return env


def _py(cfg: Config) -> str:
    return cfg.python or sys.executable


def _skipped(name: str) -> dict:
    return {"name": name, "argv": [], "exit_code": 0, "ok": True, "timed_out": False, "seconds": 0,
            "stdout_tail": "skipped: not configured", "stderr_tail": ""}


_TREES: dict = {}  # a check tree's directory -> its runner_prep.TreeSpec: what a runner needs to make the same tree itself
_PREP: dict = {}  # (tree, runner) -> {prep_s, bundle_bytes, pro_s, prep_where}: what making the tree there cost (journalled on the rung row)
_SHIPPED: dict = {}  # local tree -> its copy on [check].remote; removed by the ladder that shipped it at its end (_drop_remote)
_MINE = threading.local()  # the local trees THIS thread's ladder shipped: two ladders run at once (speed 3) and one's end must not delete the other's copy
_DOWN: list = []  # a remote failed in this ladder (one alert per runner); with every runner down the runs are here
_DEAD: dict = {}  # runner -> when it failed: not tried again for DEAD_S, or until a retry finds it back
DEAD_S = 300  # 2026-11-27: the set was cleared only when no ladder ran; with ladders always running, the Air stayed out from 12:52 on


def _dead(rem: str) -> bool:
    """Is this runner marked down? A mark older than DEAD_S has expired: the runner is tried again."""
    t = _DEAD.get(rem)
    if t is not None and time.time() - t >= DEAD_S:
        _DEAD.pop(rem, None)
        return False
    return t is not None
_ALERTED: set = set()  # the runners already alerted in this ladder: one alert each, even when a retry finds one back and it fails again


def _runners(cfg: Config) -> tuple:
    return cfg.remotes or ((cfg.remote,) if cfg.remote else ())


def _free_runners(cfg: Config) -> tuple:
    """The ring's runners not marked down: how many things the ladder may fan out at once (#8279)."""
    return tuple(x for x in _ring(cfg) if not _dead(x))


def _ring(cfg: Config) -> tuple:
    """The runners the ladder slots are dealt over: `[check].remote` without those outside their `[check].runner_hours` (#7762); all of
    them when that leaves none."""
    r = _runners(cfg)
    return machines_.interleave(tuple(x for x in r if not out_of_hours(cfg, x)) or r)  # #8288: slot i and i+1 start on different machines


def _runners_for_slot(cfg: Config) -> tuple:
    """The runners in the order THIS thread's ladder tries them: the idle runners (see `by_idleness`) keep the slot's own order (slot i, runner i mod n) and the busier ones follow, idlest first: a busy own runner does not go first.
    2026-11-27: every ladder tried [check].remote in the same order, so all four slots queued on the first runner that answered
    (the iMac's first gate dir, behind its heavy lock) while imac:~/fichero-gate2 and m4 had no run all day."""
    r = _ring(cfg)
    if not r:
        return r
    i = SLOT[0] % len(r)
    ring = r[i:] + r[:i]
    if not _dead(ring[0]):
        return by_idleness(ring, cfg, spread=True)  # local.runners.spread-by-load: idle runners in the slot's order, then the busier, idlest first
    # its own runner is down: the next FREE gate dir first, one no other held slot owns (2026-11-27 18:17-18:57: the Air was down and
    # its slot queued on imac:~/fichero-gate behind slot 1's run while imac:~/fichero-gate2 was idle)
    owned = _owned(cfg)
    rest = ring[1:]
    return (ring[0], *by_idleness(tuple(x for x in rest if x not in owned), cfg), *by_idleness(tuple(x for x in rest if x in owned), cfg))


def _owned(cfg: Config) -> set:
    """The runners the OTHER held ladder slots start on (slot i, runner i mod n): busy for this thread."""
    r = _ring(cfg)
    return {r[j % len(r)] for j in HELD if j != SLOT[0]} if r else set()


def _runners_for_base(cfg: Config) -> tuple:
    """The runners in order for red-on-base's base runs: the head run's runner (the router's pick, else the slot's first) holds its
    heavy lock, so the base runs put it last; with one runner they wait on it."""
    r = _runners_for_slot(cfg)
    if (head := HEAD_PICK.get(_KEY[0])) is not None:
        head[0].wait()  # set by the head run's route, or when the head run ends
        if head[1] in r:
            return (*(x for x in r if x != head[1]), head[1])
    return r[1:] + r[:1]


ROW_TAIL_BYTES = 1 << 20  # runner rows are written every 30-300 s per runner: the last ROUTE_ROW_S of them are in the journal's last MiB


def _runner_rows() -> dict:
    """runner -> its latest journal `runner` row, when under ROUTE_ROW_S old. Reads only the journal's last ROW_TAIL_BYTES (the file is
    100+ MB and every ladder process calls this): a partial first line is dropped, a line that does not parse is skipped."""
    from fichero_builder import fleet
    try:
        with journal.path().open("rb") as f:
            f.seek(0, 2)
            size = f.tell()
            f.seek(max(0, size - ROW_TAIL_BYTES))
            tail = f.read()
    except OSError:
        return {}
    lines = tail.split(b"\n")[1:] if size > ROW_TAIL_BYTES else tail.split(b"\n")
    now, out = time.time(), {}
    for ln in lines:
        if b'"event": "runner"' not in ln:
            continue
        try:
            r = json.loads(ln)
        except ValueError:
            continue
        if isinstance(r, dict) and r.get("runner") and now - fleet._ts(r.get("ts")) < ROUTE_ROW_S:
            out[r["runner"]] = r  # file order: the last one wins
    return out


def by_idleness(entries: tuple, cfg: Config, spread: bool = False) -> tuple:
    """`entries` (runner names) ordered by load per core from the fresh runner rows, the idlest first; an unreachable runner or one under
    `runner_min_free_ram_gb` free memory goes after the usable ones. Stable. By default "local" and an entry with no fresh row keep their
    places (the build hosts). `spread` (a ladder's runners, local.runners.spread-by-load): the idle runners (machines.IDLE_PER_CORE) first in
    their given order, then the busier by load, the unusable, an entry with no fresh row last. No rows: unchanged. A row with no load (failed probe, sweep) is unusable."""
    if not (rows := _runner_rows()):
        return entries
    def key(e: str):
        r = rows.get(e)
        if r is None or not (r.get("reachable") and r.get("free_ram_gb", 0) >= cfg.runner_min_free_ram_gb):
            return (3 if r is None else 2, 0.0)
        per = r["load"] / max(1, r["cores"])
        return (0, 0.0) if spread and per < machines_.IDLE_PER_CORE else (1, per)
    ordered = iter(sorted((e for e in entries if spread or e in rows), key=key))
    return tuple(ordered) if spread else tuple(next(ordered) if e in rows else e for e in entries)


PROBE = r"""sysctl -n hw.ncpu; sysctl -n vm.loadavg | tr -d '{}' | awk '{print $1}'
vm_stat | awk '/page size/ {ps=$8} /Pages (free|inactive|speculative)/ {sub(/\./, "", $NF); n+=$NF} END {printf "%.1f\n", n*ps/1073741824}'
df -g BASE | awk 'NR>1 {print $4}'
df -g /tmp | awk 'NR>1 {print $4}'
sysctl -n vm.swapusage | awk '{v=$6; u=substr(v,length(v)); n=v+0; if (u=="M") n/=1024; if (u=="K") n/=1048576; printf "%.1f\n", n}'
echo $(stat -f %Su /dev/console) $(id -un) $(ioreg -n Root -d1 | grep -c 'CGSSessionScreenIsLocked.=Yes') $(launchctl print gui/$(id -u) >/dev/null 2>&1 && echo 1 || echo 0)
echo sysfree $(df -g /System/Volumes/Data | awk 'NR>1 {print $4}')
echo pressure $(sysctl -n kern.memorystatus_vm_pressure_level)PYCHECK
GUILAUNCH
REAPSHORTCUTS
"""  # ponytail: no `"` before the closing triple quote: Python would take it as the string's end (2026-12-03 every runner unreachable)
# local.flow.swift-tests-need-an-unlocked-gui (2026-12-04): a tiny GUI host, bootstrapped into the ssh user's launchd gui domain as
# the test runner is (its failure reads "Launchd job spawn failed"), asks AppKit for the screens; one line `gui-launch <rc> <answer>`.
# Its plist and proof sit in a fresh `mktemp -d` dir (mode 700), never at a guessable shared /tmp path another account could forge.
GUI_LAUNCH = r"""l=fichero.guiprobe.$$; t=$(mktemp -d /tmp/fichero.guiprobe.XXXXXX) || exit 0; p=$t/p; d=gui/$(id -u)
src=$(cd TREEDIR/build-tree && f=$(find . -name '*.swift' -print -quit) && [ -n "$f" ] && echo "$PWD/${f#./}")
# the file name is data: an extra ProgramArguments entry read as argv[0], never spliced into the plist or the script (a name may hold " & <)
js='ObjC.import("AppKit"); function run(argv) { $.NSApplication.sharedApplication; var f = argv[0] || ""; var s = f ? $.NSString.stringWithContentsOfFileEncodingError(f, 4, null) : null; return $.NSScreen.screens.count + (f ? (s.isNil() ? " tree denied" : " tree ok") : " tree none"); }'
plutil -create xml1 $p.plist && plutil -insert Label -string $l $p.plist && plutil -insert RunAtLoad -bool true $p.plist && plutil -insert StandardOutPath -string $p.out $p.plist && plutil -insert StandardErrorPath -string $p.err $p.plist && plutil -insert ProgramArguments -array $p.plist
for a in /usr/bin/osascript -l JavaScript -e "$js" "$src"; do plutil -insert ProgramArguments -string "$a" -append $p.plist; done
launchctl bootstrap $d $p.plist 2>$p.err; rc=$?; i=0
while [ $rc = 0 ] && [ ! -s $p.out ] && [ $i -lt 20 ]; do sleep 0.5; i=$((i+1)); done
launchctl bootout $d/$l >/dev/null 2>&1; echo gui-launch $rc $(cat $p.out $p.err 2>/dev/null | tr '\n' ' ') "$src"; rm -rf "$t"
"""
# 2026-12-05: macOS BackgroundShortcutRunner processes (WorkflowKit) piled up to 40 under one account and spun the iMac to load 500-750;
# the probe counts the ssh user's own (pgrep -u its uid: never another user's) and over SHORTCUT_RUNNERS_MAX kills them all. One line
# `shortcut-runners <counted> <killed>`, then `cpu-idle <percent>` (the `load_suspect` reading).
SHORTCUT_RUNNERS_MAX = 4
REAP_SHORTCUTS = (r"""n=$(pgrep -u $(id -u) -x BackgroundShortcutRunner | wc -l | tr -d ' '); k=0
if [ "$n" -gt SHORTMAX ]; then pgrep -u $(id -u) -x BackgroundShortcutRunner | xargs kill -9 >/dev/null 2>&1; k=$n; fi
echo shortcut-runners $n $k
top -l 2 -s 1 | awk '/CPU usage/ {v=$7} END {sub(/%/, "", v); print "cpu-idle", v}'""").replace("SHORTMAX", str(SHORTCUT_RUNNERS_MAX))
IDLE_SUSPECT_PCT = 15  # a runner over runner_max_load a core while its CPU is over this idle is `load_suspect`: load that is not work
GUI_PROOF_S = 600  # a GUI launch proof stands this long per runner; an older one is launched again before a GUI rung is placed
GUI_UNKNOWN_ALERT_S = 1800  # a runner whose GUI probe could not run this long: one alert
TMP_MIN_FREE_GB = 1.0  # the runner's own /tmp (pytest writes there); the gate dir's floor is [check].remote_min_free_gb


GUI_MISS = "the GUI host launched but gave no answer of a screen"  # the reason text of one miss (local.reliable.one-gui-miss-keeps-the-runner)


def _gui_proof(lines: list, user: str, console: str) -> tuple:
    """(gui, why) from the probe's `gui-launch <rc> <answer>` line: True only when the host launched and answered a screen count;
    False with the reason when it did not; None ("unknown") when there is no launch line."""
    line = next((ln.split(None, 2) for ln in lines if ln.startswith("gui-launch")), None)
    if line is None or len(line) < 2 or not line[1].isdigit():
        return None, "unknown: the GUI launch probe did not run"
    rc, said = int(line[1]), (line[2] if len(line) > 2 else "").strip()
    where = f"as {user or '?'} (console {console or '?'})"
    if rc:
        return False, f"the GUI host did not launch {where}: rc {rc}: {said[:200] or 'no message'}"
    if not said.split()[:1] or not said.split()[0].isdigit() or int(said.split()[0]) < 1:
        if not said.split()[:1] or said.split()[0].startswith("/"):  # the launch line holds only the echoed source path: no answer, not a path
            said = ""
        return False, f"{GUI_MISS} {where}: {said[:200] or 'no answer in 10 s'}"
    if said.split()[1:3] == ["tree", "denied"]:  # the host answered but the OS would not let it read a tracked source under the gate tree (best effort: read as osascript, not as the test host)
        return False, f"the GUI host {where} cannot read its build tree: {said.partition('tree denied')[2].strip()[:200]}: Operation not permitted"
    return True, f"launched a GUI host {where}: {said.split()[0]} screen(s)"


GUI_PROOFS: dict = {}  # ssh target (user@host) -> its newest GUI proof {gui, gui_why, gui_at}: one launch answers for every gate dir of that account


def _fresh_proof(host: str, last: dict | None, now: float) -> dict | None:
    """The GUI proof under GUI_PROOF_S old that stands for `host` (the ssh user's account): this process's own or `last`'s, the newer."""
    found = [p for p in (GUI_PROOFS.get(host), last) if p and p.get("gui") is not None and now - (p.get("gui_at") or 0) < GUI_PROOF_S]
    return max(found, key=lambda p: p["gui_at"]) if found else None


def _shortcut_counts(lines: list) -> tuple[int, int]:
    line = next((ln.split() for ln in lines if ln.startswith("shortcut-runners")), [])
    return (int(line[1]), int(line[2])) if len(line) == 3 and line[1].isdigit() and line[2].isdigit() else (0, 0)


def load_suspect(row: dict, max_load: float) -> bool:
    """A reachable runner row over `max_load` a core while its CPU is over IDLE_SUSPECT_PCT idle: the load is not work (a spinning-thread storm)."""
    idle = row.get("cpu_idle_pct")
    return bool(row.get("reachable")) and idle is not None and idle > IDLE_SUSPECT_PCT and row["load"] / max(1, row["cores"]) > max_load


def probe_runner(remote: str, last: dict | None = None, max_load: float | None = None, python: str | None = None, gates: tuple = ()) -> dict:
    """One `runner` row's facts for a [check].remote entry: reachable, cores, 1-minute load, free memory, free disk of the gate dir
    and of /tmp (GiB), swap in use (GiB, and in MB for the router; None when unread), one ssh.
    `gui` (a UI test run needs it; local.flow.swift-tests-need-an-unlocked-gui, 2026-12-04): proved by a launch (GUI_LAUNCH), never
    by comparing the console user with the ssh user. True: the host launched and answered; False: it did not, the reason in `gui_why`;
    None: unknown (no launch reading), which routes like False and, after GUI_UNKNOWN_ALERT_S, is one alert. `gui_at` is the proof's
    time; `last` (this runner's previous row) with a proof under GUI_PROOF_S old is carried over without a launch.
    `python` (#8288; None = not checked): the interpreter a check runs there ("" = the gate venv's); `python_ok` says it is executable. `gates`: every listed gate dir of this host (`remote` alone when empty); the one ssh tests each, `python_ok_of` maps each to its answer."""
    host, _, base = remote.partition(":")
    gates = tuple(gates) or (remote,)
    now = time.time()
    proof = _fresh_proof(host, last, now)  # per host and account, not per gate dir (2026-12-05: six launches every 5 min on one account)
    cached = proof is not None
    r = _ssh(host, PROBE.replace("BASE", base or ".").replace("GUILAUNCH", "true" if cached else GUI_LAUNCH.replace("TREEDIR", base or ".")).replace("REAPSHORTCUTS", REAP_SHORTCUTS).replace("PYCHECK", "" if python is None else "".join(f"; echo python-ok {i} $([ -x {python or (g.partition(':')[2] or '.') + '/venv/bin/' + 'python'} ] && echo 1 || echo 0)" for i, g in enumerate(gates))), 30, probe=True)
    text = r.stdout.decode(errors="replace")
    vals = text.split()
    try:
        cores, load, ram, disk, tmp = int(vals[0]), float(vals[1]), float(vals[2]), float(vals[3]), float(vals[4])
    except (IndexError, ValueError):
        return {"runner": remote, "reachable": False, "detail": (r.stderr.decode(errors="replace").strip() or "no answer")[-200:]}
    swap = float(vals[5]) if len(vals) > 5 and vals[5].replace(".", "", 1).isdigit() else None  # swap used, GiB
    row = {"runner": remote, "reachable": True, "cores": cores, "load": load, "free_ram_gb": ram, "free_gb": disk, "free_tmp_gb": tmp,
           "swap_used_gb": swap, "swap_mb": None if swap is None else swap * 1024}
    lines = text.splitlines()
    counted, killed = _shortcut_counts(lines)
    idle = next((ln.split()[1] for ln in lines if ln.startswith("cpu-idle") and len(ln.split()) == 2), "")
    sysfree = next((ln.split()[1] for ln in lines if ln.startswith("sysfree") and len(ln.split()) == 2), "")
    row["free_sys_gb"] = float(sysfree) if sysfree.replace(".", "", 1).isdigit() else None  # the internal disk the OS logs and swaps on
    row["cpu_idle_pct"] = float(idle) if idle.replace(".", "", 1).isdigit() else None
    # #7762: the swap is judged with the memory pressure and with its growth since this runner's row before (budget.swap_tight)
    level = next((ln.split()[1] for ln in lines if ln.startswith("pressure ") and len(ln.split()) == 2), "")
    row["pressure"] = budget.PRESSURE.get(level, "?")
    was = (last or {}).get("swap_mb") if now - ((last or {}).get("at") or 0) < ROUTE_ROW_S else None
    row["swap_grew_mb"] = None if was is None or row["swap_mb"] is None else round(row["swap_mb"] - was, 1)
    if python is not None and remote in (pyok := {gates[int(i)]: v == "1" for _, i, v in (ln.split() for ln in lines if ln.startswith("python-ok ") and len(ln.split()) == 3)
                                                  if i.isdigit() and int(i) < len(gates) and v in ("0", "1")}):
        row["python_ok"], row["python_ok_of"] = pyok[remote], pyok
    row["shortcut_runners"] = counted
    if killed:
        row["reaped_shortcut_runners"] = killed
    row["load_suspect"] = load_suspect(row, Config().runner_max_load if max_load is None else max_load)
    if cached:
        return {**row, "gui": proof["gui"], "gui_why": proof.get("gui_why", ""), "gui_at": proof["gui_at"],
                **({"gui_misses": last["gui_misses"]} if last and last.get("gui_misses") and last.get("gui_at") == proof["gui_at"] else {})}
    console, user = (vals[6], vals[7]) if len(vals) > 7 and not vals[6].startswith("gui-launch") else ("", "")
    gui, why = _gui_proof(text.splitlines(), user, console)
    row.update(gui=gui, gui_why=why, gui_at=now)
    if gui is False and why.startswith(GUI_MISS) and (last or {}).get("gui") is True and not (last or {}).get("gui_misses"):
        # one miss after a proof keeps the runner (the proof's own time stays, so the next probe launches again); a second in a row drops it
        row.update(gui=True, gui_why=f"{(last or {}).get('gui_why', '')}; one miss: {why}", gui_at=last["gui_at"], gui_misses=1)
        return row
    if gui is not None:
        GUI_PROOFS[host] = {"gui": gui, "gui_why": why, "gui_at": now}
    if gui is False:  # #6589: a failed GUI proof is the runner's alert; it holds back the UI tests only, never the Swift unit tests
        _rung_alert("gui-probe", f"{remote}: {why}: UI tests do not go there")
    if gui is None:
        since = (last or {}).get("gui_unknown_since") if (last or {}).get("gui", False) is None else None
        row["gui_unknown_since"] = since or now
        if now - row["gui_unknown_since"] >= GUI_UNKNOWN_ALERT_S:
            _rung_alert("gui-probe", f"the GUI probe on {remote} could not run for {GUI_UNKNOWN_ALERT_S // 60} min: Swift tests do not go there")
    return row


HOURS = re.compile(r"([01]\d|2[0-3]):([0-5]\d)-([01]\d|2[0-3]):([0-5]\d)")


def _runner_hours(table) -> dict:
    """`[check].runner_hours` as read: {ssh host: "HH:MM-HH:MM"}; anything else refuses the rules file."""
    if not isinstance(table, dict) or any(not isinstance(v, str) or not HOURS.fullmatch(v) for v in table.values()):
        raise ValueError(f'harness.toml [check].runner_hours: each entry is host = "HH:MM-HH:MM" (got {table!r})')
    return dict(table)


def out_of_hours(cfg: Config, runner: str, now: float | None = None) -> str:
    """local.flow.runner-hours (#7762, owner 2026-12-14: the MacBook Pro is a runner while nobody works on it): why `runner` (a host or a
    `host:dir` entry) takes no NEW work now, or "". `[check].runner_hours` names a host's window in this Mac's local time, e.g.
    `"pro-tester" = "21:00-07:00"` (a window may pass midnight); a host not named is always in its hours. What already runs there finishes."""
    span = cfg.runner_hours.get(runner.partition(":")[0])
    if not span:
        return ""
    h1, m1, h2, m2 = map(int, HOURS.fullmatch(span).groups())
    t = time.localtime(time.time() if now is None else now)
    a, b, cur = h1 * 60 + m1, h2 * 60 + m2, t.tm_hour * 60 + t.tm_min
    return "" if daily_window.in_hours(cur, a, b) else f"outside its hours {span}"


def runner_slots(rows: dict, cfg: Config, now: float, tick_s: float, train: bool = False) -> tuple[int, dict]:
    # `tick_s` is the loop's measured interval between ticks (#7760), at most ROUTE_ROW_S / 3: a row's age limit never passes ROUTE_ROW_S.
    """local.flow.check-slots-from-runners: the ladders that may run at once, from each runner's latest row (`rows`: runner -> row
    with `at`), and why each counts or not. A runner (a gate dir: each `host:dir` entry counts, #9189) gives `slots_per_runner` while its row is under three ticks old (the loop's measured interval, #7760), reachable, its
    load per core at most `runner_max_load`, free memory at least `runner_min_free_ram_gb` free disk at least `remote_min_free_gb` and free `/tmp` at least `TMP_MIN_FREE_GB`.
    `parallel` is a ceiling and `slots_min` a floor (#7762: on 2026-12-14 one loaded iMac took every slot away, though a ladder is mostly
    light rungs and a heavy command still waits for its gate dir's own lock); no runner counted and no floor is one ladder on the loop's machine."""
    why = {}
    limit = 3 * min(tick_s, ROUTE_ROW_S / 3)
    for name in _runners(cfg):
        r = rows.get(name)
        if r is None or now - r.get("at", 0) >= limit:
            why[name] = "no row in three ticks"
        else:
            why[name] = runner_unfit(r, cfg, now) or f"counts {cfg.slots_per_runner}"
    n = cfg.slots_per_runner * sum(1 for w in why.values() if w.startswith("counts")) + (train_slots.reserve(why) if train else 0)  # a gate dir each (#9189: three iMac gate dirs counted once left 3-4 of 8 slots; a heavy command still waits for its host's lock); #8592 a waiting train's reserve
    return max(1, min(max(n, cfg.slots_min), cfg.parallel)), why


def runner_unfit(r: dict, cfg: Config, now: float | None = None) -> str:
    """Why a runner's latest row does not fit a heavy run ("" when it does): outside its `[check].runner_hours` (out_of_hours), unreachable, its load per core over `runner_max_load`,
    free memory under `runner_min_free_ram_gb`, free disk under `remote_min_free_gb`, free `/tmp` under `TMP_MIN_FREE_GB`, no swap
    reading, memory pressure critical, or swap that budget.swap_tight calls tight (#7762: over SWAP_MB_MAX WITH memory pressure or
    growth since the row before, or over SWAP_MB_HARD; the total in use alone refuses nothing)."""
    if late := out_of_hours(cfg, r.get("runner", ""), now):
        return late
    if not r.get("reachable") or r.get("python_ok") is False:
        return f"unreachable: {r.get('detail', '')}" if not r.get("reachable") else "no interpreter on the gate (the configured python is not executable): not provisioned, held, never red"
    if r["load"] / max(1, r["cores"]) > cfg.runner_max_load:
        return f"load {r['load']:g} on {r['cores']} cores is over {cfg.runner_max_load:g} a core"
    if r["free_ram_gb"] < cfg.runner_min_free_ram_gb:
        return f"{r['free_ram_gb']:g} GiB free memory, under {cfg.runner_min_free_ram_gb:g}"
    if r["free_gb"] < cfg.remote_min_free_gb:
        return f"{r['free_gb']:g} GiB free disk, under {cfg.remote_min_free_gb:g}"
    if r.get("free_tmp_gb", TMP_MIN_FREE_GB) < TMP_MIN_FREE_GB:
        return f"{r['free_tmp_gb']:g} GiB free in /tmp, under {TMP_MIN_FREE_GB:g}"
    if low := sys_low_why(cfg.machines, r.get("runner", "").partition(":")[0], r if r.get("free_sys_gb") is not None else None):
        return low
    if r.get("swap_mb") is None:
        return "no swap reading"
    if r.get("pressure") == "critical":
        return "memory pressure critical"
    return budget.swap_tight(r["swap_mb"], r.get("pressure", "?"), r.get("swap_grew_mb"))


ROUTE_ROW_S = 900  # a runner row routes for this long: three of the probe's RUNNER_ROW_S rounds when slots_from_runners is off
_PY = re.compile(r"python3?(\.\d+)?$")
HEAVY_TOOLS = ("xcode" + "build",)  # spelled apart: the worker policy hook refuses any command line holding the word


def heavy(argv) -> bool:
    """Heavy: `swift build`/`swift test`, the Xcode build tool, and pytest over the whole suite, a directory or more than one file.
    Light: one test file, ruff, git and anything else. Leading `env` and NAME=value words are skipped."""
    a = list(argv)
    while a and (a[0] == "env" or re.match(r"^\w+=", a[0])):
        a.pop(0)
    if not a:
        return False
    tool = Path(a[0]).name
    if tool in HEAVY_TOOLS:
        return True
    if tool == "swift":
        return len(a) > 1 and a[1] in ("build", "test")
    if _PY.match(tool) and a[1:3] == ["-m", "pytest"]:
        rest = a[3:]
    elif tool == "pytest":
        rest = a[1:]
    else:
        return False
    targets = [x for x in rest if not x.startswith("-") and (x.split("::")[0].endswith(".py") or x.endswith("/") or Path(x).is_dir())]
    return len(targets) != 1 or not targets[0].split("::")[0].endswith(".py")


def refusal(cfg: Config, name: str, rows: dict, now: float, gui: bool = False, need_row: bool = True) -> str:
    """The ONE eligibility predicate ("" = a runner may be sent a command, else why not): a fresh row (with `need_row` False no row is unknown,
    not refused), not marked down, `runner_unfit` clear, and for `gui` an unlocked console. `where` and every fallback ask it (#8288)."""
    r = rows.get(name)
    if r is None or now - (r.get("at") or 0) >= ROUTE_ROW_S:
        return f"no row in {ROUTE_ROW_S} s" if need_row else (runner_wait.marked(name) if _dead(name) else "")
    if w := runner_wait.marked(name) if _dead(name) else runner_unfit(r, cfg, now):
        return w
    if gui and r.get("gui") is not True:
        return f"no unlocked GUI session of its ssh user: {r.get('gui_why') or 'no GUI reading'}"
    return ""


def where(argv, cfg: Config, rows: dict, now: float, busy=(), heavy_: bool | None = None, gui: bool = False) -> tuple[str, str]:
    """local.flow.one-router: (runner, why) for a command; runner "" when it runs in place (or, for a rung, in its slot's order).
    Light runs in place; heavy goes to the runner whose row (under ROUTE_ROW_S old, not marked down) fits (runner_unfit) with the
    lowest load per core, a `busy` one only when no other fits. Every [check].remote runner is a Mac with Xcode (manager msg-7),
    so Swift fits any of them. `gui` (a Swift test run): only a runner whose row says its ssh user has the console unlocked fits.
    ponytail: when none fits it runs in place; GitHub Actions takes it once ci-actions-2 is in."""
    if not (heavy(argv) if heavy_ is None else heavy_):
        return "", "light: runs in place"
    fit, why = [], {}
    for name in _runners(cfg):
        if w := refusal(cfg, name, rows, now, gui):
            why[name] = w
        else:
            fit.append((name in busy, rows[name]["load"] / max(1, rows[name]["cores"]), name))
    if not fit:
        return "", "heavy, no runner fits: " + ("; ".join(f"{k}: {v}" for k, v in why.items()) or "no [check].remote")
    b, per_core, name = min(fit)
    return name, f"heavy: least loaded runner, {per_core:.2f} a core" + (" (every fit runner is busy)" if b else "")


def runner_rows() -> dict:
    """Each runner's latest `runner` row from the journal, its `at` the row's time (the probe writes them; any process reads them)."""
    out = {}
    for r in journal.read_cached(markers=(b'"event": "runner"',), cap=journal.KEY_CAP):  # #8550: the route runs on the tick path: runner rows only, the newest few
        if r.get("event") == "runner" and r.get("runner"):
            out[r["runner"]] = {**r, "at": time.mktime(time.strptime(r["ts"], "%Y-%m-%dT%H:%M:%S"))}
    return out


def route(argv, cfg: Config, kind: str, busy=(), heavy_: bool | None = None, otherwise: str = "here", gui: bool = False) -> str:
    """where() over the latest runner rows, with one `route` row: the command, heavy or not, needs a GUI session or not, where
    (`otherwise` when no runner), why."""
    is_heavy = heavy(argv) if heavy_ is None else heavy_
    place, why = where(argv, cfg, runner_rows(), time.time(), busy, is_heavy, gui)
    journal.append("route", kind=kind, cmd=shlex.join(map(str, argv))[:300], heavy=is_heavy, gui=gui, where=place or otherwise, runner=place or otherwise, why=why[:300])
    return place


def routed(cfg: Config, argv, kind: str, gui: bool = False, rows_only: bool = False) -> Config:
    """local.flow.one-router for a rung on `[check].build_remote` (manager msg-7: every Mac runner has Xcode): the router's pick
    (heavy, the other held slots' runners last) as build_remote; build_remote itself when none fits; unchanged without one.
    ponytail: a routed runner builds in its own derived data under its gate dir, cold on its first build there.
    `gui` (the UI tests, manager 2026-12-01 13:05; the Swift unit tests pass `rows_only`): the pick needs its ssh user's console unlocked, and leads the failover
    list, from which a runner whose latest row says its GUI session is not usable is dropped.
    local.flow.one-router (2026-12-03, six false reds from 0-test runs on the Pro): a host with no runner row is never kept; "local"
    (this Mac) only when the list names no runner, `[check].local_fallback` is on and this Mac's own row (`localhost:...`) says gui
    True. Nothing left: build_remote "" and no list, so swift_tests is NOT RUN (never red, never this Mac).
    2026-12-04: a runner is kept only on a GUI launch proof (`gui` True; unknown routes like False), and a proof older than
    GUI_PROOF_S is launched again (one `runner` row) before the rung is placed.
    local.throughput.this-mac-lands: with `[machines]` role entries "local" is never kept (the land Mac takes no Swift tests).
    `rows_only` (the train's Swift unit tests, #6589: no XCUITest, so no GUI proof): the same filters with a reachable runner row in
    place of a GUI proof, and no relaunch of the proof."""
    if not cfg.build_remote:
        return cfg
    pick = route(argv, cfg, kind, busy={*_owned(cfg), *_build_busy(cfg)}, heavy_=True, otherwise=cfg.build_remote, gui=gui)
    if pick and pick.partition(":")[0] not in {h.partition(":")[0] for h in (_build_hosts(cfg) or (cfg.build_remote,))}:  # 2026-12-06: the least-loaded check runner took the Swift run on the M4,
        pick = ""  # which [check].build_remotes had dropped (4694 failures, then it went off the network): Swift goes only on the hosts build_remotes names (#7762: any of their gate dirs, each with its own build lock)
    if not (gui or rows_only):
        return replace(cfg, build_remote=pick) if pick else cfg
    rows = runner_rows()
    fits = (lambda r: r.get("gui") is True) if gui else (lambda r: bool(r.get("reachable")))  # a GUI proof, or only a runner that answers
    listed = _build_hosts(cfg)
    for h in ({pick, *listed} - {"", "local"}) if gui else ():  # a GUI proof older than GUI_PROOF_S is launched again before the rung is placed
        if h in rows and time.time() - (rows[h].get("gui_at") or rows[h]["at"]) >= GUI_PROOF_S:
            journal.append("runner", **{**probe_runner(h, last=rows[h], max_load=cfg.runner_max_load), "runner": h, "host": h.partition(":")[0]})
            rows = runner_rows()
    if pick and not fits(rows.get(pick, {})):
        pick = ""
    here_ok = not cfg.machines and cfg.local_fallback and not any(h != "local" for h in listed) and any(  # the land Mac: never
        k.startswith("localhost:") and fits(r) for k, r in rows.items())

    def keep(h: str) -> bool:
        return here_ok if h == "local" else h in rows and fits(rows[h])  # unknown routes like False
    hosts = ((pick,) if pick else ()) + tuple(h for h in listed if h != pick and keep(h))
    return replace(cfg, build_remote=hosts[0] if hosts else "", build_remotes=hosts, night_build_remotes=())

def run_routed(argv, root, cfg: Config) -> int:
    """`builder run -- <cmd>` (local.flow.one-router, manager msg-6): route() decides where; on a runner the tree is shipped, a
    python word becomes the runner's gate python and the runner's own heavy lock is held (_remote_run), its copy removed after;
    in place (light, no runner fits, or the runner is down) a heavy command holds this machine's heavy lock. One `ran` row; the
    command's exit code is returned. ponytail: the runner's output comes back as run_command's tails, not streamed."""
    place = route(argv, cfg, kind="run")
    r = None
    if place:
        try:
            r = _remote_run("run", [_py(cfg) if _PY.match(Path(a).name) else a for a in argv], root, cfg.build_timeout_s, cfg,
                            None, Path.cwd(), remote=place)
        finally:
            _drop_remote(cfg)
    if r is not None:
        print(r.get("stdout_tail", ""), end="")
        print(r.get("stderr_tail", ""), end="", file=sys.stderr)
        rc = r["exit_code"]
    else:
        with journal.heavy("run: " + shlex.join(map(str, argv))[:80]) if heavy(argv) else contextlib.nullcontext():
            rc = subprocess.run(list(argv), env={**os.environ, journal.HEAVY_ENV: "1"} if heavy(argv) else None).returncode
    journal.append("ran", cmd=shlex.join(map(str, argv))[:300], where=place if r is not None else "here", exit_code=rc)
    return rc


HOST_DOWN_S = 600  # a host that failed to connect is not tried for this long, by any ladder or tick (owner 2026-12-01: 164 ssh timeouts overnight)
SSH_TIMEOUT = 124  # _ssh's code when the command outran its budget (the host connected); ssh's own failure is 255. 124 is timeout(1)'s
SSH_CONNECT_FAIL = re.compile(r"timed out|connection (refused|closed|reset)|no route|network is unreachable|operation timed out|marked down", re.I)  # #8558: not "could not resolve": the caller's own config (a writer has no gate alias), instant, and the mark is shared


def _hosts_down() -> Path:
    return journal.STATE / "hosts-down.json"


def _hosts_read() -> dict:
    try:
        return json.loads(_hosts_down().read_text())
    except (OSError, ValueError):
        return {}


def _host_marked(host: str) -> bool:
    """Is `host` marked down on disk (shared by every ladder and every loop tick) and the mark younger than HOST_DOWN_S?"""
    t = _hosts_read().get(host)
    return t is not None and time.time() - t < HOST_DOWN_S


def _host_mark(host: str, down: bool) -> None:
    with journal.Lock("hosts-down"):
        marks = {h: t for h, t in _hosts_read().items() if time.time() - t < HOST_DOWN_S}
        if down == (host in marks):
            return
        marks.pop(host, None)
        if down:
            marks[host] = time.time()
        _hosts_down().parent.mkdir(parents=True, exist_ok=True)
        _hosts_down().write_text(json.dumps(marks))


def sweep_gate_runs(remote: str, keep_h: float, ssh=None) -> float:
    """local.check.gate-run-sweep: on `host:base`, as the runner's own user, delete the `run-*` dirs of the gate dir older than `keep_h` hours
    that no live process names; one `gate-runs-swept` row with the GB freed (returned). An ssh failure raises OSError."""
    host, _, base = remote.partition(":")
    mins = int(keep_h * 60)
    script = (f"cd {base or '.'} || exit 1; b=$(df -k . | awk 'NR>1 {{print $4}}'); "
              f"for d in $(find . -maxdepth 1 -type d -name 'run-*' -mmin +{mins}); do pgrep -f -- \"$PWD/${{d#./}}\" >/dev/null || rm -rf \"$d\"; done; "
              "a=$(df -k . | awk 'NR>1 {print $4}'); echo $(( (a - b) / 1048576 ))")
    r = (ssh or _ssh)(host, script, 600)
    if r.returncode:
        raise OSError(f"{host}: sweeping {base}: {r.stderr.decode(errors='replace').strip()[-200:]}")
    out = r.stdout.decode().split()
    freed = float(out[-1]) if out and out[-1].lstrip("-").isdigit() else 0.0
    journal.append("runner", runner=remote, state="gate-runs-swept", freed_gb=freed, keep_h=keep_h)
    return freed


def sweep_orphan_runs(cfg: Config, ssh=None) -> float:
    """At loop start: every runner's gate dir loses its `run-*` dirs older than the longest rung timeout that no live process names
    (a killed ladder's copy). One `gate-runs-swept` row per dir; an unreachable runner is one `gate-runs-sweep-failed` row. Returns the GB freed."""
    keep_h = max(cfg.build_timeout_s, cfg.swift_core_timeout_s, cfg.actions_timeout_s, 3600) / 3600
    freed = 0.0
    for remote in dict.fromkeys(_runners(cfg)):
        try:
            freed += sweep_gate_runs(remote, keep_h, ssh=ssh)
        except OSError as e:
            journal.append("runner", runner=remote, state="gate-runs-sweep-failed", detail=str(e)[:200])
    return freed


def _ssh(host: str, script: str, timeout_s: float, stdin=None, probe: bool = False) -> subprocess.CompletedProcess:
    """One ssh. A host marked down answers 255 at once without connecting; a connect failure marks it. `probe`: goes through the mark,
    and a connect clears it. A command that outruns `timeout_s` answers SSH_TIMEOUT, never 255, and marks nothing."""
    if not probe and _host_marked(host):
        return subprocess.CompletedProcess([], 255, b"", f"{host} marked down (a connect failed in the last {HOST_DOWN_S // 60} min)".encode())
    allowed = timeout_s if (at := getattr(TRAIN_LIMIT, "at", None)) is None else min(timeout_s, max(1.0, at - time.time()))  # #8308: a train's ssh ends at its deadline
    try:
        r = subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", host, script], input=stdin, capture_output=True, timeout=allowed)
    except subprocess.TimeoutExpired:  # the command's own budget (ConnectTimeout covers connecting): the host did connect
        return subprocess.CompletedProcess([], SSH_TIMEOUT, b"", f"ssh {host}: the command timed out after {allowed:g} s".encode())
    except OSError as e:
        _host_mark(host, True)
        return subprocess.CompletedProcess([], 255, b"", str(e).encode())
    if r.returncode == 255 and SSH_CONNECT_FAIL.search(r.stderr.decode(errors="replace")):
        _host_mark(host, True)
    elif probe and r.returncode == 0:
        _host_mark(host, False)
    return r


def _ship(root, cfg: Config, remote: str = "") -> str:
    """The tree's directory on the remote, made THERE from the runner's own clone (runner_prep): the Pro sends only the commit objects
    the runner lacks, never a tar. A fresh dir in the gate dir; its absolute path. `_PREP` keeps what the prep cost."""
    remote = remote or cfg.remote
    root = str(root)
    if not hasattr(_MINE, "roots"):
        _MINE.roots = set()
    _MINE.roots.add((root, remote))
    if (root, remote) in _SHIPPED:
        return _SHIPPED[(root, remote)]
    host, _, base = remote.partition(":")
    # the gate dir and the runner's /tmp are measured apart (#7193): the M4's internal disk sits at 2-4 GB free while its gate dir
    # is on an external disk, so the smaller of the two refused every slot. Each has its own floor.
    df = _ssh(host, f"df -g {base or '.'} | awk 'NR>1 {{print $4}}'; df -g /tmp | awk 'NR>1 {{print $4}}'", 30)
    if df.returncode in (255, SSH_TIMEOUT):  # ssh's own failure or a hung df: its reason, not the "marked down" the next ssh would answer
        raise OSError(f"{host}: {df.stderr.decode(errors='replace').strip()[-200:]}")
    free = df.stdout.decode().split()
    gate_free, tmp_free = (free + ["", ""])[:2]
    if gate_free.isdigit() and int(gate_free) < cfg.remote_min_free_gb:  # the iMac is 98% full: never fill it
        raise OSError(f"{host}: {gate_free} GiB free, under {cfg.remote_min_free_gb:g}")
    if tmp_free.isdigit() and int(tmp_free) < TMP_MIN_FREE_GB:
        raise OSError(f"{host}: {tmp_free} GiB free in /tmp, under {TMP_MIN_FREE_GB:g}")
    spec = _TREES.get(root) or runner_prep.spec_of_checkout(root)
    mk = _ssh(host, f'mkdir -p {base or "."} && cd {base or "."} && d=$(mktemp -d "$PWD/run-XXXXXX") && echo "$d"', 30)
    rdir = mk.stdout.decode().strip()
    if mk.returncode or not rdir.startswith("/"):
        raise OSError(f"{host}: {(mk.stderr.decode().strip() or 'no run dir')[-200:]}")
    try:
        _PREP[(root, remote)] = {**runner_prep.prepare(_ssh, host, rdir, spec), "prep_where": host}
    except BaseException:  # any failure or kill mid-prepare: the run-XXXXXX dir is removed, never left for the sweep
        runner_prep.drop(_ssh, host, rdir)
        raise
    _SHIPPED[(root, remote)] = rdir
    return rdir


def _drop_remote(cfg: Config, marks: bool = True) -> None:
    """Remove the remote copies THIS thread's ladder shipped, never another running ladder's (review 2026-11-02); the down flag
    is cleared when no ladder runs, unless `marks` is False (a train rung's end leaves the shared down marks to its siblings)."""
    for key in list(getattr(_MINE, "roots", ())):
        if rdir := _SHIPPED.pop(key, None):
            runner_prep.drop(_ssh, key[1].partition(":")[0], rdir)
            _PREP.pop(key, None)
    _MINE.roots = set()
    if marks and _JAIL_USERS[0] <= 0:
        _DOWN.clear()
        _DEAD.clear()
        _ALERTED.clear()


_LOCK_CODE = (
    "import fcntl, os, signal, subprocess, sys, time\n"
    "t = time.time(); wait = float(sys.argv[3]) if sys.argv[3] else None\n"
    "limit = float(sys.argv[4]) if sys.argv[4] else None\n"
    "for f in (files := [open(p, 'a') for p in sys.argv[1:2] + sys.argv[5:6] if p]):\n"  # the gate's lock, then the host-wide one (#8592 fix 4)
    "  while True:\n"
    "    try:\n        fcntl.flock(f, fcntl.LOCK_EX | (fcntl.LOCK_NB if wait is not None else 0))\n        break\n"
    "    except BlockingIOError:\n"
    "        if time.time() - t >= wait:\n            print('the heavy lock stayed held', file=sys.stderr)\n            sys.exit(75)\n"
    "        time.sleep(1)\n"
    "got = time.time() - t\nif got >= 1:\n    print('heavy-lock-got %.1f' % got, file=sys.stderr, flush=True)\np = subprocess.Popen(['/bin/sh', '-c', sys.argv[2]], start_new_session=True)\n"
    "try:\n    rc = p.wait(None if limit is None else max(1, limit - (time.time() - t)))\n    print('heavy-lock-waited %.1f' % got, file=sys.stderr, flush=True)\n    sys.exit(rc)\n"
    "except subprocess.TimeoutExpired:\n"
    "    try:\n        os.killpg(p.pid, signal.SIGKILL)\n    except ProcessLookupError:\n        pass\n"
    "    p.wait()\n    print(f'the run holding the heavy lock passed {limit:g} s and was killed', file=sys.stderr)\n    sys.exit(76)")
LOCK_GRACE_S = 30  # the ssh outlives the wrapper's limit by this much, so the wrapper's own exit code reaches the caller
LOCK_BUSY = 75  # #7274: the wrapper with a wait limit gave up on the heavy lock (EX_TEMPFAIL); the script never ran
LOCK_HELD_TOO_LONG = 76  # the script held the lock past the wrapper's limit: its process group was killed and the lock freed


def _remote_heavy(py: str, lock: str, script: str, wait_s: float | None = None, limit_s: float | None = None, host: str = "") -> str:
    """`script` on the remote under that machine's own one-heavy-job lock (a flock file in its gate dir, held while the script runs;
    macOS has no flock(1), so the remote python takes it). Owner order 2026-11-02: one heavy job at a time per machine. With `wait_s`,
    a lock still held after that long exits LOCK_BUSY and the script does not run. With `limit_s` (counted from the wrapper's start,
    waiting included) the script runs in its own session and a run still going at the limit has its whole process group killed, the
    lock freed, and exits LOCK_HELD_TOO_LONG; without `wait_s` the wait ends at `limit_s` too."""
    wait = wait_s if wait_s is not None else limit_s
    return shlex.join([py, "-c", _LOCK_CODE, lock, script, "" if wait is None else f"{wait:g}", "" if limit_s is None else f"{limit_s:g}", host])


SECURITY_PATH = ("/opt/homebrew/bin", "~/.local/bin")  # semgrep and gitleaks (brew), bandit (a uv tool); overridden by `[check.security].path`
GATE = "<gate>"  # stands for the runner's absolute gate dir in an argv built before the ssh that learns it


def _gate_python(cfg: Config, gate: str) -> str:
    """The one default for the interpreter on a runner: [check].remote_python, else the gate venv (<gate dir>/venv/bin/python)."""
    return cfg.remote_python or f"{gate}/venv/bin/python"


def _remote_run(name, argv, root, timeout_s, cfg: Config, extra: dict | None, cwd, remote: str = "", workers: int | None = None,
                slot: int | None = None) -> dict | None:
    """The same pytest command on [check].remote over the shipped tree: local paths become the copy's, the interpreter the
    remote's, the env the rung's own keys (a fresh base dir there). None when the remote cannot be reached: one alert row,
    and the caller runs it here (progress never waits on that machine). ponytail: the remote runs the tests unjailed as the
    ssh user; that machine holds nothing but its gate dir. [check].lock_venv: the interpreter is the commit's lock venv (lock_venv.py)."""
    host = (remote := remote or cfg.remote).partition(":")[0]
    try:
        rdir = _ship(root, cfg, remote)
        py = lock_venv.python_journaled(_ssh, host, _gate_python(cfg, gate := rdir.rsplit('/', 1)[0]), gate, cfg.lock_venv and f"{rdir}/{cfg.lock_venv}", name)  # #7766, #9315
    except OSError as e:
        return _remote_down(cfg, str(e), remote)
    sub = lambda x: str(x).replace(str(root), rdir)  # noqa: E731
    cmd = [py if a == _py(cfg) else sub(a) for a in argv]
    env = {k: sub(v) for k, v in _env(root, cfg, extra).items() if k not in ("HOME", "PATH", "TERM", cfg.base_path_env)}
    env[WORKERS_ENV] = (str(workers) if workers is not None  # a declared machine's test_workers per slot (#6887)
                        else f"runner-{cfg.pytest_runner_spare}" if cfg.pytest_runner_spare >= 0 else "0")  # cores minus spare, read there
    kv = " ".join(shlex.quote(f"{k}={v}") for k, v in env.items())
    bp = f'{cfg.base_path_env}="$B" ' if cfg.base_path_env else ""
    # ponytail: the runner's own TMPDIR is NOT passed through env -i: the M4's Dev Disk name holds spaces, and builder tests
    # build shell lines from unquoted tmp paths (38 red under a spaced TMPDIR, 2026-11-16; #6589 item 14). Quote them first.
    script = (f'cd {shlex.quote(sub(cwd or root))} && B=$(mktemp -d) && env -i HOME="$HOME" PATH=/usr/bin:/bin {kv} {bp}'
              f'{shlex.join(cmd)}; rc=$?; rm -rf "$B"; exit $rc')
    lock = f"check-slot-{slot}.lock" if slot is not None else "heavy.lock"  # declared machines: the heavy lock is per check slot (#6887)
    script = _remote_heavy(py, f"{rdir.rsplit('/', 1)[0]}/{lock}", script, limit_s=timeout_s)  # the lock is never held past the rung's limit
    r = run_command(name, ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", host, script], root, timeout_s + LOCK_GRACE_S, None, as_jail=False)
    if r["exit_code"] == 255:  # ssh's own failure, never pytest's
        return _remote_down(cfg, r["stderr_tail"][-200:], remote)
    if r["exit_code"] == 127 and py in (r["stderr_tail"] or ""):  # the gate has no interpreter: nothing ran, so nothing was judged (#8288)
        journal.append("check", state="gate-no-interpreter", rung=name, runner=remote, detail=f"{py} is missing on {host}: the gate was never provisioned")
        _DOWN.append(runner_wait.note(remote, f"{remote}: no interpreter at {py}"))
        _DEAD[remote] = time.time()  # tried elsewhere now; the probe's python_ok keeps it out until the interpreter is there
        return None
    if r["exit_code"] in (LOCK_BUSY, LOCK_HELD_TOO_LONG):  # nothing was judged: infra, never red
        why = (f"waited {timeout_s:g} s for the heavy lock on {host} and gave up" if r["exit_code"] == LOCK_BUSY
               else f"the run holding the heavy lock passed {timeout_s:g} s and was killed")
        journal.append("check", state="heavy-lock-limit", rung=name, runner=host, detail=why)
        _remote_back(remote)
        return {"name": name, "argv": list(argv), "exit_code": None, "ok": False, "timed_out": False, "seconds": r.get("seconds", 0), "not_run": True,
                "infra": True, "stdout_tail": f"NOT RUN: {why}", "stderr_tail": r["stderr_tail"], "remote": host, "runner": remote}
    _remote_back(remote)
    return {**r, "remote": host, "runner": remote, **_PREP.pop((str(root), remote), {})}  # prep on the first rung that used the tree; the gate dir too: imac:~/fichero-gate and ~/fichero-gate2 read apart


def _outages() -> Path:
    return journal.STATE / "runners-down.json"


def _remote_back(remote: str) -> None:
    """A runner that answered again ends its outage: the outage's alert is answered `runner back` and the next outage alerts anew."""
    with journal.Lock("runners"):
        down = json.loads(_outages().read_text()) if _outages().is_file() else {}
        if remote not in down:
            return
        aid = down.pop(remote).get("alert", "")
        _outages().write_text(json.dumps(down))
    journal.auto_answer(aid, "runner-back", "runner-back", f"{remote} answered again")


def _remote_down(cfg: Config, why: str, remote: str = "") -> None:
    from . import queue
    remote = remote or cfg.remote
    _DOWN.append(runner_wait.note(remote, why))  # #8552: the reason outlives this ladder's list
    _DEAD[remote] = time.time()
    left = [r for r in _runners(cfg) if not _dead(r)]
    if remote in _ALERTED:
        return None
    _ALERTED.add(remote)
    # one alert per OUTAGE, not per ladder (speed batch 4, manager 2026-11-03: 40 alerts in a day while the iMac was off); the
    # outage is kept in the state dir across ladders and ends when the runner answers (_remote_back)
    with journal.Lock("runners"):
        down = json.loads(_outages().read_text()) if _outages().is_file() else {}
        if remote in down:
            return None
        aid = queue.alert("check", "remote", f"the check runner {remote} is unreachable; " + (f"trying {left[0]}" if left else "the tests ran here")
                          + f"; one alert for this outage, answered when it is back: {why}", remote, [])
        down[remote] = {"since": time.strftime("%Y-%m-%dT%H:%M:%S"), "alert": aid}
        _outages().parent.mkdir(parents=True, exist_ok=True)
        _outages().write_text(json.dumps(down))
    return None


@machines_.dispatched
def _run(name, argv, root, timeout_s, cfg: Config, extra: dict | None = None, cwd=None, remote: bool = False, log=None) -> dict:
    """run_command with a fresh scratch env, its HOME and base dirs removed afterwards (no litter per rung). `remote`: an
    engine pytest run, sent to the first reachable of [check].remote when one is set; a red whose tail names no test and no source
    error (`runner_trouble`) is retried ONCE on another runner before it counts (manager 2026-11-03: the iMac was off and the tests
    went red on the jail user's own home; #8354: a red naming failing tests stands, even from a fallback runner); no lane is told."""
    if not remote:
        return _local(name, argv, root, timeout_s, cfg, extra, cwd, log)
    if cfg.machines:
        return _run_placed(name, argv, root, timeout_s, cfg, extra, cwd, log)
    # local.flow.one-router: a head rung asks the router first; base runs take the runners after the head run's (_runners_for_base)
    pick = "" if BASE_RUN[0] else machines_.reserve(lambda busy: route(argv, cfg, name, busy=busy, heavy_=True, otherwise="slot order"), _owned(cfg))  # #8288: atomic with the pick
    if not BASE_RUN[0] and (head := HEAD_PICK.get(_KEY[0])) is not None and not head[0].is_set():
        head[1] = pick  # red-on-base's base runs put this runner last (_runners_for_base)
        head[0].set()
    order = lambda fit=machines_.eligible(cfg, _runners(cfg), _runner_rows()): tuple(x for x in (_runners_for_base(cfg) if BASE_RUN[0] else (*((pick,) if pick else ()), *(x for x in _runners_for_slot(cfg) if x != pick))) if x in fit)  # noqa: E731  # #8091: rows read once; never a runner the router refused
    rows_ = runner_rows(); runners, res, used, tried, fit, refused = order(), None, "", set(), ("", ""), {x: w for x in _runners(cfg) if (w := refusal(cfg, x, rows_, time.time(), need_row=False))}  # noqa: E702  # refused: before any dispatch, over every candidate (#8288)  # rows read once per dispatch, never once per candidate runner
    while (rem := next((x for x in order() if x not in tried and not refusal(cfg, x, rows_, time.time(), need_row=False)), None) or (runner_wait.revived([x for x in runners if x not in tried and _dead(x)], lambda x: _ssh(x.partition(":")[0], "true", 15, probe=True).returncode == 0, _DEAD, getattr(TRAIN_LIMIT, "at", None)) if getattr(TRAIN_LIMIT, "no_local", False) else None)) is not None:  # #8552: every runner dead in a train: probed again, waited for
        tried.add(rem)  # moves its slot to the next free gate dir
        if (res := _remote_run(name, argv, root, timeout_s, cfg, extra, cwd, rem)) is not None:
            used = rem
            break
    if res is None and getattr(TRAIN_LIMIT, "no_local", False) and (tried or BASE_RUN[0] or all(_dead(x) for x in runners or [""]) or not (fit := machines_.wait_fit(cfg, _runners(cfg)))[0] or (res := _remote_run(name, argv, root, timeout_s, cfg, extra, cwd, (used := fit[0]))) is None):  # [train].infra_is_not_red: no runner answered, and this Mac never takes the run; #8487: a head run none was tried for (every one refused, not dead: #8552 probed those) waits for a fit one first
        return {"name": name, "argv": list(argv), "exit_code": None, "ok": False, "timed_out": False, "seconds": 0, "not_run": True, "infra": True,
                "stdout_tail": "NOT RUN: no check runner answered: " + (fit[1] or runner_wait.why(_runners(cfg), _DOWN, lambda x: refusal(cfg, x, rows_, time.time(), need_row=False))), "stderr_tail": "", "runner": ",".join(tried) or used, "placement": {"proposed": pick, "tried": sorted(tried), "refused": refused}}  # #8288
    res = {**(res or _local(name, argv, root, timeout_s, cfg, extra, cwd)), "placement": {"proposed": pick, "tried": sorted(tried), "refused": refused}}  # pytest_row journals it (#8288)
    # its red names no test and no source error (#6589: runner trouble; #8354: not merely a fallback runner); a base run's red is the
    # expected result (the new test must fail on the old code) and is never re-run elsewhere (#6872)
    if runners and not BASE_RUN[0] and not res.get("ok") and runner_trouble(res) and _KEY[0] not in RED_STOOD:
        for rem in runners:
            if rem == used:
                continue
            if _dead(rem) and _ssh(rem.partition(":")[0], "true", 15, probe=True).returncode == 0:
                _DEAD.pop(rem, None)  # it is back
            if not refusal(cfg, rem, rows_, time.time(), need_row=False) and (again := _remote_run(name, argv, root, timeout_s, cfg, extra, cwd, rem)) is not None:
                journal.append("runner-retry", rung=name, first=used or "here", retried=rem, ok=bool(again.get("ok")))
                if not again.get("ok"):  # red on a second gate dir too: the runner was not the cause; this ladder retries no more
                    RED_STOOD.add(_KEY[0])  # 2026-11-27 18:34-18:38: six retries in four minutes, every one red again
                return {**again, "placement": res["placement"]} if again.get("ok") else res
    return res


def _runner_history(now: float, window_s: float = machines_.SWAP_WINDOW_S) -> list:
    """The journal's `runner` rows of the last `window_s` seconds, each with its `at` (the swap trend machines.place reads)."""
    out = []
    for r in reversed(journal.read_cached(markers=(b'"event": "runner"',))):  # newest first: stop at the first row out of the window
        if r.get("event") == "runner" and r.get("runner"):
            at = time.mktime(time.strptime(r["ts"], "%Y-%m-%dT%H:%M:%S"))
            if now - at > window_s:
                break
            out.append({**r, "at": at})
    out.reverse()
    return out


def _land_load(cfg: Config) -> float | None:
    """This (the land) Mac's 15-minute load per declared core. ponytail: the spec reads 10 min; getloadavg gives 1, 5 and 15."""
    land = next((m for m in cfg.machines if m.role == "land"), None)
    return os.getloadavg()[2] / max(1, land.cores) if land else None


def _run_placed(name, argv, root, timeout_s, cfg: Config, extra: dict | None, cwd, log=None) -> dict:
    """An engine pytest rung with declared machines (#6887): machines.place picks the machine, one `route` row says where and why,
    the rung holds one check slot there and runs on that slot's gate dir with the machine's test_workers. No machine admitted: NOT
    RUN with the reasons, never a red and never this Mac. A runner that does not answer is left out and the rung placed again."""
    exclude: tuple = ()
    while True:
        now = time.time()
        m, why = machines_.place(cfg.machines, runner_rows(), "check", now, history=_runner_history(now), exclude=exclude,
                                 land_load=_land_load(cfg))
        journal.append("route", kind=name, cmd=shlex.join(map(str, argv))[:300], heavy=True, gui=False,
                       where=m.name if m else "not run", runner=m.name if m else "not run", why=why[:300])
        if m is None:
            return {**not_configured(name, why), "name": name}
        with machines_.take(m, "check", what=f"{_KEY[0]} {name}") as i:
            if m.role == "land":
                return _local(name, argv, root, timeout_s, replace(cfg, pytest_workers=m.test_workers), extra, cwd, log)
            gates = [r for r in _runners(cfg) if r.partition(":")[0] == m.ssh]
            if not gates:
                return {**not_configured(name, f"no [check].remote gate dir on {m.ssh}"), "name": name}
            res = _remote_run(name, argv, root, timeout_s, cfg, extra, cwd, remote=gates[i % len(gates)], workers=m.test_workers,
                              slot=i)
        if res is not None:
            return res
        exclude = (*exclude, m.name)


NAMES_A_TEST = re.compile(r"::test_|\bFAILED\b")
NAMES_A_SOURCE_ERROR = re.compile(r"(?s)(?:[\w./-]+\.\w+:\d+|File \"[^\"]+\", line \d+).*\w*Error\b|\w*Error\b.*(?:[\w./-]+\.\w+:\d+|File \"[^\"]+\", line \d+)")


def runner_trouble(res: dict) -> bool:
    """A red whose tail names no test (`::test_`, `FAILED`) and no source error (an Error with a file:line): the runner's, not the code's."""
    tail = f"{res.get('stdout_tail') or ''}\n{res.get('stderr_tail') or ''}"
    return not NAMES_A_TEST.search(tail) and not NAMES_A_SOURCE_ERROR.search(tail) and not SOURCE_ERROR.search(tail)


def _local(name, argv, root, timeout_s, cfg: Config, extra: dict | None, cwd, log=None) -> dict:
    prep, env = _materialize(root), _env(root, cfg, extra)  # a rung's row says where its tree was made and what that cost (prep_s, prep_where)
    try:
        return {**pytest_slots.held_local(_JAIL, name, lambda: run_command(name, argv, cwd or root, timeout_s, env, log=log)), **({"prep_s": prep, "prep_where": "pro"} if prep else {})}
    finally:
        for d in (env["HOME"], env.get(cfg.base_path_env or "")):
            if d:
                _remove_scratch(d)


def _remove_scratch(d: str) -> None:
    """A scratch dir the jailed user wrote into is removed AS that user (the owner cannot delete its files: nine
    check-base dirs were left behind on 2026-11-01); unjailed, a plain rmtree."""
    if _JAIL is not None:
        run_command("cleanup", ["rm", "-rf", d], "/", 60)
    shutil.rmtree(d, ignore_errors=True)


def ready(root, cfg: Config, timeout_s: float = 600) -> dict:
    if not cfg.ready:
        return not_configured("ready", "[check].ready is empty: no ready check is declared")
    argv = [str(Path(root) / cfg.ready[0]) if "/" in cfg.ready[0] and not cfg.ready[0].startswith("/") else cfg.ready[0],
            *cfg.ready[1:]]
    return _run("ready", argv, root, timeout_s, cfg, extra={"FICHERO_LADDER_RUNGS": "1"})  # #8560: spec-touched and diff-bound are its own rungs


def _top_package(root, f: str) -> bool:
    """True when `f` sits under a top-level folder of the tree that is itself an importable package (pipeline/)."""
    try:
        top = (Path(f).resolve().relative_to(Path(root).resolve()) if Path(f).is_absolute() else Path(f)).parts[0]
    except (ValueError, IndexError):
        return False
    return _has(root, f"{top}/__init__.py")


WORKERS_ENV = "FICHERO_CHECK_PYTEST_WORKERS"  # "N": at most N here; "runner-K": the machine's cores minus K; read and removed by the run
XDIST_CODE = (  # runner-cores (owner 2026-12-03: the runners sat at 10% while work waited): pytest-xdist where it is installed
    f"w = os.environ.pop({WORKERS_ENV!r}, '') or '0'; m = os.cpu_count() or 1\n"
    "n = m - int(w[7:]) if w.startswith('runner-') else min(int(w), m)\n"
    "import importlib.util\n"
    "if n > 1 and not globals().get('SMALL') and importlib.util.find_spec('xdist'): a[:0] = (['-p', 'xdist.plugin'] if os.environ.get('PYTEST_DISABLE_PLUGIN_AUTOLOAD') else []) + ['-n', str(n), '--dist', 'loadfile']\n")
XDIST_MIN_FILES = 4  # #8262 xdist-small: a run naming fewer test files than this is one process (each xdist child is a full interpreter plus fixtures; a few files run no faster)
# ponytail: `-p xdist.plugin` only with autoload off (a rung's env): with it on, xdist's entry point registers it a second time and pytest refuses


def pytest_argv(root, files: list[str], cfg: Config, package: str = "", per_file: bool = False, report_passed: bool = False, all_reds: bool = False) -> list[str]:
    """The engine-shaped command (cwd = the tree root, the pinned `-c`), or with `package` a whole-tests run: its own
    pytest from that package dir, `-c <package>/pyproject.toml` only when it exists, the package dir FIRST on the path
    (so `from tests import x` finds its own `tests`), and only the plugins installed for it. `per_file` (red-on-base's one
    base run, #6873): no `-x`, collection errors do not stop the run, and the last stdout line is `FILE-RESULTS {json}`
    naming each given file "failed" (a failed test or collection error) or "passed"; a file that ran nothing is left out. A whole-tests run (`package`) has no `-x`, so every failing case is reported;
    only `per_file` adds `--continue-on-collection-errors` and `FILE-RESULTS`. `all_reds` (verify-all) drops `-x` of the engine-shaped run too. `report_passed` adds `-rp`: a `PASSED id` line per passing case."""
    pkg = Path(root) / package if package else None
    conf = (pkg / "pyproject.toml" if _has(root, f"{package}/pyproject.toml") else None) if pkg else (Path(root) / cfg.pytest_config if cfg.pytest_config else None)
    cfgfile = ["-c", str(conf)] if conf else []
    plugins = [x for p in cfg.pytest_plugins for x in ("-p", p)]
    paths = [str(Path(root) / p) for p in cfg.python_path]
    if not pkg and any(_top_package(root, f) for f in files):  # a test of a top-level package (pipeline/tests) imports it from the tree root
        paths.append(str(root))
    if pkg:
        paths.insert(0, str(pkg))
        plugins = [x for p in cfg.pytest_plugins if importlib.util.find_spec(p.partition(".")[0]) and importlib.util.find_spec(p) for x in ("-p", p)]  # a dotted name raises when its package is missing
    args = ["-q", "-p", "no:cacheprovider", *(["--continue-on-collection-errors"] if per_file else [] if package or all_reds else ["-x"]), *(["-rp"] if report_passed else []), *cfgfile, *plugins,
            *(f"--deselect={c}" for c in DESELECT[0]), *files]
    # review 5 N5 + review 6 R1: `python -I` (no PYTHONPATH, no cwd); the tree's folders go in RIGHT AFTER the site-packages
    # directory: after it, so a planted src/pluggy.py shadows no installed package, and before what its .pth files add,
    # so an editable install never replaces the commit under test. (`_isolated` for guards inserts before site-packages.)
    # THE LIMIT: tests run the worker's own code, so a green is never proof against a hostile worker (a test file can
    # always exit 0). The reviewer is the wall; land_tool.risky_paths makes it name the files that forge a green cheaply.
    # a throwaway pycache prefix per rung (`-I` ignores PYTHON* env vars): pytest's assertion-rewrite cache keys on mtime
    # seconds + size, so a same-size edit in the same second would otherwise run the PREVIOUS rung's bytecode of a test
    # (the already-built red-on-base test flaked 1 in 3 on 2026-11-01)
    # #6589: resolved where it runs: a gate dir that is a link (the M4's, the iMac's ~/fichero-gate) gives pytest a real
    # cwd, and a `-c` or a folder named through the link roots the test ids outside their folders, so one folder's
    # autouse conftest fixture ran under every test of the run.
    conf_at = args.index("-c") + 1 if "-c" in args else -1
    code = ("import os, sys, shutil, tempfile; R = os.path.realpath; i = next((n for n, p in enumerate(sys.path) if p.endswith('site-packages')), len(sys.path) - 1) + 1; "
            f"sys.path[i:i] = [R(p) for p in {paths!r}]\n"
            # a killed or timed-out run never reaches the rmtree below: its prefix stays, so a run first drops those over 2 h old
            # (2026-12-01: 149 left on the M4 filled its internal disk; 230 on the M1 Air held 24 GB)
            "import glob, time; [shutil.rmtree(d, ignore_errors=True) for d in glob.glob(os.path.join(tempfile.gettempdir(), 'check-pyc-*')) if time.time() - os.path.getmtime(d) > 7200]\n"
            "sys.pycache_prefix = tempfile.mkdtemp(prefix='check-pyc-')\n"
            f"a = {args!r}; c = {conf_at!r}; SMALL = {bool(files) and not pkg and len(files) < XDIST_MIN_FILES!r}\n"
            "if c > 0: a[c] = R(a[c])\n"
            + XDIST_CODE
            + (f"F = {{R(f): f for f in {list(files)!r}}}; O = {{}}\n"
               "class P:\n"
               " def pytest_configure(self, config): self.c = config\n"
               " def pytest_collectreport(self, report): report.failed and self.m(report)\n"
               " def pytest_runtest_logreport(self, report): self.m(report)\n"
               " def m(self, r):\n"
               "  f = F.get(R(os.path.join(str(self.c.rootpath), r.nodeid.split('::')[0])))\n"
               "  if f and O.get(f) != 'failed': O[f] = 'failed' if r.failed else 'passed'\n"
               f"import pytest, json; rc = pytest.main(a, plugins=[P()]); print({FILE_RESULT_PREFIX!r} + json.dumps(O)); "
               if per_file else "import pytest; rc = pytest.main(a); ")
            + "shutil.rmtree(sys.pycache_prefix, ignore_errors=True); sys.exit(rc)")
    return [_py(cfg), "-I", "-c", code]


def pytest_rung(root, files: list[str], cfg: Config = Config(), timeout_s: float = 1800, all_reds: bool = False) -> dict:  # noqa: B008
    """Named test files only (the env gives a fresh base path, so a run never opens real data)."""
    if not files:
        return run_command("pytest", [sys.executable, "-c", "import sys; sys.exit('no test files named')"], root, 5)
    # safe path comes from `python -I` in pytest_argv (it implies -P): the cwd is not on sys.path, so a worker's pytest.py shadows
    # nothing. NOT a PYTHONSAFEPATH env var: `-I` ignores it for pytest, and every child a test starts inherited it, so a guard
    # script a test runs lost its own dir from sys.path (2026-11-05: test_guardrails_scan_floor red in every safe-path rung)
    return _run("pytest", pytest_argv(root, files, cfg, per_file=BASE_RUN[0], all_reds=all_reds), root, timeout_s, cfg, None, remote=True)


def whole_tests_rung(root, tests_dir: str, cfg: Config = Config(), timeout_s: float = 1800, files: tuple = ()) -> dict:  # noqa: B008
    """One [check.whole_tests] dir run whole as ITS OWN pytest, the way its suite runs everywhere else: cwd = its package
    dir (the tests dir's parent), so a sibling `tests` package in another project never shadows its `from tests import x`.
    `files` (package-relative, as a failing id names them): only those files, each case's PASSED line reported."""
    package = str(Path(tests_dir).parent)
    cwd = Path(root) / package
    argv = pytest_argv(root, [str(cwd / f) for f in files] if files else [str(Path(root) / tests_dir)], cfg, package=package, report_passed=bool(files))
    return _run("pytest", argv, root, timeout_s, cfg, None, cwd=cwd, remote=True)  # safe path from -I, as pytest_rung


LOAD_FLAKE = re.compile(r"TransactionException: .*Cannot CHECKPOINT|OSError|_path_stat|Too many open files")


def _load_flake(r: dict) -> bool:
    """A red pytest run whose only trouble is ERROR lines (no FAILED test) of a load kind: a teardown/import OSError or a DuckDB
    CHECKPOINT TransactionException (manager 2026-11-02: two of these on one lane under load ~35, neither a test failing)."""
    out = (r.get("stdout_tail") or "") + (r.get("stderr_tail") or "")
    return (not r["ok"] and not r.get("timed_out") and not re.search(r"^FAILED ", out, re.M) and bool(re.search(r"^ERROR ", out, re.M))
            and bool(LOAD_FLAKE.search(out)))


def _retry_flake(run_it, r: dict, what: str) -> dict:
    """Once, alone: the same run again; the retry is a journal row either way, and the second result stands."""
    if not _load_flake(r):
        return r
    journal.append("check", state="retry", rung=what, detail="a load flake (only ERROR lines of a teardown/import OSError or a CHECKPOINT TransactionException): re-run once alone")
    return {**run_it(), "retried": True}


def _heavy(what: str, local_only: bool = False):
    """The machine's one-heavy-job lock around a rung; local_only: a Config with [check].remote runs it on the iMac, whose own lock it takes."""
    def deco(fn):
        @functools.wraps(fn)
        def wrapped(*a, **k):
            cfg = next((x for x in (*a, *k.values()) if isinstance(x, Config)), None)
            if local_only and cfg is not None and _runners(cfg):
                return fn(*a, **k)
            with journal.heavy(f"{what} for {_KEY[0]}" if _KEY[0] else what):  # #7816: a waiting rung names its own ladder (the key is per thread)
                return fn(*a, **k)
        return wrapped
    return deco


def _by_package(files: list[str]) -> list[list[str]]:
    """One pytest per top-level package: two `tests` dirs in one run shadow each other."""
    groups: dict[str, list[str]] = {}
    for f in files:
        groups.setdefault(Path(f).parts[0] if len(Path(f).parts) > 1 else "", []).append(f)
    return list(groups.values())


def case_homes(root, dirs, f: str) -> list[tuple[str, str]]:
    """Where a failing file lies: (whole-tests dir, the file relative to its package) for every dir whose package holds `f`
    (`tests/test_x.py`); failing that, the ONE dir that holds `f` named relative to the dir itself (`test_x.py`, as a suite run
    from its package names it, #7729). A bare name under two dirs has no home: never guessed."""
    homes = [(d, f) for d in dirs if (Path(root) / Path(d).parent / f).is_file()]
    bare = [(d, f"{Path(d).name}/{f}") for d in dirs if (Path(root) / d / f).is_file()]
    return homes or (bare if len(bare) == 1 else [])


PLACE_SKIP = {".git", "node_modules", ".build", "DerivedData", ".venv", "__pycache__"}


def place_in_tree(root, f: str) -> str:
    """local.reds.case-ids-are-placed (#7762): the ONE file of the tree whose root-relative path ends with `f` (a case id that lost its
    dir, `test_security_rung.py` for a builder test), found in any dir; '' when none or more than one."""
    root, name, hits = Path(root), Path(f).name, []
    for d, subdirs, names in os.walk(root):
        subdirs[:] = [x for x in subdirs if x not in PLACE_SKIP]
        if name in names:
            rel = (Path(d) / name).relative_to(root).as_posix()
            if rel == f or rel.endswith("/" + f):
                hits.append(rel)
                if len(hits) > 1:
                    return ""
    return hits[0] if hits else ""


def rerun_files(tree, dirs: tuple, ids: list[str], cfg: Config, timeout_s: float, place_anywhere: bool = False) -> dict:
    """The step search's rerun: the whole file of each failing case id, run the way its suite runs (a whole-tests dir's package
    folder and config; an id that is a tree-root path runs engine-shaped). `unplaced` names the files no dir or root path holds.
    `place_anywhere` (local.reds.case-ids-are-placed): such a file is looked for in any dir of the tree (`placed`: {id file: its path
    from the root}, run engine-shaped), and one in no dir at all runs the whole dirs (`whole_for`); nothing is left unplaced."""
    root, runs, unplaced, by_dir, placed = Path(tree), [], [], {}, {}
    homing = tuple(dict.fromkeys([*dirs, *(d for v in cfg.whole_tests.values() for d in ([v] if isinstance(v, str) else v) if not d.endswith(".py"))]))
    for f in dict.fromkeys(i.split("::")[0] for i in ids):  # a test of any whole-tests dir is placed, not only of the diff's own dirs
        if homes := case_homes(root, homing, f):
            by_dir.setdefault(homes[0][0], []).append(homes[0][1])
        elif (root / f).is_file():
            by_dir.setdefault("", []).append(f)
        elif place_anywhere and (p := place_in_tree(root, f)):
            placed[f] = p
            by_dir.setdefault("", []).append(p)
        else:
            unplaced.append(f)
    whole_for = []
    if place_anywhere and unplaced:
        whole_for, unplaced = unplaced, []
        for d in dirs:
            if not d.endswith(".py") and d not in by_dir:
                by_dir[d] = []
    for d, fs in by_dir.items():
        runs.append(pytest_rung(tree, fs, cfg, timeout_s) if not d else whole_tests_rung(tree, d, cfg, timeout_s, tuple(fs)))
    return {"ok": bool(runs) and not unplaced and all(r["ok"] for r in runs), "timed_out": any(r.get("timed_out") for r in runs),
            "unplaced": unplaced, "runs": runs, **({"placed": placed} if placed else {}), **({"whole_for": whole_for} if whole_for else {})}


FILE_RESULT_LINE = re.compile(r"^FILE-RESULTS (\{.*\})\s*$", re.M)


def _base_runs(base, files: list[str], cfg: Config, timeout_s: float) -> dict[str, tuple[bool, dict]]:
    """red-on-base's base runs (#6873): ONE pytest per top-level package for all the files. Each file gets (passed on base, the
    run's row): "passed" in the run's FILE-RESULTS line. A shared run with no line (a timeout, a crash, a runner fault) proves
    nothing about any one file: each of its files runs alone, the path before #6873, and a lone run with no line takes its
    own exit."""
    out = {}
    for fs in _by_package(files):
        BASE_RUN[0] = True
        try:
            r = pytest_rung(base, fs, cfg, timeout_s)
        finally:
            BASE_RUN[0] = False
        found = FILE_RESULT_LINE.findall(r.get("stdout_tail") or "")
        if not found and len(fs) > 1:
            for f in fs:
                out.update(_base_runs(base, [f], cfg, timeout_s))
            continue
        report = json.loads(found[-1]) if found else None
        out.update({f: ((report.get(f) == "passed") if report is not None else bool(r.get("ok")), r) for f in fs})
    return out


@_heavy("the full engine suite", local_only=True)
def green_runs(tree, files: list[str], whole: tuple, cfg: Config, timeout_s: float, all_reds: bool = False, only: dict | None = None, keep_ran: bool = False) -> dict:
    """The green run: the engine-shaped pytest over the changed test files, then each whole-tests dir as its own pytest.
    One row: the first red (or the last green) as the row's own fields, `runs` = every command and its tail. A red package or dir stops the
    ones after it (a ladder's speed) unless `all_reds` (verify-all, #7410): every package and dir runs to the end, without `-x`, and `runs` lists every red. `keep_ran` (the base run, #9191): only in a parallel fan-out, keep every result it produced; one at a time the first red still stops."""
    runs = []
    # a whole_tests FILE (a tree-scanning guardrail test, 2026-11-08) runs engine-shaped beside the changed tests; a dir runs whole
    files = list(dict.fromkeys([*files, *(d for d in whole if d.endswith(".py"))]))
    whole = tuple(d for d in whole if not d.endswith(".py"))
    expected = len(_by_package(files)) + len(whole)
    jobs = [lambda fs=fs: pytest_rung(tree, fs, cfg, timeout_s, all_reds) for fs in _by_package(files)]
    for d in whole:
        sel = tuple((only or {}).get(d, ()))  # tests-by-reach: only these package-relative files of the dir
        extra = (sel,) if sel else ()  # key off / no selection: the call keeps its four-argument shape
        jobs.append(lambda d=d, extra=extra: whole_tests_rung(tree, d, cfg, timeout_s, *extra))
    n = len(_free_runners(cfg))
    if n >= 2 and len(jobs) >= 2:  # #8279: two or more free runners: the packages and dirs run at once, one per runner
        with ThreadPoolExecutor(max_workers=min(n, len(jobs))) as pool:
            firsts = [f.result() for f in [pool.submit(_in_thread, _MINE_ROOTS(), _KEY[0], j, slot=SLOT[0] + i) for i, j in enumerate(jobs)]]
        for j, r in zip(jobs, firsts):  # the serial ladder's shape: a red stops the ones after it from the row (the work already ran)
            # a load flake is retried alone, once the pool has finished, and, unless `keep_ran`, none past the first red
            runs.append(r := _retry_flake(j, r, "green-run"))
            if not r["ok"] and not all_reds and not keep_ran:
                break
    else:
        for j in jobs:
            if runs and not runs[-1]["ok"] and not all_reds:
                break
            runs.append(_retry_flake(j, j(), "green-run"))
    if not runs:  # 2026-11-30 train-20261130-094603: a bisect half with no test files and no whole dirs crashed on runs[-1]
        return {"argv": [], "exit_code": 0, "ok": True, "seconds": 0.0, "stdout_tail": "nothing to run", "stderr_tail": "", "runs": [], "complete": True}
    row = next((r for r in runs if not r["ok"]), runs[-1])
    if not row["ok"] and (m := re.search(r"ERROR collecting (\S+).*?\n(?:.*\n)*?(E\s+\w+Error[^\n]*)", row.get("stdout_tail") or "")):
        # a collection error is not a red test (manager 2026-11-02): say which file could not be collected and why
        row = {**row, "stderr_tail": f"could not collect {m.group(1)}: {m.group(2).lstrip('E ').strip()}\n" + (row.get("stderr_tail") or "")}
    # complete: every selected package ran; a red package stops the ones after it, so its summary line is not a finished run
    return {**row, "complete": len(runs) == expected,
            "runs": [{k: r[k] for k in ("argv", "exit_code", "ok", "seconds", "stdout_tail", "stderr_tail")} for r in runs]}


def _isolated(script: Path, root: Path, cfg: Config) -> list[str]:
    """`python -I` so a planted sitecustomize/.pth is never imported; the tree's paths go in after site."""
    paths = [str(script.parent), *[str(root / p) for p in cfg.python_path]]
    code = ("import sys, runpy; i = next((n for n, p in enumerate(sys.path) if 'site-packages' in p), len(sys.path)); "
            f"sys.path[i:i] = {paths!r}; runpy.run_path({str(script)!r}, run_name='__main__')")
    return [_py(cfg), "-I", "-c", code]


def guards(root, cfg: Config, changed: list[str] | None = None, force: tuple = ()) -> dict:
    """The guards rung: the guards that run HERE under their OWN lock (speed batch 3, manager 2026-11-03: never behind the machine's
    heavy lock, where it waited 65 min for a dev build). The ones sent to a runner go outside it (2026-11-26: the lock held across the
    remote batch made every lane's guards wait on one another, 2 h of waits a day with three runners free). `changed`: the batch's
    paths, for `[check].guards_by_diff`; None (verify, the nightly) = every guard."""
    return _guards(root, cfg, changed, force)


STALE_ENTRY = re.compile(r"no longer occur", re.I)  # a shrink-only allowlist's red: an entry the tree no longer has


def guards_on_current_base(root, since: str, head: str, pinned, cfg: Config, tree, force: tuple = (), **scratch) -> dict:
    """local.check.stale-base-guards (#6589): the guards over `tree` (head on its own base). When every red is a shrink-only allowlist's
    "no longer occurs" and the lane's base is older than the pinned copy's (integration now), the guards run again over head merged with
    that tip: integration's allowlist names code the old base never had, so the merge is what lands and what is judged. Green there =
    green, with the reason said; a conflict or a red there keeps the first red."""
    changed = _lines(root, "diff", "--name-only", "--no-renames", f"{since}...{head}") if cfg.guards_by_diff else None
    by = (changed,) if changed is not None else ()
    r = guards(tree, cfg, *by, **({"force": force} if force else {}))
    if r["ok"]:  # #8091: the guards the diff selects (every guard without guards_by_diff) also run on head merged with the current base (what the train lands); `force` = the guards a train sent the step back for
        if (red := _forced_on_base(root, head, pinned, cfg, force, changed, **scratch)) is not None:
            return red
    reds = [x for x in r.get("results") or [] if not x.get("ok")]
    if r["ok"] or not reds or not all(STALE_ENTRY.search(f"{x.get('stdout_tail', '')}\n{x.get('stderr_tail', '')}") for x in reds):
        return r
    tip = (_lines(pinned, "rev-parse", "HEAD") or [""])[0]
    if not tip or tip.startswith(since):
        return r
    merged, tip = _merged_with_base(root, head, pinned)
    if not merged and _git(root, "merge-base", "--is-ancestor", tip, head)["ok"]:
        return r  # the lane already has integration's tip: a real red
    if not merged:
        return {**r, "reason": (r.get("reason") or "") + f" (head does not merge cleanly with {tip[:9]}: the stale-base re-run was not possible)"}
    mtree = _scratch_tree(root, merged, pinned, cfg, **scratch)
    try:
        again = guards(mtree, cfg, *by, **({"force": force} if force else {}))
    finally:
        drop_tree(root, mtree)
    if not again["ok"]:
        return r
    names = ", ".join(x.get("name", "?") for x in reds)
    journal.append("check", state="stale-base-guards", rung="guards", head=head, base=tip, detail=f"{names}: green on head merged with {tip[:9]}")
    return {**again, "reason": f"{names} reported allowlist entries that no longer occur on the lane's older base; on head merged with "
                               f"the current base {tip[:9]} every guard is green (the current base still needs those entries)", "stale_base": True}


def _merged_with_base(root, head: str, pinned) -> tuple[str, str]:
    """(a throwaway commit of head merged with the pinned copy's tip, that tip); the commit is "" on a conflict or when head has the tip."""
    tip = (_lines(pinned, "rev-parse", "HEAD") or [""])[0]
    if not tip or _git(root, "merge-base", "--is-ancestor", tip, head)["ok"]:
        return "", tip
    tree_id = (_lines(root, "merge-tree", "--write-tree", head, tip) or [""])[0]
    who = ("-c", "user.name=builder", "-c", "user.email=builder@localhost")
    return ((_lines(root, *who, "commit-tree", tree_id, "-p", head, "-p", tip, "-m", "check: head merged with the current base") or [""])[0] if tree_id else ""), tip


def _forced_on_base(root, head: str, pinned, cfg: Config, force: tuple, changed: list[str] | None = None, **scratch) -> dict | None:
    """The guards `force` names (every guard when empty), run over head merged with the current base, selected by `changed` as the first run is; the red result (a conflict or a missing tip is red), or None when green or head already holds the tip."""
    merged, tip = _merged_with_base(root, head, pinned)
    if not merged:  # no tip or a conflict is red (#8091); head already holding the tip is not
        return None if tip and _git(root, "merge-base", "--is-ancestor", tip, head)["ok"] else {"ok": False, "reason": f"head does not merge cleanly with the current base {tip[:9] or '(no tip)'}: the merged-base run could not run", "results": []}
    mtree = _scratch_tree(root, merged, pinned, cfg, **scratch)
    try:
        r = guards(mtree, replace(cfg, guard_skip=frozenset(cfg.guard_skip) | (frozenset(s.stem for s in Path(mtree).glob(cfg.guard_glob)) - set(force)), min_guards=0), changed, force) if force else guards(mtree, cfg, changed)
    finally:
        drop_tree(root, mtree)
    if r["ok"]:
        return None
    return {**r, "reason": f"{', '.join(x['name'] for x in r['results'] if not x.get('ok'))}: red on head merged with the current base {tip[:9]}" + (", the guard a merge train sent this step back for" if force else "")}


def untouched_guards(found: list[Path], root: Path, cfg: Config, changed: list[str], force: tuple = ()) -> set[Path]:
    """The guards with declared inputs (`[check.guard_inputs]`) that no changed path is under, and whose own script did not change:
    their verdict is base's, which the nightly's full gate judges. A guard with no declared inputs reads the whole tree: it runs."""
    def under(n: str, p: str) -> bool:
        p = p.rstrip("/")
        return n == p or n.startswith(p + "/")
    out = set()
    for s in found:
        ins = cfg.guard_inputs.get(s.stem)
        own = str(s.relative_to(root)) if s.is_relative_to(root) else str(s)
        if ins and s.stem not in force and own not in changed and not any(under(n, p) for n in changed for p in ins):
            out.add(s)
    return out


def _found_guards(root: Path, cfg: Config) -> list[Path]:
    """The guard scripts the glob finds, less the skip list (review-2 H10: skipped ones do not count toward min_guards)."""
    return [s for s in sorted(root.glob(cfg.guard_glob)) if s.stem not in cfg.guard_skip]


def _guards(root, cfg: Config, changed: list[str] | None = None, force: tuple = ()) -> dict:
    """Every guard script matching the project's glob and not in its skip list. Fewer than `min_guards` found =
    blind = not green."""
    root = Path(root)
    if not cfg.guard_glob:
        return {"ok": True, "reason": "skipped: not configured", "results": []}
    found = _found_guards(root, cfg)
    if len(found) < cfg.min_guards:
        return {"ok": False, "reason": f"fewer than {cfg.min_guards} guards to run ({len(found)}): blind is not green",
                "results": []}
    results = []
    skip = untouched_guards(found, root, cfg, changed, force) if cfg.guards_by_diff and changed is not None else set()
    if skip:
        journal.append("check", state="guards-by-diff", rung="guards", skipped=len(skip), ran=len(found) - len(skip),
                       detail="guards whose declared inputs the batch does not touch: base's verdict, the nightly runs them")
    cache = _guard_cache_load()
    keys = {s: _guard_key(root, s, cfg) if GUARD_CACHE[0] else "" for s in found if s not in skip}
    away = [s for s in keys if not (keys[s] and keys[s] in cache) and _guard_away(s, cfg)]
    there = _remote_guard_batch(away, root, cfg) if away else None  # ONE ssh for all of them; None = no runner: they run here
    with journal.Lock("guards", what="the guards rung"):  # only the ones run here; the remote batch above ran outside it
        _guards_here(found, skip, keys, cache, there, results, root, cfg)
    _guard_cache_save(cache)
    return {"ok": all(r["ok"] for r in results), "reason": "", "results": results, **guard_not_run.fields(results)}


def _guards_here(found, skip, keys, cache, there, results, root, cfg) -> None:
    for s in found:
        if s in skip:
            results.append({"name": s.stem, "argv": [str(s)], "ok": True, "seconds": 0, "exit_code": 0, "skipped": "inputs untouched",
                            "stdout_tail": "", "stderr_tail": ""})
            continue
        key = keys[s]
        if key and key in cache:  # the same guard, the same inputs, the same tools: its green is reused (speed 5)
            results.append({**cache[key], "name": s.stem, "argv": [str(s)], "seconds": 0, "cached": True})
            continue
        r = (there or {}).get(s.stem) or _run(s.stem, _isolated(s, root, cfg), root, cfg.guard_timeout_s, cfg)
        if not r["ok"] and r.get("remote"):  # a red over there may be the runner's (no .git, no tool): it counts only if red here
            journal.append("check", state="retry", rung="guards", detail=f"{s.stem} red on {r['remote']}: re-run here before it counts")
            r = {**_run(s.stem, _isolated(s, root, cfg), root, cfg.guard_timeout_s, cfg), "rerun_here": True}
        if r.get("timed_out"):  # a load flake (manager 2026-11-03: a guard printed all-ok, then hit the timeout at load 35): once more
            journal.append("check", state="retry", rung="guards", detail=f"{s.stem} timed out after {cfg.guard_timeout_s:g} s: re-run once")
            r = {**_run(s.stem, _isolated(s, root, cfg), root, cfg.guard_timeout_s, cfg), "retried": True}
        r["argv"] = [str(s)]
        results.append(r)
        if key and r["ok"]:  # only a green is kept: a red always runs again
            cache[key] = {k: r[k] for k in ("exit_code", "ok", "timed_out", "stdout_tail", "stderr_tail")}


_HERE_ONLY = re.compile(r"\b(subprocess|git|swiftlint|xcodebuild)\b")


def _guard_away(script: Path, cfg: Config) -> bool:
    """Whether this guard runs on a [check].remote runner (manager 2026-11-06: the Pro, where the owner's Xcode runs, sat at load 30 to
    57 under the ladders). `remote_guards = "auto"`: only a guard that needs nothing the shipped tree lacks (it names no git, subprocess,
    swiftlint or xcodebuild) goes; true sends every guard, false none.
    ponytail: a name match, not an analysis; a guard that needs the Pro and is sent anyway is caught by the re-run here on a red."""
    if cfg.remote_guards == "auto":
        try:
            return not _HERE_ONLY.search(script.read_text(errors="replace"))
        except OSError:
            return False
    return bool(cfg.remote_guards)


GUARD_WORKERS = 4  # #8279: the remote guard batch runs this many guards at once on the runner (guards are light)


def _remote_guard_batch(scripts: list, root, cfg: Config) -> dict | None:
    """{guard name: result} for `scripts`, all run in ONE ssh on the first reachable [check].remote over the shipped tree, each with
    its own timeout and base dir, under no heavy lock there (guards are light; behind a pytest run they would time out). None when no
    runner is reachable: the caller runs them here."""
    rows_ = runner_rows()  # once per batch
    for rem in _runners_for_slot(cfg):
        if refusal(cfg, rem, rows_, time.time(), need_row=False): continue  # noqa: E701
        host = rem.partition(":")[0]
        try:
            rdir = _ship(root, cfg, rem)
        except OSError as e:
            _remote_down(cfg, str(e), rem)
            continue
        py = _gate_python(cfg, rdir.rsplit('/', 1)[0])
        sub = lambda x: str(x).replace(str(root), rdir)  # noqa: E731
        jobs = [[s.stem, [py if a == _py(cfg) else sub(a) for a in _isolated(s, root, cfg)]] for s in scripts]
        env = {k: sub(v) for k, v in _env(root, cfg).items() if k not in ("HOME", "PATH", "TERM", cfg.base_path_env)}
        payload = json.dumps({"jobs": jobs, "env": env, "cwd": rdir, "timeout": cfg.guard_timeout_s, "bp": cfg.base_path_env,
                              "workers": GUARD_WORKERS})
        waves = -(-len(jobs) // GUARD_WORKERS)  # the guards run GUARD_WORKERS at a time: the ssh may take this many timeouts
        r = _ssh(host, f"{shlex.quote(py)} -I -c {shlex.quote(guard_driver.SOURCE)}", cfg.guard_timeout_s * waves + 60,
                 payload.encode())
        try:
            out = json.loads(r.stdout.decode().strip().splitlines()[-1]) if r.returncode == 0 else None
        except (ValueError, IndexError):
            out = None
        if out is None:
            _remote_down(cfg, f"guard batch: exit {r.returncode}: {r.stderr.decode(errors='replace')[-200:]}", rem)
            continue
        _remote_back(rem)
        journal.append("check", state="remote-guards", rung="guards", runner=host, guards=len(jobs))
        return {n: {**out[n], "name": n, "argv": a, "remote": host} for n, a in jobs if n in out}
    return None


GUARD_CACHE: list = [None]  # the cache file, set by the chain and `builder check`; None (tests) = no cache
_VERSIONS: list = []


def _versions(cfg: Config) -> str:
    """The interpreter and the linters a guard may call: a new version is a new key."""
    if not _VERSIONS:
        out = []
        for argv in ([_py(cfg), "--version"], ["ruff", "--version"], ["swiftlint", "version"]):
            try:
                out.append(subprocess.run(argv, capture_output=True, text=True, timeout=30).stdout.strip())
            except (OSError, subprocess.TimeoutExpired):
                out.append("-")
        _VERSIONS.append("|".join(out))
    return _VERSIONS[0]


def _guard_key(root, script: Path, cfg: Config) -> str:
    """sha256 of the guard's own bytes, the git tree ids of the inputs it declares (or of the whole tree), and the tools'
    versions; '' (no cache, it runs) when any part cannot be read. Any doubt = run."""
    import hashlib
    try:
        h = hashlib.sha256(script.read_bytes())
    except OSError:
        return ""
    prefixes = cfg.guard_inputs.get(script.stem) or [""]
    for pre in prefixes:
        tid = (_lines(root, "rev-parse", f"HEAD:{pre}".rstrip("/").rstrip(":") if pre else "HEAD^{tree}") or [""])[0]
        if not tid:
            return ""
        h.update(f"{pre}={tid};".encode())
    # what is not in the tree id: the pinned overlay and anything uncommitted (its diff and its status)
    h.update("\n".join((_lines(root, "diff", "HEAD") or []) + (_lines(root, "status", "--porcelain", "--untracked-files=all") or [])).encode())
    h.update(_versions(cfg).encode())
    return h.hexdigest()


def _guard_cache_load() -> dict:
    try:
        return json.loads(Path(GUARD_CACHE[0]).read_text()) if GUARD_CACHE[0] else {}
    except (OSError, ValueError):
        return {}


def _guard_cache_save(cache: dict) -> None:
    if GUARD_CACHE[0]:
        with contextlib.suppress(OSError):
            tmp = Path(f"{GUARD_CACHE[0]}.{threading.get_ident()}")  # two ladders at once: never a half-written file
            tmp.write_text(json.dumps(dict(list(cache.items())[-2000:])))
            tmp.replace(GUARD_CACHE[0])


def contract_current(root, changed: list[str], cfg: Config, timeout_s: float = 300) -> dict:
    """The project's contract guards, only when the diff touches its contract paths."""
    if not cfg.contract_guards:
        return not_configured("contract-current", "[check].contract_guards is empty: no contract guard is declared")
    if not cfg.contract_paths:
        return not_configured("contract-current", "[check].contract_paths is empty: no path makes the contract guards run")
    if not any(f.startswith(cfg.contract_paths) for f in changed):
        return {"ok": True, "skipped": True, "results": []}
    root = Path(root)
    cache = _guard_cache_load()
    results = []
    for g in cfg.contract_guards:  # a green is kept under the guard's input hash, as the guards rung's (local.speed.rung-verdicts-by-input-hash)
        key = _guard_key(root, root / g, cfg) if GUARD_CACHE[0] else ""
        if key and key in cache:
            results.append({**cache[key], "name": Path(g).stem, "argv": [g], "seconds": 0, "cached": True})
            continue
        r = _run(Path(g).stem, _isolated(root / g, root, cfg), root, timeout_s, cfg)
        if key and r["ok"]:
            cache[key] = {k: r.get(k) for k in ("exit_code", "ok", "timed_out", "stdout_tail", "stderr_tail")}
        results.append(r)
    _guard_cache_save(cache)
    return {"ok": all(r["ok"] for r in results), "skipped": False, "results": results}


def since_guards(root, since: str, changed: list[str], cfg: Config, timeout_s: float = 300, repo=None, head: str = "") -> dict:
    """Each `[check].since_guards` guard whose prefix the diff touches, run in the scratch tree with `--since <base>`: its
    question about this range only (#6318: the SwiftLint ratchet's `--since`, which the gate ran and the ladder did not)."""
    todo = [g for g, prefix in cfg.since_guards.items()
            if any(f.startswith(tuple([prefix] if isinstance(prefix, str) else prefix)) for f in changed)]
    if not todo and not xcode_baseline.due(repo, changed):  # #8712: the baseline check (repo, head) runs when the diff touches the baseline
        return {"ok": True, "skipped": True, "results": []}
    root = Path(root)
    results = [_run(Path(g).stem, [*_isolated(root / g, root, cfg), "--since", since], root, timeout_s, cfg) for g in todo] + xcode_baseline.rung(repo, since, head, cfg, changed, timeout_s)
    return {"ok": all(r["ok"] for r in results), "skipped": False, "results": results, **guard_not_run.fields(results)}


def build_names(root, since: str, head: str) -> list[str]:
    """Changed paths for the build rung: added, modified AND deleted (a deleted Swift file still referenced must fail the
    build, review 1 M7); the other rungs keep their added-or-modified list."""
    return [f for _s, _m, f in _changes(root, since, head, "--diff-filter=AMD")]


# manager 2026-11-03: a build rung went red once on this alone (a killed build's xcodebuild still held the jail's derived dir)
BUILD_DB_LOCKED = re.compile(r"build\.db.*database is locked|database is locked.*two concurrent builds", re.S)
# 2026-11-05: four red builds in a night were all real source errors (`X.swift:157:13: error: ...`), and each clean retry rebuilt from
# nothing for 6 to 9 min only to say the same, leaving the next build cold too. A red naming a Swift source error is the code's: no retry.
SOURCE_ERROR = re.compile(r"(?:\.swift|macro expansion [^:\n]+):\d+:\d+: error: ")  # #8354: a macro expansion (#expect) error is the code's too
BUILD_RETRY_WAIT_S = 30  # ponytail: one fixed wait; the other build's end is not watched


SHARED_DERIVED = ("build", "test", "ui")  # these share the runner's one `<gate>/derived`, kept between checks so a build is incremental; the compile rung keeps its own `derived-compile`, so it never rewrites the products a train tests
STALE_CACHE = re.compile(r"No such module '|module '[^']+' not found|PCM|precompiled module|was compiled with module cache path|module file '[^']+' is out of date"
                         r"|module '[^']+' is defined in both")  # 2026-11-28: PCMs from the symlinked gate path (before 0e12ef0c95) beside the real one
TEST_FAILED = re.compile(r"\*\* TEST FAILED \*\*|Test [Cc]ase '[^']+' failed|^Failing tests:[ \t]*\n[ \t]+\S|Test run with \d+ tests? in \d+ suites? failed|^[ \t]+\S+\(\)[ \t]*\n\s*\*\* TEST EXECUTE FAILED \*\*", re.M)
# a failing test is the code's red, not the runner's: XCTest's lines, Swift Testing's run line and xcodebuild's `Failing tests:` list,
# which end in "** TEST EXECUTE FAILED **" (2026-11-26, the train: 14 failing cases were labelled "the runner could not run the tests")
FAILING_LIST = re.compile(r"^Failing tests:[ \t]*\n((?:[ \t]+\S.*(?:\n|$))+)", re.M)


def failing_cases(out: str) -> list[str]:
    """The failing test cases a Swift test run names: XCTest's `Test Case '...' failed` and xcodebuild's `Failing tests:` list."""
    names = set(re.findall(r"Test [Cc]ase '([^']+)' failed", out))
    for block in FAILING_LIST.findall(out):
        names |= {ln.strip() for ln in block.splitlines() if ln.strip()}
    return sorted(names)
WARNING_PLATFORMS = {"build": "mac", "ios-sim": "ios"}  # the remote build rung holds the mac count, the iOS daily build the iOS count (the Swift test target holds none; iPad waits for a scheme that carries the iPad plan)
RATCHET_SCRIPT = client.scripts_dir() / "check_xcode_warning_ratchet.py"  # the harness's own copy judges: a batch's own script never runs, jailed or not


def _warning_ratchet(tree: Path, host: str, bundle: str, name: str, r: dict) -> None:
    """#6610 `perf-sweep.warnings.ratchet`: the green build's result bundle, read over there with xcresulttool, held against the tree's
    `scripts/xcode_warning_baseline.json` by `scripts/check_xcode_warning_ratchet.py --hold-only`. Exit 1 turns the row red with the ratchet's
    lines (it is the code's, never the runner's); exit 2 (BLIND: no baseline yet, an unreadable bundle) is a journal note, never a red and
    never a silent green. Only a build the rung ran: the rung's own tree is read, nothing is written."""
    if not RATCHET_SCRIPT.is_file():
        return
    got = _ssh(host, f"xcrun xcresulttool get build-results --path {shlex.quote(bundle)}", 300)
    if got.returncode or not got.stdout:
        journal.append("check", state="warnings-blind", rung=name, detail=got.stderr.decode(errors="replace")[-200:] or "no build results")
        return
    fd, tmp = tempfile.mkstemp(prefix=f"{name}-", suffix=".warnings.json")  # removed below: nothing accumulates in build-logs
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(got.stdout)
        p = subprocess.run([sys.executable, str(RATCHET_SCRIPT), "--platform", WARNING_PLATFORMS[name], "--bundle", tmp, "--hold-only",
                            "--baseline", str(Path(tree) / "scripts" / "xcode_warning_baseline.json")], capture_output=True, text=True, timeout=120)
    finally:
        Path(tmp).unlink(missing_ok=True)
    if p.returncode == 1:
        r["ok"] = False
        r["warnings_grew"] = True
        r["stdout_tail"] = ((r.get("stdout_tail") or "") + "\n" + p.stdout)[-6000:]
    elif p.returncode:
        journal.append("check", state="warnings-blind", rung=name, detail=(p.stderr or p.stdout)[-200:])


def with_result_bundle(argv, path) -> list[str]:
    """#6610 `perf-sweep.warnings.from-the-result-bundle`: the Xcode command with `-resultBundlePath <path>` before its action, so the
    warnings are read from the bundle and never a regex over the log alone. A path already there is replaced; any other command is left alone."""
    b = list(argv)
    if not b or Path(b[0]).name != "xcodebuild":
        return b
    if "-resultBundlePath" in b[:-1]:
        b[b.index("-resultBundlePath") + 1] = str(path)
        return b
    return [*b[:-1], "-resultBundlePath", str(path), b[-1]]


def build(root, changed: list[str], cfg: Config) -> dict:
    """The project's build-only compile, only when the diff touches its build paths; one at a time under the lock
    (owner 2026-11-01: a Swift change nobody compiled reached the land gate; builds stay serial on this machine). The skip is decided
    BEFORE the heavy lock (2026-11-06: a docs-only or harness batch waited hours on the owner's Xcode hold just to learn it builds nothing)."""
    if not cfg.build or not any(f.startswith(cfg.build_paths) for f in changed):
        return {"ok": True, "skipped": True, "results": []}
    if str(_KEY[0]).startswith("train "):
        cfg = replace(cfg, build_ios=())  # the iOS compile is a daily build, not a train's (23 of a train's 38 min)
    if cfg.build_ios and _side_by_side(cfg):
        return _build_both(root, changed, cfg)
    cfg = replace(cfg, parallel_builds=False)  # in order: both builds under the one lock pair
    mac = _build_one(root, changed, cfg, _mac_build_cmd(cfg), "build", tuple(cfg.build))
    if not mac["ok"] or not cfg.build_ios:
        return mac
    ios = _build_one(root, changed, cfg, tuple(cfg.build_ios), "build-ios")  # #7183: an iOS-only error is caught by a lane's build and the daily build, not at the release
    return {**ios, "results": [*mac["results"], *ios["results"]]}


def _mac_build_cmd(cfg: Config) -> tuple:
    """tool.check.swift-tests-reuse-the-build: a merge train's Mac build is `[check].swift_tests` with build-for-testing, so its Swift rung
    runs the built tests with `-xctestrun` and builds nothing again; every other build is `[check].build`."""
    if not cfg.swift_tests or not cfg.swift_test_target or not str(_KEY[0]).startswith("train "):
        return tuple(cfg.build)
    return _build_for_testing_cmd(cfg)


def _build_for_testing_cmd(cfg: Config) -> tuple:
    return (*cfg.swift_tests, *(() if "-derivedDataPath" in cfg.swift_tests else ("-derivedDataPath", "derived")), "build-for-testing")


def compile_rung(root, changed: list[str], cfg: Config, hosted=None) -> dict:
    """local.train.compile-before-train: with the train on (the ladder skips `build`), a step whose diff has a `[check].build_paths` file is
    compiled once before it boards: build-for-testing, no tests, in its own `<gate>/derived-compile` (never the train's `derived`), under the same build lock and slots as
    every build, so one runs at a time. A compile error is this rung's red and sends the step back to its worker; the row carries the seconds."""
    if "build" not in SKIP_RUNGS[0] or not cfg.build or not cfg.swift_tests or not cfg.swift_test_target or not any(f.startswith(cfg.build_paths) for f in changed) or (len(rs := _build_hosts(cfg)) == 1 and rs[0] != "local" and not (hosted and not build_lock_free(cfg))):  # #8279: one remote build runner is the train's host and a compile there queues on its lock, unless that lock is held or awaited: then GitHub compiles (local.check.compile-on-github-when-the-imac-builds)
        return {"ok": True, "skipped": True, "results": [], "detail": "no per-step compile (no app file, no train, or one remote build runner)"}
    from fichero_builder import build_reap; build_reap.reap(root); t0 = time.time()  # noqa: E702 - local.runner.reap-orphan-worker-builds: an orphaned worker build goes before this one
    r = (hosted() if hosted else None) or ({"ok": True, "skipped": True, "results": [], "detail": "no per-step compile (the one build runner is busy and GitHub did not answer green)"} if len(rs) == 1 and rs[0] != "local" else _build_one(root, changed, replace(cfg, parallel_builds=False), _build_for_testing_cmd(cfg), "compile", tuple(cfg.build)))
    return {**r, "seconds": round(time.time() - t0, 1)}


def _side_by_side(cfg: Config) -> bool:
    """local.speed.mac-and-ios-builds-side-by-side: `[check].parallel_builds` is on, the first build runner is a remote Mac, and it
    reports no more swap in use than `parallel_swap_gb`; otherwise the builds run in order (a `check` row says which, when the swap decided)."""
    hosts = _build_hosts(cfg)
    if not cfg.parallel_builds or not hosts or hosts[0] == "local":
        return False
    swap = probe_runner(hosts[0]).get("swap_used_gb")
    if swap is None or swap > cfg.parallel_swap_gb:
        journal.append("check", state="build-in-order", rung="build", runner=hosts[0], detail=f"swap in use {swap} GiB (limit {cfg.parallel_swap_gb:g}): the Mac and iOS builds run in order")
        return False
    return True


@daily_lock.not_run_on_wait_expired
def _build_both(root, changed: list[str], cfg: Config) -> dict:
    """The Mac build and `build_ios` at once. `[check].build_lock` is held across both, so no other ladder rewrites a tree meanwhile;
    each build has its own tree (the iOS one beside the Mac one, `<build_tree>-ios`, here and on the runner as `build-tree-ios`), made
    before the two split, and the iOS compile has its own remote lock file. Both results come back, the iOS one even when the Mac build is red."""
    key, slot = _KEY[0], SLOT[0]
    unlocked = replace(cfg, build_lock="")
    ios_cfg = replace(unlocked, build_tree=cfg.build_tree + "-ios" if cfg.build_tree else "")

    def ios():
        _KEY[0], SLOT[0] = key, slot  # per-thread state of the ladder this thread works for
        return _build_one(root, changed, ios_cfg, tuple(cfg.build_ios), "build-ios")
    if cfg.build_lock_per_runner:  # #7762: each build takes its own (runner, tree) lock where it lands; the trees are made under build-tree-git
        unlocked, ios_cfg = cfg, replace(ios_cfg, build_lock=cfg.build_lock)
    with contextlib.nullcontext() if cfg.build_lock_per_runner else build_lock(cfg):
        if cfg.build_tree and not cfg.build_lock_per_runner:  # one at a time: a second `worktree add` beside a checkout is not safe
            _stable_build_tree(root, cfg)
            _stable_build_tree(root, ios_cfg)
        with ThreadPoolExecutor(max_workers=1) as pool:
            pending = pool.submit(ios)
            mac = _build_one(root, changed, unlocked, _mac_build_cmd(cfg), "build", tuple(cfg.build))
            other = pending.result()
    first = mac if not mac["ok"] else other
    return {**first, "ok": mac["ok"] and other["ok"], "results": [*mac["results"], *other["results"]]}


def _build_one(root, changed: list[str], cfg: Config, cmd: tuple, name: str, local: tuple = ()) -> dict:
    """`cmd` on a runner; `local` (default `cmd`) when it runs here: the train's build-for-testing command has a relative derived dir and no
    package flag, which only a runner build rewrites."""
    if cfg.machines:
        return _build_placed(root, cfg, cmd, name)
    for i, h in enumerate(_build_hosts(cfg)):  # the first runner is the router's pick (local.flow.one-router); a failover follows the list
        c = replace(cfg, build_remote=h)
        if h != "local" and (r := _remote_build(root, routed(c, cmd, name) if i == 0 else c, cmd, name)) is not None and not r.get("remote_env_red"):
            return r  # an env-red there (not the code's) builds here, as before
    return _build_locked(root, changed, cfg, local or cmd, name)  # ponytail: the remote down under the owner's hold waits here, holding its slot


def _build_placed(root, cfg: Config, cmd: tuple, name: str) -> dict:
    """A build with declared machines (#6887, .one-heavy-per-machine): machines.place picks a runner (never the land Mac), one `route`
    row says where and why, the build holds one build slot there (the train tries slot 0 first) and runs on that slot's gate dir under
    that slot's remote lock. No runner admitted: NOT RUN with the reasons, never this Mac and never a red. A runner that does not
    answer, or env-reds, is left out and the build placed again.
    ponytail: _remote_build still holds this Mac's build_lock across the remote compile (one stable tree here), so builds stay serial
    from this Mac until the stable tree is one per slot."""
    exclude: tuple = ()
    while True:
        now = time.time()
        m, why = machines_.place(cfg.machines, runner_rows(), "build", now, history=_runner_history(now), exclude=exclude)
        journal.append("route", kind=name, cmd=shlex.join(map(str, cmd))[:300], heavy=True, gui=False,
                       where=m.name if m else "not run", runner=m.name if m else "not run", why=why[:300])
        if m is None:
            return {**not_configured(name, why), "name": name}
        gates = [r for r in _runners(cfg) if r.partition(":")[0] == m.ssh]
        if not gates:
            return {**not_configured(name, f"no [check].remote gate dir on {m.ssh}"), "name": name}
        with machines_.take(m, "build", what=f"{_KEY[0]} {name}", train=str(_KEY[0]).startswith("train ")) as i:
            BUILD_SLOT[0] = i
            try:
                r = _remote_build(root, replace(cfg, build_remote=gates[i % len(gates)]), cmd, name)
            finally:
                BUILD_SLOT[0] = None
        if r is not None and not r.get("remote_env_red"):
            return r
        exclude = (*exclude, m.name)


def _remote_arg(path: str) -> str:
    """`path` as one argument of a remote shell command; a leading `~/` still expands there."""
    return "~/" + shlex.quote(path[2:]) if path.startswith("~/") else shlex.quote(path)


ENV_RED_LINE = re.compile(r"(?:error|fatal|failure)\b[^\n]*", re.I)


def env_red_why(row: dict) -> str:
    """The first error line of a build that went red over there with no Swift source error (2026-11-28: 'COULD NOT RUN' hid
    "module 'Darwin' is defined in both ..."), else its last stderr line."""
    text = "\n".join(row.get(k) or "" for k in ("errors", "stdout_tail", "stderr_tail"))
    m = ENV_RED_LINE.search(text)
    return (m.group(0) if m else (text.strip().splitlines() or ["no output"])[-1]).strip()[:240]


BUILD_ENV_RED_ALERT_AFTER = 3
_BUILD_RAN = {"build-remote-env-red": False, "build-remote-crash": False, "build-remote": True}  # journal state -> did the build run there


def _build_env_red(host: str, name: str, why: str) -> None:
    """Called just after the env-red's journal row is written. The count is read from the journal (each ladder is its own process), the
    consecutive env-reds of that runner since its last build that ran: the third raises one alert naming the runner and the last error
    (the build then runs here, as before, but no longer quietly)."""
    rows = journal.rows()
    start, run = 0, 0  # `start`: where this runner's streak began (after its last build that ran); `run`: its env-reds since
    for i, r in enumerate(rows):
        if r.get("event") == "check" and r.get("runner") == host and r.get("state") in _BUILD_RAN:
            start, run = (i + 1, 0) if _BUILD_RAN[r["state"]] else (start, run + 1)
    already = start < len(rows) and any(r.get("event") == "alert" and r.get("step") == "rung-build-remote" and f" on {host} " in r.get("what", "") and r.get("ts", "") >= rows[start].get("ts", "") for r in journal.alert_rows())  # #8550: an alert since the streak's first row, by marker, no cap
    if run >= BUILD_ENV_RED_ALERT_AFTER and not already:  # a streak already past three (older rows) alerts now, once per streak
        _rung_alert("build-remote", f"the remote {name} on {host} env-red {run} times in a row; last error: {why}")


BUILT_FOR_TESTING = "built-for-testing.json"
DERIVED_PROJECT = "derived-project.json"  # {runner: the land base's project-file blob the runner's kept derived dir was built against}
SYMBOL_MISMATCH = re.compile(r"Symbol not found[\s\S]{0,400}?Expected in:[^\n]*/derived/")  # the test bundle was linked against another build of the app than the one in the derived tree
TEST_CRASHED = re.compile(r"Test crashed with signal[^\n]{0,80}")  # the test host died: no case was judged


def _state_json_read(name: str, empty):
    """A JSON state file of the state dir, `empty` when it is absent or unreadable."""
    f = journal.STATE / name
    try:
        return json.loads(f.read_text()) if f.is_file() else empty
    except ValueError:
        return empty


def _state_json_write(name: str, d) -> None:
    """Atomically replace a JSON state file (a tmp file per process and thread, then a rename)."""
    f = journal.STATE / name
    f.parent.mkdir(parents=True, exist_ok=True)
    tmp = f.with_suffix(f".{os.getpid()}.{threading.get_ident()}.tmp")
    tmp.write_text(json.dumps(d))
    tmp.replace(f)


def _built_read() -> dict:
    return _state_json_read(BUILT_FOR_TESTING, {})


def _built_write(d: dict) -> None:
    _state_json_write(BUILT_FOR_TESTING, d)


def built_for_testing(runner: str, sha: str) -> str:
    """tool.check.swift-tests-reuse-the-build: the .xctestrun path of the build-for-testing that built `sha` on `runner` and left that
    runner's one derived dir untouched since; '' when there is none (another sha, another runner, or a later build changed the products)."""
    rec = _built_read().get(runner) or {}
    return rec.get("xctestrun", "") if sha and rec.get("sha") == sha else ""


def _built_set(runner: str, rec: dict | None) -> None:
    d = _built_read()
    if rec is None and runner not in d:
        return
    _built_write({**{k: v for k, v in d.items() if k != runner}, **({runner: rec} if rec else {})})


SSH_RUN = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", "-o", "ServerAliveInterval=15", "-o", "ServerAliveCountMax=3"]  # a runner that stops answering ends the run in ~45 s (255), not at max_run_min
IDLE_CPU_PCT, IDLE_KILL_S, IDLE_POLL_S, RUNNER_WAIT_S = 5.0, 600.0, 60.0, 120.0  # local.reliable.stuck-run: a Swift run's tree under 5% CPU for 10 min is killed
RUNNER_IDLE: dict = {}  # thread id -> when its Swift run's tree on the runner went idle; see runner_waiting
NOT_TREE = re.compile(r"^(?:python[\d.]*|bash|sh|zsh|ssh|sshd|ps|flock)$")


def runner_waiting(now: float | None = None) -> bool:
    """A Swift run in this process has had an idle process tree (or none yet) on its runner for RUNNER_WAIT_S: it waits for the runner,
    so a re-exec need not wait for it (its train's steps are requeued)."""
    now = time.time() if now is None else now
    return any(now - since >= RUNNER_WAIT_S for since in list(RUNNER_IDLE.values()))


def tree_cpu(host: str, derived: str) -> tuple[float, list[int]] | None:
    """(summed %CPU, pids) of the Swift run's processes on `host`: those whose command line names its derived-data dir (the build
    driver, its compiler and linker children, the test host); never a process matched by name, which could belong to another run,
    another job or a launchd daemon. None when the runner did not answer. ponytail: macOS %CPU is a decaying average; the upgrade is two `top -l 2` samples."""
    r = _ssh(host, "ps -axo pid=,pcpu=,command=", 30, probe=True)
    if r.returncode:
        return None
    cpu, pids = 0.0, []
    mine = re.compile(re.escape(derived) + r"(?![\w.-])")  # "<gate>/derived" is not "<gate>/derived-build-ios"
    for ln in r.stdout.decode(errors="replace").splitlines():
        f = ln.split(None, 2)
        if len(f) < 3 or not f[0].isdigit():
            continue
        exe = os.path.basename(f[2].split()[0])
        if NOT_TREE.match(exe) or not mine.search(f[2]):
            continue
        try:
            cpu += float(f[1])
        except ValueError:
            continue
        pids.append(int(f[0]))
    return cpu, pids


REAP_TEST_HOST = "for p in testmanagerd xctest; do pgrep -u $(id -u) -x $p | xargs kill -9 >/dev/null 2>&1; done; true"
STALE_TEST_HOSTS: set = set()  # runners whose last Swift run was killed or whose canary ran no case: the next test script there reaps first


def mark_test_host_stale(host: str, why: str) -> None:
    """#8028: the next test script on `host` (bare ssh host or `host:path`) starts by ending the ssh user's own stale testmanagerd and
    xctest (pgrep -u its uid, exact names), INSIDE the account's test-host lock: a reap sent after the lock is free could kill another
    gate dir's live run. One `swift-test-host-stale` row."""
    STALE_TEST_HOSTS.add(host.partition(":")[0])
    journal.append("check", state="swift-test-host-stale", runner=host, why=why)


def _watch_idle(host: str, derived: str, stop: threading.Event, hit: dict) -> None:
    """While a Swift run is out on `host`: one look at its process tree every IDLE_POLL_S. A tree under IDLE_CPU_PCT for IDLE_KILL_S is
    killed and the reason put in `hit`; no process yet (a lock wait) marks the run waiting, is never killed and resets the idle clock."""
    tid, since = threading.get_ident(), None
    try:
        while not stop.wait(IDLE_POLL_S):
            seen = tree_cpu(host, derived)
            if seen is None:  # unreachable: the ssh keepalive ends the run
                continue
            cpu, pids = seen
            if pids and cpu >= IDLE_CPU_PCT:
                since = None
                RUNNER_IDLE.pop(tid, None)
                continue
            since = (since or time.time()) if pids else None  # #8490: an empty tree (a lock wait) resets the kill clock
            RUNNER_IDLE[tid] = RUNNER_IDLE.get(tid) or time.time()  # waiting on its runner, with no process yet or an idle one
            if pids and time.time() - since >= IDLE_KILL_S:
                if not (killed := stuck_why.kill(_ssh, host, pids))[0]:
                    continue  # nothing was killed: no stuck report; the next look tries again
                mark_test_host_stale(host, "a stalled Swift run was killed")
                hit.update(procs=killed[1], why=f"its process tree on {host} stayed under {IDLE_CPU_PCT:g}% CPU for {IDLE_KILL_S / 60:g} min ({len(pids)} process(es) killed); {killed[2]}")
                return
    finally:
        RUNNER_IDLE.pop(tid, None)


@daily_lock.not_run_on_wait_expired
def _remote_build(root, cfg: Config, cmd: tuple = (), name: str = "build", reuse: bool = True, timeout_s: float | None = None,
                  lock_wait_s: float | None = None, clean: bool = False) -> dict | None:
    """The build rung on `[check].build_remote` (manager 2026-11-06 t88: the M1 Air, so the Pro stays the owner's; the first step of
    the machine pool, #6356): the stable build tree rsynced (mtimes kept, removed files removed, no .git) to <dir>/build-tree there,
    xcodebuild there with <dir>/derived as its derived data, under that Mac's own one-heavy-job lock. Everything lives under the
    one registered root <dir>. A green key is reused as here. None when that Mac cannot be reached (ssh failed): the build runs here.
    A stale-cache red (module not found, PCM mismatch) there clears that derived dir and builds once more, saying so. With `lock_wait_s`
    (#7274) each lock is waited for at most that long, apart from `timeout_s`: the build lock here (a TimeoutError) and the heavy lock
    there (`lock_busy`, the command never ran). `clean`: the derived dir is emptied inside the locked script, before the command."""
    host, _, base = cfg.build_remote.partition(":")
    where = _remote_arg(base or ".")
    home = _ssh(host, f"mkdir -p {where} && cd {where} && pwd -P", 30)  # -P: the physical path; Xcode sees one derived-data path, not a symlink's two
    rbase = home.stdout.decode().strip()
    if home.returncode or not rbase.startswith("/"):
        journal.append("check", state="build-remote-down", rung="build", runner=host, detail=home.stderr.decode(errors="replace")[-200:])
        return None
    if name == "security" and not _security_push(root, host, rbase):  # local prep, before the lock
        return None
    # one build at a time over the stable tree here and the one there: a second ladder's rsync must never rewrite a tree mid-build
    with build_lock(cfg, wait_s=lock_wait_s):
        return _remote_build_locked(root, cfg, host, rbase, cmd, name, reuse, timeout_s, lock_wait_s, clean)


def _project_blob(src: str, cmd: list) -> str:
    """The blob of the `-project` file's project.pbxproj at the train's land base ("" when no train base is set or it has none)."""
    base = getattr(TRAIN_LIMIT, "base", "")
    if not base or "-project" not in cmd[:-1]:
        return ""
    return (_lines(src, "rev-parse", f"{base}:{cmd[cmd.index('-project') + 1].rstrip('/')}/project.pbxproj") or [""])[0]


def _security_push(root, host: str, rbase: str) -> bool:
    """The batch's history to the runner's persistent bare repo `<rbase>/security.git` (ref `refs/scan/<sha>`, the newest 200 kept; #8091: one shared `scan` ref failed two pushes at once with "incorrect old value provided"): only the objects it lacks travel, so no full clone a run (the scratch tree's own .git is a worktree link or a --shared clone, pointing back at this machine's repo, so rsync would ship no history). Done BEFORE the build lock is taken: it is local prep, not a heavy job. False when the runner refused."""
    head = (_lines(root, "rev-parse", "HEAD") or [""])[0]
    bare = f"{rbase}/security.git"
    init = _ssh(host, f"{{ test -d {shlex.quote(bare)}/objects || git init --bare -q {shlex.quote(bare)}; }} && git --git-dir={shlex.quote(bare)} for-each-ref --sort=-committerdate --format='%(refname)' refs/scan | tail -n +201 | while read r; do git --git-dir={shlex.quote(bare)} update-ref -d \"$r\"; done", 60)
    if not head or init.returncode:
        journal.append("check", state="build-remote-down", rung="security", runner=host, detail=init.stderr.decode(errors="replace")[-200:] or "no HEAD")
        return False
    env = {**_git_env(), "GIT_SSH_COMMAND": "ssh -o BatchMode=yes -o ConnectTimeout=10"}
    push = run_command("security-push", _git_argv(root, ("push", "-q", "--force", f"{host}:{bare}", f"{head}:refs/scan/{head}")), root, SCRATCH_CHECKOUT_S, env, as_jail=False)
    if not push["ok"]:
        journal.append("check", state="build-remote-down", rung="security", runner=host, detail=f"push: {push['stderr_tail'][-200:]}")
    return push["ok"]


def _remote_build_locked(root, cfg: Config, host: str, rbase: str, cmd: tuple = (), name: str = "build", reuse: bool = True, timeout_s: float | None = None,
                        lock_wait_s: float | None = None, clean: bool = False) -> dict | None:
    if name == "security":  # a worktree of this run's own head commit (pushed under `scan`) in its own folder there (the build rung's tree is untouched); history comes with it
        return _remote_build_synced(root, cfg, host, rbase, cmd, name, reuse, str(root), True, timeout_s, lock_wait_s, clean)
    return _remote_build_synced(root, cfg, host, rbase, cmd, name, reuse, _stable_build_tree(root, cfg) if cfg.build_tree else str(root), False, timeout_s,
                                lock_wait_s, clean)


def _remote_build_synced(root, cfg: Config, host: str, rbase: str, cmd: tuple, name: str, reuse: bool, src: str, keep_git: bool, timeout_s: float | None = None,
                        lock_wait_s: float | None = None, clean: bool = False) -> dict | None:
    key = _build_key(src, cfg, cmd) if reuse else ""  # a measurement is never reused: the same tree on another night is another figure
    if key and (hit := _build_results().get(key)):
        journal.append("check", state="build-reused", rung=name, detail=f"green at {hit.get('head', '?')[:9]} {hit.get('ts', '')}: {key[:12]}")
        return {"ok": True, "skipped": False, "results": [{"name": "build", "ok": True, "exit_code": 0, "timed_out": False, "seconds": 0,
                                                           "stdout_tail": f"reused: the same build key built green at {hit.get('head', '?')[:9]}", "stderr_tail": "", "reused": key}]}
    tree, derived = f"{rbase}/{'security-tree' if keep_git else 'build-tree-ios' if name == 'build-ios' and cfg.parallel_builds else 'worker-tree' if name == WORKER_TEST else 'build-tree-compile' if name == 'compile' else name if name.startswith(MEASURE) else 'build-tree'}", f"{rbase}/derived" + ("" if name in SHARED_DERIVED else f"-{name}")  # a daily build: its own derived data
    if keep_git:
        # the exact commit, never the shared `scan` ref: another ladder's push may have moved it since this run's push
        head = (_lines(root, "rev-parse", "HEAD") or [""])[0]
        g, t = shlex.quote(f"{rbase}/security.git"), shlex.quote(tree)
        sync = run_command("security-checkout", ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", host,
                           f"git --git-dir={g} worktree unlock {t}; git --git-dir={g} worktree prune; rm -rf {t}; git --git-dir={g} worktree add -q -f --detach {t} {shlex.quote(head)}"], src, 300, None, as_jail=False)  # #8558: a missing but locked tree is unlocked, so prune clears it
    else:
        sync = run_command("build-sync", ["rsync", "-a", "--delete", "--exclude", ".git", "-e", "ssh -o BatchMode=yes -o ConnectTimeout=10",
                                          f"{src}/", f"{host}:{_remote_arg(tree)}/"], src, 900, None, as_jail=False)
    if not sync["ok"]:
        journal.append("check", state="build-remote-down", rung=name, runner=host, detail=f"{'checkout' if keep_git else 'rsync'}: {sync['stderr_tail'][-200:]}")
        return {"_runner_refused": [f"{CHECKOUT_FAILED}: {sync['stderr_tail'][-200:].strip()}"]} if keep_git else None  # #8558: ssh connected, so never "unreachable"
    b = daily_window.for_name(name, cfg, [a.replace(GATE, rbase) for a in (cmd or cfg.build) if a != "-disableAutomaticPackageResolution"])  # #8592: a daily build's -jobs cap; that flag goes: its first build there resolves the packages into its own derived data
    i = b.index("-derivedDataPath") if "-derivedDataPath" in b[:-1] else 1 if Path(b[0]).name == "xcodebuild" else -1  # #8039: without one, Xcode makes ~/Library/Developer/Xcode/DerivedData/<name>-<hash of the run-* dir>, one per run, never swept
    if i >= 0:
        b[i:i + 2 * (b[i] == "-derivedDataPath")] = ["-derivedDataPath", derived, "-clonedSourcePackagesDirPath", f"{rbase}/SourcePackages"]  # SwiftPM checkouts outside every derived dir: a derived-data clean never refetches them
    bundle = f"{rbase}/results/{name}.xcresult"  # a build only: Xcode refuses a bundle path that exists, so it is removed first
    b = with_result_bundle(b, bundle)
    pre = f"rm -rf {shlex.quote(bundle)} && mkdir -p {shlex.quote(rbase + '/results')} && " if "-resultBundlePath" in b else ""
    if clean:
        pre = f"(rm -rf {shlex.quote(derived)}/* {shlex.quote(derived)}/.[!.]* 2>/dev/null; true) && {pre}"
    shared = name in SHARED_DERIVED and not keep_git
    proj = _project_blob(src, b) if shared and not clean else ""  # local.train.build-reuses-derived: the derived dir is cleaned when the land base's project file changed
    dkey = cfg.build_remote if cfg.build_lock_per_runner else host  # per runner entry: each gate dir keeps its own derived data
    if proj and (seen := _state_json_read(DERIVED_PROJECT, {}).get(dkey)) and seen != proj:
        journal.append("check", state="derived-cleaned", rung=name, runner=host, detail=f"the base's project file changed ({seen[:9]} -> {proj[:9]}): {derived}/Build/Intermediates.noindex cleared")
        clean = True
        pre = f"rm -rf {shlex.quote(derived)}/Build/Intermediates.noindex && {pre}"
    warm = shared and not clean and _ssh(host, f"test -d {shlex.quote(derived)}/Build/Products && echo warm", 30).stdout.decode().strip() == "warm"
    if shared and (name == "ui" or b[-1] in ("build", "build-for-testing", "test")):  # the products of an earlier build-for-testing change
        _built_set(cfg.build_remote, None)
    lock = (f"build-slot-{BUILD_SLOT[0]}.lock" if BUILD_SLOT[0] is not None  # declared machines: the heavy lock is per build slot (#6887)
            else "heavy-ios.lock" if name == "build-ios" and cfg.parallel_builds else "heavy.lock")  # side by side: the iOS compile has its own lock file
    script = f"{pre}cd {shlex.quote(tree)} && {shlex.join(daily_window.under_policy(name, cfg, b))}"  # #8592: taskpolicy goes last
    if (name in ("ui", WORKER_TEST) or b[-1] in ("test", "test-without-building")) and host in STALE_TEST_HOSTS:
        STALE_TEST_HOSTS.discard(host)
        script = f"{REAP_TEST_HOST}; {script}"  # #8028: runs under the locks below, so no other gate dir's live test host is there
    if cfg.build_lock_per_runner and (name in ("ui", WORKER_TEST) or b[-1] in ("test", "test-without-building")):
        # #7762: the test host is the app (TEST_HOST), one bundle id, one app-support folder and one GUI session per account: two gate dirs of
        # one account compile side by side but run their tests one at a time, under a lock beside the gate dirs (the account's, not a gate's)
        script = _remote_heavy(f"{rbase}/venv/bin/python", f"{rbase.rsplit('/', 1)[0]}/{TEST_HOST_LOCK}", script, wait_s=lock_wait_s,
                               limit_s=(timeout_s or cfg.build_timeout_s) + (lock_wait_s or 0))
    script = _remote_heavy(f"{rbase}/venv/bin/python", f"{rbase}/{lock}", script, wait_s=lock_wait_s,
                         limit_s=(timeout_s or cfg.build_timeout_s) + (lock_wait_s or 0), host="" if lock == "heavy-ios.lock" or BUILD_SLOT[0] is not None else f"{rbase.rsplit('/', 1)[0]}/xcode-host.lock")  # #8592 fix 4: one Xcode build per host, beside the gate dirs; the side-by-side iOS compile and a declared build slot keep their own lock only
    timeout_s = (timeout_s or cfg.build_timeout_s) + (lock_wait_s or 0) + LOCK_GRACE_S  # the lock wait has its own limit: the run keeps all of timeout_s
    daily = name in cfg.daily_builds or name == "ios"  # a daily build's log is named so, for the alert's evidence
    log = journal.STATE / "build-logs" / f"{'daily-' if daily else ''}{name}-{time.strftime('%Y%m%d-%H%M%S')}-{host}.log"
    stop, hit = threading.Event(), {}
    watch = threading.Thread(target=_watch_idle, args=(host, derived, stop, hit), name=f"idle-watch-{host}", daemon=True) if name == "test" else None
    if watch:
        watch.start()
    try:
        r = lock_wait.seen(run_command(name, [*SSH_RUN, host, script], src, timeout_s or cfg.build_timeout_s, None, as_jail=False, log=log), name, host)
    finally:
        stop.set()
        if watch:
            watch.join(IDLE_POLL_S + 60)
    if hit:  # local.reliable.stuck-run-says-why: the row has the last 40 lines, the processes and the phase; the alert, the phase and last line
        journal.append("check", state="build-remote-stuck", rung=name, runner=host, detail=f"{hit['why']}; {(ev := stuck_why.evidence(r, hit['procs']))['why']}", **{k: ev[k] for k in ("phase", "last_lines", "procs")})
        return {"ok": False, "skipped": False, "stuck": f"{hit['why']}; {ev['why']}", "remote": host, "results": [r]}
    if r["exit_code"] == 255:
        _host_mark(host, True)  # no connect failure was seen, but the runner stopped answering: no ladder tries it for HOST_DOWN_S
        journal.append("check", state="build-remote-down", rung=name, runner=host, detail=r["stderr_tail"][-200:])
        return None
    if lock_wait_s is not None and r["exit_code"] == LOCK_BUSY:  # the heavy lock stayed held: nothing ran, nothing is said of the runner
        journal.append("check", state="heavy-lock-busy", rung=name, runner=host, detail=f"the runner's heavy lock stayed held for {lock_wait_s:g} s")
        return {"ok": False, "skipped": False, "lock_busy": True, "remote": host, "results": [r]}
    if r["exit_code"] == LOCK_HELD_TOO_LONG:  # this run passed its limit holding the lock and was killed: not judged, the runner's
        journal.append("check", state="heavy-lock-limit", rung=name, runner=host, detail=r["stderr_tail"][-200:])
        r["stderr_tail"] = f"NOT RUN: {r['stderr_tail'].strip()}"
        return {"ok": False, "skipped": False, "remote_env_red": True, "remote": host, "results": [r]}
    if not r["ok"] and not r.get("timed_out") and name != "perf" and STALE_CACHE.search((r.get("errors") or "") + (r.get("stdout_tail") or "") + (r.get("stderr_tail") or "")):
        # a stale module cache (a module not found, a PCM mismatch) is the runner's kept DerivedData, not the code: clear it, build once more
        journal.append("check", state="retry", rung=name, runner=host, detail=f"stale-cache signature: {derived} cleared, built once more")
        _ssh(host, f"rm -rf {shlex.quote(derived)}/* {shlex.quote(derived)}/.[!.]* 2>/dev/null; true", 300)
        r = {**run_command(name, [*SSH_RUN, host, script], src, timeout_s or cfg.build_timeout_s, None,
                           as_jail=False, log=log.with_suffix(".clean.log")), "retried": "clean"}
        r["stdout_tail"] = f"retried once with {derived} cleared (a stale-cache signature)\n" + (r.get("stdout_tail") or "")
        if r["exit_code"] == 255:
            journal.append("check", state="build-remote-down", rung=name, runner=host, detail=r["stderr_tail"][-200:])
            return None
    if not r["ok"] and not r.get("timed_out") and name == "perf":
        # a perf run that exits non-zero crashed over there: its stderr is the row, never "unreachable"
        journal.append("check", state="build-remote-crash", rung=name, runner=host, detail=(r.get("stderr_tail") or "")[-200:])
        _build_env_red(host, name, (r.get("stderr_tail") or "")[-200:])
        return {"ok": False, "skipped": False, "crashed": True, "remote_env_red": True, "remote": host, "results": [r]}
    if not r["ok"] and name != "perf" and not SOURCE_ERROR.search((r.get("errors") or "") + (r.get("stdout_tail") or "")) \
            and not (name in ("test", "ui", "swift-core", WORKER_TEST) and TEST_FAILED.search((r.get("stdout_tail") or "") + "\n" + (r.get("stderr_tail") or ""))):
        # 2026-12-06: Xcode 27 marks a failed Swift Testing run with an SF Symbol, not ✘, and prints `Failing tests:` on stderr (TEST_FAILED); both were missed, so five real failures read as "the runner could not run the tests"; a red naming no source error is the Mac's
        why = ((r.get("stdout_tail") or "") + "\n" + (r.get("stderr_tail") or "")).rpartition("Build complete!")[2].strip()[-300:] if name == "swift-core" else (r.get("stderr_tail") or "")[-200:]  # #8117: swift-core says what the test run printed after its build
        r = {**r, "stderr_tail": why} if name == "swift-core" else r
        journal.append("check", state="build-remote-env-red", rung=name, runner=host, detail=why)
        _build_env_red(host, name, why)
        return {"ok": False, "skipped": False, "remote_env_red": True, "remote": host, "results": [r]}  # the row stays: its stderr says why
    r["remote"] = host
    if shared:
        r["incremental"] = bool(warm and not r.get("retried"))  # a build over kept products, not a cold one
        r["build_s"] = r.get("seconds")
        if r["ok"] and proj:
            _state_json_write(DERIVED_PROJECT, {**_state_json_read(DERIVED_PROJECT, {}), dkey: proj})
    if r["ok"] and name in WARNING_PLATFORMS and not keep_git and b[-1] != "build-for-testing":  # the baseline counts the app only; the test target is not in it
        _warning_ratchet(Path(src), host, bundle, name, r)
    journal.append("check", state="build-remote", rung=name, runner=host, ok=r["ok"], seconds=r.get("seconds"))
    if r["ok"] and shared and b[-1] == "build-for-testing":
        ls = _ssh(host, f"ls -t {shlex.quote(derived)}/Build/Products/*.xctestrun 2>/dev/null | head -1", 30)
        if (xt := ls.stdout.decode().strip()).startswith("/") and (sha := (_lines(src, "rev-parse", "HEAD") or [""])[0]):
            _built_set(cfg.build_remote, {"sha": sha, "xctestrun": xt})
            r["xctestrun"] = xt
    if r["ok"] and key:
        _build_result_put(key, (_lines(src, "rev-parse", "HEAD") or [""])[0])
    return {"ok": r["ok"], "skipped": False, "results": [r]}


WORKER_TEST = "worker-test"
TEST_HOST_LOCK = "test-host.lock"  # beside an account's gate dirs: one app-hosted test run at a time per account (build_lock_per_runner)
WORKER_SUITE = re.compile(r"^[\w.+-]+/[\w.+-]+$")


def worker_swift_test(root, cfg: Config, suites: list[str], wait_min: float = 20.0) -> tuple[int, str]:
    """`builder worker-swift-test` (a worker's own Swift tests): the named suites, `-only-testing` only, on `[check].worker_test_remote` (the iMac's
    tester GUI session). The worker's tree (not a stable copy of HEAD) is shipped to its own `worker-tree` there and built in its own
    `derived-worker-test`, never a train's `build-tree` or `derived`. The runner's heavy lock is the one every build and a train's Swift rung take,
    waited for at most `wait_min`; so one worker test runs at a time per runner and never inside a train's Swift rung. (exit code, text)."""
    if not suites or not all(WORKER_SUITE.match(x) for x in suites):
        return 2, "REFUSED: --suite Target/Suite (one or more), e.g. --suite FicheroTests/AppSourceTests"
    if not cfg.worker_test_remote or not cfg.swift_tests:
        return 2, "REFUSED: no [check].worker_test_remote and swift_tests in the pinned rules"
    base = cfg.swift_tests if "-derivedDataPath" in cfg.swift_tests else (*cfg.swift_tests, "-derivedDataPath", "derived")
    cmd = (*base, *(f"-only-testing:{x}" for x in suites), "test")
    host = cfg.worker_test_remote
    try:
        r = _remote_build(root, replace(cfg, build_remote=host, build_tree=""), cmd, WORKER_TEST, reuse=False, timeout_s=cfg.build_timeout_s, lock_wait_s=wait_min * 60)
    except TimeoutError:  # the local build lock stayed held (another worker's run on this account): the same "busy" as the runner's lock
        r = {"lock_busy": True}
    if r is None:
        return 2, f"COULD NOT RUN: {host} is not reachable"
    if r.get("lock_busy"):
        return 2, f"WAITED {wait_min:g} min: {host} is busy (a train's Swift rung or another worker's test holds its lock); run it again later"
    row = (r.get("results") or [{}])[0]
    if r.get("remote_env_red"):
        return 2, f"COULD NOT RUN on {host}: {env_red_why(row)} (log {row.get('log', '-')})"
    if r["ok"]:
        return 0, f"GREEN: {', '.join(suites)} on {host}"
    try:
        full = Path(row["log"]).read_text(errors="replace") if row.get("log") and Path(row["log"]).is_file() else ""
    except OSError:
        full = ""
    full = full or (row.get("stdout_tail") or "") + "\n" + (row.get("stderr_tail") or "")
    msgs = [ln.strip() for ln in full.splitlines() if ISSUE_LINE.search(ln)][:40]
    cases = failing_cases(full)
    return 1, "RED: " + (f"{len(cases)} failing case(s)" if cases else "no failing case named (a build error?)") + "\n" + "\n".join([*cases, *msgs] or [(row.get("errors") or full)[-1500:]]) + f"\nlog {row.get('log', '-')}"


MEASURE = "worker-measure"
MEASURE_EVERY_S = 5  # seconds between soak readings: a 30-page run ends within a few readings, so a 60 s default would mis-state its rate by up to 2x
MEASURE_STEPS = ("regions", "segment", "read")  # scripts/soak_run.py's --steps names


def _export_ref(root, ref: str, dest) -> None:
    """The tree of `ref` in `root`, as files in `dest` (git archive; no .git)."""
    arch = subprocess.run(_git_argv(root, ("archive", ref)), capture_output=True)
    if arch.returncode:
        raise RuntimeError(f"git archive {ref} failed: {arch.stderr.decode(errors='replace')[-200:]}")
    subprocess.run(["tar", "-x", "-C", str(dest)], input=arch.stdout, check=True)


def _measure_script(cfg: Config, steps: list[str], pages: int) -> tuple:
    py, folder = _gate_python(cfg, GATE), shlex.quote(cfg.measure_folder)
    each = "; ".join(f'rm -f m-{s}.out; {py} scripts/soak_run.py {folder} --limit {pages} --steps {s} --every {MEASURE_EVERY_S} --out m-{s}.json > m-{s}.out 2>&1; '
                     f'echo "MEASURE-STEP {s} $? $(grep \'^FIGURES \' m-{s}.out | tail -1 | cut -c9-)"' for s in steps)
    host = 'echo "MEASURE-HOST $(sysctl -n machdep.cpu.brand_string)|$(sysctl -n hw.ncpu)|$(sysctl -n hw.memsize)"'
    return ("sh", "-c", f"{host}; {each}; true")  # a judged red (exit 1) still has its figures; only a run with no pages is no figure


def _measure_parse(out: str) -> tuple[str, dict]:
    """(the runner's chip line, {step: figures}) from one run's MEASURE lines; a step whose run printed no pages is left out."""
    chip, got = "", {}
    for ln in out.splitlines():
        if ln.startswith("MEASURE-HOST "):
            name, cores, mem = (ln[13:].split("|") + ["", ""])[:3]
            chip = f"{name.strip()}, {cores.strip()} cores, {round(int(mem) / 2**30) if mem.strip().isdigit() else '?'} GB"
        elif ln.startswith("MEASURE-STEP "):
            _, step, _rc, *rest = ln.split(" ", 3) + [""]
            try:
                fig = json.loads(rest[0]) if rest and rest[0].strip() else None
            except ValueError:
                fig = None
            if fig and fig.get("pages") and fig.get("pages_per_min"):
                got[step] = fig
    return chip, got


def worker_measure(root, cfg: Config, steps: list[str], pages: int = 30, wait_min: float = 20.0, base: str | None = None) -> tuple[int, str]:
    """`builder worker-measure` (local.worker.measure): scripts/soak_run.py on `[check].measure_folder` of `[check].worker_test_remote`, once on `base`'s tree (default `origin/<[land].branch>`) and once on
    the worker's (uncommitted changes included), each in its own `worker-measure-<label>` dir, under the runner's heavy lock like `worker_swift_test`. One table of
    per-step pages a minute (base, head, ratio), CPU %, loads, peak RSS, swap. Exit 0 measured; 2 could not run, with no figure. (exit code, text)."""
    base = base or f"origin/{client.land_branch(root)}"
    if not steps or any(s not in MEASURE_STEPS for s in steps) or pages < 1 or base.startswith("-"):
        return 2, f"REFUSED: --steps from {','.join(MEASURE_STEPS)} and --pages at least 1, --base not an option"
    if not cfg.worker_test_remote or not cfg.measure_folder:
        return 2, "REFUSED: no [check].worker_test_remote and measure_folder in the pinned rules"
    host, wait = cfg.worker_test_remote, f"WAITED {wait_min:g} min: {cfg.worker_test_remote} is busy (a train's Swift rung or another worker's run holds its lock); run it again later"
    cmd, figs, chip = _measure_script(cfg, steps, pages), {}, ""
    with tempfile.TemporaryDirectory(prefix="worker-measure-") as tmp:
        try:
            _export_ref(root, base, tmp)
        except (RuntimeError, subprocess.CalledProcessError) as e:
            return 2, f"COULD NOT RUN: the base tree {base} is not readable: {e}"
        for label, src in (("base", tmp), ("head", str(root))):
            try:
                r = _remote_build(src, replace(cfg, build_remote=host, build_tree=""), cmd, f"{MEASURE}-{label}", reuse=False, timeout_s=cfg.build_timeout_s, lock_wait_s=wait_min * 60)
            except TimeoutError:
                return 2, wait
            if r is None:
                return 2, f"COULD NOT RUN: {host} is not reachable"
            if r.get("lock_busy"):
                return 2, wait
            row = (r.get("results") or [{}])[0]
            if r.get("remote_env_red") or not r["ok"]:
                return 2, f"COULD NOT RUN on {host}: {env_red_why(row)} (log {row.get('log', '-')})"
            chip, figs[label] = _measure_parse(row.get("stdout_tail") or "")
    lost = [f"{s} on the {lb}" for s in steps for lb in ("base", "head") if s not in figs[lb]]
    if lost:
        return 2, f"NOT GREEN: no pages were measured for {', '.join(lost)}: no figure (a measurement that did not happen is not green)"
    lines = [f"MEASURED {pages} pages of {cfg.measure_folder} on {host} ({chip}); base {base}", "",
             "| step | base pages/min | head pages/min | ratio | CPU % base/head | loads base/head | peak RSS MB | swap MB |", "|---|---|---|---|---|---|---|---|"]
    for s in steps:
        b, h = figs["base"][s], figs["head"][s]
        lines.append(f"| {s} | {b['pages_per_min']} | {h['pages_per_min']} | x{h['pages_per_min'] / b['pages_per_min']:.2f} | {b['cpu_pct']}/{h['cpu_pct']} | "
                     f"{b['model_loads']}/{h['model_loads']} | {h['peak_rss_mb']} | {h['swap_mb']} |")
    return 0, "\n".join(lines)


def daily_builds(root, cfg: Config) -> list[tuple[str, dict | None]]:
    """#6390 (owner 2026-11-07): what the build rung does not compile (the iOS Simulator app, the Swift test target; the device iOS app is `build_ios`, #7183), built once a day on
    `[check].build_remote` from the stable tree at the loop's checkout, each with its own derived data there, under the same locks (each build
    takes the build lock anew, after any waiting train: #8091); a green key is reused. None for a name = it could not run there. Start/end rows."""
    if not cfg.build_remote:
        return []
    out, was, t0, builds = [], _KEY[0], time.time(), {**({"ios": tuple(cfg.build_ios)} if cfg.build_ios else {}), **cfg.daily_builds}
    _KEY[0] = was or "daily-builds"  # #7816: the build lock file names its holder
    journal.append("daily-builds", state="start", builds=list(builds), detail=f"the daily builds start: {', '.join(builds)}")
    try:
        for name, argv in builds.items():
            out.append((name, None) if daily_window.deferred(name, _train_waiting(_build_lock_path(cfg)), daily_window.host_row(runner_rows(), cfg.build_remote.partition(":")[0]), cfg.runner_max_load) else (name, daily_lock.hosted(root, cfg, name) or _remote_build(root, cfg, tuple(argv), name)))  # #8592: before each build, a deferral (None: not run today); an env red is kept; [ci].daily_hosted: GitHub
    finally:
        _KEY[0] = was
        journal.append("daily-builds", state="end", took_s=round(time.time() - t0), builds=[n for n, _ in out], freed_mb=daily_lock.drop_derived(cfg, [n for n, _ in out]))
    return [(n, None if r and r.get("lock_busy") else r) for n, r in out]  # #8728: a build whose lock wait ran out could not run there (None)

BUILD_YIELD_S, TRAIN_LINGER_S = 2.0, 15.0  # a lane's build rung that took the build lock while a train waits (or ran a rung under it TRAIN_LINGER_S ago, #8107) lets go and tries again BUILD_YIELD_S later


def _build_tree_path(cfg: Config) -> str:
    """The stable build tree of this Config: `[check].build_tree`; with `build_lock_per_runner` and a remote `build_remote`, one per build runner entry (`<build_tree>-<host-and-dir>`), so two builds on two entries never rewrite one tree (2026-12-06: two trains on the one tree failed on its index.lock)."""
    slug = re.sub(r"[^A-Za-z0-9]+", "-", cfg.build_remote).strip("-") if cfg.build_lock_per_runner and cfg.build_remote not in ("", "local") else ""
    return cfg.build_tree + (f"-{slug}" if slug and cfg.build_tree else "")


def _build_lock_path(cfg: Config) -> Path:
    """The file build_lock takes: `[check].build_lock`; with `build_lock_per_runner`, `<build_lock>.<the stable tree's name>`: one build at
    a time per build runner entry and tree (the Mac and iOS trees apart), each with its own `build-tree`, `derived` and heavy lock on the
    runner's gate dir. The plain file when no stable tree is named."""
    lp = Path(os.path.expanduser(cfg.build_lock))
    tree = _build_tree_path(cfg)
    return lp.with_name(f"{lp.name}.{Path(tree).name}") if cfg.build_lock_per_runner and tree and tree != cfg.build_tree else lp


def _build_busy(cfg: Config) -> set:
    """With `build_lock_per_runner`: the build runner entries whose build lock is held now (a build or a Swift run is on them)."""
    out = set()
    if not (cfg.build_lock_per_runner and cfg.build_lock):
        return out
    for h in dict.fromkeys((*cfg.build_remotes, *cfg.night_build_remotes, cfg.build_remote)):
        lp = _build_lock_path(replace(cfg, build_remote=h)) if h else None
        if lp is None or not lp.exists():
            continue
        with open(lp, "a") as f:
            try:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                out.add(h)
    return out


def _train_waiting(lp: Path) -> bool:
    """A train of a live process waits for the build lock (its `<lock>.train-<pid>-<thread>` file), or ran a rung under it less than TRAIN_LINGER_S ago (`-linger`, #8107); a dead process's file is removed."""
    for w in lp.parent.glob(lp.name + ".train-*"):
        try:
            os.kill(int(w.name.rsplit(".train-", 1)[1].split("-")[0]), 0)
            if not w.name.endswith("-linger") or time.time() - w.stat().st_mtime < TRAIN_LINGER_S:
                return True
        except (ValueError, ProcessLookupError):
            w.unlink(missing_ok=True)
        except PermissionError:
            return True
    return False


@contextlib.contextmanager
def build_lock(cfg: Config, train: bool | None = None, wait_s: float | None = None):  # noqa: D401 - see _build_lock_path for which file
    """local.train.build-lock-first: `[check].build_lock` held for one build. A merge train's build (its rung key starts `train `) says it waits first, so a lane's build rung that gets the lock meanwhile lets go at once and tries again: the train takes the next turn; #8107: for TRAIN_LINGER_S after it too. With `wait_s` (the Swift canary, #7274): a lock still held after that long is a TimeoutError, with no turn taken. A train's wait ends at its deadline (`TRAIN_LIMIT.at`) with a TimeoutError too (#7730)."""
    if not cfg.build_lock:
        yield
        return
    lp = _build_lock_path(cfg)
    lp.parent.mkdir(parents=True, exist_ok=True)
    train = str(_KEY[0]).startswith("train ") if train is None else train
    wait_s = (cfg.build_lock_wait_s or None) if wait_s is None and not train and str(_KEY[0]) != "daily-builds" else wait_s  # #8728: no limit of its own: [check].build_lock_wait_s (0 = none)
    with open(lp, "a") as f:
        with journal.waiting():  # #9096: a wait on the lock is the rung's life, not a stall
            if train and wait_s is None:
                try:
                    fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    fcntl.flock(f, fcntl.LOCK_UN)
                except BlockingIOError:  # #7816: say who holds it (daily-builds, another ladder), once, before the wait
                    holder = lp.read_text().strip() or "?"
                    journal.append("check", state="build-lock-wait", rung=str(_KEY[0]), holder=holder, detail=f"{_KEY[0]} waits for the build lock held by {holder}" + (" (the daily builds)" if "daily-builds" in holder else ""))
            if wait_s is not None:
                t0, said = time.time(), False
                while True:
                    try:
                        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                        if train or not (_train_waiting(lp) or daily_lock.due(lp)):  # #8107/#8091: nor a train, nor daily builds waiting FIRST_S
                            break
                        fcntl.flock(f, fcntl.LOCK_UN); raise BlockingIOError  # noqa: E702
                    except BlockingIOError:
                        said = said or (_train_waiting(lp) and (journal.append("check", state="build-lock-yield", rung="build", detail="a merge train waits for the build lock: it builds first") or True))  # the row is said once per wait, by whoever sees a train waiting
                        if time.time() - t0 >= wait_s:
                            journal.append("check", state="wait-expired", rung=str(_KEY[0]), holder=(h := lp.read_text().strip()[:80]), detail=f"{_KEY[0]}: the build lock held by {h} stayed held for {wait_s:g} s"); raise daily_lock.LockWaitExpired(f"the build lock stayed held for {wait_s:g} s") from None  # noqa: E702
                        time.sleep(min(1.0, BUILD_YIELD_S, wait_s / 4))
            elif train:
                want = lp.with_name(f"{lp.name}.train-{os.getpid()}-{threading.get_ident()}")
                want.write_text(str(_KEY[0]))
                at, t0 = getattr(TRAIN_LIMIT, "at", None), time.time()  # the wait ends in a build-lock-got row (#8107: the waits measured)
                try:
                    while True:  # #7730: a train rung waits no longer than the train's deadline (TRAIN_LIMIT.at), then a TimeoutError says why
                        try:
                            fcntl.flock(f, fcntl.LOCK_EX | (fcntl.LOCK_NB if at is not None else 0))
                            break
                        except BlockingIOError:
                            if time.time() >= at:
                                raise TimeoutError(f"could not get the build lock in {(time.time() - t0) / 60:.0f} min, before the train's deadline") from None
                            time.sleep(max(0.05, min(1.0, at - time.time())))
                finally:
                    want.unlink(missing_ok=True)
                journal.append("check", state="build-lock-got", rung=str(_KEY[0]), waited_s=round(time.time() - t0, 1), holder=lp.read_text().strip()[:80])
            else:
                said, daily = False, str(_KEY[0]) == "daily-builds"
                while True:
                    daily_lock.take(f, lp, _train_waiting) if daily else fcntl.flock(f, fcntl.LOCK_EX)  # #8091: the daily builds poll, in line; no limit set: wait as long as the holder runs
                    if not _train_waiting(lp) and (daily or not daily_lock.due(lp)):
                        break
                    fcntl.flock(f, fcntl.LOCK_UN); said = said or journal.append("check", state="build-lock-yield", rung="build", detail="a merge train waits for the build lock: it builds first") or True  # noqa: E702
                    time.sleep(BUILD_YIELD_S)
        f.truncate(0)  # who holds it, for the next one who waits (append mode: the write lands at the start of the emptied file)
        f.write(f"{os.getpid()} {_KEY[0] or threading.current_thread().name}")  # #8306
        f.flush()
        yield
        if train:  # #8107 (train 044159 waited about 50 of 55 min: checks' Swift runs took the lock between its rungs): its next rung goes first
            lp.with_name(f"{lp.name}.train-{os.getpid()}-linger").touch()


def build_lock_free(cfg: Config) -> bool:
    """No build holds `[check].build_lock` now (local.train.second-train-on-the-first: a second train starts only then)."""
    if not cfg.build_lock:
        return True
    if cfg.build_lock_per_runner and (hosts := tuple(h for h in _build_hosts(cfg) if h != "local")):  # #7762: a build runner entry with no build on it and no train waiting for it
        busy = _build_busy(cfg)
        return any(h not in busy and not _train_waiting(_build_lock_path(replace(cfg, build_remote=h))) for h in hosts)
    lp = Path(os.path.expanduser(cfg.build_lock))
    if not lp.exists():
        return True
    with open(lp, "a") as f:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            return False
    return not _train_waiting(lp)


@daily_lock.not_run_on_wait_expired
@_heavy("xcodebuild (the build rung)")
def _build_locked(root, changed: list[str], cfg: Config, cmd: tuple = (), name: str = "build") -> dict:
    cmd = cmd or tuple(cfg.build)
    with build_lock(cfg):  # ~ = the owner's own state dir (review 1 N3); the owner's process takes it, the build itself runs jailed
        src = _stable_build_tree(root, cfg) if cfg.build_tree else str(root)
        key = _build_key(src, cfg, cmd)
        if key and (hit := _build_results().get(key)):  # the same fichero/ tree, command and Xcode built green before: reused
            journal.append("check", state="build-reused", rung="build", detail=f"green at {hit.get('head', '?')[:9]} {hit.get('ts', '')}: {key[:12]}")
            return {"ok": True, "skipped": False, "results": [{"name": name, "ok": True, "exit_code": 0, "timed_out": False, "seconds": 0,
                                                               "stdout_tail": f"reused: the same build key built green at {hit.get('head', '?')[:9]}", "stderr_tail": "", "reused": key}]}
        log = journal.STATE / "build-logs" / f"{name}-{time.strftime('%Y%m%d-%H%M%S')}-{time.time_ns() % 10**9:09d}.log"  # only a red build writes it; ponytail: never rotated, prune by age if the dir grows
        r = _run(name, cmd, src, cfg.build_timeout_s, cfg, log=log)
        if not r["ok"] and BUILD_DB_LOCKED.search((r.get("stdout_tail") or "") + (r.get("stderr_tail") or "") + (r.get("errors") or "")):
            journal.append("check", state="retry", rung="build", detail="XCBuildData build.db was locked by another build in the same derived dir: re-run once")
            time.sleep(BUILD_RETRY_WAIT_S)
            r = {**_run(name, cmd, src, cfg.build_timeout_s, cfg, log=log.with_suffix(".retry.log")), "retried": True}
        if not r["ok"] and not r.get("timed_out") and cfg.build_tree and (dd := _derived_dir(cfg, cmd)) and not SOURCE_ERROR.search(r.get("errors") or ""):
            # an incremental red can be stale build state, not the code (memory: a stale incremental build): once more from a
            # clean derived dir, and the second result stands (manager 2026-11-03)
            journal.append("check", state="retry", rung="build", detail=f"an incremental build was red: {dd} cleared, built once more from clean")
            _clear_dir(dd)
            r = {**_run(name, cmd, src, cfg.build_timeout_s, cfg, log=log.with_suffix(".clean.log")), "retried": "clean"}
        if r["ok"] and key:
            _build_result_put(key, (_lines(src, "rev-parse", "HEAD") or [""])[0])
    return {"ok": r["ok"], "skipped": False, "results": [r]}


ROUTE_KEY = re.compile(r"^(GET|POST|PUT|PATCH|DELETE) (/\S*)$")
REASON_REF = re.compile(r"#\d+|\b[Ss]tep \d")


def _route_keys(api) -> set:
    """{"GET /path"} of an OpenAPI document's paths; empty when it is not a JSON object."""
    return {f"{m.upper()} {p}" for p, ops in (api.get("paths") or {}).items() for m in (ops or {})} if isinstance(api, dict) else set()


def known_gaps_added_only(repo, since: str, head: str, f: str, cfg: Config) -> str:
    """`guard-data-added-routes`: '' when `f` (a *_known_gaps.json of route keys) only gains entries whose key is a route in
    `[check].routes_file` at head and whose reason names an issue or a step; otherwise why not (the stop stays the manager's)."""
    if not f.endswith("_known_gaps.json") or not cfg.routes_file:
        return "not a known-gaps file, or no [check].routes_file"
    try:
        old = json.loads("\n".join(_lines(repo, "show", f"{since}:{f}") or ["x"]))
        new = json.loads("\n".join(_lines(repo, "show", f"{head}:{f}") or ["x"]))
        api = json.loads("\n".join(_lines(repo, "show", f"{head}:{cfg.routes_file}") or ["x"]))
    except ValueError:
        return "a file did not read as JSON at one of the heads"
    if not (isinstance(old, dict) and isinstance(new, dict) and isinstance(api, dict)) or any(not ROUTE_KEY.match(k) for k in old):
        return "not a dict keyed by routes"
    if removed := [k for k in old if k not in new]:
        return f"removes {removed[:3]}"
    if edited := [k for k in old if new[k] != old[k]]:
        return f"changes the text of {edited[:3]}"
    routes = _route_keys(api)
    for k in [k for k in new if k not in old]:
        if not ROUTE_KEY.match(k) or k not in routes:
            return f"{k!r} is not a route of the engine at head"
        if not isinstance(new[k], str) or not REASON_REF.search(new[k]):
            return f"{k!r} gives no issue (#N) or step in its reason"
    return ""

_TREE_GIT: contextvars.ContextVar[bool] = contextvars.ContextVar("build_tree_git", default=False)  # this thread holds the build-tree-git lock


def _stable_build_tree(root, cfg: Config) -> str:
    """`[check].build_tree`: ONE worktree of the engine repo at a fixed path (the jail's workroot), checked out at the scratch
    tree's head and cleaned, so xcodebuild's records (absolute paths) match the last build and it compiles only what changed
    (2026-11-03: every ladder built in a new path, median 8.5 min for any change). Only the build rung and build-check use it,
    under the build and heavy locks; never the owner's own Xcode derived data."""
    if cfg.build_lock_per_runner and not _TREE_GIT.get():  # #7762: the trees are several now; `worktree add` beside a checkout in one repo is not safe
        token = _TREE_GIT.set(True)
        try:
            with journal.Lock("build-tree-git", what=f"the stable build tree of {cfg.build_remote or 'this Mac'}"):
                return _stable_build_tree(root, cfg)
        finally:
            _TREE_GIT.reset(token)
    sha = (_lines(root, "rev-parse", "HEAD") or [""])[0]
    common = (_lines(root, "rev-parse", "--path-format=absolute", "--git-common-dir") or [""])[0]
    repo = str(Path(common).parent) if common.endswith("/.git") else common
    tree = Path(git_locks.ready_build_tree(_build_tree_path(cfg)))  # #8672: the lock a stopped train left is cleared before the checkout
    if not (tree / ".git").exists():
        tree.parent.mkdir(parents=True, exist_ok=True)
        _git(repo, "worktree", "prune")
        r = _git(repo, "-c", "core.hooksPath=/dev/null", "worktree", "add", "--detach", "-q", str(tree), sha, timeout_s=SCRATCH_CHECKOUT_S)
        if not r["ok"]:
            raise RuntimeError(f"build tree failed: {r['stderr_tail']}")
        os.chmod(tree, 0o755)
    else:
        for args in (("-c", "core.hooksPath=/dev/null", "checkout", "-q", "--detach", "-f", sha), ("clean", "-fdxq")):
            r = _git(str(tree), *args)
            if not r["ok"]:
                raise RuntimeError(f"build tree {' '.join(args[-3:])} failed: {r['stderr_tail']}")
    return str(tree)


def _derived_dir(cfg: Config, cmd: tuple = ()) -> str:
    """The build's `-derivedDataPath`, only when it lies under the build tree's own parent (the jail's workroot): never a path
    the owner's Xcode or app uses, never one a clear could reach outside the workroot. '' = no clean retry."""
    b = list(cmd or cfg.build)
    d = b[b.index("-derivedDataPath") + 1] if "-derivedDataPath" in b[:-1] else ""
    if not d or not cfg.build_tree:
        return ""
    root = Path(cfg.build_tree).resolve().parent
    return d if Path(d).resolve().is_relative_to(root) and Path(d).resolve() != root else ""


def _clear_dir(d: str) -> None:
    """The derived dir's contents removed, as the jail user who wrote them (the dir itself stays)."""
    run_command("clean-derived", ["/bin/sh", "-c", f'rm -rf "{d}"/* "{d}"/.[!.]* 2>/dev/null; true'], "/", 600)


_XCODE: list = []


def _build_key(tree, cfg: Config, cmd: tuple = ()) -> str:
    """What a build reads: the tree hash of each [check].build_paths dir, the build command, and the Xcode version. A harness
    change never reuses a Swift result across a different tree hash; '' = no key (nothing is reused)."""
    trees = [(_lines(tree, "rev-parse", f"HEAD:{p.rstrip('/')}") or [""])[0] for p in cfg.build_paths]
    if not all(trees):
        return ""
    if not _XCODE:
        try:
            _XCODE.append(subprocess.run(["xcodebuild", "-version"], capture_output=True, text=True, timeout=60).stdout.strip())
        except (OSError, subprocess.TimeoutExpired):
            _XCODE.append("")
    return hashlib.sha256(json.dumps([trees, list(cmd or cfg.build), _XCODE[0]]).encode()).hexdigest()


def _build_results() -> dict:
    f = journal.STATE / "build-results.json"
    try:
        return json.loads(f.read_text()) if f.is_file() else {}
    except ValueError:
        return {}


def _build_result_put(key: str, head: str) -> None:
    """A GREEN build's key, owner-side (a red never counts from the cache: it always builds). Kept to the last 200."""
    with journal.Lock("build-results"):
        d = _build_results()
        d[key] = {"head": head, "ts": time.strftime("%Y-%m-%dT%H:%M:%S")}
        f = journal.STATE / "build-results.json"
        tmp = f.with_suffix(".tmp")
        tmp.write_text(json.dumps(dict(list(d.items())[-200:])))
        tmp.replace(f)

def _git_argv(root, args) -> list[str]:
    """git with hooks, fsmonitor, every filter driver and external diff the repo's own config names switched off
    (review 2 B2: a worker's .git/config must run no code at checkout or diff)."""
    r = subprocess.run(["git", "config", "--local", "--name-only", "--get-regexp", r"^filter\."], cwd=str(root),
                       capture_output=True, text=True, env=_git_env())
    names = {k.split(".")[1] for k in r.stdout.split() if k.count(".") >= 2}
    off = ["-c", "core.hooksPath=/dev/null", "-c", "core.fsmonitor=false", "-c", "diff.external=",
           "-c", "core.attributesFile=/dev/null", "-c", "safe.directory=*"]  # #6507: the jail user's tree, read as the owner with the global config off
    for n in sorted(names):
        off += ["-c", f"filter.{n}.smudge=", "-c", f"filter.{n}.clean=", "-c", f"filter.{n}.process=",
                "-c", f"filter.{n}.required=false"]
    return ["git", *off, *args]


def _git_env() -> dict:
    return {"PATH": os.environ.get("PATH", ""), "HOME": tempfile.gettempdir(), "GIT_CONFIG_GLOBAL": "/dev/null",
            "GIT_CONFIG_SYSTEM": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1", "GIT_ATTR_NOSYSTEM": "1"}


def _git(root, *args, timeout_s: float = 60) -> dict:
    return run_command("git", _git_argv(root, args), root, timeout_s, _git_env(), as_jail=False)  # the engine's own repo


def _lines(root, *args) -> list[str] | None:
    """git stdout, whole (the typed result's tail is capped); None on failure."""
    r = subprocess.run(_git_argv(root, args), cwd=str(root), capture_output=True, text=True, env=_git_env())
    return r.stdout.splitlines() if r.returncode == 0 else None


def _changes(root, since: str, head: str, *extra: str) -> list[tuple[str, str, str]]:
    """[(status, new mode, path)] of since...head, NUL-separated so no path is ever quoted or split (review 4 B6)."""
    r = subprocess.run(_git_argv(root, ["diff", "--raw", "-z", "--no-renames", "--no-abbrev", *extra, f"{since}...{head}"]),
                       cwd=str(root), capture_output=True, env=_git_env())
    if r.returncode:
        return []
    tok = r.stdout.decode("utf-8", "surrogateescape").split("\0")
    out = []
    for i in range(0, len(tok) - 1, 2):
        meta = tok[i].lstrip(":").split()
        if len(meta) >= 5:
            out.append((meta[4][0], meta[1], tok[i + 1]))
    return out


def _bound_excluded(path: str, cfg: Config) -> bool:
    """A path the diff bound leaves out: `[check].generated`, a `Generated/` folder, `*.generated.*`, or a `[check].bound_exclude` glob."""
    parts = path.split("/")
    return (path in cfg.generated or "Generated" in parts[:-1] or ".generated." in parts[-1]
            or any(fnmatch.fnmatchcase(path, g) for g in cfg.bound_exclude))


def diff_bound(root, since: str, head: str, cfg: Config, maintainer: bool = False) -> dict:
    """The diff since the item's start stays inside a size bound (files and added+removed lines). A maintainer batch is
    not bound (owner 2026-11-02: the bound is for a jailed worker's range; review splits a big batch by size); its row
    still shows the size. ponytail: a size bound only; a per-folder scope bound if workers wander."""
    out = _lines(root, "diff", "--numstat", f"{since}...{head}")
    if out is None:
        return {**_git(root, "diff", "--numstat", f"{since}...{head}"), "name": "diff-bound"}
    r = _git(root, "rev-parse", "--short", head)  # a typed shell of the result
    rows = [ln.split("\t") for ln in out if ln.count("\t") == 2]
    skipped = [r for r in rows if _bound_excluded(r[2], cfg)]  # generated output and contract snapshots are not the step's own work
    rows = [r for r in rows if r not in skipped]
    skipped_lines = sum(int(a) + int(d) for a, d, _ in skipped if a.isdigit() and d.isdigit())
    lines = sum(int(a) + int(d) for a, d, _ in rows if a.isdigit() and d.isdigit())
    note = f" (+{len(skipped)} generated files, {skipped_lines} lines, not counted)" if skipped else ""
    msg = ""
    if len(rows) > cfg.max_files:
        msg = f"diff bound: {len(rows)} files, over {cfg.max_files}{note}"
    elif lines > cfg.max_lines:
        msg = f"diff bound: {lines} lines, over {cfg.max_lines}{note}"
    if maintainer:
        return {**r, "name": "diff-bound", "ok": True, "stdout_tail": f"maintainer batch, not bound: {len(rows)} files, {lines} lines{note}", "stderr_tail": ""}
    return {**r, "name": "diff-bound", "ok": not msg, "stdout_tail": f"{len(rows)} files, {lines} lines{note}", "stderr_tail": msg}


def data_only(root, since: str, head: str, f: str) -> bool:
    """A test file on base whose test functions are all unchanged at head (only module-level data, such as a registration
    set, changed): it owes no red, since its tests are the ones already there (manager 2026-11-02, #6325's OWNER_ONLY_GETS)."""
    def defs(rev):
        t = "\n".join(_lines(root, "show", f"{rev}:{f}") or [])
        try:
            tree = ast.parse(t)
        except SyntaxError:
            return None
        # every top-level function and class (a class with its methods), not only test_*: a changed fixture or helper can hollow
        # a test out while the test functions look unchanged (review 2026-11-02); module-level data is what may differ
        return [ast.dump(n) for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))]
    old, new = defs(since), defs(head)
    return bool(old) and old == new


CHECK_LINE = re.compile(r"\bassert\b|\braises\(|\bfail\(")
TEST_DEF = re.compile(r"^\s*(?:async )?def test_\w+")


def pure_moves(root, since: str, head: str) -> dict[str, str]:
    """{new path: old path} of each file the range renames with its content unchanged (`git diff -M100%`: R100 only); {} on failure.
    A moved test passes on base where its old copy already runs: that proves nothing and owes nothing (`red-on-base-pure-move`)."""
    out = {}
    for ln in _lines(root, "diff", "-M100%", "--name-status", "--diff-filter=R", f"{since}...{head}") or []:
        parts = ln.split("\t")
        if len(parts) == 3 and parts[0] == "R100":
            out[parts[2]] = parts[1]
    return out


def trim_only(root, since: str, head: str, f: str) -> bool:
    """`red-on-base-trim-only`: a test file on base whose diff adds no check line (assert, raises, fail) and no new test
    function (as many `def test_` added as removed: a rename) can only have lost checks, so it proves nothing on base either way."""
    if not _git(root, "cat-file", "-e", f"{since}:{f}")["ok"]:
        return False  # a new file is never trim-only
    diff = _lines(root, "diff", "--no-ext-diff", "--unified=0", f"{since}...{head}", "--", f)  # diff.external= is off: a patch needs --no-ext-diff
    if diff is None:
        return False  # unreadable: fail closed, the red stays owed
    added = [ln[1:] for ln in diff if ln.startswith("+") and not ln.startswith("+++")]
    removed = [ln[1:] for ln in diff if ln.startswith("-") and not ln.startswith("---")]
    return (not any(CHECK_LINE.search(a) for a in added)
            and sum(bool(TEST_DEF.match(a)) for a in added) <= sum(bool(TEST_DEF.match(r)) for r in removed))


TIMEOUT_NUM = re.compile(r"(\btimeout\w*\s*=\s*|\.timeout\(\s*)\d+(?:\.\d+)?")
TIMEOUT_LINE = re.compile(r"^\s*@pytest\.mark\.timeout\([^)]*\)\s*(#.*)?$")
COMMENT_LINE = re.compile(r"^\s*(#.*)?$")


def timeout_only(root, since: str, head: str, f: str) -> bool:
    """`red-on-base-timeout-only`: a test file on base whose every changed line is a comment, a whole `@pytest.mark.timeout(...)` line,
    or the same line with only its timeout numbers changed. Anything else (a new assert, a call, a changed argument) keeps the red."""
    if not _git(root, "cat-file", "-e", f"{since}:{f}")["ok"]:
        return False  # a new file is never timeout-only
    diff = _lines(root, "diff", "--no-ext-diff", "--unified=0", f"{since}...{head}", "--", f)
    if diff is None:
        return False  # unreadable: fail closed
    # per hunk, in order, indentation kept (review 106: sorted and stripped, a moved or re-indented assert read as timeout-only)
    hunks: list[tuple[list[str], list[str]]] = []
    for ln in diff:
        if ln.startswith("@@"):
            hunks.append(([], []))
        elif hunks and ln.startswith("-") and not ln.startswith("---"):
            hunks[-1][0].append(ln[1:])
        elif hunks and ln.startswith("+") and not ln.startswith("+++"):
            hunks[-1][1].append(ln[1:])

    def norm(lines):
        return [TIMEOUT_NUM.sub(r"\1N", ln).rstrip() for ln in lines if not (COMMENT_LINE.match(ln) or TIMEOUT_LINE.match(ln))]
    return bool(hunks) and all(norm(old) == norm(new) for old, new in hunks)


def deleted_modules(root, since: str, head: str, cfg: Config) -> set[str]:
    """The DOTTED module paths of non-test Python files this diff deletes: repo-relative and relative to each [check].python_path
    root (`fichero-builder/fichero_builder/watch.py` is `fichero_builder.watch`), never a bare file name (review -72: a deleted
    `api/routes/ai/models.py` must not excuse tests of `fichero_builder.models`)."""
    out = set()
    for _s, _m, f in _changes(root, since, head, "--diff-filter=D"):
        if not f.endswith(".py") or any(fnmatch.fnmatch(Path(f).name, g) for g in cfg.test_globs):
            continue
        out.add(f[:-3].replace("/", "."))
        for r in cfg.python_path:
            if f.startswith(r.rstrip("/") + "/"):
                out.add(f[len(r.rstrip("/")) + 1:-3].replace("/", "."))
    return out


def _bindings(tree) -> dict:
    """{name the file binds: the full dotted module it is}, for `import m`, `import a.b as m`, `from a.b import m [as y]`; a relative
    import or `import a.b` (which binds only `a`) maps to no module, so it never matches a deleted one."""
    out = {}
    for n in tree.body:
        if isinstance(n, ast.Import):
            for a in n.names:
                if a.asname:
                    out[a.asname] = a.name
                elif "." not in a.name:
                    out[a.name] = a.name
        elif isinstance(n, ast.ImportFrom) and not n.level and n.module:
            for a in n.names:
                out[a.asname or a.name] = f"{n.module}.{a.name}"
    return out


def _uses(fn, bound: dict) -> set:
    """The full dotted modules a function calls through `m.<attr>` (a local variable named like a module is not the module)."""
    return {bound[x.value.id] for x in ast.walk(fn) if isinstance(x, ast.Attribute) and isinstance(x.value, ast.Name) and x.value.id in bound}


def weakened_by_a_deleted_module(root, since: str, head: str, f: str, gone: set[str], judge=None) -> bool:
    """`weakened-tests-of-a-deleted-module`, kept narrow on purpose (reviews -63, -65, -67: every counting rule had a way round it):
    a changed test file is excused only when its head IS its base with whole top-level test functions removed, each of which called
    a module this diff deletes (imports may change); a deleted test file only when every test in it called one. A cut inside a
    surviving test, any change to a class, a helper or a marker, or anything else: refused as before, for the manager."""
    if not gone and judge is None:
        return False
    uses_gone = judge or (lambda n, imp: bool(_uses(n, imp) & gone))
    try:
        old = ast.parse("\n".join(_lines(root, "show", f"{since}:{f}") or []))
        alive = _git(root, "cat-file", "-e", f"{head}:{f}")["ok"]
        new = ast.parse("\n".join(_lines(root, "show", f"{head}:{f}") or [])) if alive else None
    except SyntaxError:
        return False
    imported = _bindings(old)
    if new is None:
        tests = [n for n in ast.walk(old) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith("test_")]
        return bool(tests) and all(uses_gone(n, imported) for n in tests)
    is_test = lambda n: isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith("test_")  # noqa: E731
    kept = {n.name for n in new.body if is_test(n)}
    removed = [n for n in old.body if is_test(n) and n.name not in kept]
    body = lambda tree, drop=(): [ast.dump(n) for n in tree.body if not isinstance(n, (ast.Import, ast.ImportFrom)) and n not in drop]  # noqa: E731

    def names(tree) -> set:  # every imported name with what it is bound to: an `import mod` swapped for a mock is a change (review -70)
        return {(type(n).__name__, getattr(n, "module", None) or "", a.name, a.asname or "") for n in tree.body
                if isinstance(n, (ast.Import, ast.ImportFrom)) for a in n.names}
    dropped = {x for x in names(old) - names(new) if (f"{x[1]}.{x[2]}" if x[0] == "ImportFrom" else x[2]) in gone}  # only the deleted module's own import may go
    imports_ok = names(new) == names(old) - dropped
    return bool(removed) and imports_ok and all(uses_gone(n, imported) for n in removed) and body(new) == body(old, removed)


ROUTE_DECORATOR = re.compile(r"@\w+(?:\.\w+)*\.(?:get|post|put|patch|delete|route|websocket)\(\s*[\"'](/[^\"']*)[\"']")


def deleted_code(root, since: str, head: str, cfg: Config) -> tuple[set[str], list[re.Pattern]]:
    """(the dotted names `<module>.<symbol>` of the top-level defs and classes, and the route patterns, that non-test Python files
    lose in this diff: a deleted file loses all of its own, a changed one the ones its head no longer has). A route with no literal
    segment (`/{id}`) is left out: it would match any path."""
    syms: set[str] = set()
    routes: list[re.Pattern] = []
    for _s, _m, f in _changes(root, since, head, "--diff-filter=MD"):
        if not f.endswith(".py") or any(fnmatch.fnmatch(Path(f).name, g) for g in cfg.test_globs):
            continue
        try:
            old = "\n".join(_lines(root, "show", f"{since}:{f}") or [])
            new = "\n".join(_lines(root, "show", f"{head}:{f}") or [])
            lost = ({n.name for n in ast.parse(old).body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))}
                    - {n.name for n in ast.parse(new).body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))})
        except SyntaxError:
            continue
        mods = {f[:-3].replace("/", ".")} | {f[len(r.rstrip("/")) + 1:-3].replace("/", ".") for r in cfg.python_path if f.startswith(r.rstrip("/") + "/")}
        syms |= {f"{m}.{n}" for m in mods for n in lost}
        for r in set(ROUTE_DECORATOR.findall(old)) - set(ROUTE_DECORATOR.findall(new)):
            if re.search(r"/[^/{}]+", r):
                routes.append(re.compile("(?:^|/)" + re.sub(r"\\\{[^/]*?\\\}", "[^/]+", re.escape(r.strip("/"))) + "/?$"))
    return syms, routes


def repo_tops(root, since: str, cfg: Config) -> set[str]:
    """First names of the importable code in the repo at base: the top-level folders and each [check].python_path root's children."""
    out = set()
    for r in ("", *cfg.python_path):
        for n in _lines(root, "ls-tree", "--name-only", f"{since}:{r.rstrip('/')}" if r else since) or []:
            out.add(n[:-3] if n.endswith(".py") else n)
    return out


def code_judge(root, since: str, cfg: Config, gone: set[str], routes: list[re.Pattern]):
    """`weakened-tests-of-a-deleted-module`'s second leg: a removed test is excused when every repo-imported name it uses is a deleted
    module or symbol (or inside one) and every `/path` string it names is a deleted route, with at least one of them."""
    tops = repo_tops(root, since, cfg)

    def judge(fn, imported: dict) -> bool:
        used = {imported[x.id] for x in ast.walk(fn) if isinstance(x, ast.Name) and x.id in imported} | _uses(fn, imported)
        used = {u for u in used if u.split(".")[0] in tops}
        named = {c.value.split("?")[0] for c in ast.walk(fn) if isinstance(c, ast.Constant) and isinstance(c.value, str)
                 and c.value.startswith("/") and " " not in c.value}
        return bool(used or named) and all(u in gone or any(u.startswith(g + ".") for g in gone) for u in used) \
            and all(any(rx.search(n) for rx in routes) for n in named)
    return judge


def _MINE_ROOTS() -> set:
    if not hasattr(_MINE, "roots"):
        _MINE.roots = set()
    return _MINE.roots


def _in_thread(shipped: set, key: str, fn, *a, slot: int = 0):
    """`fn` in a helper thread: the remote copies it ships are recorded in `shipped`, for the calling ladder's thread to drop."""
    _MINE.roots = shipped
    _KEY[0] = key  # the ladder's key: cancel_requested() reads it, so a superseded check stops this run too
    SLOT[0] = slot  # the ladder's runner order
    return fn(*a)


def swift_only_new_tests(root, since: str, head: str, cfg: Config) -> list[str]:
    """red-on-base-swift-tests-to-train: the test files the diff adds or changes when every one is a Swift file under [check].swift_test_dir;
    else []. Changed counts too (2026-12-01, designer-ready-7186: a step that only edited Swift tests was asked as needing approval)."""
    if not cfg.swift_test_dir:
        return []
    under = cfg.swift_test_dir.rstrip("/") + "/"
    added = [n for n in _lines(root, "diff", "--name-only", "--diff-filter=AM", f"{since}...{head}") or []
             if n.startswith(under) or any(fnmatch.fnmatch(Path(n).name, g) for g in cfg.test_globs)]
    return added if added and all(n.startswith(under) and n.endswith(".swift") for n in added) else []


def base_skip(root, since: str, head: str, f: str, cfg: Config, have: set, moved: dict) -> tuple[str, str] | None:
    """Why red-on-base runs no base pass for changed test `f`, as (auto rule to journal or "", detail); None when it owes a red: a pure
    move, or (unless it is Already built) a data-only, trim-only or timeout-only change. The rung and the hosted Python rung share it."""
    if f in moved:  # 2026-11-25, app-bugs nightly-green-1 (alert 1932): 11 tests moved whole into the mirroring folder
        return "red-on-base-pure-move", f"a pure move of {moved[f]} (R100): passing on base is expected; it runs green on head"
    if f in have:
        return None
    if data_only(root, since, head, f):
        return "", ""
    if "red-on-base-trim-only" in cfg.auto and trim_only(root, since, head, f):
        return "red-on-base-trim-only", "adds no check and no new test: no red owed; it runs green on head"
    if "red-on-base-timeout-only" in cfg.auto and timeout_only(root, since, head, f):
        return "red-on-base-timeout-only", "only timeout numbers, timeout marks or comments changed: no red owed; it runs green on head"
    return None


def red_on_base(root, since: str, head: str, files: list[str], cfg: Config = Config(), timeout_s: float = 1800,  # noqa: B008
                head_tree=None, also_green: tuple = (), approve_red: bool | tuple = False) -> dict:
    """The failing run: each changed test file, copied onto a scratch tree at `since`, must FAIL there on its
    own, and all must PASS at `head`. A test that passes on base proves nothing."""
    root = Path(root)

    approved: list[str] = []
    not_red: list[str] = []  # every file that passes on base goes in ONE alert (2026-11-25, app-bugs nightly-green-1: three files,
    # three approves at one head, a ladder each, because the rung stopped at the first)

    def red(msg: str) -> dict | None:  # the manager's approve (an alert) records the refusal and goes on to the green run
        # True: every refusal; a tuple: only one naming an approved test file (an approve binds to the tests its alert named)
        # 2026-11-22: a refusal naming no test file ("no test file changed", a red run naming only a report) is excused by any
        # approve at this head; a tuple of files only narrows refusals that name files (kg-conf conf-2 looped on the same sha)
        names_a_test = bool(re.search(r"[\w./-]+\.py\b", msg))
        if approve_red is True or (isinstance(approve_red, tuple) and (not names_a_test or any(t in msg for t in approve_red))):
            approved.append(msg)
            return None
        return {"name": "red-on-base", "argv": [], "exit_code": 1, "ok": False, "timed_out": False, "seconds": 0,
                "stdout_tail": "", "stderr_tail": msg + "\nneeds-approval"}
    swift = swift_only_new_tests(root, since, head, cfg) if cfg and "red-on-base-swift-tests-to-train" in cfg.auto else []
    if swift:
        journal.append("auto", rule="red-on-base-swift-tests-to-train", head=head, files=swift,
                       detail=f"the new tests are Swift only ({', '.join(swift)[:300]}): the merge train's Swift tests judge; a changed Python test still owes its red")
    if not files and not swift and (r := red("no test file changed: a source change needs a test (red on base, green on the branch)")):
        return r
    sha = _git(root, "rev-parse", head)["stdout_tail"].strip()  # `HEAD` inside the scratch tree would be `since`
    since_sha = _git(root, "rev-parse", since)["stdout_tail"].strip()
    if not since_sha:  # infra, never a code verdict: an approve would skip the proof (manager 2026-11-07, alert 416)
        raise RuntimeError(f"scratch tree failed: could not make the base tree at {since[:9]}: no such commit")
    base = _new_tree(root, since_sha, True, checkout_sha=sha, checkout_files=tuple(files), since=since_sha)  # lazy: a runner makes it
    # the head's green run and the base runs go at once, each from its own shipped copy (its own gate dir): 2026-11-24 throughput
    # review, the two ran in a row. The base runs take the runners after the head run's (_runners_for_base); one runner's heavy lock
    # still lets one pytest at a time there.
    # The pool's exit waits for the head run, so a refusal returns with no run left going.
    shipped = _MINE_ROOTS()  # the head thread records its remote copies here: this thread's set, dropped when the ladder ends
    pool = ThreadPoolExecutor(max_workers=1)
    if files or also_green:  # the base runs wait for the head run's pick (or its end) before choosing a runner
        HEAD_PICK[_KEY[0]] = [threading.Event(), ""]
    here_f = pool.submit(_in_thread, shipped, _KEY[0], green_runs, head_tree or root, files, also_green, cfg, timeout_s, slot=SLOT[0]) if files or also_green else None
    if here_f:
        here_f.add_done_callback(lambda _f, h=HEAD_PICK[_KEY[0]]: h[0].set())
    try:
        have = already_built_files(root, since, head, cfg)  # a proving test of a behaviour already there passes on base by design
        data_skipped: set[str] = set()
        moved = pure_moves(root, since, head) if "red-on-base-pure-move" in cfg.auto else {}
        need = []
        for f in files:
            if (skip := base_skip(root, since, head, f, cfg, have, moved)) is not None:  # its tests are base's own; they run in the green run
                if skip[0]:
                    journal.append("auto", rule=skip[0], head=sha, file=f, detail=skip[1])
                data_skipped.add(f)  # a source change still owes a red from some other test
                continue
            need.append(f)
        for f, (passed, r) in _base_runs(base, need, cfg, timeout_s).items():
            if f in have and not passed and (x := red(f"{f} says Already built but fails on base at {since[:9]}: it owes a red like any test")):
                return x
            if f not in have and passed:
                # 2026-11-06 (lane-sharing batch-27): a NOT RED that did not reproduce, and nothing said where or how the base ran: the
                # refusal names the runner, the base tree and pytest's last lines, and one `red-on-base-base` row keeps the whole tail
                where = r.get("remote") or "here"
                tail = " | ".join(ln.strip() for ln in (r.get("stdout_tail") or "").splitlines()
                                  if ln.strip() and not ln.startswith(FILE_RESULT_PREFIX))[-300:]  # the report names the other files
                journal.append("red-on-base-base", head=sha, since=since, file=f, runner=where, tree=base, stdout_tail=(r.get("stdout_tail") or "")[-3000:])
                if (x := red(f"NOT RED ON BASE: {f} passes at {since[:9]}, so it proves nothing (base ran on {where}, tree {base}: {tail})")):
                    not_red.append(x["stderr_tail"].removesuffix("\nneeds-approval"))
        if not_red and (x := red("\n".join(not_red))):  # each line names an unapproved file: still refused
            return x
        changed = _lines(root, "diff", "--name-only", f"{since}...{head}") or []
        source = [n for n in changed if not any(fnmatch.fnmatch(Path(n).name, g) for g in cfg.test_globs) and (not cfg.red_paths or n.startswith(cfg.red_paths))]
        if source and files and set(files) <= have | data_skipped and (x := red(
                f"{source[0]} changed and every changed test says Already built" + (" or changes only module data" if data_skipped else "")
                + ": the change owes a red")):
            return x  # a data-only edit to an existing test excuses no source change (review 2026-11-02)
        here = here_f.result() if here_f else _skipped("red-on-base")
        if not here.get("ok") and not here.get("timed_out"):
            here = _judge_head_red(here, base, head_tree or root, files, also_green, cfg, timeout_s, since, sha)
        return {**here, "name": "red-on-base", **({"stdout_tail": "approved by the manager: " + "; ".join(approved) + "\n" + here.get("stdout_tail", "")} if approved else {})}
    finally:
        pool.shutdown(wait=True)
        HEAD_PICK.pop(_KEY[0], None)
        drop_tree(root, base)


BASE_REDS_FILE = "pytest-base-reds.json"  # {pytest id: {"first_seen", "line", "base"}}; the train's base-reds.json is Swift only and is never written here


def _failing_ids(row: dict) -> list[str]:
    """The failing test ids pytest's own `FAILED|ERROR path::case` summary lines name, over every run of a row."""
    from . import ci
    return ci.failing("\n".join(x.get("stdout_tail") or "" for x in row.get("runs") or [row]))


def _no_case_exit(row: dict) -> bool:
    """A non-zero exit whose pytest summary counts passes only: no FAILED or ERROR line and no failed/error count (the known-broken
    footer, an rm_rf warning). A collection error or a run with no summary at all is NOT this: it is a red."""
    out = (row.get("stdout_tail") or "") + (row.get("stderr_tail") or "")
    return bool(re.search(r"\b\d+ passed\b", out)) and not re.search(r"^(?:FAILED|ERROR) |\b\d+ (?:failed|errors?)\b|ERROR collecting", out, re.M)


def _keep_base_reds(ids: list[str], since: str, line: str | Callable[[str], str], plan: str = "", file: str = BASE_REDS_FILE) -> list[str]:
    """Record `ids` as red on the base (`line`: their failure line, or a function of the id); returns the ids that were not in `file` before.
    `plan` (the nightly's tip run) names the test plan the case failed in."""
    with journal.Lock("base-reds"):
        f = journal.STATE / file
        try:
            d = json.loads(f.read_text())
        except (OSError, ValueError):
            d = {}
        new = [c for c in ids if c not in d]
        for c in new:
            d[c] = {"first_seen": time.time(), "line": line(c) if callable(line) else line, "base": since, **({"plan": plan} if plan else {})}
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps(d, indent=1))
        return new


def _tree_ids(tree, ids: list[str], whole: tuple) -> dict[str, str]:
    """{failing id: the same id from the tree root}. A whole-tests run names its ids from its package (the tests dir's parent,
    `whole_tests_rung`) or from the tests dir itself when the package has no pytest config, so the engine-shaped base run from the
    root found none of them (exit 4) and every whole-tests red was NOT RUN. An id found under no package stays as named."""
    root, out = Path(tree), {}
    dirs = ("", *(str(Path(d).parent) for d in whole if not d.endswith(".py")), *(d for d in whole if not d.endswith(".py")))  # a package without its own pytest config roots at the tests dir itself
    for i in ids:
        f, sep, case = i.partition("::")
        pre = next((p for p in dirs if (root / p / f).is_file()), "")
        out[i] = (str(Path(pre) / f) + sep + case) if pre else i
    return out


def _judge_head_red(here: dict, base, head_tree, files: list[str], whole: tuple, cfg: Config, timeout_s: float, since: str, sha: str) -> dict:
    """A red head run judged by its failing test ids (never the output tail). Exit non-zero with no failing id: rerun once, then NOT RUN
    with the exit status. Failing ids that all fail on base too (the base run is the ids themselves, on the base tree) are a `base-red`
    row and base-reds.json, and the head runs again without them, so a head-only failure behind them still shows. Any head-only id is a
    plain red naming N on head, M of them on base, the ids: no approve action. A whole-tests run names its ids from its package (the
    tests dir's parent), so the base run gets them placed in the tree first (`_tree_ids`)."""
    left_out: list[str] = []
    seen: list[str] = []
    on_base: set[str] = set()
    try:
        for _ in range(10):  # each round leaves out more base reds; a suite of more is not this rung's to clear
            ids = _failing_ids(here)
            if not ids:
                if not _no_case_exit(here):
                    return here
                journal.append("check", state="retry", rung="red-on-base", detail=f"pytest exit {here.get('exit_code')} with no failing case: re-run once")
                here = green_runs(head_tree, files, whole, cfg, timeout_s)
                ids = _failing_ids(here)
                if here.get("ok") and not ids:
                    break
                if not ids:
                    if not _no_case_exit(here):
                        return here
                    why = f"pytest exited {here.get('exit_code')} twice with no failing test case (a banner or a warning is not a result)"
                    journal.append("check", state="not-run", rung="red-on-base", reason="no failing case", detail=why)
                    return {**here, "ok": True, "not_run": True, "skipped": False, "stdout_tail": f"NOT RUN: {why}", "stderr_tail": ""}
            seen += [i for i in ids if i not in seen]
            BASE_RUN[0] = True
            try:
                placed = _tree_ids(base, ids, whole)
                b = pytest_rung(base, list(placed.values()), cfg, timeout_s)
            finally:
                BASE_RUN[0] = False
            on_b = set(_failing_ids(b))
            now = {i for i in ids if placed[i] in on_b}
            if not b.get("ok") and not on_b:  # local.reliable.base-not-run-is-not-run: a timed-out or lost base run never passes on base
                why = f"the base run of {len(ids)} failing id(s) {'timed out' if b.get('timed_out') else 'did not run'} and named no failing id"
                journal.append("check", state="not-run", rung="red-on-base", reason="base not run", detail=why)
                return {**here, "ok": True, "not_run": True, "skipped": False, "stdout_tail": f"NOT RUN: {why}", "stderr_tail": ""}
            on_base |= {i for i in ids if i in now}
            if any(i not in now for i in ids):
                only = [i for i in seen if i not in on_base]
                return {**here, "ok": False, "stderr_tail": f"{len(seen)} failing on head, {len(on_base)} of them failing on base; head only: "
                        + ", ".join(only[:10]) + (f" (+{len(only) - 10} more)" if len(only) > 10 else "")}
            left_out += ids
            DESELECT[0] = tuple(left_out)
            here = green_runs(head_tree, files, whole, cfg, timeout_s)
            if here.get("ok"):
                break
        else:
            return {**here, "ok": False, "stderr_tail": f"{len(seen)} failing on head, {len(on_base)} of them failing on base: still red after 10 rounds"}
    finally:
        DESELECT[0] = ()
    if on_base:
        cases = sorted(on_base)
        journal.append("base-red", head=sha, base=since, cases=cases, detail="failing on the base too: not this step")
        _keep_base_reds(cases, since, "fails on base and head")
        here = {**here, "stdout_tail": f"base-red: {len(cases)} failing on head, all {len(cases)} failing on base too (not this step): {', '.join(cases[:10])}\n"
                + (here.get("stdout_tail") or "")}
    return here


ALREADY_BUILT = re.compile(r"^Already built:?\s*#\d+\s+(\S+?)::\w+", re.M | re.I)


def already_built_files(root, since: str, head: str, cfg: Config = Config()) -> set[str]:  # noqa: B008
    """Files touched ONLY by commits of since..head that prove a behaviour already in place: the message has an `Already
    built: #N <path>::<test>` line, the named file is in the commit, and the commit changes test files and nothing else. The
    worker writes the message, so a line on a commit that also changes source earns nothing. Any other commit's file owes its red."""
    have, other = set(), set()
    for sha in _lines(root, "rev-list", f"{since}..{head}") or []:
        msg = "\n".join(_lines(root, "log", "-n1", "--format=%B", sha) or [])
        touched = set(_lines(root, "diff-tree", "--no-commit-id", "--name-only", "-r", sha) or [])
        named = ALREADY_BUILT.findall(msg)
        test_only = all(any(fnmatch.fnmatch(Path(f).name, g) for g in cfg.test_globs) for f in touched)
        (have if named and test_only and set(named) <= touched else other).update(touched)
    return have - other


def _no_activity(**kw) -> None:
    return None


class _PerThread(threading.local):
    """A one-slot list of its own in each thread: two ladders run at once in the loop's chain threads (speed 3)."""

    def __init__(self, v=None):
        self.v = [v]

    def __getitem__(self, i):
        return self.v[i]

    def __setitem__(self, i, x):
        self.v[i] = x


HEAD_GREEN_ONLY = _PerThread(False)  # a kept rebase: red-on-base runs only its head-green half (the base run stood on the old base)
SKIP_RUNGS = _PerThread(())  # rung names this thread's ladder does not run: the merge train runs them once per train (work.do_check sets it)
ON_RUNG = _PerThread(None)  # (name, ok, rungs so far) after each rung: the chain starts the review early (speed 2)
ACTIVITY = _no_activity  # `builder check` and the chain set this to a journal writer (console view A); tests write nowhere
DESELECT = _PerThread(())  # pytest node ids this thread's runs leave out: the known reds (#6894)
BASE_RUN = _PerThread(False)  # this thread runs red-on-base's base tests: _run takes the runners after the head run's
_KEY = _PerThread("")  # the running ladder's key, for its rung rows
HELD: set = set()  # the ladder slots held in this process now (work.ladder_slot adds and removes them): whose runner is busy
HEAD_PICK: dict = {}  # ladder key -> [Event, runner]: red-on-base's head run's runner, set once it is chosen; the base runs put it last
RED_STOOD: set = set()  # ladder keys whose retried red stood on another runner: the reds are the code's, so no more retries in that ladder
BUILD_SLOT = _PerThread(None)  # the declared-machines build slot this thread holds (_build_placed): its remote lock file is that slot's
SLOT = _PerThread(0)  # this thread's ladder slot (0 = `ladder`, 1 = `ladder-2`, ...): its first runner (_runners_for_slot); work.ladder_slot sets it
REUSE = _PerThread(None)  # {rung name: its green row} from the SAME head, base and pinned copy: an approve resumes there, it does not start over



def _load() -> float | None:
    """The 1-minute load average, rounded; None where the OS has none."""
    try:
        return round(os.getloadavg()[0], 1)
    except OSError:
        return None

# ---- the perf and security rungs (#6600, Step 2.30): readers and judges are perf_rung.py and security_rung.py, the figures and
# findings are the tools', the decision rule is scripts/perf_trial.py's. REPORT-ONLY until real batches have measured the budget
# (`[check.perf].enforce` / `[check.security].enforce` = false): a red is shown, journalled as an alert, and the rung stays green.
PERF_MISSING = re.compile(r"No such file or directory: '?((?:\./)?(?:scripts/perf_baseline\.json|(?:fichero-server/)?tests/perf[^\s':]*))")
PERF_LINE = perf_rung.PERF_LINE  # one reader, perf_rung's (the nightly reads the same line)
SECURITY_LINE = re.compile(r"^SECURITY-RESULT (\{.*\})\s*$", re.M)
# the scanned directories are the project's: `[check.security].dirs` in harness.toml
WAIVER_RE = r"#[[:space:]]*nosec|nosemgrep"


def _rung_alert(name: str, detail: str) -> None:
    """A rung's alert, in the queue's shape (id, lane `harness`, step `rung-<name>`, what) so the console can answer it (#6589: 69
    id-less rows could never be dismissed). One open alert per rung and text: a check that says the same again adds nothing."""
    rows = journal.alert_rows()  # #8550: by marker, no cap: an old open alert of the same text is not alerted again
    answered = {r.get("id") for r in rows if r.get("event") == "alert-answer" and r.get("ok")}
    step, what, report_only_security = f"rung-{name}", detail[:300], name == "security" and "(report-only)" in detail[:300]  # #8718: auto-dismissed, so "answered" must not reopen it
    if any(r.get("event") == "alert" and r.get("step") == step and r.get("what") == what and (report_only_security or r.get("id") not in answered) for r in rows):
        return
    n = journal.next_alert_number()
    journal.append("alert", id=f"harness-{step}-{n}", lane="harness", step=step, what=what, evidence="", actions=["dismiss"],
                   rung=name, detail=what)
    if report_only_security:  # a report-only scan never blocks: the row says what it saw, the rule answers it
        journal.auto_answer(f"harness-{step}-{n}", "report-only-security", "dismiss", "a report-only security rung would be red: nothing waits on it")


def _report_only(name: str, cfg_table: dict, ok: bool, lines: list[str], extra: dict | None = None) -> dict:
    """A rung row. Enforcing, a red is red; report-only, it stays green and says what it would have said, and an alert row is journalled.
    The perf rung is red whenever it measured nothing (REFUSED / not-run lines), enforcing or not."""
    enforce = bool(cfg_table.get("enforce", False))
    if not ok and not enforce:
        _rung_alert(name, f"{name} (report-only) would be red: " + "; ".join(lines))
    refused = any(x.startswith(perf_rung.REFUSED_PREFIXES) for x in lines)  # a refused rung measured nothing: "not run", never green
    missing = refused and name == "perf"  # #6600: report-only forgives a slow figure, never a missing one: a perf run that measured nothing is red
    return {"ok": (ok or not enforce) and not missing, "skipped": False, "enforced": enforce, "stdout_tail": "\n".join(lines)[-3500:], "stderr_tail": "",
            "results": [], **({"not_run": True} if refused else {}), **(extra or {})}


def _timed_out_row(name: str, r: dict) -> dict | None:
    """A timeout is ONE `alert` row naming the rung, never a red (perf-method budget)."""
    if r.get("timed_out"):
        _rung_alert(name, f"{name} timed out after {r.get('seconds')} s: over twice its budget, not a red")
        return {"ok": True, "skipped": False, "stdout_tail": f"alert: the {name} rung timed out ({r.get('seconds')} s)", "stderr_tail": "", "results": [r]}
    return None


def _not_run(name: str, cfg_table: dict, reason: str, detail: str = "", extra: dict | None = None, also: list[str] = ()) -> dict:
    """A rung that measured nothing: `not-run: <reason>` with the remote stderr, a journal row (state not-run, an id) and never green
    (`perf-sweep.rung.not-run-is-visible`); the ladder still passes while `enforce` is off."""
    detail = (detail or "").strip()[-300:]
    rid = f"{name}-not-run-{time.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8]}"  # unique without reading the journal
    journal.append("check", state="not-run", rung=name, id=rid, reason=reason, detail=detail)
    return {**_report_only(name, cfg_table, False, [f"not-run: {reason}", *([detail] if detail else []), *also], extra), "not_run": True, "not_run_id": rid}


def _perf_engine(root, since: str, changed: list[str], cfg: Config) -> dict:
    """The engine half of the perf rung: `scripts/perf_engine_run.py` (pytest-benchmark under pyinstrument and /usr/bin/time -l, du before
    and after) on `[check].build_remote`, NEVER on this Mac, then its figures judged against scripts/perf_baseline.json by perf_trial.
    Skipped as "not required" for a batch with no engine path; skipped as not configured with no `[check.perf]` or no build_remote."""
    if not cfg.perf:
        return {"ok": True, "skipped": True, "stdout_tail": "skipped: not configured", "results": []}
    if why := perf_rung.required(changed):
        return {"ok": True, "skipped": True, "stdout_tail": why, "stderr_tail": "", "results": []}
    if not cfg.build_remote:
        return {"ok": True, "skipped": True, "stdout_tail": "not run: no [check].build_remote (a measurement never runs on the manager's Mac)", "stderr_tail": "", "results": []}
    py = _gate_python(cfg, GATE)  # the gate venv beside the build tree (resolved on the runner)
    argv = (py, "scripts/perf_engine_run.py", "--baseline", perf_rung.BASELINE, *cfg.perf.get("args", ()))
    r = _remote_build(root, push_gate.rung_runner(cfg, cfg.perf, "perf"), argv, "perf", reuse=False)
    if r is None or r.get("lock_busy"):
        return _not_run("perf", cfg.perf, "runner down", "the build runner is unreachable or its build lock stayed held: the engine perf rung did not run (never run here)")
    row = r["results"][0]
    if r.get("crashed") or r.get("remote_env_red"):
        tail = (row.get("stderr_tail") or row.get("stdout_tail") or "")[-300:]
        if (m := PERF_MISSING.search(tail)) and "No module named" not in tail:
            reason = f"{m.group(1)} missing on the runner"
        else:
            reason = "perf tool refused"
        return _not_run("perf", cfg.perf, reason, f"{r.get('remote')} exit {row.get('exit_code')}: {tail}", {"results": [row]})
    if (t := _timed_out_row("perf", row)) is not None:
        return t
    m = PERF_LINE.search(row.get("stdout_tail") or "")
    if not m:
        return _report_only("perf", cfg.perf, False, ["REFUSED: the perf run printed no PERF-RESULT line (a gate that cannot read its input fails)",
                                                       (row.get("stderr_tail") or "")[-300:]], {"results": [row]})
    res = json.loads(m.group(1))
    if res.get("void"):  # a busy or throttled machine: neither pass nor fail, an alert row for a person (not a red)
        _rung_alert("perf", f"perf run {res['void']}")
    lines = [*res.get("reds", []), *[f"finding: new own frame in the top ten: {f}" for f in res.get("findings", [])],
             *[f"falls: {f}" for f in res.get("falls", [])], *[f"change: {c}" for c in res.get("changes", [])],
             *[f"recorded (report-only, commit to scripts/perf_baseline.json): {k} = {v['median']:g}" for k, v in (res.get("recorded") or {}).items()], *([res["void"]] if res.get("void") else []), *res.get("notes", [])]
    return _report_only("perf", cfg.perf, bool(res.get("ok")), lines or ["engine perf: every figure within its tolerance"], {"results": [row]})


def _perf_swift(root, cfg: Config) -> dict:
    """The Swift half of the perf rung (#6600): `[check.perf].swift_test` run under `/usr/bin/time -l` on `[check].build_remote` (never here),
    recording wall seconds and the largest process's peak RSS. No `swift_test` is a "no workload yet" row and one alert a day; a run that
    exits non-zero or prints no readable figure is REFUSED."""
    test = cfg.perf.get("swift_test")
    if not test:
        msg = "Swift perf: no workload yet (#6600)"
        _rung_alert("perf", f"{msg} {time.strftime('%Y-%m-%d')}")
        return {"ok": True, "skipped": False, "not_run": True, "stdout_tail": msg, "stderr_tail": "", "results": []}
    if not cfg.build_remote:
        return _not_run("perf", cfg.perf, "no build_remote", "Swift perf never runs on the manager's Mac")
    argv = ("/usr/bin/time", "-l", *cfg.build[:-1], f"-only-testing:{test}", "test")
    r = _remote_build(root, cfg, argv, "perf", reuse=False)
    if r is None or r.get("lock_busy"):
        return _not_run("perf", cfg.perf, "runner down", "the build runner is unreachable or its build lock stayed held: the Swift perf rung did not run (never run here)")
    row = r["results"][0]
    if (t := _timed_out_row("perf", row)) is not None:
        return t
    text = row.get("stderr_tail") or ""
    real = re.search(r"^\s*([\d.]+)\s+real\b", text, re.M)
    try:
        if row.get("exit_code") != 0 or not real:
            raise ValueError(f"exit {row.get('exit_code')}, " + ("no `real` line" if not real else "the test failed"))
        mb = perf_rung.read_peak_rss_mb(text)
    except ValueError as e:
        return _report_only("perf", cfg.perf, False, [f"REFUSED: the Swift perf run for {test} measured nothing ({e})", text[-300:]], {"results": [row]})
    line = f"Swift perf: {test} {float(real.group(1)):g} s, peak {mb:.0f} MB (the largest process /usr/bin/time saw)"
    return _report_only("perf", cfg.perf, True, [line], {"results": [row]})


def _py_blobs(root) -> dict[str, str]:
    """{path: blob sha} of every Python file of the tree."""
    return {row.partition("\t")[2]: row.split()[1] for row in _lines(root, "ls-files", "-s", "*.py") or []}  # "<mode> <blob> <stage>\t<path>"


def reach_selection(root, changed: list[str], cfg: Config) -> tuple[dict, dict]:
    """(`affected.select` of `changed`, the tree's {py path: blob sha})."""
    from . import affected
    _materialize(root)
    blobs = _py_blobs(root)
    return affected.select(root, changed, blobs, cfg.test_globs, cfg.python_path, cfg.always_tests, journal.STATE), blobs


def reach_plan(root, changed: list[str], dirs: tuple, cfg: Config) -> dict:
    """local.check.tests-by-reach: the train's whole-tests `dirs` narrowed to the tests `changed` can reach. {"whole": why the dirs run whole
    or "", "dirs": the dirs still to run, "only": {dir: package-relative test files}, "ran": test files selected, "left_out": test files
    of the dirs not selected}. A `.py` entry of `dirs` (a tree-reading test) always runs; a dir with no reached test is dropped."""
    sel, blobs = reach_selection(root, changed, cfg)
    if sel["whole"]:
        return {"whole": sel["whole"], "dirs": tuple(dirs), "only": {}, "ran": 0, "left_out": 0}
    chosen, only, left = set(sel["tests"]), {}, 0
    for d in (x for x in dirs if not x.endswith(".py")):
        every = [f for f in blobs if f.startswith(d.rstrip("/") + "/") and any(fnmatch.fnmatch(Path(f).name, g) for g in cfg.test_globs)]
        hit = [f for f in every if f in chosen]
        left += len(every) - len(hit)
        if hit:
            only[d] = tuple(str(Path(f).relative_to(Path(d).parent)) for f in hit)
    return {"whole": "", "dirs": tuple(sorted({*only, *(x for x in dirs if x.endswith(".py"))})), "only": only,
            "ran": sum(len(v) for v in only.values()), "left_out": left}


def unit(root, changed: list[str], cfg: Config, tests_run_elsewhere: bool = True, everything: bool = False, base=None, end_known: bool = False) -> dict:
    """The unit rung (speed-tests-1): the tests this batch can affect (`affected.select`: the importers of every changed source file, the
    changed tests, `[check].always_tests`), or the whole suite when a change cannot be placed. A changed test file already ran in
    red-on-base (`tests_run_elsewhere`) and is not run twice, unless the whole suite runs. The nightly `verify-all --full` runs everything.
    Journals how many test files ran, how many tests passed, and why. Off with no `[check].always_tests`. `everything`: the whole suite
    (the merge train's unit tier, once per train). `end_known`: a green run ends the known reds whose file it ran (the train's selected run; a fallback to a directory run ends nothing, entries name files). `base`: files -> {file: red on the lane's base}, for the known reds (#6894)."""
    from . import affected
    if not cfg.always_tests and not cfg.preboard_affected:
        return {"ok": True, "skipped": True, "stdout_tail": ("no full suite: the unit tier ran nothing, " if everything else "skipped: ") + "no [check].always_tests", "results": []}
    _materialize(root)  # the selection reads the tree's files here
    blobs = _py_blobs(root)
    sel = ({"whole": "the merge train runs the full unit tier", "tests": [], "changed_tests": [], "always": []} if everything
           else affected.select(root, changed, blobs, cfg.test_globs, cfg.python_path, cfg.always_tests, journal.STATE))
    if sel["whole"]:
        area = affected.area_suites(root, changed, _whole_tests(changed, cfg), cfg.preboard_affected and not everything)  # #6589
        whole = () if area else tuple(sorted({v for v in cfg.whole_tests.values() if isinstance(v, str)}))
        files, why = area or sorted(f"{p.parent.name}/tests" for p in Path(root).glob("*/tests") if p.is_dir() and f"{p.parent.name}/tests" not in whole), f"the {'area' if area else 'whole'} suite: {sel['whole']}"
    else:
        whole = ()
        files, why = [t for t in sel["tests"] if not (tests_run_elsewhere and t in sel["changed_tests"])], f"{len(sel['tests'])} affected test files ({len(sel['changed_tests'])} changed, {len(sel['always'])} always-run)"
    if not files:
        journal.append("check", state="unit-selection", rung="unit", files=0, tests=0, why=why)
        return {"ok": True, "skipped": True, "stdout_tail": f"not required: {why}, none left to run here", "stderr_tail": "", "results": []}
    r, left_out = _past_known_reds(lambda: green_runs(root, files, whole, cfg, 1800), changed, list(blobs), base, everything, files if end_known else None)
    n = sum(int(m.group(1)) for x in r.get("runs", []) for m in [re.search(r"(\d+) passed", x.get("stdout_tail") or "")] if m)
    journal.append("check", state="unit-selection", rung="unit", files=len(files), tests=n, why=why, ok=r["ok"])
    said = f"; {len(left_out)} known red(s) left out (red on base too): {', '.join(left_out)}" if left_out else ""
    return {**r, "stdout_tail": f"unit: ran {len(files)} test files, {n} tests passed; {why}{said}\n" + (r.get("stdout_tail") or "")}


KNOWN_REDS = "known-reds.json"  # #6894: {pytest node id: {"issue", "first_seen", "file"}}, in the state dir


def _known_reds(change=None) -> dict:
    """The known-reds list. With `change` (a function that edits the dict in place), it is read, changed and written under the
    `known-reds` lock: two ladders run at once in the chain threads. The file is replaced whole, so a read never sees half of it."""
    f = journal.STATE / KNOWN_REDS
    if change is None:
        return json.loads(f.read_text()) if f.is_file() else {}
    with journal.Lock("known-reds"):
        d = json.loads(f.read_text()) if f.is_file() else {}
        change(d)
        tmp = f.with_name(f.name + ".tmp")
        tmp.write_text(json.dumps(d, indent=1, sort_keys=True))
        os.replace(tmp, f)
    return d


def _past_known_reds(run, changed: list[str], tracked: list[str], base, everything: bool, ended_in: list[str] | None = None) -> tuple[dict, list[str]]:
    """#6894: the unit run, again without its known reds until it is green or a red is the lane's. A failing case is a known red when
    its file is not one the lane changed and it is on the list, or (`base`: file -> red on the lane's base) its file is red on base too;
    a new one is listed with one issue and a `known-red` row. The merge train's whole run (`everything`, on what becomes the land
    branch) ends the entries it ran green. Any other red, or a red naming no case (a collection error), stands. Returns the last run
    and the cases left out.
    ponytail: base is judged per FILE (_base_runs' FILE-RESULTS); a case-level base judge needs per-case results from the base run.
    ponytail: the head run stops at its first red (-x), so k known reds cost k+1 runs; a run without -x would cost one."""
    from . import affected, ci
    known = _known_reds()
    left_out: list[str] = []
    while True:
        DESELECT[0] = tuple(left_out)
        try:
            r = run()
        finally:
            DESELECT[0] = ()
        if r.get("ok"):
            break
        cases = [c for c in ci.failing("\n".join(x.get("stdout_tail") or "" for x in r.get("runs") or [r])) if c not in left_out]
        files = {c: _tracked_file(c.split("::")[0], tracked) for c in cases}
        if not cases or any(not f or f in changed or affected.under_touched_dir(f, changed) for f in files.values()):
            break
        new = [c for c in cases if c not in known]
        red_on_base = base(sorted({files[c] for c in new})) if new and base else {}
        if any(not red_on_base.get(files[c]) for c in new):
            break
        def add(d, new=new, files=files):
            for c in new:
                if c not in d:  # another lane may have listed it since `known` was read: no second issue
                    d[c] = {"file": files[c], "first_seen": time.strftime("%Y-%m-%dT%H:%M:%S"), "issue": _known_red_issue(c, files[c])}
                    journal.append("known-red", test=c, file=files[c], issue=d[c]["issue"])
        if new:
            known = _known_reds(add)
        left_out += cases
    if (everything or ended_in is not None) and r.get("ok"):  # ended_in: the selected run ends only the entries whose file it ran
        def end(d):
            for c in [c for c in d if c not in left_out and (everything or d[c].get("file") in ended_in)]:
                del d[c]
                journal.append("known-red-ended", test=c, detail=f"green in the merge train's {'whole' if everything else 'selected'} unit run")
        _known_reds(end)
    return r, left_out


def base_reds(root, since: str, pinned, cfg: Config):
    """The unit rung's base judge (#6894): files -> {file: red at `since`}, each file run on a tree of the lane's base (_base_runs)."""
    def judge(files: list[str]) -> dict[str, bool]:
        tree = _scratch_tree(root, since, pinned, cfg, overlay=False, lazy=True, since=since)
        try:
            return {f: not passed for f, (passed, _r) in _base_runs(tree, files, cfg, 1800).items()}
        finally:
            drop_tree(root, tree)
    return judge


def _tracked_file(path: str, tracked: list[str]) -> str:
    """The repo path of a test file pytest named relative to its rootdir: the one tracked path equal to it or ending with it; '' when
    none or several (the red then stands)."""
    hits = [t for t in tracked if t == path or t.endswith("/" + path)]
    return hits[0] if len(hits) == 1 else ""


def _known_red_issue(case: str, file: str) -> int | None:
    """One issue for a new known red; None when gh fails (the `known-red` row says so, and the entry is listed all the same)."""
    try:
        url = steps._gh("gh", "issue", "create", "--title", f"Known red: {case}"[:250], "--body",
                        f"`{case}` (in `{file}`) fails on the land branch and on a lane's head that did not change it. It is on the "
                        f"builder's known-reds list, so it blocks no lane; the merge train's whole unit run ends the entry once it passes.\n"
                        f"Make it pass, or fix the code it tests; never skip or delete the test.\n")
    except steps.Refused as e:
        journal.append("known-red-issue-failed", test=case, detail=str(e)[:300])
        return None
    return int(url.strip().rstrip("/").rsplit("/", 1)[-1])


UI_VIEW_PATH = "fichero/fichero/Views/Preview"
UI_GREENS_NEEDED = 3


def ui_required(changed: list[str]) -> bool:
    """A batch that changes Swift under Views/Preview or a Swift file named for a segment."""
    return any(f.endswith(".swift") and (f.startswith(UI_VIEW_PATH) or "Segment" in Path(f).name) for f in changed)


def _ui_greens(ok: bool | None = None) -> int:
    """The consecutive green runs of the ui rung, kept in the state dir; `ok` records a run (a red resets it)."""
    f = journal.STATE / "ui-greens.json"
    try:
        n = int(json.loads(f.read_text()).get("greens", 0)) if f.is_file() else 0
    except ValueError:
        n = 0
    if ok is not None:
        n = n + 1 if ok else 0
        journal.STATE.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps({"greens": n}))
    return n


def _rung_not_run(rung: str, reason: str, detail: str = "") -> dict:
    """A rung that could not run: a NOT RUN row with its reason, never a red, enforcing or not."""
    journal.append("check", state="not-run", rung=rung, reason=reason, detail=detail[-300:])
    return {"ok": True, "skipped": False, "not_run": True, "stdout_tail": f"NOT RUN: {reason}" + (f"\n{detail[-300:]}" if detail else ""), "stderr_tail": "", "results": []}


def ui(root, changed: list[str], cfg: Config) -> dict:
    """One UI test pass per batch (speed-tests-1): `[check].ui_tests` (the segment editor's UI tests) on `[check].ui_runner` (default the
    build runner), the Mac with a logged-in GUI session, only when the batch changes the segment editor's Swift. Report-only
    (`[check.ui].enforce` false) until it has run green three times. No GUI session, or an unreachable runner, is NOT RUN, never red."""
    if not cfg.ui_tests:
        return {"ok": True, "skipped": True, "stdout_tail": "skipped: no [check].ui_tests", "results": []}
    if not ui_required(changed):
        return {"ok": True, "skipped": True, "stdout_tail": f"not required: no Swift under {UI_VIEW_PATH} or named Segment changed", "stderr_tail": "", "results": []}
    runner = cfg.ui_runner or cfg.build_remote
    if not runner:
        return _rung_not_run("ui", "no runner: neither [check].ui_runner nor [check].build_remote is set")
    host = runner.partition(":")[0]
    gui = _ssh(host, "launchctl print gui/$(id -u) >/dev/null 2>&1", 30)
    if gui.returncode == 255:
        return _rung_not_run("ui", f"runner {host} unreachable", gui.stderr.decode(errors="replace"))
    if gui.returncode == SSH_TIMEOUT:
        return _rung_not_run("ui", f"runner {host}: the GUI-session check timed out", gui.stderr.decode(errors="replace"))
    if gui.returncode:
        return _rung_not_run("ui", f"no logged-in GUI session for the ssh user on {host}")
    argv = (*cfg.build[:-1], *(f"-only-testing:{t}" for t in cfg.ui_tests), "test")
    r = _remote_build(root, replace(cfg, build_remote=runner), argv, "ui", reuse=False)
    if r is None or r.get("lock_busy"):
        return _rung_not_run("ui", f"runner {host} unreachable or its build lock stayed held")
    row = r["results"][0]
    if r.get("remote_env_red"):
        return _rung_not_run("ui", f"the UI tests could not run on {host} (not a test failure)", row.get("stderr_tail") or "")
    greens = _ui_greens(r["ok"])
    enforce = bool(cfg.ui.get("enforce", False))
    names = sorted(set(re.findall(r"Test [Cc]ase '([^']+)' failed", row.get("stdout_tail") or "")))
    lines = [f"ui: {len(cfg.ui_tests)} UI test filters on {host}: " + ("green" if r["ok"] else "RED " + ", ".join(names)) + f" ({greens}/{UI_GREENS_NEEDED} green runs before enforcing)"]
    if not r["ok"] and not enforce:
        _rung_alert("ui", "ui (report-only) would be red: " + lines[0])
    return {"ok": r["ok"] or not enforce, "skipped": False, "enforced": enforce, "stdout_tail": "\n".join(lines), "stderr_tail": "", "results": [row]}


SWIFT_CORE_RESOLVED = "fichero/fichero.xcodeproj/project.xcworkspace/xcshareddata/swiftpm/Package.resolved"


def swift_packages(tree) -> list[str]:
    """The local Swift packages of the tree: each `fichero/<name>` that holds a Package.swift (the client package today, the core package once it exists)."""
    return sorted(p.parent.relative_to(tree).as_posix() for p in Path(tree).glob("fichero/*/Package.swift"))


def swift_core_required(changed: list[str], packages: list[str]) -> bool:
    """code-org.core.rung: a diff under a package, or the workspace's Package.resolved, earns `swift test`; a diff under Views/ alone does not."""
    return any(f == SWIFT_CORE_RESOLVED or f.startswith(tuple(p + "/" for p in packages)) for f in changed)


def swift_core_argv(package: str) -> tuple:
    """`swift test` on one package: the committed pins only (no resolve), one build folder per runner under its gate dir, outside the checked
    tree and never removed by the rung. No Xcode build tool, no -destination, no TEST_HOST: nothing here needs a screen session."""
    return ("swift", "test", "--package-path", package, "--build-path", f"{GATE}/swift-build/{Path(package).name}", "--force-resolved-versions")


def swift_core(root, changed: list[str], cfg: Config) -> dict:
    """The host-less Swift rung (code-org.core.rung): `swift test` per local package the diff touches, on a runner that answers, no screen session needed. A red is the step's; no runner is NOT RUN."""
    packages = swift_packages(root)
    if not swift_core_required(changed, packages):
        return {"ok": True, "skipped": True, "stdout_tail": "not required: no change under a Swift package or its pins", "stderr_tail": "", "results": []}
    if not cfg.build_remote:
        return {"ok": True, "skipped": True, "stdout_tail": "skipped: no [check].build_remote", "stderr_tail": "", "results": []}
    rows = []
    for pkg in packages:
        argv = swift_core_argv(pkg)
        scfg = routed(cfg, argv, "swift-core", rows_only=True)
        if not scfg.build_remote:
            return _rung_not_run("swift-core", "no build runner answers")
        r = _remote_build(root, scfg, argv, "swift-core", reuse=False, timeout_s=cfg.swift_core_timeout_s or cfg.build_timeout_s)
        if r is None or r.get("lock_busy"):
            return _rung_not_run("swift-core", f"runner {scfg.build_remote.partition(':')[0]} unreachable or its build lock stayed held")
        row = {**r["results"][0], "name": f"swift-core:{pkg}"}
        if r.get("remote_env_red"):
            return _rung_not_run("swift-core", f"swift test could not run on {r.get('remote')} (not a test failure)", row.get("stderr_tail") or "")
        rows.append(row)
        swift_core_timing.record(pkg, scfg.build_remote, changed, row, r["ok"])
        if not r["ok"]:
            break
    return {"ok": all(x["ok"] for x in rows), "skipped": False, "results": rows, "stderr_tail": "",
            "stdout_tail": "\n".join(f"{x['name']}: {'green' if x['ok'] else 'RED'}\n{x.get('stdout_tail', '')[-800:]}" for x in rows)[-3500:]}


def ui_smoke(root, cfg: Config, timeout_s: float | None = None, only: tuple | list = ()) -> dict:
    """#7205: the train's UI smoke set, `[check].ui_smoke` as `-only-testing:` on a runner whose ssh user's console is unlocked
    (`routed(gui=True)`). No such runner, or a run that executed no case, is NOT RUN with `held`: never green. A launch that could not
    start the tests is tried once more; a red is red. The whole rung, retry included, stays inside `[check].ui_smoke_budget_s`."""
    if not cfg.ui_smoke:
        return {"ok": True, "skipped": True, "stdout_tail": "skipped: no [check].ui_smoke", "results": []}
    host = ""

    def not_run(why: str, detail: str = "", held: bool = False) -> dict:
        journal.append("check", state="not-run", rung="ui-smoke", reason=why, detail=detail[-300:], runner=host)
        return {"ok": False, "skipped": False, "not_run": True, "stdout_tail": f"NOT RUN: {why}\n{detail[-300:]}".strip(), "stderr_tail": "", "results": [],
                **({"held": why} if held else {})}
    r = routed(cfg, cfg.build, "ui-smoke", gui=True)
    hosts = tuple(h for h in _build_hosts(r) if not on_this_mac(h))  # never this Mac: a UI run quits the maintainer's app
    if not hosts:
        why = "no build runner fits the UI smoke set (no runner row with an unlocked console for the ssh user, see the route row)"
        _rung_alert("ui-smoke", why)
        return not_run(why, held=True)
    host = hosts[0]
    ids = tuple(t for t in cfg.ui_smoke if any(t.rpartition("/")[2] in o for o in only)) or cfg.ui_smoke  # a search runs the suites of the failing cases
    argv = (*cfg.build[:-1], *(f"-only-testing:{t}" for t in ids), "test")
    t0, budget = time.time(), float(min(cfg.ui_smoke_budget_s, timeout_s or cfg.ui_smoke_budget_s))
    said = ""
    for attempt in (1, 2):
        left = budget - (time.time() - t0)
        if left < 60:
            return not_run(f"the {cfg.ui_smoke_budget_s} s budget ran out before attempt {attempt}", said)
        t = _remote_build(root, replace(r, build_remote=host, build_remotes=(host,)), argv, "ui", reuse=False, timeout_s=left)
        if t is None or t.get("lock_busy"):
            return not_run(f"runner {host} unreachable or its build lock stayed held", said)
        row = t["results"][0]
        out = (row.get("stdout_tail") or "") + "\n" + (row.get("stderr_tail") or "")
        names = failing_cases(out)
        count, failed = swift_count(out, names)
        if t.get("remote_env_red"):
            return not_run(f"the runner {host} could not run the UI tests (not a test failure)", row.get("stderr_tail") or "")
        if not t["ok"] and (why := with_disk_cause(runner_fault(row), cfg.machines, host)):
            return not_run(why, out)
        if not names and (count == 0 or (not t["ok"] and COULD_NOT_RUN.search(out))):  # no case ran: a flaky launch, tried once more
            said = out
            continue
        head = f"ui-smoke: {count} tests, {failed} failed on {host}"
        journal.append("check", state="ui-smoke", rung="ui-smoke", ok=bool(t["ok"]), tests=count, failures=failed, runner=host, attempt=attempt,
                       seconds=round(time.time() - t0, 1))
        if t["ok"]:
            return {"ok": True, "skipped": False, "stdout_tail": head, "stderr_tail": "", "results": [row]}
        return {"ok": False, "skipped": False, "stdout_tail": f"RED: {head}\nfailing: {', '.join(names) or '(no test name read)'}\n" + out[-2000:],
                "stderr_tail": row.get("stderr_tail") or "", "results": [row], "failing": names}
    return not_run("the UI tests ran no case on two launches (not a test failure)", said)


# 2026-11-26 journal: 296 suites (1006 tests) took 921 and 858 s, the whole plan (5077 tests) 786 to 1246 s, 58 tests 181 s: about
# 140 s + 2.6 s a suite, so near 300 suites -only-testing costs what the whole plan does. ponytail: a fixed 150, from one day's runs;
# the `swift-tests` check rows now carry `suites`, so it can be set again from more of them.
SWIFT_SELECT_MAX = 150  # more suites than this: the whole plan runs
SWIFT_FIXTURES = "Fixtures"  # the directory beside [check].swift_test_dir holding the tests' data files: a change there maps to the suites naming the file
SWIFT_NEUTRAL = (".pbxproj", ".xcfilelist", ".md")  # project bookkeeping: the Swift files the change adds carry the selection
_SUITE = re.compile(r"^(?:@Suite\b[^\n]*\n)?(?:@\w+(?:\([^)]*\))?\s+)*(?:(?:final|public|internal)\s+)*(?:struct|class|actor|enum)\s+(\w+)([^{\n]*)", re.M)


def _suites(text: str) -> list[str]:
    """The test suites a Swift test file declares at top level: a type named ...Test(s), an XCTestCase, or one marked @Suite."""
    out = []
    for m in _SUITE.finditer(text):
        name, rest = m.group(1), m.group(2)
        if name.endswith(("Tests", "Test")) or "XCTestCase" in rest or m.group(0).startswith("@Suite"):
            out.append(name)
    return out


def _is_fixture(f: str, cfg: Config) -> bool:
    """A non-Swift data file under the Fixtures directory beside `[check].swift_test_dir`."""
    return bool(cfg.swift_test_dir) and not f.endswith(".swift") and f.startswith(f"{Path(cfg.swift_test_dir).parent.as_posix()}/{SWIFT_FIXTURES}/")


def swift_affected(root, changed: list[str], cfg: Config, contract_types: set | None = None) -> list[str] | None:
    """The `<target>/<suite>` ids of the Swift test suites a diff can affect, the way `affected.select` picks Python tests: a changed
    test file's own suites; for any other changed Swift file, the suites of the test files named after its type or that name it.
    None = run the whole suite: no `[check].swift_test_target`, a changed non-Swift build input other than a test fixture (a resource, a setting, a package
    pin), or more suites than SWIFT_SELECT_MAX. The nightly always runs the whole suite (owner 2026-11-26)."""
    if swift_whole_why(changed, cfg, contract_types is not None):
        return None
    built = _swift_built(changed, cfg)
    tests = {str(p.relative_to(root)): p for p in Path(root, cfg.swift_test_dir).rglob("*.swift")}
    texts: dict = {}

    def text(f: str) -> str:
        if f not in texts:
            try:
                texts[f] = tests[f].read_text(errors="replace")
            except OSError:
                texts[f] = ""
        return texts[f]
    picked: set[str] = set()
    for f in (x for x in built if _is_fixture(x, cfg)):  # a fixture: the test files that name it, with or without its extension
        word = re.compile(rf"\b{re.escape(Path(f).stem)}\b")
        picked |= {t for t in tests if word.search(text(t))}
    for f in (x for x in built if x.endswith(".swift")):
        if f in tests:
            picked.add(f)
            continue
        stem = Path(f).stem.split("+")[0]
        word = re.compile(rf"\b{re.escape(stem)}\b")
        picked |= {t for t, p in tests.items() if p.stem.startswith(stem) or word.search(text(t))}
    if contract_types:  # an openapi.json change: the tests that name a type it changed (generated, so no Swift file of it is in the diff)
        words = re.compile(r"\b(" + "|".join(map(re.escape, sorted(contract_types))) + r")\b")
        picked |= {t for t in tests if words.search(text(t))}
    picked |= swift_reach.client_tests(built, tests, text, cfg)
    suites = sorted({f"{cfg.swift_test_target}/{n}" for t in picked for n in _suites(text(t))})
    return None if len(suites) > SWIFT_SELECT_MAX else suites


def _swift_built(changed: list[str], cfg: Config) -> list[str]:
    """The changed files the Swift build reads; a test plan other than the one `[check].swift_tests` runs is not one of them
    (2026-11-26: the iOS UI plan in a train's diff made its unit run the whole suite)."""
    plan = cfg.swift_tests[list(cfg.swift_tests).index("-testPlan") + 1] if "-testPlan" in cfg.swift_tests[:-1] else ""
    built = [f for f in changed if f.startswith(tuple(cfg.build_paths))] if cfg.build_paths else changed
    return [f for f in built if not (f.endswith(".xctestplan") and Path(f).stem != plan)]


CONTRACT_FILE = "openapi.json"  # the API client's generator input: mapped to the suites naming its changed types (contract_types)


def contract_types(repo, base: str, head: str, changed: list[str]) -> set | None:
    """The schema and operation names an `openapi.json` in `changed` adds, drops or changes between base and head: the generated
    client's types (Components.Schemas.<Name>, Operations.<operationId>). None = no contract file changed, or one cannot be read."""
    from . import land_tool
    files = [f for f in changed if Path(f).name == CONTRACT_FILE]
    if not files:
        return None
    names: set = set()
    for f in files:
        try:
            docs = [json.loads(subprocess.run([land_tool.GIT, "-C", str(repo), "show", f"{rev}:{f}"], capture_output=True, text=True).stdout or "{}")
                    for rev in (base, head)]
        except ValueError:
            return None
        old, new = (d.get("components", {}).get("schemas", {}) for d in docs)
        names |= {n for n in set(old) | set(new) if old.get(n) != new.get(n)}
        ops = [{o.get("operationId"): o for p in d.get("paths", {}).values() for o in p.values() if isinstance(o, dict) and o.get("operationId")}
               for d in docs]
        names |= {n for n in set(ops[0]) | set(ops[1]) if ops[0].get(n) != ops[1].get(n)}
    return names


def other_runner(cfg: Config, skip: frozenset | set = frozenset()) -> str:
    """Another build runner than [check].build_remote, for one retry (a `[check].remote` entry); the same one when there is no other.
    `skip` (swift_faulted_today): runners left out; "" when every other runner is skipped (local.train.swift-down-holds-app-steps)."""
    hosts = _build_hosts(cfg)
    if len(hosts) > 1:  # [check].build_remotes: the first runner of the list that is not build_remote (a routed one may be second)
        return next((h for h in hosts if h != cfg.build_remote and h not in skip), "")
    if cfg.build_remotes or cfg.night_build_remotes:  # 2026-12-07: a listed runner retries where it is, never on a check runner the list left out
        return "" if cfg.build_remote in skip else cfg.build_remote
    return next((r for r in _runners(cfg) if r != cfg.build_remote and r not in skip), "" if skip else cfg.build_remote)


def swift_faulted_today() -> set:
    """The runners whose last swift-tests check row today is NOT RUN for a runner fault (`runner_fault`, set by swift_tests)."""
    today, last = time.strftime("%Y-%m-%d"), {}
    for r in journal.rows():
        if r.get("event") == "check" and r.get("rung") == "swift-tests" and r.get("runner") and r.get("ts", "").startswith(today):
            last[r["runner"]] = r.get("state") == "not-run" and bool(r.get("runner_fault"))
    return {h for h, fault in last.items() if fault}


SWIFT_BENCH_S = 7200  # local.check.swift-runner-benched: a machine's Swift runner fault keeps every slot of it out this long


def swift_benched(now: float | None = None) -> dict:
    """local.check.swift-runner-benched: {machine: why} for each machine (host before `:`) whose last swift-tests row with a runner is a runner-fault NOT RUN younger than SWIFT_BENCH_S; a later run or fit canary there lifts it."""
    now = time.time() if now is None else now
    last = {}
    for r in journal.rows():
        if r.get("event") == "check" and r.get("rung") == "swift-tests" and r.get("runner") and (r.get("state") != "not-run" or r.get("runner_fault")):  # a later NOT RUN with no runner fault leaves an earlier fault standing
            last[r["runner"].partition(":")[0]] = r
    out, canaries = {}, swift_canary_read()  # a fit canary newer than the fault is a real Swift run there: the bench is lifted
    for m, r in last.items():
        if r.get("state") == "not-run" and r.get("runner_fault"):
            try:
                at = time.mktime(time.strptime(r.get("ts", "")[:19], "%Y-%m-%dT%H:%M:%S"))
            except ValueError:
                continue
            if now - at < SWIFT_BENCH_S and not any(c.get("fit") and c.get("at", 0) > at for h, c in canaries.items() if h.partition(":")[0] == m):
                out[m] = f"{r['runner']}: {r.get('reason', '')} at {r['ts'][11:16]}"
    return out


def swift_whole_why(changed: list[str], cfg: Config, contract: bool = False) -> str:
    """Why the train's Swift run is the whole suite ('' = a selection may be made): what the train row says beside the rung.
    `contract`: an openapi.json is mapped to suites (contract_types), never the whole plan; the generator's Package and config still are."""
    if not cfg.swift_test_target or not cfg.swift_test_dir:
        return "no [check].swift_test_target and swift_test_dir in the pinned rules"
    other = [f for f in _swift_built(changed, cfg) if not f.endswith((".swift", *SWIFT_NEUTRAL)) and not (contract and Path(f).name == CONTRACT_FILE)
             and not _is_fixture(f, cfg)]
    return f"a non-Swift build input changed: {', '.join(other[:3])}" if other else swift_reach.support_why(_swift_built(changed, cfg), cfg)


def swift_selectors(names, target: str) -> list[str]:
    """Every `-only-testing` value as `<target>/<Suite>` (train-20261126-210725: a case name `Suite.case()` went to -only-testing
    raw and xcodebuild refused it on both runners). Reads `<target>/<Suite>[/case]`, `Suite/case()`, `Suite.case()`, `Target.Suite.case()`
    and `-[Target.Suite case]`; a name none of these reads is dropped. Sorted, each once."""
    out = set()
    for f in names:
        f = str(f).strip()
        m = (re.fullmatch(rf"{re.escape(target)}/(\w+)(?:/.*)?", f) or re.fullmatch(r"-\[(?:\w+\.)?(\w+) \w+\]", f)
             or re.fullmatch(r"(\w+)/\w+\(.*\)", f) or re.fullmatch(r"(?:\w+\.)?(\w+)\.\w+\(.*\)", f) or re.fullmatch(r"(\w+)", f))
        if m:
            out.add(f"{target}/{m.group(1)}")
    return sorted(out)


def selection_missed(only, log: str) -> list[str]:
    """The `-only-testing` selectors whose suite the run's log never shows as started. Only the lines a runner prints for a suite that ran
    count: the `Command line invocation:` header repeats every selector and would name them all as run. ponytail: a Swift Testing
    `@Suite("display name")` prints its display name, so such a suite can be listed as missed, which only makes the journal note longer."""
    def ran(name: str) -> bool:
        n = re.escape(name)
        return bool(re.search(rf"Test Suite '(?:\w+\.)?{n}' started|Suite (?:\"{n}\"|{n}\b) started|Test Case '-\[(?:\w+\.)?{n} ", log))
    return [x for x in only if not ran(x.split("/")[1] if "/" in x else x)]


DISK_FULL = re.compile(r"No space left on device|ENOSPC|disk is full", re.I)
ZERO_TESTS = "the Swift test tool executed 0 tests"  # a NOT RUN reason the velocity watchdog counts


def sys_low_why(machines, host: str, row: dict | None = None) -> str:
    """Why the runner `host`'s system data volume is under its machine's `sys_min_free_gb` ("" when it is not, or unread). Read from
    `row`; with no reading in it, from the host's latest fresh journalled runner row (the journal's tail), so the separate ladder
    process sees what the queue's probe wrote. A host that is no declared runner machine reads nothing."""
    m = next((x for x in machines if x.role == "runner" and x.ssh == host), None)
    if m is None:
        return ""
    free = (row or {}).get("free_sys_gb")
    if row is None:
        free = next((r.get("free_sys_gb") for r in _runner_rows().values() if r.get("runner", "").partition(":")[0] == host and r.get("free_sys_gb") is not None), None)
    if free is None or free >= m.sys_min_free_gb:
        return ""
    return f"{m.name}: {free:g} GiB free on /System/Volumes/Data, under {m.sys_min_free_gb:g}"


def runner_fault(row: dict) -> str:
    """Why a red run is the runner's, not the code's ("" when it is not): it timed out, or the runner's disk is full. `with_disk_cause`
    adds the system-disk floor."""
    why = ""
    if row.get("timed_out"):
        why = "the run timed out on the runner (not a test failure)"
    elif DISK_FULL.search((row.get("stderr_tail") or "") + (row.get("stdout_tail") or "") + (row.get("errors") or "")):
        why = "the runner's disk is full (not a test failure)"
    return why


def with_disk_cause(why: str, machines, host: str) -> str:
    """`why` with the system-disk floor named as the likely cause when `host` is under it."""
    low = sys_low_why(machines, host.partition(":")[0]) if why else ""
    return f"{why}; likely cause: {low}" if low else why


sysdisk_watch, python_watch = runner_prep.sysdisk_watch, runner_prep.python_watch  # the probe's alerts live with provisioning


ISSUE_LINE = re.compile(r"recorded an issue|: error: ")
NO_READ = re.compile(r"Operation not permitted|Code=257")
NO_READ_MIN = 5  # fewer permission-denied issues than this stay red, whatever their share


def unreadable_tree(log: str, runner: str) -> str:
    """local.check.swift-tree-unreadable-is-not-run: "runner: path" of one sample when at least half of the issues a Swift run recorded
    (and at least NO_READ_MIN) are "Operation not permitted" / Code=257 on a path under the runner's gate dir (the OS would not let the
    test host read its own tree: test-20261204-032224-imac.log, 11 of 11); "" otherwise. Read from the whole log, not its tail."""
    gate = runner.partition(":")[2].removeprefix("~/").strip("/")
    issues = [ln for ln in log.splitlines() if ISSUE_LINE.search(ln)]
    paths = [m.group(0) for ln in issues if NO_READ.search(ln) and (m := re.search(r"/[^\s\"'},]+", ln.partition("NSFilePath=")[2] or ln))]
    hits = [p for p in paths if not gate or f"/{gate}/" in p or p.endswith(f"/{gate}")]
    return f"{runner}: {hits[0]}" if len(hits) >= NO_READ_MIN and len(hits) * 2 >= len(issues) else ""


NOT_IN_PLAN = re.compile(r"isn.t a member of the specified test plan or scheme")  # xcodebuild refusing a selector: the builder's error, not a runner's


THIS_MAC = ("local", "localhost", "127.0.0.1")  # the build-runner names that are the manager's Mac (the Pro)


def on_this_mac(runner: str) -> bool:
    """A `[check]` runner entry that is the manager's Mac: `local`, or a gate dir over ssh to localhost."""
    return runner.partition(":")[0] in THIS_MAC


def _build_hosts(cfg: Config, hour: int | None = None) -> tuple:
    """The build runners in the order tried: between `[check].night_hours` the `night_build_remotes`, else `build_remotes`, else the single
    `build_remote`, else none, each ordered by `by_idleness` (load per core from the runners' latest rows). "local" is this Mac and keeps its place."""
    if cfg.night_hours and cfg.night_build_remotes:
        a, b = cfg.night_hours
        h = time.localtime().tm_hour if hour is None else hour
        if daily_window.in_hours(h, a, b):
            return _free_first(cfg, by_idleness(_in_hours(cfg, tuple(cfg.night_build_remotes)), cfg))
    return _free_first(cfg, by_idleness(_in_hours(cfg, tuple(cfg.build_remotes) or ((cfg.build_remote,) if cfg.build_remote else ())), cfg))


def _free_first(cfg: Config, hosts: tuple) -> tuple:
    """With `build_lock_per_runner` and more than one build runner entry: those with no build on them first, the order otherwise kept."""
    if not cfg.build_lock_per_runner or len(hosts) < 2:
        return hosts
    busy = _build_busy(cfg)
    return tuple(sorted(hosts, key=lambda h: h in busy))


def _in_hours(cfg: Config, hosts: tuple) -> tuple:
    """`hosts` without the runners outside their `[check].runner_hours` (#7762); all of them when that would leave none, so a Swift run
    is never NOT RUN for the clock alone."""
    return tuple(h for h in hosts if not out_of_hours(cfg, h)) or hosts


@daily_lock.not_run_on_wait_expired
def _swift_here(root, cfg: Config, cmd: tuple, timeout_s: float | None) -> dict | None:
    """A Swift test command on this Mac, the last build runner (`"local"` in `[check].build_remotes`). None unless `[check].local_fallback`
    is on, or when this Mac has less than `local_min_free_gb` free. One heavy job at a time under the build lock, in the stable build tree
    with its derived data beside it; the row is shaped like `_remote_build`'s."""
    if not cfg.local_fallback or not cfg.build_tree:
        return None
    tree = Path(cfg.build_tree)
    tree.parent.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(tree.parent).free / 2**30 < cfg.local_min_free_gb:
        journal.append("check", state="build-local-down", rung="swift-tests", detail=f"under {cfg.local_min_free_gb:g} GiB free on this Mac")
        return None
    argv = [str(tree.parent / "derived-local") if a == "derived" else a for a in cmd]
    with build_lock(cfg), pytest_slots.swift_launch(_JAIL):  # #8262, the loop's own jail never the head's harness.toml: heavy Python admission pauses while the test host launches and the run goes
        src = _stable_build_tree(root, cfg)
        r = _run("test", tuple(argv), src, timeout_s or cfg.build_timeout_s, cfg, log=journal.STATE / "build-logs" / f"test-{time.strftime('%Y%m%d-%H%M%S')}-local.log")
    return {"ok": r["ok"], "skipped": False, "results": [r]}


COULD_NOT_RUN = re.compile(r"Could not launch [^\n]{0,120}|Launchd job spawn failed[^\n]{0,80}|\*\* TEST EXECUTE FAILED \*\*")


def swift_count(log: str, names: list) -> tuple[int, int]:
    """(tests executed, failed) from an xcodebuild test log: XCTest's last `Executed N tests, with F failures` plus Swift Testing's
    last `Test run with N tests`; failed is at least the failing names read. 0 when neither total is printed."""
    xc = re.findall(r"Executed (\d+) tests?, with (\d+) failures?", log)
    st = re.findall(r"Test run with (\d+) tests?", log)
    count = (int(xc[-1][0]) if xc else 0) + (int(st[-1]) if st else 0)
    return count, max(int(xc[-1][1]) if xc else 0, len(names))


SWIFT_UP_GREENS = 2  # local.train.swift-down-holds-app-steps: green Swift runs after a down spell before the app steps board as usual


def swift_down() -> dict | None:
    """local.train.swift-down-holds-app-steps: `swift-down.json` in the state dir, {down, since, runner, reason, train, greens}: down
    while a train's Swift rung was NOT RUN after its retry, then recovering (down False) until SWIFT_UP_GREENS green runs; None after."""
    return _state_json_read("swift-down.json", None)


def _swift_down_write(d: dict) -> None:
    _state_json_write("swift-down.json", d)


def swift_down_set(runner: str, reason: str, by: str) -> None:
    """Swift is down: the train `by`'s swift-tests rung ended NOT RUN on `runner` after its retry. One `swift-down` row per spell."""
    if (d := swift_down()) and d.get("down"):
        return
    reason = reason.removeprefix("NOT RUN: ").strip()[:300]
    _swift_down_write({"down": True, "since": time.strftime("%Y-%m-%dT%H:%M:%S"), "runner": runner, "reason": reason, "train": by, "greens": 0})
    journal.append("swift-down", runner=runner, reason=reason, train=by)


def swift_down_ran(ok: bool, runner: str) -> None:
    """A Swift run on `runner` executed at least one case: a down fact turns to recovering (one `swift-up` row), and each green counts
    toward SWIFT_UP_GREENS, when the fact is removed."""
    if (d := swift_down()) is None:
        return
    if d.get("down"):
        journal.append("swift-up", runner=runner, ok=ok, was=d.get("runner"), since=d.get("since"))
    greens = (0 if d.get("down") else int(d.get("greens", 0))) + (1 if ok else 0)
    if greens >= SWIFT_UP_GREENS:
        (journal.STATE / "swift-down.json").unlink(missing_ok=True)
        return
    _swift_down_write({**d, "down": False, "greens": greens})


SWIFT_CANARY = "swift-canary.json"
_CANARY_LOCK = threading.Lock()
SWIFT_CANARY_DOWN_S = 900  # while Swift is down, or a runner's last Swift run was NOT RUN, its canary repeats this often
HUNG = re.compile(r"hung before establishing connection[^\n]{0,80}|Test runner exited before starting test execution[^\n]{0,40}")


def swift_canary_read() -> dict:
    """local.check.swift-canary: {runner: {fit, why, at, cases}} from `swift-canary.json` in the state dir; fit None = unknown."""
    return _state_json_read(SWIFT_CANARY, {})


def swift_canary_unfit() -> dict:
    """{runner: why} for every runner whose last canary said unfit. Unknown and fit runners are not in it."""
    return {h: r.get("why", "") for h, r in swift_canary_read().items() if r.get("fit") is False}


def swift_canary_due(host: str, cfg: Config, now: float | None = None) -> bool:
    """No canary yet, one older than `swift_canary_max_age_min`, or (older than SWIFT_CANARY_DOWN_S) while Swift is down or the runner's
    last Swift run today was NOT RUN for a runner fault, or its last canary said unfit."""
    now = time.time() if now is None else now
    rec = swift_canary_read().get(host) or {}
    at = rec.get("at")
    if at is None or now - at >= cfg.swift_canary_max_age_min * 60:
        return True
    return now - at >= SWIFT_CANARY_DOWN_S and (rec.get("fit") is False or bool((swift_down() or {}).get("down")) or host in swift_faulted_today())


CRASH_REPORTS = "cd ~/Library/Logs/DiagnosticReports 2>/dev/null && grep -lE 'EXC_BAD_ACCESS|SIGBUS' Fichero-*.ips 2>/dev/null; true"


def _crash_reports(host: str) -> set[str] | None:
    """Names of the Fichero-*.ips crash reports on the runner that show EXC_BAD_ACCESS or SIGBUS; None when it cannot be asked."""
    r = _ssh(host.partition(":")[0], CRASH_REPORTS, 60)
    return set(r.stdout.decode(errors="replace").split()) if r.returncode == 0 else None


def _clean_canary(root, cfg: Config, host: str) -> dict:
    """The runner's derived dir emptied and built once more (build-for-testing under the build and heavy locks, the kept products recorded
    again), then the canary once more."""
    base = cfg.swift_tests if "-derivedDataPath" in cfg.swift_tests else (*cfg.swift_tests, "-derivedDataPath", "derived")
    lim = int(cfg.swift_canary_limit_s)
    _remote_build(root, replace(cfg, build_remote=host), (*base, "build-for-testing"), "test", reuse=False, timeout_s=lim * 10, lock_wait_s=lim, clean=True)
    out = _swift_canary_run(root, cfg, host)
    if out["fit"] is None:  # the clean build left no products: the runner is unfit, not unknown
        out.update(fit=False, why="the clean rebuild after a crash of the test host built no products")
    return out


def swift_canary(root, cfg: Config, host: str, cold: bool = False) -> dict:
    """local.check.swift-canary: a canary that ends "the test host did not run a case" while a new Fichero-*.ips on the runner shows
    EXC_BAD_ACCESS or SIGBUS (a stale incremental build) clears the runner's derived dir and runs once more on a clean build; that
    second result stands, and one `swift-canary-clean` row says the runner, the report and the result."""
    if cold and cfg.swift_tests and not (_built_read().get(host) or {}).get("xctestrun"):  # #8420: a failed build dropped the kept products; the recovery canary builds the base first
        with contextlib.suppress(TimeoutError):  # the canary below then reports "no kept products": unknown
            _remote_build(root, replace(cfg, build_remote=host), (*(cfg.swift_tests if "-derivedDataPath" in cfg.swift_tests else (*cfg.swift_tests, "-derivedDataPath", "derived")), "build-for-testing"), "test", reuse=False, timeout_s=max(int(cfg.swift_canary_limit_s), 1800), lock_wait_s=int(cfg.swift_canary_limit_s))
    before = _crash_reports(host) if (_built_read().get(host) or {}).get("xctestrun") else None  # None: no products (nothing runs) or no answer
    out = _swift_canary_run(root, cfg, host)
    after = _crash_reports(host) if before is not None and out["fit"] is False and out["why"].startswith("the test host did not run a case") else None
    if after is not None and (new := sorted(after - before)):
        out = _clean_canary(root, cfg, host)
        journal.append("check", state="swift-canary-clean", rung="swift-canary", runner=host, crash=new[-1], fit=out["fit"], why=out["why"])
    return _swift_canary_record(host, out)


def _swift_canary_run(root, cfg: Config, host: str) -> dict:
    """local.check.swift-canary: one small named suite (`[check].swift_canary`) with test-without-building against `host`'s kept products,
    hard-limited to `swift_canary_limit_s`, through `_remote_build` like every Swift run (build lock, the runner's heavy lock). At least one case run = fit, failing cases or not;
    hung, could not launch, ran no case or the limit hit = unfit, with the reason; no kept products = unknown (fit None). The result is
    evidence about the runner only: no Swift rung of any step, no green, no red. A fit run while Swift is down ends the down fact."""
    kept = _built_read().get(host) or {}
    xt = kept.get("xctestrun", "")
    out = {"runner": host, "fit": None, "why": "no kept products: the first real run decides", "at": time.time(), "cases": 0}
    if xt and cfg.swift_canary and cfg.swift_test_target and cfg.swift_tests:
        dest = [a for i, a in enumerate(cfg.swift_tests) if a == "-destination" or (i and cfg.swift_tests[i - 1] == "-destination")]
        cmd = (cfg.swift_tests[0], "-xctestrun", xt, *dest, *(f"-only-testing:{cfg.swift_test_target}/{x}" for x in cfg.swift_canary), "test-without-building")
        lim, t0 = int(cfg.swift_canary_limit_s), time.time()
        # the same path as every Swift run: the build lock and the runner's one-heavy-job lock, so no build runs beside it; each lock
        # wait has its own `lim` (#7274: 26 'limit hit' on m4 in two days were mostly the wait behind a build), the run keeps all of it
        try:
            r = _remote_build(root, replace(cfg, build_remote=host), cmd, "test", reuse=False, timeout_s=lim, lock_wait_s=lim)
        except TimeoutError as e:
            r = {"lock_busy": True, "results": [{"stderr_tail": str(e)}]}
        row = ((r or {}).get("results") or [{}])[0]
        said = "\n".join(row.get(k) or "" for k in ("stdout_tail", "stderr_tail", "errors"))
        count, failed = swift_count(said, [])
        out.update(cases=count, failed=failed, seconds=round(time.time() - t0, 1))
        if r and r.get("lock_busy"):  # it only waited: nothing ran, nothing is known of the runner
            out.update(why=f"the canary did not run: {row.get('stderr_tail') or 'the heavy lock stayed held'}: the first real run decides")
        elif (_built_read().get(host) or {}) != kept:  # a build took its turn first and replaced the products this ran against: says nothing of the host
            out.update(why="a build changed the runner's kept products while the canary waited: the first real run decides")
        elif r is None:
            out.update(fit=False, why="the runner could not be reached")
        elif count > 0:
            out.update(fit=True, why="")
        elif row.get("timed_out"):
            out.update(fit=False, why=f"the canary hit its {lim} s limit" + (f": {m.group(0)}" if (m := HUNG.search(said)) else ""))
        else:
            m = HUNG.search(said) or COULD_NOT_RUN.search(said)
            out.update(fit=False, why=f"the test host did not run a case: {m.group(0) if m else said.strip()[-200:] or 'no output'}")
            mark_test_host_stale(host, "the canary's test host ran no case")
    return out


def _swift_fault_at(host: str) -> float:
    """When the machine's (the host before ':') last swift-tests row with a runner was NOT RUN for a runner fault; 0.0 when its last such row is not one."""
    last = None
    for r in journal.rows():
        if r.get("event") == "check" and r.get("rung") == "swift-tests" and (r.get("runner") or "").partition(":")[0] == host.partition(":")[0]:
            last = r
    if not last or last.get("state") != "not-run" or not last.get("runner_fault"):
        return 0.0
    try:
        return time.mktime(time.strptime(last.get("ts", "")[:19], "%Y-%m-%dT%H:%M:%S"))
    except ValueError:
        return 0.0


def _swift_canary_record(host: str, out: dict) -> dict:
    """The canary's result kept, journaled and alerted; a fit one while Swift is down ends the down fact."""
    kept = False
    with _CANARY_LOCK:  # the runners' canaries finish in parallel threads: one read-modify-write at a time
        old = swift_canary_read()
        # local.check.swift-canary (#7815): a canary that did not run (fit None) says nothing of the runner, so it never replaces a fit
        # record newer than the machine's last runner fault; the attempt is still journaled
        kept = out["fit"] is None and (old.get(host) or {}).get("fit") is True and (old[host].get("at") or 0) > _swift_fault_at(host)
        if not kept:
            _state_json_write(SWIFT_CANARY, {**old, host: out})
    journal.append("check", state="swift-canary", rung="swift-canary", runner=host, fit=out["fit"], why=out["why"], cases=out["cases"], kept_fit=kept or None)
    if out["fit"] is False:
        _rung_alert(f"swift-canary-{time.strftime('%Y-%m-%d')}-{host.partition(':')[0]}", f"the Swift canary says {host} is unfit: {out['why']}")
    elif out["fit"] and host.partition(":")[0] not in swift_benched() and not swift_held_lately():  # a canary runs where the route lets no
        # Swift run go (2026-12-06 08:21-12:47: fit, a train, held, down), so a held spell keeps the fact
        swift_down_ran(True, host)  # #8634: a case ran there: Swift is up, and a canary pass is a green toward SWIFT_UP_GREENS (trains do not run Swift while it is down)
    return out


_CANARY_TICK: list = [None]
_PROBE_TICK: list = [None]
SWIFT_PROBE = "swift-probe.json"
SWIFT_PROBE_S = 1200  # local.train.swift-down-holds-app-steps: while Swift is down, the Swift tests run on base this often, no train needed
SWIFT_DOWN_ALERT_S = 7200  # a down fact this old with no probe since it began: one alert


def swift_probe(root, cfg: Config) -> dict:
    """While Swift is down, the Swift tests on base through `swift_tests` on a runner `routed` keeps (#8724: the train's one answer; with none, a NOT RUN row at once and no build lock): a run that executed any
    case has already called `swift_down_ran` (the fact turns to recovering, no green credited); a NOT RUN keeps the fact. One `swift-probe` row, the result
    kept in `swift-probe.json` for the rate and the alert."""
    t0 = time.time()
    r = swift_tests(root, routed(cfg, cfg.swift_tests, "swift-probe", rows_only=True), cfg.swift_smoke or cfg.swift_canary, bypass_bench=True, credit_green=False)  # local.check.swift-probe-uses-smoke (#8422): never the whole plan. #8354: a benched runner with no kept products has no canary to lift the bench; the probe is the one run that may
    ran = not r.get("not_run") and not r.get("skipped") and not r.get("held")
    rec = {"at": t0, "ran": ran, "ok": bool(r.get("ok")), "why": "" if ran else (r.get("stdout_tail") or "")[:300]}
    _state_json_write(SWIFT_PROBE, rec)
    journal.append("swift-probe", ran=ran, ok=rec["ok"], why=rec["why"], seconds=round(time.time() - t0, 1))
    return rec


def _swift_down_since(d: dict, now: float) -> float:
    try:
        return time.mktime(time.strptime(d.get("since", ""), "%Y-%m-%dT%H:%M:%S"))
    except ValueError:
        return now


def swift_probe_train_due(minutes: float, boardable: int, held: int, now: float | None = None) -> str:
    """local.train.swift-down-probe-train: why the next train is a probe, "" when it is not. While a Swift down fact stands (down, or
    recovering with swift-held steps waiting) and `held` steps wait: one when `minutes` have passed since the down time or the last probe
    (the base probe's record counts, and so does a train probe's). local.reliable.probe-honours-its-timer (#7304): also when nothing else
    can board; that path once answered at once, and probe trains ran back to back."""
    now = time.time() if now is None else now
    d = swift_down() or {}
    if not d or held <= 0 or (_PROBE_TICK[0] and _PROBE_TICK[0].is_alive()) or swift_held_lately(now, max(SWIFT_PROBE_S, minutes * 60)) or ((seen := {r["runner"].partition(":")[0] for r in journal.rows() if r.get("event") == "check" and r.get("rung") == "swift-tests" and r.get("runner")}) and seen <= set(swift_benched(now))):  # #8420: no Swift runner eligible now (every machine benched)  # a live base probe answers the question; a hold waits the whole swift_probe_min, not 20 min
        return ""
    last = max(_swift_down_since(d, now), _state_json_read(SWIFT_PROBE, {}).get("at", 0.0))
    if now - last < minutes * 60:
        return ""
    return "nothing else can board" if boardable <= 0 else "swift_probe_min passed"


SWIFT_HELD = ("no build runner fits", "every Swift runner is benched", "no Swift runner passed its canary")  # swift_tests' holds before any build


def swift_held_lately(now: float | None = None, within: float = SWIFT_PROBE_S) -> str:
    """local.train.swift-down-probe-train: the reason when the last swift-tests row was held before any build (SWIFT_HELD) less than
    `within` seconds (SWIFT_PROBE_S by default) ago, "" otherwise. 2026-12-06 08:21-12:47: eight probe trains ran their Python rungs for 20-30 min each only to hold
    there; the base probe asks the same question in seconds and ends the down fact when a case runs."""
    from fichero_builder.swift_hold import held_reason
    return held_reason(journal.rows(), time.time() if now is None else now, within, SWIFT_HELD)


def swift_probe_train_boarded(tid: str, key: str, why: str) -> None:
    """The oldest app step `key` boards train `tid` alone as the probe: one `swift-probe` row, and the time kept for the next probe's timer."""
    _state_json_write(SWIFT_PROBE, {"at": time.time(), "ran": False, "ok": False, "why": f"train {tid} carries {key}"})
    journal.append("swift-probe", kind="train", train=tid, step=key, why=why)


def swift_probe_tick(root, cfg: Config, now: float | None = None) -> None:
    """Each loop tick while Swift is down: a probe in the background when the last one is SWIFT_PROBE_S old (none running), and one alert
    when the down fact is older than SWIFT_DOWN_ALERT_S and no probe has run since it began."""
    now = time.time() if now is None else now
    d = swift_down() or {}
    if not (d.get("down") or swift_benched()) or not cfg.swift_tests:  # #8354: a bench alone also probes
        return
    last = _state_json_read(SWIFT_PROBE, {}).get("at", 0.0)
    since = _swift_down_since(d, now)
    if d.get("down") and now - since >= SWIFT_DOWN_ALERT_S and last < since:
        _rung_alert("swift-down", f"Swift has been down since {d.get('since')} ({d.get('runner')}: {d.get('reason', '')[:150]}) and no probe has run: steps wait for it")
    if now - last >= SWIFT_PROBE_S and not any(x and x.is_alive() for x in (_PROBE_TICK[0], _CANARY_TICK[0])) and not importlib.import_module("fichero_builder.queue").train_running() and build_lock_free(cfg):  # lazy import: queue imports this module; #8420: a 9 min base probe beside the 15 s canary and a probe train held the build lock 552 s
        _state_json_write(SWIFT_PROBE, {"at": now, "ran": False, "ok": False, "why": "base probe started"})  # at its start, so swift_probe_train_due boards no probe train in this tick
        _PROBE_TICK[0] = threading.Thread(target=_in_thread, args=(set(), "swift-probe", swift_probe, root, cfg), name="swift-probe-tick", daemon=True)
        _PROBE_TICK[0].start()


def swift_canary_tick(root, cfg: Config) -> None:
    """Each loop tick: while Swift is down or a machine is benched after a runner fault (#8259: a fit canary lifts the bench), the canary of each runner
    that is due (every SWIFT_CANARY_DOWN_S) runs in the background; a fit one ends the down fact. One at a time. The probe (swift_probe_tick) runs beside it."""
    t = _CANARY_TICK[0]
    if ((swift_down() or {}).get("down") or swift_benched()) and cfg.swift_tests and cfg.swift_canary and not (t and t.is_alive()):
        _CANARY_TICK[0] = threading.Thread(target=swift_canaries, args=(root, cfg, False, True), name="swift-canary-tick", daemon=True)
        _CANARY_TICK[0].start()
    swift_probe_tick(root, cfg)


def swift_canaries(root, cfg: Config, force: bool = False, cold: bool = False) -> dict:
    """The canary on every Swift runner whose last one is due (all, with `force`), the runners in parallel. {runner: record}."""
    hosts = tuple(h for h in _build_hosts(cfg) if not on_this_mac(h))
    due = [h for h in hosts if force or swift_canary_due(h, cfg)]
    with ThreadPoolExecutor(max(1, len(due))) as pool:
        return dict(zip(due, pool.map(lambda h: _in_thread(set(), "swift-canary", swift_canary, root, cfg, h, cold), due)))


def swift_tests(root, cfg: Config, only: list[str] | tuple = (), timeout_s: float | None = None, stuck_retried: bool = False, clean: bool = False, bypass_bench: bool = False, credit_green: bool = True) -> dict:
    """The Swift unit tests (not a per-step rung; the merge train runs it once per train): `[check].swift_tests` with build-for-testing,
    then test-without-building, on `[check].build_remote` in the runner's one kept DerivedData. A test target that does not compile
    is RED with the compiler errors; failing tests are RED naming them. No runner, or one that cannot run it, is a not-run row (never green)."""
    from fichero_builder import build_reap; build_reap.reap(root); host = ""  # noqa: E702 - local.runner.reap-orphan-worker-builds; the runner it ran on, once one is chosen; `fault`: the runner's fault, not the selection's (swift_faulted_today)
    bad = {}; crashed = [False]  # noqa: E702 -# the log said "Test crashed with signal": the row carries `crashed`, so the train can rebuild clean and run once more
    def not_run(why: str, detail: str = "", fault: bool = False) -> dict:
        journal.append("check", state="not-run", rung="swift-tests", reason=why, detail=detail[-300:], runner=host, **({"runner_fault": True} if fault else {}))
        return {"ok": False, "skipped": False, "not_run": True, "stdout_tail": f"NOT RUN: {why}\n{detail[-300:]}".strip(), "stderr_tail": "", "results": [],
                **({"crashed": True} if crashed[0] else {})}
    if not cfg.swift_tests:
        return {"ok": True, "skipped": True, "stdout_tail": "skipped: no [check].swift_tests", "results": []}
    hosts = _build_hosts(cfg)
    if any(not on_this_mac(h) for h in hosts):  # owner 2026-12-03: the app build and the Swift tests never run on this Mac while a runner is named
        hosts = tuple(h for h in hosts if not on_this_mac(h))
    if hosts and (bad := {h: w for h, w in swift_canary_unfit().items() if h in hosts}):  # local.check.swift-canary: held before any build-for-testing
        hosts = tuple(h for h in hosts if h not in bad)
        if not hosts:
            why = "no Swift runner passed its canary: " + "; ".join(f"{h}: {w}" for h, w in bad.items())
            return {**not_run(why), "held": why}
    if hosts and not bypass_bench and (benched := swift_benched()) and any(h.partition(":")[0] in benched for h in hosts):  # local.check.swift-runner-benched
        left = tuple(h for h in hosts if h.partition(":")[0] not in benched)
        if not left:  # held at once: no build-for-testing on a machine that just failed one
            why = "every Swift runner is benched after a runner fault: " + "; ".join(benched.values())
            return {**not_run(why), "held": why}
        hosts = left
    if not hosts:
        why = "no build runner fits the Swift tests (no runner row fit, see the route row); never this Mac"
        _rung_alert("swift-tests", why)
        return {**not_run(why), "held": why}
    given = list(only)  # a run that goes to another runner asks again with the names it was given, not the selectors made from them
    if only and cfg.swift_test_target:
        asked, only = list(only), swift_selectors(only, cfg.swift_test_target)
        if not only:  # never the whole plan for a selection no name of which reads as a suite
            return not_run("no -only-testing selector could be read from the names", ", ".join(asked)[:300])
    t0 = time.time()
    base = cfg.swift_tests if "-derivedDataPath" in cfg.swift_tests else (*cfg.swift_tests, "-derivedDataPath", "derived")  # the runner's kept dir is put in by _remote_build
    def on(h: str, cmd: tuple, limit):
        return _swift_here(root, cfg, cmd, limit) if h == "local" else _remote_build(root, replace(cfg, build_remote=h), cmd, "test", reuse=False, timeout_s=limit,
                                                                                    **({"clean": True} if clean and cmd[-1] == "build-for-testing" else {}))  # `clean`: the derived dir emptied before this build
    sha = (_lines(root, "rev-parse", "HEAD") or [""])[0]
    hosts = tuple(sorted(hosts, key=lambda h: not built_for_testing(h, sha)))  # the runner that built this candidate leads
    host, b, xctestrun = "", None, ""
    for host in hosts:
        if xctestrun := built_for_testing(host, sha) if host != "local" and not clean else "":
            b = {"ok": True, "results": []}  # the build rung built it here: nothing to build again
            break
        if (b := on(host, (*base, "build-for-testing"), timeout_s)) is not None:
            if b.get("lock_busy"): return {**not_run("the local build lock stayed held; the Swift tests did not run", host), "lock_busy": True}  # noqa: E701 - nothing was built
            break
    if b is None:
        why = f"no build runner reachable ({', '.join(hosts)}): the Swift tests wait; the train is held, not red" + "".join(f"; {h} is canary-unfit: {w}" for h, w in bad.items())
        _rung_alert("swift-tests", why)
        return {**not_run("every build runner is unreachable", ", ".join(hosts)), "runner_down": True, "held": why}
    def elsewhere(row: dict, stuck: bool = False) -> dict:
        """The run goes to the next build runner in this call. A stuck run gets one such retry; a second stuck run is returned as it is."""
        rest = tuple(h for h in hosts if h != host)
        if not rest or (stuck and stuck_retried):
            return row
        return swift_tests(root, replace(cfg, build_remote=rest[0], build_remotes=rest, night_build_remotes=()), given,
                           None if timeout_s is None else max(60.0, timeout_s - (time.time() - t0)), stuck_retried or stuck, bypass_bench=bypass_bench, credit_green=credit_green)
    if b.get("stuck"):
        return elsewhere({**not_run(f"the Swift build stopped: {b['stuck']}", fault=len(hosts) > 1 or stuck_retried), "stuck": b["stuck"]}, True)  # #8552: one stall on the only runner benches nothing
    if b.get("remote_env_red"):
        return not_run(with_disk_cause("the runner could not build (not a compile error)", cfg.machines, host), b["results"][0].get("stderr_tail") or "", fault=True)
    if not b["ok"] and (why := runner_fault(b["results"][0])):
        return not_run(with_disk_cause(why, cfg.machines, host), b["results"][0].get("stderr_tail") or "", fault=True)
    if not b["ok"]:
        row = b["results"][0]
        return {"ok": False, "skipped": False, "stdout_tail": "RED: the test target does not compile\n" + (row.get("errors") or row.get("stdout_tail") or "")[-3000:],
                "stderr_tail": row.get("stderr_tail") or "", "results": [row]}
    left = None if timeout_s is None else max(60.0, timeout_s - (time.time() - t0))
    budget = cfg.swift_tests_budget_s if cfg.swift_tests_budget_s and (left is None or cfg.swift_tests_budget_s < left) else 0  # #8596: the rung's own budget, when it is the shorter limit
    left = budget or left
    if xctestrun:  # -xctestrun takes the place of -project/-scheme/-testPlan; the destination and the per-test timeouts stay
        dest = [a for i, a in enumerate(base) if a == "-destination" or (i and base[i - 1] == "-destination")]
        cmd = (base[0], "-xctestrun", xctestrun, *dest, *hung_test.timeout_flags(base), *(f"-only-testing:{x}" for x in only), "test-without-building")
    else:
        cmd = (*base, *(f"-only-testing:{x}" for x in only), "test-without-building")
    t = on(host, cmd, left)
    if t is None:  # the runner stopped answering mid-run (marked down by _remote_build): the next runner takes it in this tick
        return elsewhere(not_run("the build runner became unreachable", fault=True))
    if t.get("lock_busy"): return {**not_run("the local build lock stayed held; the Swift tests did not run", host), "lock_busy": True}  # noqa: E701
    if budget and t["results"][0].get("timed_out"): return hung_test.over_budget(t, host, t0, only, budget)  # noqa: E701
    if t.get("stuck"):
        return hung_test.red(t, hung, host, t0, only) if (hung := hung_test.named(t["results"][0])) else elsewhere({**not_run(f"the Swift tests stopped: {t['stuck']}", fault=len(hosts) > 1 or stuck_retried), "stuck": t["stuck"]}, True)
    said = "\n".join((x.get("stderr_tail") or "") + (x.get("stdout_tail") or "") for x in t.get("results") or [])
    if NOT_IN_PLAN.search(said):  # no runner can run what the builder asked for: one alert, never a retry on another runner
        what = next((ln for ln in said.splitlines() if NOT_IN_PLAN.search(ln)), "")[-300:]
        _rung_alert("swift-tests", f"builder error: xcodebuild refused an -only-testing selector: {what}")
        return {"ok": False, "skipped": False, "builder_error": True, "stdout_tail": f"BUILDER ERROR: an -only-testing selector the test plan lacks\n{what}",
                "stderr_tail": "", "results": t.get("results") or []}
    if t.get("remote_env_red"):
        return not_run("the runner could not run the tests (not a test failure)", t["results"][0].get("stderr_tail") or "", fault=True)
    row = t["results"][0]
    out = (row.get("stdout_tail") or "")
    if not t["ok"] and (why := with_disk_cause(runner_fault(row), cfg.machines, host)):
        return elsewhere(not_run(why, row.get("stderr_tail") or out, fault=True))  # #8422: another runner runs the tests, never the one that faulted
    try:  # the names from the whole log: the tail cut the top of a long `Failing tests:` list (2026-11-26 14:16: 0 names read of 40)
        full = Path(row["log"]).read_text(errors="replace") if row.get("log") and Path(row["log"]).is_file() else out
    except OSError:
        full = out
    if not t["ok"] and (sample := unreadable_tree(full, host)):  # the runner's fault: the train's retry, hold and one alert a day
        _rung_alert(f"swift-tree-{time.strftime('%Y-%m-%d')}-{host.partition(':')[0]}", f"{host} cannot read its build tree: the Swift tests do not go there today")
        return not_run("the runner cannot read its build tree", sample, fault=True)
    if not t["ok"] and SYMBOL_MISMATCH.search(full + "\n" + out):  # a build tree in two states: the runner's fault, not the app's
        if clean:
            return not_run("the build tree still mismatches after a clean rebuild (not a test failure)", out, fault=True)
        journal.append("check", state="swift-symbol-mismatch", rung="swift-tests", runner=host, detail="the tests loaded a bundle built against another app build: rebuilt clean, run once more")
        return swift_tests(root, cfg, only, None if timeout_s is None else max(60.0, timeout_s - (time.time() - t0)), stuck_retried, clean=True, bypass_bench=bypass_bench, credit_green=credit_green)
    names = failing_cases(full)
    crashed[0] = bool(TEST_CRASHED.search(full + "\n" + out))
    count, failed = swift_count(full + "\n" + out, names)
    secs = round(time.time() - t0, 1)
    if not names and not failed and (count == 0 or (not t["ok"] and COULD_NOT_RUN.search(full + "\n" + out))):
        # dev-workflows.check.swift-tests-command (2026-12-03: six 0-test runs on the Pro read RED and sent three steps back): a run
        # that executed no case, or could not launch its host and names no failing case, is NOT RUN, never red and never green
        if only and count == 0 and t["ok"]:  # the selection is the builder's error, never the step's: the whole suite runs in this call
            missed = selection_missed(only, full + "\n" + out)
            journal.append("check", state="swift-selection-empty", rung="swift-tests", runner=host, selectors=list(only),
                           detail=f"{', '.join(missed)[:300]} matched no test (a class renamed or moved, a Swift Testing suite named the XCTest way, or a test the step deleted): the whole suite runs instead")
            left = None if timeout_s is None else max(60.0, timeout_s - (time.time() - t0))
            return {**swift_tests(root, cfg, (), left, stuck_retried, bypass_bench=bypass_bench, credit_green=credit_green), "selection_missed": missed}
        if m := COULD_NOT_RUN.search(full + "\n" + out):
            return elsewhere(not_run(f"the runner could not run the tests (not a test failure): {count} test(s) executed: {m.group(0)}", out[-300:], fault=True))  # #8422
        return not_run(ZERO_TESTS, out, fault=True)  # the reason the velocity watchdog counts
    # local.train.swift-tests-against-base (train-20261203-214318): a run cut early names cases in `Failing tests:` that never ran;
    # only a `✘ Test ... failed` or XCTest `Test Case '...' failed` line is a case that ran and failed
    run = re.findall(r"Test run with \d+ tests? in (\d+) suites? (?:passed|failed) after ([\d.]+) seconds?(?: with (\d+) issues?)?", full + "\n" + out)
    ran_suites, cut_at, issues = (int(run[-1][0]), float(run[-1][1]), int(run[-1][2]) if run[-1][2] else None) if run else (None, None, None)
    early = {}
    if (only and ran_suites is not None and len(only) > ran_suites) or (issues is not None and failed > issues):
        ran_failing = sorted({x.strip('"') for x in re.findall(r"✘ Test (?!run with )(.+?) failed after", full + "\n" + out)}
                             | set(re.findall(r"Test [Cc]ase '([^']+)' failed", full + "\n" + out)))
        ran_failed = len(ran_failing)
        # train-20261207-111304: Swift Testing's run line counts no XCTest class and no XCTest failure, and xcodebuild lists an XCTest
        # case that ran as `Suite.test()` beside its `-[Target.Suite test]` line. Neither count says the run was cut: only a listed
        # case with no ran-and-failed line of its own does (an XCTest case by its name, the rest by their number)
        xc = {m.group(1) + "." + m.group(2) + "()" for n in names if (m := re.match(r"-\[(?:\w+\.)?(\w+) (\w+)\]$", n))}
        listed = {n for n in names if not n.startswith("-[")} - xc
        never_ran = max(0, len(listed) - (ran_failed - len(xc)))
        if never_ran > count:
            return not_run(f"the run ended early: {never_ran} of the named cases never ran, {count} test(s) executed", out[-300:])
        if never_ran:
            failed = ran_failed
            early = {"early": True, "selected": len(only) if only else "whole", "ran": ran_suites, "cut_at_s": cut_at, "never_ran": never_ran,
                     "ran_failing": ran_failing}
    missed = selection_missed(only, full + "\n" + out) if only else []
    if missed:  # the runner ran the names that matched and said nothing of the rest
        journal.append("check", state="swift-selection-empty", rung="swift-tests", runner=host, selectors=list(only),
                       detail=f"{', '.join(missed)[:300]} matched no test (a class renamed or moved, a Swift Testing suite named the XCTest way, or a test the step deleted); the others ran")
    journal.append("check", state="swift-tests", rung="swift-tests", ok=t["ok"], seconds=secs, tests=count, failures=failed, runner=host,
                   suites=len(only) if only else "whole", build_reused=bool(xctestrun))  # the selection's size beside its time: SWIFT_SELECT_MAX is set from these
    swift_down_ran(bool(t["ok"]) and credit_green, host)  # it executed cases: Swift is up
    head = f"swift-tests: {count} tests, {failed} failed, {secs} s"
    if early:
        head = (f"swift-tests: {count} tests, {failed} failed, {early['never_ran']} never ran, {secs} s (ended early: {early['selected']} suites "
                f"selected, {ran_suites} ran, cut at {cut_at} s)")
    if not t["ok"]:
        return {"ok": False, "skipped": False, "stdout_tail": f"RED: {head}\nfailing: {', '.join(names) or '(no test name read)'}\n" + out[-2000:],
                "stderr_tail": row.get("stderr_tail") or "", "results": [row], "failing": names, "failures": failed, "seconds": secs, **early, **({"crashed": True} if crashed[0] else {}), **({"selection_missed": missed} if missed else {})}
    return {"ok": True, "skipped": False, "stdout_tail": head, "stderr_tail": "", "results": [row], **({"selection_missed": missed} if missed else {})}


def perf(root, since: str, changed: list[str], cfg: Config) -> dict:
    """The perf rung: the engine half, and, when a changed path is under `fichero/`, the Swift half. ok = both ok; a Swift-only batch is
    never "not required"."""
    if SCANS_OWED[0]:
        return {"ok": True, "skipped": True, "stdout_tail": "owed to the nightly: perf runs there, on an idle machine (#8256)", "stderr_tail": "", "results": []}
    eng = _perf_engine(root, since, changed, cfg)
    if not cfg.perf or not any(f.startswith(perf_rung.APP_PATHS) for f in changed):
        return eng
    sw = _perf_swift(root, cfg)
    if eng.get("skipped") and "not required" in eng.get("stdout_tail", ""):
        return sw
    return {**eng, "ok": eng["ok"] and sw["ok"], "skipped": False, "stdout_tail": (eng["stdout_tail"] + "\n" + sw["stdout_tail"])[-3500:],
            "results": [*eng.get("results", []), *sw.get("results", [])], **({"not_run": True} if eng.get("not_run") or sw.get("not_run") else {})}


def _grep_waivers(root, rev: str, dirs: tuple[str, ...]) -> tuple[dict[str, int], list[str]]:
    """In-code waiver counts per tool at `rev` over the scanned dirs, and the lines (for the issue numbers)."""
    from . import security_rung
    out = _lines(root, "grep", "-hE", WAIVER_RE, rev, "--", *dirs) or []
    return security_rung.waiver_counts({"all": "\n".join(out)}), out


def _added_lines(root, since: str, head: str, dirs: tuple[str, ...]) -> list[tuple[str, int, str]]:
    """(file, line number, text) of every line the range adds under the scanned dirs (`git diff -U0`)."""
    out, f, n = [], "", 0
    for line in _lines(root, "diff", "-U0", "--no-ext-diff", "--no-color", "--no-renames", f"{since}...{head}", "--", *dirs) or []:
        if line.startswith("+++ "):
            f = line[6:] if line.startswith("+++ b/") else ""
        elif line.startswith("@@"):
            m = re.search(r"\+(\d+)", line)
            n = int(m.group(1)) - 1 if m else 0
        elif line.startswith("+") and not line.startswith("+++"):
            n += 1
            out.append((f, n, line[1:]))
    return out


def _entries(doc) -> int:
    """How many findings a baseline file holds: bandit's {"results": [...]} or gitleaks's bare list."""
    return len(doc.get("results", [])) if isinstance(doc, dict) else len(doc)


def security_lints(root, since: str, head: str, approved=None, dirs: tuple[str, ...] = ()) -> list[str]:
    """What the batch's diff may not do (`scan-thresholds-and-waivers`): add a waiver without a rule, a reason and an issue; raise a
    tool's waiver count without an issue carrying the approved label; raise a baseline; write an osv ignore too far out or without a
    reason; write a gitleaks allowlist without a description."""
    from . import security_rung as sr
    out = sr.waiver_lint(_added_lines(root, since, head, dirs))
    base_c, base_lines = _grep_waivers(root, since, dirs)
    head_c, head_lines = _grep_waivers(root, head, dirs)
    issues = sorted({int(i) for line in head_lines if line not in set(base_lines) for i in re.findall(r"\(#(\d+)\)", line)})
    why: dict[int, str] = {}
    out += sr.waiver_ratchet(base_c, head_c, issues, approved or (lambda i: sr.issue_is_approved("".join(_lines(root, "remote", "get-url", "origin") or []), i, why)))
    out += [f"could not ask GitHub: issue #{i}: {r}" for i, r in sorted(why.items())]  # apart from "not labelled"
    for f in ("scripts/bandit_baseline.json", "scripts/gitleaks_baseline.json"):
        old, new = _lines(root, "show", f"{since}:{f}"), _lines(root, "show", f"{head}:{f}")
        if old is not None and new is not None:
            try:
                out += sr.baseline_raised(f, _entries(json.loads("\n".join(old))), _entries(json.loads("\n".join(new))))
            except ValueError:
                out.append(f"{f} does not read as JSON at one of the heads")
    for f, check in (("osv-scanner.toml", sr.osv_config_problems), ("scripts/gitleaks.toml", sr.gitleaks_config_problems)):
        if (text := _lines(root, "show", f"{head}:{f}")) is not None:
            try:
                out += check("\n".join(text))
            except (ValueError, tomllib.TOMLDecodeError) as e:
                out.append(f"{f} does not read: {e}")
    return out


SCANS_OWED = _PerThread(False)  # local.train.security-and-perf-once: the scanners and perf are the train's (work.do_check sets it)


def security(root, since: str, head: str, changed: list[str], cfg: Config) -> dict:
    """The security rung: the waiver lints, then `scripts/security_scan_run.py` over the batch (bandit with its baseline, semgrep with
    --baseline-commit, gitleaks over the batch's commits; osv-scanner only when `[check.security].osv` is on), reading only what is NEW.
    A scanner missing or at a version that is not pinned is REFUSED by name. Its table is in the row (`table`) and goes into the review
    prompt under SECURITY SCAN. Runs on `[check].build_remote` (never on this Mac) over the scratch tree shipped WITH its .git, under
    `[check.security].path`; an unreachable runner is a not-run row."""
    if not cfg.security:
        return {"ok": True, "skipped": True, "stdout_tail": "skipped: not configured", "results": []}
    dirs = tuple(cfg.security.get("dirs") or ())
    if not [f for f in changed if (dirs and f.startswith(dirs)) or f in ("osv-scanner.toml", "scripts/gitleaks.toml")]:
        return {"ok": True, "skipped": True, "stdout_tail": "not required: no changed path is under a scanned directory", "stderr_tail": "", "results": []}
    problems = security_lints(root, since, head, dirs=dirs)
    if SCANS_OWED[0]:  # the added-line lints only; the scanners run once on the train's candidate
        return _report_only("security", cfg.security, not problems, [*problems, "the scanners are owed to the train"])
    pins = dict(cfg.security.get("pins") or {})
    osv_on = bool(cfg.security.get("osv", False))
    if not cfg.build_remote:
        return _not_run("security", cfg.security, "no runner", "no [check].build_remote: the security scan never runs on the manager's Mac", {}, problems)
    # 2026-11-27 11:16 (train-20261127-111606): green on every rung but security, where the iMac said "bandit/semgrep/gitleaks is not
    # installed on the runner", and the train went back red. A runner without the pinned tools is a fault of the runner, never a
    # step's red: the next runner that has them scans; with none, a not-run row that is never red and one alert naming the runners
    tried, missing = [], {}
    for runner in dict.fromkeys([cfg.security.get("remote") or cfg.build_remote, *_runners(cfg)]):  # [check.security].remote first: its own gate dir and lock (#6589)
        if runner.partition(":")[0] in {t_.partition(":")[0] for t_ in missing}:
            continue  # the same Mac in another folder has the same tools
        r = _security_on(root, since, head, push_gate.rung_runner(cfg, cfg.security, "security", runner), problems, pins, osv_on)
        tried.append(runner)
        if not (infra := r.pop("_runner_refused", None)):
            return r
        missing[runner] = infra
    why = "; ".join(f"{h}: {', '.join(v)}" for h, v in missing.items())
    journal.append("check", state="runner-tools-missing", rung="security", runners=list(missing), detail=why[-600:])
    reason = "runner down" if all(v == ["(unreachable)"] for v in missing.values()) else "no runner has the pinned scanners" if any(not v[0].startswith(("(unreachable)", CHECKOUT_FAILED)) for v in missing.values()) else CHECKOUT_FAILED  # #8558: a checkout is no scanner
    _runner_alert({"runner down": f"no check runner could run the security scan ({why[:300]})", CHECKOUT_FAILED: f"no check runner could check out the scan's tree ({why[:300]}): look at that gate's security.git"}.get(
        reason, f"no check runner has the pinned security scanners ({why[:300]}): `builder machines scanners --install` puts them on each"))
    return {**_not_run("security", cfg.security, reason, why, {}, problems), "ok": True, "infra": True}


RUNNER_ALERTED: set = set()
CHECKOUT_FAILED = "the security tree checkout failed"  # #8558: the scan's tree on a runner could not be checked out (ssh connected)


def _runner_alert(why: str) -> None:
    """One manager alert per cause per process, from the loop only (a jailed check has no alert of its own to raise)."""
    if why in RUNNER_ALERTED:
        return
    RUNNER_ALERTED.add(why)
    try:
        from fichero_builder import queue
        queue.alert("-", "runner-tools", why, str(journal.STATE / "journal.jsonl"), ["retry"])
    except Exception:  # noqa: BLE001 - an alert that cannot be raised is the journal row above
        pass


RUNNER_FAULT = re.compile(r"^REFUSED: (\S+) (?:is not installed on the runner|is \S+ on the runner, the pin is)")


def _security_on(root, since: str, head: str, cfg: Config, problems: list, pins: dict, osv_on: bool, only: str = "", lock_wait_s: float | None = None) -> dict:
    """The scan on cfg.build_remote (`only`: that scanner alone, push_gate's). A result whose every REFUSED line is the runner's (a tool
    missing there, or at another version than the pin) carries `_runner_refused` (those tools), so the caller tries the next runner."""
    # the runner's ssh PATH is only the system dirs; a leading ~/ becomes $HOME/ (expanded there, so it sits inside double quotes), the rest is quoted
    parts = [*(cfg.security.get("path") or SECURITY_PATH), "/usr/bin", "/bin", "/usr/sbin", "/sbin"]
    path = ":".join('"$HOME/"' + shlex.quote(d[2:]) if d.startswith("~/") else shlex.quote(d) for d in parts)
    scan = shlex.join([_gate_python(cfg, GATE), "scripts/security_scan_run.py", "--since", since, "--head", head, "--pins", json.dumps({**pins, "osv-scanner-enabled": osv_on}), *(("--only", only) if only else ())])
    # the pin check first (its report goes to stderr; a mismatch is the scan's own REFUSED line), then the scan under the same PATH
    script = f"export PATH={path}; scripts/install_security_tools.sh --check >&2; {scan}"
    rr = _remote_build(root, cfg, ("sh", "-c", script), "security", reuse=False, timeout_s=float(cfg.security.get("timeout_s", 720)), **({"lock_wait_s": lock_wait_s} if lock_wait_s else {}))  # the scan keeps its own budget
    if rr is None or "_runner_refused" in rr or rr.get("lock_busy"):  # unreachable, its build lock held, or its tree could not be made (#8558: named): the runner's fault too, the next one scans
        return {"_runner_refused": ["(its build lock stayed held)"]} if rr and rr.get("lock_busy") else rr or {"_runner_refused": ["(unreachable)"]}
    r = rr["results"][0]
    if (t := _timed_out_row("security", r)) is not None:
        return t
    m = SECURITY_LINE.search(r.get("stdout_tail") or "")
    refused, rows, rows_table = [], [], "none"
    if not m:
        return _not_run("security", cfg.security, "scan refused", "the scan printed no SECURITY-RESULT line: " + (r.get("stderr_tail") or r.get("stdout_tail") or "")[-300:], {"results": [r]}, problems)
    res = json.loads(m.group(1))
    refused, rows, rows_table = res.get("refused", []), res.get("rows", []), res.get("table", "none")
    reds = [x for x in rows if x.get("red")]
    if refused and all(RUNNER_FAULT.match(x) for x in refused) and not [x for x in rows if x.get("red")]:
        return {"_runner_refused": [RUNNER_FAULT.match(x)[1] for x in refused]}  # a red the scanners that ran found stands (below)
    if refused:  # REFUSED: <tool> ...: that scanner did not scan; the others did, so their reds and the lint problems stay in the lines
        tools = [(re.match(r"REFUSED: (\S+)", x) or [None, "a scanner"])[1] for x in refused]
        return _not_run("security", cfg.security, f"{', '.join(tools)} refused", "\n".join(refused), {"results": [r], "table": rows_table},
                        [*problems, *[f"{x['scanner']} {x['rule']} {x['where']}" for x in reds]])
    lines = [*problems, *refused, *[f"{x['scanner']} {x['rule']} {x['where']}" for x in reds]]
    return _report_only("security", cfg.security, not (problems or refused or reds), lines or ["no new finding"],
                        {"results": [r], "table": rows_table, "gitleaks_clean": not any(x.get("scanner") == "gitleaks" for x in reds)})


def push_blocker(root, pinned, since: str, head: str, scan: dict | None) -> str:
    """Why the head may not be sent to GitHub yet, or "". Whatever `[check.security].enforce` says, the push needs (1) no hit of the land
    boundary patterns over since..head and (2) a `security` row that scanned this batch with gitleaks and found nothing new: a skipped,
    not-run, refused or missing row, or a gitleaks finding, blocks it (the batch then runs the rung on the Macs)."""
    from . import land_tool
    try:  # the PINNED harness.toml, as the land step reads it: a lane's own edit of [land].boundary never loosens the patterns
        patterns = list((tomllib.loads((Path(pinned) / "harness.toml").read_text()).get("land") or {}).get("boundary", land_tool.DEFAULT_BOUNDARY))
    except (OSError, ValueError) as e:
        return f"the pinned harness.toml could not be read: {e}"
    if patterns and (hits := land_tool.boundary(root, since, head, patterns)):  # an empty list is refused where a head lands (land_tool.boundary), not at this push gate
        return "the public boundary: " + "; ".join(hits)
    if not scan:
        return "no security row: the head was not scanned"
    if scan.get("skipped") or scan.get("not_run") or scan.get("gitleaks_clean") is not True:
        return "the security rung did not show a clean gitleaks scan over " + f"{since[:9]}..{head[:9]}: " + (scan.get("stdout_tail") or "")[:160].replace("\n", " ")
    return ""


def from_actions(rung: str, root, head: str, cfg: Config, local, pinned, since: str = "", scan: dict | None = None, lane: str = "") -> dict:
    """A rung in [check].actions takes its result from the GitHub Actions run of the batch head (actions.fetch): green or red from the run,
    or `local()` with one journal row saying why when there is no usable run. Not listed: `local()` and no push. The head is pushed only
    when `push_blocker` is empty (boundary clear, `scan` = the security row shows gitleaks ran clean), to `lane-<lane>` and only when `head`
    is the tip of that lane's `work-<lane>` ref (actions.lane_branch)."""
    if rung not in cfg.actions or (rung == "unit" and not cfg.always_tests and not cfg.preboard_affected):  # a rung the local run skips is not turned on by Actions
        return local()
    if why := push_blocker(root, pinned, since, head, scan):
        journal.append("check", state="actions-local", rung=rung, head=head, reason="not pushed: " + why)
        return local()
    res = actions.fetch(root, head, actions.lane_branch(root, lane, head), cfg.actions_timeout_s)
    if res["state"] == "none":
        journal.append("check", state="actions-local", rung=rung, head=head, reason=res["why"])
        return local()
    return {"argv": [], "exit_code": 0 if res["ok"] else 1, "ok": res["ok"], "timed_out": False, "seconds": 0, "results": [], "actions_run": res["run"],
            "stdout_tail": f"from GitHub run {res['run']}: step {actions.STEP!r} {res['conclusion']}", "stderr_tail": "" if res["ok"] else res["lines"]}


_MAC_ONLY = re.compile(r"\b(swiftlint|xcodebuild|xcrun)\b")  # a guard naming these needs the Mac's tools: never sent to the Linux runner


def guards_from_actions(root, head: str, pinned_sha: str, cfg: Config, tree, changed: list[str] | None, local, scan,
                        lane: str = "", *, since: str = "", pinned=None) -> dict:
    """local.speed.guards-may-come-from-actions: with "guards" in [check].actions, the portable guards of `tree` (the ones the diff
    selects, none naming swiftlint or the Xcode tools) run in guards.yml over the batch head with `pinned_sha`'s check paths over it
    (actions.fetch_guards); a green there leaves `local` (the local rung, given a Config) only the Mac-only guards, and the hosted rows
    join its result. A red, no run in actions_timeout_s, a push blocker (`pinned` = the pinned dir, `scan()` = the security row) or too
    few guards found runs `local(cfg)`, the whole rung, with a journal row saying why: a hosted red counts only when red here."""
    if "guards" not in cfg.actions or not cfg.guard_glob:
        return local(cfg)
    tree = Path(tree)
    found = _found_guards(tree, cfg)
    if len(found) < cfg.min_guards:
        return local(cfg)  # its blind red
    if cfg.guards_by_diff and changed is not None:
        found = [s for s in found if s not in untouched_guards(found, tree, cfg, changed)]

    def mac_only(s: Path) -> bool:
        try:
            return bool(_MAC_ONLY.search(s.read_text(errors="replace")))
        except OSError:
            return True
    portable = sorted(s.stem for s in found if not mac_only(s))
    if not portable:
        return local(cfg)
    if why := push_blocker(root, pinned, since, head, scan()):
        journal.append("check", state="actions-local", rung="guards", head=head, reason="not pushed: " + why)
        return local(cfg)
    res = actions.fetch_guards(root, head, actions.lane_branch(root, lane, head), pinned_sha, portable, cfg.actions_timeout_s)
    if res["state"] != "green":
        why = res.get("why") or f"GitHub run {res.get('run')} red: the whole rung runs here, where a red counts"
        journal.append("check", state="actions-local", rung="guards", head=head, reason=why)
        return local(cfg)
    rest = local(replace(cfg, guard_skip=frozenset(cfg.guard_skip) | set(portable), min_guards=0))
    hosted = [{"name": n, "argv": [], "ok": True, "exit_code": 0, "seconds": 0, "actions_run": res["run"],
               "stdout_tail": f"green in GitHub run {res['run']}", "stderr_tail": ""} for n in portable]
    return {**rest, "results": hosted + list(rest.get("results") or []), "actions_run": res["run"]}


HOSTED_PY_PREFIXES = ("fichero-server/", "fichero-builder/")  # the packages python-check.yml installs; a path elsewhere keeps the rung on the Macs


def _marks_macos_only(root, head: str, paths) -> bool:
    """True when a file under `paths` (a test file, or a directory of them) at `head` names the macos_only marker: python-check.yml
    deselects those tests, so a hosted green says nothing about them. One `git grep` over head's blobs, never root's working tree;
    exit 1 is no match, any other failure counts as marked."""
    r = subprocess.run(_git_argv(root, ["grep", "-l", "-F", "-q", "macos_only", head, "--", *paths]), cwd=str(root), capture_output=True, env=_git_env())
    return r.returncode != 1


def hosted_python_rung(root, since: str, head: str, pinned, tests: list[str], whole: tuple, needs_red: bool, scan, lane: str, local) -> dict:
    """local.throughput.python-rungs-on-hosted-linux: with [ci].hosted_python = "rung" the red-on-base rung's pytest runs go to
    python-check.yml (actions.fetch_python) while the Mac runs nothing; "report" runs the rung on the Mac as well and journals whether
    the two agree; "off" (the default) is `local()`. Only a hosted green is the rung's green, as the Mac's red-on-base demands (it
    subtracts no known reds). Anything else (a red, a run that never started, a queued or timed-out run, a push blocker, a red owed with
    no changed test) is `local()`: the Mac judges, where red-on-base's refusals, exemptions and approvals live, so a hosted failure is
    never a red by itself and a wait is never a red."""
    from . import ci as _ci
    toml = Path(pinned) / "harness.toml"
    try:
        ccfg = _ci.load(tomllib.loads(toml.read_text())) if toml.is_file() else None
    except (ValueError, OSError) as e:  # tomllib.TOMLDecodeError is a ValueError, as is a bad [ci] value
        journal.append("check", state="actions-local", rung="red-on-base", head=head, reason=f"harness.toml [ci] not readable: {e}")
        return local()
    if ccfg is None:
        return local()
    mode = ccfg.hosted_python
    owe_whole = bool(OWE_WHOLE[0])
    paths = [*tests, *(() if owe_whole else whole)]
    if mode == "off" or not paths or (needs_red and not tests) or not all(p.startswith(HOSTED_PY_PREFIXES) for p in paths):
        return local()
    if _marks_macos_only(root, head, paths):  # the hosted run deselects macos_only: the Mac runs the whole Python rung
        journal.append("check", state="actions-local", rung="red-on-base", head=head, reason="a changed or owed test is marked macos_only: the Mac runs the rung")
        return local()
    cfg = load(pinned)
    if needs_red:  # red_on_base's refusals (Already built, data-only, pure move, trim-only, timeout-only) live in the Mac rung
        have = already_built_files(root, since, head, cfg)
        moved = pure_moves(root, since, head) if "red-on-base-pure-move" in cfg.auto else {}
        if kept := sorted(f for f in tests if f in have or base_skip(root, since, head, f, cfg, have, moved) is not None):
            journal.append("check", state="actions-local", rung="red-on-base", head=head, reason=f"{kept}: Already built, data-only, a pure move, trim-only or timeout-only: the Mac judges the rung")
            return local()
    if why := push_blocker(root, pinned, since, head, scan()):
        journal.append("check", state="actions-local", rung="red-on-base", head=head, reason="not pushed: " + why)
        return local()
    res = actions.fetch_python(root, head, actions.lane_branch(root, lane, head), (_lines(pinned, "rev-parse", "HEAD") or [""])[0], since,
                               paths, tests if needs_red else [], ccfg.start_min, min(ccfg.wait_min, cfg.actions_timeout_s / 60))
    green = res["state"] == "green"
    if res["state"] in ("none", "wait"):
        journal.append("check", state="actions-local" if res["state"] == "none" else "actions-wait", rung="red-on-base", head=head, reason=res["why"])
    if mode == "report" or not green:
        r = local()
        journal.append("ci", state="python-report", head=head, mode=mode, hosted=res["state"], hosted_green=green, local_ok=bool(r.get("ok")),
                       agree=green == bool(r.get("ok")), run=res.get("run", ""), detail="hosted Python run against the Mac's own")
        return r
    return {"argv": [], "exit_code": 0, "ok": True, "timed_out": False, "seconds": 0, "results": [], "actions_run": res["run"],
            "stdout_tail": (f"owed to the train: {', '.join(whole)}\n" if owe_whole and whole else "")
            + f"from GitHub run {res['run']}: {len(paths)} path(s) green on the head, {len(tests) if needs_red else 0} owed file(s) red on the base",
            "stderr_tail": "", **({"owed": list(whole)} if owe_whole and whole else {})}


def rung_not_run(r: dict) -> bool:
    """A rung that was skipped, refused or could not run is "not run" on the ladder and the console, never ok/green."""
    return bool(r.get("not_run") or r.get("skipped"))


CHEAP_RUNGS = ("ready", "guards", "contract-current", "since-guards")  # independent of each other and of the tests: all report in one pass; `unit` is not one: it pushes the head to GitHub, so only a ladder green so far (security included) reaches it


def _carried(fn):
    """`fn` for another thread, with this thread's value of every _PerThread (the ladder's key, slot, skips, reuse ...) and its
    set of shipped remote copies, so the ladder's `_drop_remote` removes the copies `fn` ships."""
    state = [(p, p[0]) for p in globals().values() if isinstance(p, _PerThread)]
    shipped = _MINE_ROOTS()

    def run():
        for p, v in state:
            p[0] = v
        _MINE.roots = shipped
        return fn()
    return run


def ladder(rungs: list, together: tuple = ()) -> dict:
    """Run (name, callable) rungs in order. A red stops the ladder, except that the cheap independent rungs (CHEAP_RUNGS) that
    follow a red cheap rung still run, so the worker gets every one of their findings in one fix brief (throughput review
    2026-11-24: 14 of 58 check reds were a later rung failing after the worker fixed an earlier one). `failed` is the first red,
    `also_failed` the other cheap reds. `together` (dev-workflows.pool.parallel-gate, #6887): at the first of these rungs that runs,
    the later ones (not skipped, not reused) start on their own threads and are joined at their turn; a red that stops the ladder
    drops their results (the ladder still waits for them: they work in its tree)."""
    pool = ThreadPoolExecutor(max_workers=len(together)) if together else None
    try:
        return _ladder(rungs, together, pool)
    finally:
        if pool:
            pool.shutdown(wait=True)


def _ladder(rungs: list, together: tuple, pool) -> dict:
    out = []
    reds: list[str] = []
    ahead: dict = {}  # name -> (start time, future) of a together-rung started early
    for at, (name, fn) in enumerate(rungs):
        if reds and name not in CHEAP_RUNGS:
            continue
        if name in SKIP_RUNGS[0]:
            out.append({"name": name, "ok": True, "skipped": True, "stdout_tail": "skipped: the merge train runs it once per train", "results": []})
            continue
        if (prior := (REUSE[0] or {}).get(name)) is not None:  # green before the approve, for this exact head: not run again (dev-workflows.run.loop-needs-maintainer)
            out.append({**prior, "name": name, "cached": True})
            if prior.get("reused"):  # local.check.fix-round-reuses-verdicts: one rung row naming the head it was judged at
                ACTIVITY(kind="check", key=_KEY[0], state="rung", rung=name, ok=bool(prior.get("ok")), reused=prior["reused"])
            if not prior.get("ok"):  # a red of the same tree (local.perf.rungs-keyed-by-tree) is a red
                reds.append(name)
                if name not in CHEAP_RUNGS:
                    break
            continue
        if pool and name in together and name not in ahead:
            for n, f in rungs[at + 1:]:
                if n in together and n not in SKIP_RUNGS[0] and (REUSE[0] or {}).get(n) is None:
                    ACTIVITY(kind="check", key=_KEY[0], state="rung-start", rung=n, load=_load())
                    ahead[n] = (time.time(), pool.submit(_carried(f)))
        if name in ahead:
            t0, pending = ahead.pop(name)
            r = {"name": name, **pending.result()}
        else:
            ACTIVITY(kind="check", key=_KEY[0], state="rung-start", rung=name, load=_load())
            t0 = time.time()
            r = {"name": name, **fn()}
        # every rung row: its own wall time and the machine's load at its start and end (manager 2026-11-04: the ladder-time report
        # had no load and no wall time for the multi-result rungs)
        ACTIVITY(kind="check", key=_KEY[0], state="rung", rung=name, ok=bool(r.get("ok")), not_run=rung_not_run(r), seconds=r.get("seconds"), runner=hosted_compile.rung_runner(r),
                 wall_s=round(time.time() - t0, 1), load=_load())
        out.append(r)
        if ON_RUNG[0]:
            ON_RUNG[0](name, bool(r.get("ok")), out)
        if not r["ok"]:
            reds.append(name)
            if name not in CHEAP_RUNGS:
                break
    return {"ok": not reds, "failed": reds[0] if reds else "", "also_failed": reds[1:], "rungs": out}


BYPASS_NAMES = ("sitecustomize.py", "usercustomize.py")
# pinned by NAME anywhere, any status: pytest reads these from whatever directory it finds them in (review 4 B6)
PINNED_NAMES = ("conftest.py", "pytest.ini", ".pytest.ini", "pytest.toml", ".pytest.toml", "pyproject.toml", "tox.ini",
                "setup.cfg", ".gitattributes", "ruff.toml", ".ruff.toml")  # every name pytest's findpaths reads (review 6)


def pinned_violations(root, since: str, head: str, cfg: Config, pinned) -> list[str]:
    """What the diff may not do: change or delete a pinned check file, add or touch a file pytest or Python would
    obey before or instead of the checks (sitecustomize, .pth, a pinned NAME anywhere, a pytest.py / _pytest shadow, a
    dist-info plugin), add any symlink, or touch .claude/. Adding a new guard is allowed. Paths come from `git diff -z`."""
    pinned_set = {f for f in (_lines(pinned, "ls-files") or []) if f.startswith(cfg.check_paths)}
    bad = []
    for status, mode, f in _changes(root, since, head):
        name = (parts := Path(f).parts)[-1]
        if f in pinned_set:
            if status == "D" or mode == "120000" or not (b := _blob(root, head, f)) or b != _blob(pinned, "HEAD", f):  # #9249: head's copy is the pinned copy's (a landed step made the same edit): nothing changed
                bad.append(f"{f}: a pinned check file was {'deleted' if status == 'D' else 'changed'}")
        elif f.startswith(".claude/"):
            bad.append(f"{f}: .claude/ changed")
        elif status == "D":
            if name in PINNED_NAMES:
                bad.append(f"{f}: a pinned-name file was deleted")
        elif mode == "120000":
            bad.append(f"{f}: a symlink (the checks read through it)")
        elif name in PINNED_NAMES:
            bad.append(f"{f}: {name} is pinned by name anywhere (it changes what pytest does)")
        elif name in BYPASS_NAMES or name.endswith(".pth") or name == "pytest.py" or "_pytest" in parts or any(
                x.endswith((".dist-info", ".egg-info")) for x in parts):
            bad.append(f"{f}: would run before, instead of, or inside the checks")
        elif status == "A" and f.startswith(cfg.check_paths) and not (cfg.guard_glob and fnmatch.fnmatch(f, cfg.guard_glob)):
            bad.append(f"{f}: a new file under a pinned path (only a new guard may be added there)")
    return bad


SKIP_LINE = r"(?m)^\s*(?:@pytest\.mark\.(?:skip|skipif|xfail)\b|pytestmark\b.*\bpytest\.mark\.(?:skip|skipif|xfail)\b|pytest\.(?:skip|xfail)\()"


def weakened_tests(root, since: str, head: str, cfg: Config) -> list[str]:
    """Existing test files the diff weakens: a test function removed, fewer `assert`s, or more skip/xfail markers
    (conftest.py counts: it can skip everything). New test files are free. Ported from the frozen pipeline.
    ponytail: counts per file by regex; a renamed file is not compared; an AST diff if a worker games the counts."""
    base = (_lines(root, "merge-base", since, head) or [since])[0]

    def counts(rev, f):
        t = "\n".join(_lines(root, "show", f"{rev}:{f}") or [])
        return (set(re.findall(r"(?m)^\s*(?:async )?def (test_\w+)", t)), len(re.findall(r"\bassert\b", t)),
                len(re.findall(SKIP_LINE, t)))
    bad = []
    for _s, _m, f in _changes(root, since, head, "--diff-filter=MD"):
        if not (f.endswith(".py") and (f.endswith("conftest.py") or any(fnmatch.fnmatch(Path(f).name, g) for g in cfg.test_globs))):
            continue
        (t0, a0, s0), (t1, a1, s1) = counts(base, f), counts(head, f)
        if t0 - t1 or a1 < a0 or s1 > s0:
            bad.append(f)
    return bad


TAG_RE = re.compile(r"\[(?:OK|PARTIAL|MISSING|GAP|BROKEN|PROPOSED)[^\]]*\]|\(#\d+\)")


def _acceptance_lines(text: str, ids) -> list[str]:
    """The behaviour bullets (`- \\`area.id\\``, continuation lines included) that name one of `ids`, with status
    tags and `(#N)` removed, so flipping [PROPOSED] to [OK] or adding the issue number is not a change."""
    out, lines = [], text.splitlines()
    for i, line in enumerate(lines):
        if re.match(r"\s*- `[a-z][a-z0-9-]*\.[a-z0-9.-]+`", line) and any(f"`{x}`" in line for x in ids):
            block = [line]
            for nxt in lines[i + 1:]:
                if not (nxt.startswith("  ") and not nxt.lstrip().startswith("- ")):
                    break
                block.append(nxt)
            out.append(" ".join(b.strip() for b in block))
    return [re.sub(r"\s+", " ", TAG_RE.sub("", s)).strip() for s in out]


def acceptance_changed(root, since: str, head: str, cfg: Config, ids) -> list[str]:
    """Lines of the item's own acceptance that differ between `since` and `head` in a changed spec file: a worker
    may not rewrite what it is judged on (it asks instead). A tag flip or an added (#N) is not a change.
    ponytail: stricter than the frozen pipeline (no [OK]-flip-with-prose rule); a flip that also edits prose asks."""
    if not cfg.spec_dir or not ids:
        return []
    hits = []
    for _s, _m, f in _changes(root, since, head, "--diff-filter=MD"):
        if not (f.startswith(cfg.spec_dir.rstrip("/") + "/") and f.endswith(".md")):
            continue
        before = _acceptance_lines("\n".join(_lines(root, "show", f"{since}:{f}") or []), ids)
        after = _acceptance_lines("\n".join(_lines(root, "show", f"{head}:{f}") or []), ids)
        if before != after:
            hits += [f"{f}: - {x[:160]}" for x in before if x not in after] + [f"{f}: + {x[:160]}" for x in after if x not in before]
    return hits


NOT_A_REPO = "fatal: not a git repository"  # git's words when a check tree's .git link is gone
SCRATCH_CHECKOUT_S = 600.0  # a scratch tree's `git worktree add`: minutes under load, never the 60 s other git calls get


def _overlay_files(pinned, cfg: Config, data_from_head: tuple, stricter_from_head: tuple) -> tuple:
    """The pinned copy's check files laid over a tree (relative paths); a symlink among them is refused."""
    out = []
    for f in _lines(pinned, "ls-files") or []:
        if f.startswith(cfg.check_paths):
            if (f in data_from_head and f.endswith(".json")) or f in stricter_from_head:  # stricter: see `stricter_files`
                continue
            if (Path(pinned) / f).is_symlink():
                raise RuntimeError(f"pinned file {f} is a symlink: refused")
            out.append(f)
    return tuple(out)


def _new_tree(root, spec_sha: str, lazy: bool, **spec) -> str:
    """A check tree's directory with its spec registered: made here now, or (lazy) only when a local consumer needs it, so a rung that
    runs on a runner makes no tree on this machine (`_materialize`)."""
    tree = _mkdtemp("check-tree-", readable=True)
    sp = runner_prep.TreeSpec(repo=str(root), sha=spec_sha, dest=tree, made=False, **spec)
    _TREES[tree] = sp
    if not lazy:
        try:
            _materialize(tree)
        except BaseException:
            _TREES.pop(tree, None)
            raise
    return tree


def _materialize(tree) -> float:
    """The tree's files on this machine, when a local rung needs them (never for a rung a runner runs); the seconds it took here."""
    sp = _TREES.get(str(tree))
    if sp is None or sp.made:
        return 0.0
    with sp.lock:
        if sp.made:
            return 0.0
        t0 = time.time()
        try:
            _make_tree(sp)
        except RuntimeError as e:
            if sp.checkout_sha:  # a base tree: infra, never a code verdict (an approve would skip the proof, manager 2026-11-07, alert 416)
                raise RuntimeError(str(e).replace("scratch tree failed: ", f"scratch tree failed: could not make the base tree at {sp.sha[:9]}: ", 1)) from e
            raise
        sp.made = True
        return round(time.time() - t0, 2)


def _has(root, rel: str) -> bool:
    """Is `rel` a file of the tree, asked of git when the tree is not made here yet."""
    sp = _TREES.get(str(root))
    if sp is not None and not sp.made:
        return _git(sp.repo, "cat-file", "-e", f"{sp.sha}:{rel}")["ok"]
    return (Path(root) / rel).is_file()


def _make_tree(sp) -> None:
    tree, root, sha = sp.dest, sp.repo, sp.sha
    # no repo hook runs as the owner. A whole checkout at load 100 with Defender scanning every write took over git's default 60 s and
    # was killed (2026-11-07: 'reset died of signal 9', then an empty reason): the checkout gets SCRATCH_CHECKOUT_S
    r = _git(root, "-c", "core.hooksPath=/dev/null", "worktree", "add", "--detach", "--lock", "-q", tree, sha, timeout_s=SCRATCH_CHECKOUT_S)
    # --lock: a `git worktree prune` run by another user (a landing's, as the loop's user) cannot see into a tree it may not read and
    # would drop its admin dir mid-run ("not a git repository", the 2026-12-02 nightly); a locked worktree is never pruned
    if not r["ok"] and "Permission denied" in r["stderr_tail"]:
        # 2026-11-11: the manager's `builder done` cannot add a worktree to the worker's clone (its .git/worktrees is the jail user's):
        # a shared clone instead, every new file the invoking user's, the objects by alternates, the remote refs the checks diff against
        os.rmdir(tree)
        r = _git(root, "clone", "-q", "--shared", "--no-checkout", str(root), tree, timeout_s=SCRATCH_CHECKOUT_S)
        if r["ok"]:
            _git(tree, "fetch", "-q", str(root), "+refs/remotes/*:refs/remotes/*", timeout_s=SCRATCH_CHECKOUT_S)
            r = _git(tree, "-c", "core.hooksPath=/dev/null", "checkout", "-q", "--detach", sha, timeout_s=SCRATCH_CHECKOUT_S)
    if not r["ok"]:
        why = r["stderr_tail"].strip() or (f"timed out after {SCRATCH_CHECKOUT_S:g} s" if r.get("timed_out") else f"exit {r.get('exit_code')}")
        raise RuntimeError(f"scratch tree failed: {why}")
    try:
        if sp.checkout_files:  # a base tree: a new test file is not on base; checkout still copies it
            r = _git(tree, "checkout", sp.checkout_sha, "--", *sp.checkout_files)
            if not r["ok"]:
                raise RuntimeError(f"scratch tree failed: could not put the test files over the base tree at {sha[:9]}: {r['stderr_tail'].strip()}")
        for f in sp.overlay:
            src, dest = Path(sp.pinned) / f, Path(tree) / f
            if src.is_symlink():
                raise RuntimeError(f"pinned file {f} is a symlink: refused")
            dest.parent.mkdir(parents=True, exist_ok=True)
            if not dest.parent.resolve().is_relative_to(Path(tree).resolve()):
                raise RuntimeError(f"{f} resolves outside the scratch tree: refused")
            dest.unlink(missing_ok=True)  # never write through a worker-committed symlink (review 4 H1)
            dest.write_bytes(src.read_bytes())
            dest.chmod(src.stat().st_mode)
    except (RuntimeError, OSError):
        sp.made = True  # the worktree exists: drop_tree removes it, not just the directory
        drop_tree(root, tree)  # a refusal leaves no half-made worktree behind (review -89)
        raise


def _scratch_tree(root, head: str, pinned, cfg: Config, overlay: bool = True, data_from_head: tuple = (), stricter_from_head: tuple = (),
                  lazy: bool = False, since: str = "") -> str:
    """A detached worktree of `head` with the pinned copy's check files laid over it: the checks judge the worker's
    committed code, never its uncommitted edits and never its own copies of the checks. overlay=False: head's own tree,
    for the pytest rungs (manager 2026-11-02: pinned copies JUDGE, they are not the code under test; a batch that changes a
    guard and its test, or harness.toml and the code reading it, is tested as it will land). `data_from_head`: guard DATA files
    (a .json under a check path, e.g. an allowlist a guard reads beside itself) the manager approved by name: head's own copy
    stays instead of the pinned one, so the pinned guard judges head's routes against head's allowlist; the script stays pinned.
    `lazy`: no files here until a local rung needs them; a runner makes its own (local.speed.runner-prepares-its-own-tree)."""
    sha = (_lines(root, "rev-parse", head) or [""])[0]
    files = _overlay_files(pinned, cfg, data_from_head, stricter_from_head) if overlay else ()
    return _new_tree(root, sha, lazy, pinned=str(pinned), overlay=files, since=since)


def stricter_files(root, since: str, head: str, cfg: Config, pinned, rows: bool = False) -> tuple:
    """`allowlist-entries-only-removed` (2026-11-14: a guard on base reported a stale entry, "drop from the set", and the lane could not
    drop it: any edit to a pinned guard was a refusal and the pinned copy kept saying stale): the check-path files the diff changes
    whose head copy is the PINNED copy with allowlist entries removed (review: compared with the lane's merge base, an older guard minus
    an entry would have replaced a newer pinned one). The ladder lays head's copy of exactly these over the pinned ones; `rows`: one
    `auto` row each (the ladder's call only, never the presubmit's or the precheck's)."""
    removed, lowered = "allowlist-entries-only-removed" in cfg.auto, "baseline-ints-only-lowered" in cfg.auto
    if not (removed or lowered):
        return ()
    from fichero_builder import autofix
    out = []
    for _s, _m, f in _changes(root, since, head, "--diff-filter=M"):
        src = Path(pinned) / f
        if f.startswith(cfg.check_paths) and f.endswith((".py", ".json")) and src.is_file() and not src.is_symlink():
            was, now = src.read_text(errors="replace"), "\n".join(_lines(root, "show", f"{head}:{f}") or [])
            if removed and autofix.allowlist_only_removed(f, was, now):
                rule, detail = "allowlist-entries-only-removed", "the pinned copy with only allowlist entries removed: the guard is stricter; head's copy judges"
            elif lowered and autofix.baseline_only_lowered(f, was, now):
                rule, detail = "baseline-ints-only-lowered", "the pinned copy with only a baseline's integer counts cut: the guard is stricter; head's copy judges"
            else:
                continue
            if rows:
                journal.append("auto", rule=rule, head=head, file=f, detail=detail)
            out.append(f)
    return tuple(out)


def new_route_gap_files(root, since: str, head: str, cfg: Config, pinned) -> tuple:
    """`train-keeps-new-known-gap-rows` (#7196): the `*_known_gaps.json` check files the diff changes that only ADD rows
    (`known_gaps_added_only`: routes at head, a reason naming an issue or step) and whose every added row names a route absent from
    `[check].routes_file` at `since`: a step's own new endpoints, never a new gap on an old one. The train lays head's copy of these
    over the pinned ones, as it does for `stricter_files`."""
    out, have = [], None
    for _s, _m, f in _changes(root, since, head, "--diff-filter=M"):
        if not (f.startswith(cfg.check_paths) and (Path(pinned) / f).is_file() and known_gaps_added_only(root, since, head, f, cfg) == ""):
            continue
        old, new = (json.loads("\n".join(_lines(root, "show", f"{rev}:{f}"))) for rev in (since, head))
        if have is None:
            have = _route_keys(json.loads("\n".join(_lines(root, "show", f"{since}:{cfg.routes_file}") or ["{}"])))
        if all(k not in have for k in new if k not in old):
            out.append(f)
    return tuple(out)


def rebuild_once(rebuilt: list, name: str, fn, remake, head: str) -> dict:
    """#6589 rule check-tree-rebuilt, shared by the ladder and `verify-all`: a red that says the check tree is `not a git repository` is
    the tree's, not the code's: `remake()` makes the trees again and the rung runs once more, one `recover` row; once per `rebuilt` list."""
    r = fn()
    if r.get("ok") or rebuilt or NOT_A_REPO not in json.dumps(r, default=str):
        return r
    rebuilt.append(name)
    remake()
    again = fn()
    journal.append("recover", rule="check-tree-rebuilt", rung=name, head=head, ok=bool(again.get("ok")),
                   detail="the check tree was not a git repository: both trees made again and the rung run once more")
    return again


def drop_tree(root, tree: str) -> None:
    """Remove a scratch tree, a worktree of `root` or a shared clone (2026-11-11): git forgets it, then the directory goes."""
    if not tree:
        return
    sp = _TREES.pop(str(tree), None)
    if sp is not None and not sp.made:  # never made here: nothing to remove but the empty directory
        shutil.rmtree(tree, ignore_errors=True)
        return
    if os.path.isdir(os.path.join(tree, ".git")):  # a clone: not a worktree of root; its own dir holds everything
        shutil.rmtree(tree, ignore_errors=True)
        return
    _git(root, "worktree", "remove", "--force", "--force", tree)  # twice: a locked worktree (_make_tree) goes only with the second
    shutil.rmtree(tree, ignore_errors=True)


class EmptyRange(RuntimeError):
    """since equals head: a landing branch that never got its commit judged green on nothing (2026-11-02)."""


def ladder_over(root, since_sha: str, head: str, pinned, protected_ids=(), maintainer: bool = False, approve_weakened: bool | tuple = False,
                approve_red: bool = False, approve_pinned_new: bool = False, guard_data: tuple = (), lane: str = "", train_guards: tuple = ()) -> dict:
    """The one way `builder check` and `builder work` run the ladder: an empty range is refused, never judged. `lane`: the lane whose
    batch this is; the `unit` rung pushes only to its branch (from_actions)."""
    if since_sha == head:
        raise EmptyRange(f"{since_sha[:9]}..{head[:9]} is empty: nothing to check")
    return run_ladder(root, since_sha, head, pinned, list(protected_ids), maintainer=maintainer, approve_weakened=approve_weakened, approve_red=approve_red,
                      approve_pinned_new=approve_pinned_new, guard_data=guard_data, lane=lane, train_guards=train_guards)


def run_ladder(root, since: str, head: str, pinned, protected_ids=(), jail_required: bool = True, maintainer: bool = False,
               approve_weakened: bool | tuple = False, approve_red: bool = False, approve_pinned_new: bool = False, guard_data: tuple = (), lane: str = "", train_guards: tuple = ()) -> dict:
    """The project's whole ladder over the diff since..head, judged by the PINNED copy (an engine-owned checkout
    outside the worker's tree; its harness.toml is the config): pinned-checks, ready, diff bound, red-on-base for
    the changed test files (its green run is the pytest rung), guards, contract. Stops at the first red.
    `protected_ids`: the behaviour ids of the item, whose spec acceptance the worker may not rewrite.
    `maintainer`: a maintainer batch changes pinned files on purpose; the pinned-checks row records which and the
    ladder runs on (weakened tests and a rewritten acceptance still refuse)."""
    from . import jail as _jailmod
    if jail_required and (problems := rules_problems(pinned)):  # review 4 B5: the start's own checks, here too
        raise _jailmod.JailMissing("rules file refused: " + "; ".join(problems))
    j = _jailmod.load(pinned)
    if j is None and jail_required:  # review 3 B5: no [jail] means refuse, never run as the owner
        raise _jailmod.JailMissing("no [jail] in the rules file: the ladder will not run as the owner")
    if j is not None:  # [jail] in the rules file = the ladder runs as that user, and refuses if it is not there
        j.require()
        if wall := j.probe():
            raise _jailmod.JailMissing("the jail leaks: " + "; ".join(wall))
    _jail_enter(j)
    _KEY[0] = f"check {since[:9]}..{str(head)[:9]}"
    RED_STOOD.discard(_KEY[0])  # a new ladder over the range judges its runners afresh
    _jailmod.note_unjailed(j, "check", since=since, head=str(head))
    sweep_cancels()
    ACTIVITY(kind="check", key=_KEY[0], state="start")
    ended: dict = {}
    try:
        ended = _run_ladder(root, since, head, pinned, protected_ids, maintainer, approve_weakened, approve_red, approve_pinned_new, guard_data, lane, train_guards)
        return ended
    finally:
        ACTIVITY(kind="check", key=_KEY[0], state="end", ok=bool(ended.get("ok")), failed=ended.get("failed", "?"))
        cancel_file(str(head)).unlink(missing_ok=True)  # the superseded ladder has ended: its marker has done its work
        _jail_exit()
        if _SHIPPED or _DOWN:
            _drop_remote(load(pinned))


def _needs_red(names: list[str], tests: list[str], cfg: Config) -> bool:
    """By path (spec): with red_paths set, only a diff touching them (or changing a test) owes a red-on-base run."""
    return not cfg.red_paths or bool(tests) or any(n.startswith(cfg.red_paths) for n in names)


def inert(f: str, cfg: Config) -> bool:  # a test file (a `test_globs` name), a file in a `tests`/`Tests` directory, or a Markdown file
    return any(fnmatch.fnmatch(Path(f).name, g) for g in cfg.test_globs) or bool({"tests", "Tests"} & set(Path(f).parts[:-1])) or Path(f).suffix == ".md"


def tests_only(changed: list[str], cfg: Config) -> bool:
    """`red-on-base-tests-only`: the rule is on, red_paths is set, and every changed path (any status, so a deletion counts) is `inert`.
    A path outside red_paths that is code (`scripts/*.py`, `pipeline/*.py`) is source: its red stays owed. No changed path (a failed git call) is not test-only."""
    return ("red-on-base-tests-only" in cfg.auto and bool(cfg.red_paths) and bool(changed)
            and not any(f.startswith(cfg.red_paths) for f in changed) and all(inert(f, cfg) for f in changed))


def _whole_tests(names: list[str], cfg: Config) -> tuple:
    """Tests dirs the green run takes whole: a changed source can break an old test its own new test never imports."""
    return tuple(sorted({d for p, v in cfg.whole_tests.items() if any(n.startswith(p) for n in names)
                         for d in ([v] if isinstance(v, str) else v)}))


def _no_red_row(tree, whole: tuple, cfg: Config) -> dict:
    """No red-on-base owed; a change under a whole_tests prefix (a deletion too) still runs those dirs whole."""
    if whole:
        return green_runs(tree, [], whole, cfg, 1800)
    return {**_skipped("red-on-base"), "stdout_tail": "not required: no changed path is under [check].red_paths"}


RUNGS = ("ready", "diff-bound", "spec-touched", "red-on-base", "guards", "security", "unit", "contract-current", "since-guards", "build", "swift-core", "compile", "ui")  # the ladder below, in order; perf is the nightly's (#8256)


def pick_rungs(all_rungs: list, cfg: Config, tree) -> list:
    """The ladder's rungs: every one of RUNGS in order unless [check].rungs names which to run and in what order; a name there may also
    be a [[check.rung]] (argv run in the scratch tree `tree()` returns when the rung runs: a rebuilt tree is read). A name that is
    neither refuses."""
    if not cfg.rungs and not cfg.rung:
        return all_rungs
    have = dict(all_rungs)
    for d in cfg.rung:
        if not d.get("name") or not d.get("argv"):
            raise ValueError(f"harness.toml [[check.rung]] needs a name and an argv: {d!r}")
        have[d["name"]] = (lambda d=d: _run(d["name"], list(d["argv"]), tree(), d.get("timeout_s", 600), cfg))
    names = cfg.rungs or tuple(n for n, _ in all_rungs) + tuple(d["name"] for d in cfg.rung if d["name"] not in dict(all_rungs))
    if unknown := [n for n in names if n not in have]:
        raise ValueError(f"harness.toml [check].rungs names unknown rungs {unknown}")
    return [(n, have[n]) for n in names]


def _blob(root, rev: str, f: str) -> str:
    """The blob sha of `f` at `rev`, "" when it is not there (a deleted file has no blob to approve)."""
    r = _lines(root, "rev-parse", "--verify", "-q", f"{rev}:{f}")
    return r[0] if r else ""


def approved_blobs(f: str) -> set[str]:
    """The blob shas of pinned file `f` a maintainer batch already approved (`pinned-approved` rows): a later step of the lane that
    still carries the same content is not asked about again, a different content is."""
    return {r["blob"] for r in journal.read_cached(markers=(b'"event": "pinned-approved"',)) if r.get("event") == "pinned-approved" and r.get("file") == f}


def pinned_checks(root, since: str, head: str, cfg: Config, pinned, protected_ids=(), maintainer: bool = False,
                  approve_weakened: bool | tuple = False, approve_pinned_new: bool = False, rows: bool = True) -> tuple[list[str], str, tuple]:
    """The ladder's pinned-checks rung without a scratch tree: (the refusals, what an approve or a maintainer batch let through, the
    stricter files kept as head's). Shared by `_run_ladder` and the worker's DONE prediction (run.predict_red, #6874), which passes
    rows=False so only the ladder writes stricter_files' `auto` journal rows."""
    stricter = stricter_files(root, since, head, cfg, pinned, rows=rows)
    bad = [b for b in pinned_violations(root, since, head, cfg, pinned) if b.split(": ", 1)[0] not in stricter]
    noted = ""
    if prior := [b for b in bad if b.endswith(": a pinned check file was changed") and _blob(root, head, b.split(": ", 1)[0]) in approved_blobs(b.split(": ", 1)[0])]:
        noted, bad = "pinned change already approved (same blob): " + "; ".join(b.split(": ", 1)[0] for b in prior), [b for b in bad if b not in prior]
        stricter = (*stricter, *(b.split(": ", 1)[0] for b in prior if b.split(": ", 1)[0].endswith("pyproject.toml")))  # as for a maintainer batch below
    if maintainer:  # only "a pinned check file was changed/deleted" is noted; a symlink, sitecustomize/.pth, .claude/, a new pinned-path file still refuse
        changed = [b for b in bad if b.endswith((": a pinned check file was changed", ": a pinned check file was deleted")) or " is pinned by name anywhere (" in b]  # a conftest.py edit: the manager's approve excuses it (2026-11-02)
        if changed:
            noted, bad = (noted + "; " if noted else "") + "maintainer batch: " + "; ".join(changed), [b for b in bad if b not in changed]
            if rows:
                for b in changed:
                    if b.endswith(": a pinned check file was changed") and (blob := _blob(root, head, b.split(": ", 1)[0])):
                        journal.append("pinned-approved", file=b.split(": ", 1)[0], blob=blob, head=head)
            # a dependency bump changes pyproject.toml with requirements.txt; the approved pyproject is then head's copy under the guards (they
            # compare the two files), else the pinned old pin is judged against head's requirements.txt and stays red. Scripts stay pinned.
            stricter = (*stricter, *(b.split(": ", 1)[0] for b in changed if b.endswith(": a pinned check file was changed") and b.split(": ", 1)[0].endswith("pyproject.toml")))
    if approve_pinned_new:  # the manager answered the alert with approve: a new file under a pinned path, recorded, not refused
        new = [b for b in bad if b.endswith(": a new file under a pinned path (only a new guard may be added there)")]
        if new:
            noted, bad = (noted + "; " if noted else "") + "approved new pinned files: " + "; ".join(new), [b for b in bad if b not in new]
    if (weak := weakened_tests(root, since, head, cfg)) and "weakened-tests-of-a-deleted-module" in cfg.auto:
        gone = deleted_modules(root, since, head, cfg)
        syms, routes = deleted_code(root, since, head, cfg)
        judge = code_judge(root, since, cfg, gone | syms, routes)
        for f in [w for w in weak if weakened_by_a_deleted_module(root, since, head, w, gone) or weakened_by_a_deleted_module(root, since, head, w, gone | syms, judge)]:
            journal.append("auto", rule="weakened-tests-of-a-deleted-module", head=head, file=f,
                           detail=f"its lost checks used {', '.join(sorted(gone | syms))}{' and routes' if routes else ''}, deleted by this diff")
            weak.remove(f)
    # the manager answered the alert with approve (an owner ruling renamed or dropped them): recorded, not refused; a tuple of files
    # (an approve bound to their content, ladder.approve-is-fingerprinted) excuses only those
    excused = [w for w in weak if approve_weakened is True or (isinstance(approve_weakened, tuple) and w in approve_weakened)]
    if excused:
        noted = (noted + "; " if noted else "") + f"approved weakened tests: {', '.join(excused[:5])}"
    if weak := [w for w in weak if w not in excused]:
        bad.append(f"the diff deletes or weakens existing tests ({', '.join(weak[:5])})")
    bad += [f"the diff rewrites the item's own acceptance ({h})" for h in acceptance_changed(root, since, head, cfg, protected_ids)[:8]]
    return bad, noted, tuple(stricter)


def _run_ladder(root, since: str, head: str, pinned, protected_ids=(), maintainer: bool = False, approve_weakened: bool | tuple = False,
                approve_red: bool = False, approve_pinned_new: bool = False, guard_data: tuple = (), lane: str = "", train_guards: tuple = ()) -> dict:
    cfg = load(pinned)
    bad, noted, stricter = pinned_checks(root, since, head, cfg, pinned, protected_ids, maintainer, approve_weakened, approve_pinned_new)
    if bad:
        r = {"name": "pinned-checks", "argv": [], "exit_code": 1, "ok": False, "timed_out": False, "seconds": 0,
             "stdout_tail": "", "stderr_tail": "\n".join(bad) + "\nneeds-maintainer"}
        return {"ok": False, "failed": "pinned-checks", "rungs": [r]}
    names = [f for _s, _m, f in _changes(root, since, head, "--diff-filter=AM")]
    whole = _whole_tests([f for _s, _m, f in _changes(root, since, head)], cfg)  # a deletion under the prefix counts too
    tests = [f for f in names if any(fnmatch.fnmatch(Path(f).name, g) for g in cfg.test_globs)]
    if cfg.base_ref and not _git(root, "rev-parse", "--verify", "-q", f"refs/remotes/{cfg.base_ref}")["ok"]:
        _git(root, "update-ref", f"refs/remotes/{cfg.base_ref}", since)  # a remote-less clone: ready checks diff against it
    tree = _scratch_tree(root, head, pinned, cfg, data_from_head=tuple(guard_data), stricter_from_head=stricter, since=since)
    own = _scratch_tree(root, head, pinned, cfg, overlay=False, lazy=True, since=since)  # the pytest rungs: head as it will land; a runner makes its own
    rebuilt = []
    busy = {"running": 0, "remaking": False}  # together rungs share the trees: remake waits for the other rung to leave them
    cond = threading.Condition()

    def remake():
        nonlocal tree, own
        with cond:
            busy["remaking"] = True
            cond.wait_for(lambda: busy["running"] == 0)
        try:
            drop_tree(root, tree)
            drop_tree(root, own)
            tree = _scratch_tree(root, head, pinned, cfg, data_from_head=tuple(guard_data), stricter_from_head=stricter, since=since)
            own = _scratch_tree(root, head, pinned, cfg, overlay=False, lazy=True, since=since)
            seen.pop("security", None)  # the scan of the old tree is not reused
        finally:
            with cond:
                busy["remaking"] = False
                cond.notify_all()

    def counted(fn):
        def run():
            with cond:
                cond.wait_for(lambda: not busy["remaking"])
                busy["running"] += 1
            try:
                return fn()
            finally:
                with cond:
                    busy["running"] -= 1
                    cond.notify_all()
        return run

    def once_more(name, fn):  # the lambdas read the new trees
        return lambda: rebuild_once(rebuilt, name, counted(fn), remake, head)
    try:
        ok_pin = {"name": "pinned-checks", "argv": [], "exit_code": 0, "ok": True, "timed_out": False, "seconds": 0,
                  "stdout_tail": (noted + "\n" if noted else "") + f"checks from the pinned copy over {head}", "stderr_tail": ""}
        green_only = HEAD_GREEN_ONLY[0] or tests_only([f for _s, _m, f in _changes(root, since, head)], cfg)
        if tests and not HEAD_GREEN_ONLY[0] and green_only:
            journal.append("auto", rule="red-on-base-tests-only", head=head, file=",".join(tests),
                           detail="every changed path is a test, a tests directory file or a Markdown file: no red owed; the tests run green on head")
        seen: dict = {}  # the security row, read by `unit` and the hosted guards before they may push the head

        def scan() -> dict:  # run once: the hosted guards may need it before the security rung's turn
            if "security" not in seen:
                seen["security"] = security(tree, since, head, names, cfg)
            return seen["security"]
        gate_scan = lambda: push_gate.gate(seen, tree, since, head, cfg, scan)  # noqa: E731 - the push gate's row: gitleaks alone when the scanners are owed
        def guards_rung() -> dict:
            local = lambda c: guards_on_current_base(root, since, head, pinned, c, tree, force=tuple(train_guards), data_from_head=tuple(guard_data), stricter_from_head=stricter)  # noqa: E731
            if guard_data or stricter or train_guards:  # the hosted overlay is the pinned copy alone: a head's own guard data or stricter guard stays here
                return local(cfg)
            changed = _lines(root, "diff", "--name-only", "--no-renames", f"{since}...{head}") if cfg.guards_by_diff else None
            return guards_from_actions(root, head, (_lines(pinned, "rev-parse", "HEAD") or [""])[0], cfg, tree, changed, local, gate_scan, lane,
                                       since=since, pinned=pinned)
        out = ladder([(n, once_more(n, f)) for n, f in pick_rungs([
            ("ready", lambda: ready(tree, cfg)),
            ("diff-bound", lambda: diff_bound(root, since, head, cfg, maintainer)), ("spec-touched", lambda: spec_tool.spec_touched(root, since, head)),  # #8487
            ("red-on-base", lambda: hosted_python_rung(root, since, head, pinned, tests, whole, not green_only and _needs_red(names, tests, cfg), gate_scan, lane,
                                                      lambda: red_on_base_rung(root, since, head, names, tests, whole, cfg, own, approve_red, green_only))),
            ("guards", guards_rung),
            ("security", scan),
            ("unit", lambda: from_actions("unit", root, head, cfg, lambda: unit(own, [f for _s, _m, f in _changes(root, since, head)], cfg, base=base_reds(root, since, pinned, cfg)), pinned, since, seen.get("security"), lane)),
            ("contract-current", lambda: contract_current(tree, names, cfg)),
            ("since-guards", lambda: since_guards(tree, since, names, cfg, repo=root, head=head)),
            ("build", lambda: build(tree, build_names(root, since, head), cfg)),
            ("swift-core", lambda: swift_core(tree, [f for _s, _m, f in _changes(root, since, head)], cfg)),
            ("compile", lambda: compile_rung(tree, build_names(root, since, head), cfg, hosted=lambda: hosted_compile.run(root, head, cfg, lambda: push_blocker(root, pinned, since, head, scan()), lane, client.land_branch(root)))),
            ("ui", lambda: ui(tree, [f for _s, _m, f in _changes(root, since, head)], cfg)),
        ], cfg, lambda: tree)], together=("red-on-base", "guards") if cfg.machines or len(_free_runners(cfg)) >= 2 else ())  # declared machines: on different slots at once (#6887)
    finally:
        drop_tree(root, tree)
        drop_tree(root, own)
    owed = next((x.get("owed") for x in out["rungs"] if x.get("name") == "red-on-base" and x.get("owed")), [])
    return {**out, "rungs": [ok_pin, *unpinned_rows(cfg), *out["rungs"]], **({"owed": owed} if owed else {})}


OWE_WHOLE = _PerThread(False)  # local.check.red-on-base-changed-tests-only: with the train on, the whole-tests dirs are the train's (work.do_check sets it)


def red_on_base_rung(root, since: str, head: str, names: list[str], tests: list[str], whole: tuple, cfg: Config, own, approve_red=False,
                     green_only: bool = False) -> dict:
    """The red-on-base rung. With the train on (OWE_WHOLE) it runs the changed test files only, on the base and on the head; the
    `[check.whole_tests]` dirs of the diff are not run here, and the row lists them as `owed` to the train, which runs them once on its
    candidate (local.train.whole-tests-against-base). With the train off the head run takes them, as before."""
    owed, whole = (whole, ()) if OWE_WHOLE[0] else ((), whole)
    if green_only:
        r = green_runs(own, tests, whole, cfg, 1800) if tests or whole else _no_red_row(own, whole, cfg)
    elif _needs_red(names, tests, cfg):
        r = red_on_base(root, since, head, tests, cfg, head_tree=own, also_green=whole, approve_red=approve_red)
    else:
        r = _no_red_row(own, whole, cfg)
    if owed:
        r = {**r, "owed": list(owed), "stdout_tail": f"owed to the train: {', '.join(owed)}\n" + (r.get("stdout_tail") or "")}
    return r


def unpinned_rows(cfg: Config) -> list[dict]:
    """With [check].check_paths declared empty no check file is pinned: one NOT RUN row says so on every ladder (builder.client.empty-rungs)."""
    return [] if cfg.check_paths else [not_configured("pinned-paths", "[check].check_paths is empty: no check file is pinned, so none is protected from the diff")]


def run_tests(root, head: str, pinned, paths: list[str], jail_required: bool = True) -> dict:
    """`builder test` (the console's Run tests, owner 2026-11-02): the pinned pytest over `paths` (test files or dirs) in a
    scratch tree of `head`, as the jail user, on [check].remote when one is set; one pytest per top-level package."""
    from . import jail as _jailmod
    cfg = load(pinned)
    j = _jailmod.load(pinned)
    if j is None and jail_required:
        raise _jailmod.JailMissing("no [jail] in the rules file: tests will not run as the owner")
    if j is not None:
        j.require()
    _jail_enter(j)
    _jailmod.note_unjailed(j, "tests", head=str(head))
    tree = _scratch_tree(root, head, pinned, cfg, overlay=False)  # tests run on head as it is (manager 2026-11-02)
    try:
        return {**green_runs(tree, list(paths), (), cfg, 3600), "name": "tests"}
    finally:
        _jail_exit()
        _git(root, "worktree", "remove", "--force", "--force", tree)
        if _SHIPPED or _DOWN:
            _drop_remote(cfg)
