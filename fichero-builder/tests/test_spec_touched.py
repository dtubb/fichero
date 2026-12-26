"""local.check.spec-touched (#8487): a cheap rung is red when the diff changes a file a spec bullet names (its file:line or its test
path) and leaves that spec file alone; the worker's DONE prediction says so in its own turn."""
from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from fichero_builder import check_tool, queue, run, spec_tool

SPEC = "docs/contributor_manual/specs/area.md"


def git(tree, *args):
    return subprocess.run(["git", "-C", str(tree), "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", *args],
                          check=True, capture_output=True, text=True).stdout.strip()


def put(tree, files: dict, msg: str) -> str:
    for name, text in files.items():
        (Path(tree) / name).parent.mkdir(parents=True, exist_ok=True)
        (Path(tree) / name).write_text(text)
    git(tree, "add", "-A")
    git(tree, "commit", "-qm", msg)
    return git(tree, "rev-parse", "HEAD")


@pytest.fixture
def tree(tmp_path):
    git(tmp_path, "init", "-q", "-b", "lane")
    base = put(tmp_path, {SPEC: "- `area.thing` [OK] — the thing (`pkg/a.py:3`). Test: `tests/test_a.py::test_thing`.\n",
                          "pkg/a.py": "A = 1\n", "pkg/other.py": "B = 1\n", "tests/test_a.py": "def test_thing():\n    pass\n"}, "base")
    return tmp_path, base


def test_a_diff_that_changes_a_file_a_bullet_names_without_its_spec_is_red_and_names_the_spec(tree):
    t, base = tree
    head = put(t, {"pkg/a.py": "A = 2\n"}, "change a")
    r = spec_tool.spec_touched(t, base, head)
    assert r["name"] == "spec-touched" and r["ok"] is False
    assert "pkg/a.py" in r["stderr_tail"] and f"{SPEC}:1" in r["stderr_tail"]


def test_the_same_change_with_its_spec_touched_or_a_file_no_bullet_names_is_green(tree):
    t, base = tree
    head = put(t, {"pkg/a.py": "A = 2\n", SPEC: "- `area.thing` [OK] — the thing, now two (`pkg/a.py:3`). Test: `tests/test_a.py::test_thing`.\n"}, "a and spec")
    assert spec_tool.spec_touched(t, base, head)["ok"] is True
    other = put(t, {"pkg/other.py": "B = 2\n"}, "other")
    assert spec_tool.spec_touched(t, head, other)["ok"] is True


def test_a_test_file_a_bullet_names_counts_as_named_and_a_file_named_outside_a_bullet_does_not(tree):
    t, base = tree
    head = put(t, {"tests/test_a.py": "def test_thing():\n    assert True\n"}, "test")
    assert spec_tool.spec_touched(t, base, head)["ok"] is False
    put(t, {"docs/contributor_manual/specs/map.md": "| the loop | `pkg/other.py:12` |\n\nThe loop lives in `pkg/other.py:3`.\n"}, "a map")
    later = put(t, {"pkg/other.py": "B = 3\n"}, "other")
    assert spec_tool.spec_touched(t, git(t, "rev-parse", "HEAD~1"), later)["ok"] is True


def test_the_done_prediction_reports_spec_drift_and_the_ladder_runs_it_after_the_diff_bound_before_the_tests(tree, monkeypatch, tmp_path):
    t, base = tree
    head = put(t, {"pkg/a.py": "A = 3\n"}, "change a")
    monkeypatch.setattr(run, "merge_refusal", lambda *a: "")
    monkeypatch.setattr(check_tool, "load", lambda p: None)
    monkeypatch.setattr(queue, "changed_files", lambda *a: (head, base, ["pkg/a.py"]))
    monkeypatch.setattr(check_tool, "pinned_checks", lambda *a, **k: ([], None))
    monkeypatch.setattr(check_tool, "diff_bound", lambda *a, **k: {"ok": True})
    monkeypatch.setattr(queue, "precheck", lambda *a: (0, "all green"))
    said = run.predict_red(tmp_path, t, head, tmp_path)
    assert said.startswith("spec-touched") and "pkg/a.py" in said
    assert check_tool.RUNGS.index("spec-touched") == check_tool.RUNGS.index("diff-bound") + 1 < check_tool.RUNGS.index("red-on-base")


def test_one_git_grep_reads_every_changed_path_and_each_hit_goes_back_to_its_path(tree, monkeypatch):
    """Batch review: one `git grep -F` with every changed path as an `-e` pattern, not one per path; the reds are the same."""
    t, base = tree
    head = put(t, {"pkg/a.py": "A = 2\n", "pkg/other.py": "B = 2\n", "tests/test_a.py": "def test_thing():\n    assert True\n"}, "three")
    greps, real = [], subprocess.run
    monkeypatch.setattr(spec_tool.subprocess, "run", lambda argv, **k: (greps.append(argv) if "grep" in argv else None, real(argv, **k))[1])
    r = spec_tool.spec_touched(t, base, head)
    assert len(greps) == 1, greps
    assert r["ok"] is False and "pkg/a.py is named" in r["stderr_tail"] and "tests/test_a.py is named" in r["stderr_tail"]
    assert "pkg/other.py" not in r["stderr_tail"]
