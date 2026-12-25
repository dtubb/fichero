"""local.train.swift-by-reach (#8600): what the train's swift-tests selection adds to `check_tool.swift_affected`.
The selection is made on the TRAIN (train.py calls `swift_affected` over the combined diff) and by the step check; `[check].swift_test_dir`
is read by both. This module holds the three rules beside it: shared test support runs the whole plan, the generated client's files run
the suites that use the client, and the row says how many suites ran and how many were left out."""
from __future__ import annotations

import re
from pathlib import Path


def is_support(f: str, cfg) -> bool:
    """A Swift file under `[check].swift_test_dir` that is no suite file (its name does not end in Test or Tests): a helper, a harness, a
    mock the suites share, so any suite can reach it."""
    return bool(cfg.swift_test_dir) and f.endswith(".swift") and f.startswith(cfg.swift_test_dir.rstrip("/") + "/") and not Path(f).stem.endswith(("Test", "Tests"))


def support_why(changed: list[str], cfg) -> str:
    """'' or the reason the whole plan runs: a shared test support file changed."""
    hit = [f for f in changed if is_support(f, cfg)]
    return f"shared test support changed: {', '.join(hit[:3])}" if hit else ""


def client_tests(built: list[str], tests: dict, text, cfg) -> set:
    """The test files that name the generated client's module, when a changed file is under `[check].swift_client_dir` (the module is its last directory)."""
    d = cfg.swift_client_dir.rstrip("/")
    if not d or not any(f.startswith(d + "/") for f in built):
        return set()
    word = re.compile(rf"\b{re.escape(Path(d).name)}\b")
    return {t for t in tests if word.search(text(t))}


def counts(sel, root, cfg) -> dict:
    """The row's facts: suites that ran, and suites left out of the whole plan. {} for a whole run or no test dir."""
    if not sel or not cfg.swift_test_dir or not cfg.swift_test_target:
        return {}
    from fichero_builder import check_tool
    every = {n for p in Path(root, cfg.swift_test_dir).rglob("*.swift") for n in check_tool._suites(p.read_text(errors="replace"))}
    return {"suites_ran": len(sel), "suites_left_out": max(0, len(every) - len(sel))}
