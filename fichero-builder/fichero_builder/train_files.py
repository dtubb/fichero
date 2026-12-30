"""local.train.files-are-the-candidates-diff: the files a train judges are what its merge changes, not each head's diff from its merge base. `failure_line` is the train text helper that moved here to keep train.py inside its size ratchet."""
from __future__ import annotations

import os
import re
import subprocess

from fichero_builder import land_tool


def _merged_tree(repo, base: str, head: str) -> str:
    """The tree of `head` merged onto `base` (no commit), or "" when it does not merge cleanly."""
    m = subprocess.run([land_tool.GIT, "-C", str(repo), "merge-tree", "--write-tree", base, head], capture_output=True, text=True)
    return m.stdout.split()[0] if m.returncode == 0 and m.stdout.split() else ""


def _diff(repo, *args) -> subprocess.CompletedProcess:
    return subprocess.run([land_tool.GIT, "-C", str(repo), "diff", *args], capture_output=True, text=True)


def files_changed(repo, base: str, head: str) -> list[str]:
    """`git diff --name-only <base> <merge of base and head>`: a change that reached the base by another route is not in it (the three-dot
    diff from the merge base still lists it). A head that does not merge cleanly keeps the three-dot diff; git_merge names its conflict."""
    tree = _merged_tree(repo, base, head)
    return sorted(set(_diff(repo, "--name-only", base, tree).stdout.split() if tree else _diff(repo, "--name-only", f"{base}...{head}").stdout.split()))


def already_present(repo, base: str, head: str) -> bool:
    """The head merges cleanly onto `base` and changes nothing: its commits already reached the base by another route."""
    tree = _merged_tree(repo, base, head)
    return bool(tree) and _diff(repo, "--quiet", base, tree).returncode == 0


def run_train(run, steps: list[dict], present, *, tid: str, **kw):
    """`run(steps, tid=, **kw)` over the steps that change something: a step with `present(head)` lands as already-present and never boards;
    with none left the train is green and runs nothing. Its keys join `landed` when the train lands."""
    from fichero_builder.train import Result
    here = [s["key"] for s in steps if present is not None and present(s["head"])]
    rest = [s for s in steps if s["key"] not in here]
    if not rest:
        return Result(id=tid, steps=[s["key"] for s in steps], landed=here, result="green")
    res = run(rest, tid=tid, **kw)
    if here:
        res.steps = [s["key"] for s in steps]
        if res.result in ("green", "red"):
            res.landed = [s["key"] for s in steps if s["key"] in here or s["key"] in res.landed]
    return res


def failure_line(case: str, out: str) -> str:
    test = case.removesuffix("()").replace("/", ".").split(".")[-1]
    lines = [ln.strip() for ln in out.splitlines() if test in ln]
    hits = [ln for ln in lines if re.search(r"error:|XCTAssert|Issue recorded|Expectation failed", ln)] or [ln for ln in lines if "fail" in ln.lower()]
    return hits[-1][:300] if hits else ""  # the assertion's own line first, `Test Case ... failed` only when there is none


def writable(tree) -> None:
    """Every directory and file of a scratch tree writable by the jailed worker (the `.git` link file is left alone)."""
    for d, dirs, files in os.walk(tree):
        os.chmod(d, os.stat(d).st_mode | 0o777)
        for f in files:
            p = os.path.join(d, f)
            if not os.path.islink(p) and f != ".git":
                os.chmod(p, os.stat(p).st_mode | 0o666)
