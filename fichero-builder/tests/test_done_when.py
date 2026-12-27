"""#8649: a step whose commit flips a spec behaviour to [OK]/[BUILT] has every test its `Done when:` names on the branch; the check runs
where the spec-clean rule runs (landed.py's message function, the lane ready check), in the same words."""
import os
import subprocess
import sys
from pathlib import Path

from fichero_builder import landed

SCRIPT = next(p for p in Path(__file__).resolve().parents if (p / "scripts" / "lane_ready_check.sh").exists()) / "fichero-builder" / "fichero_builder" / "scripts" / "lane_ready_check.sh"
GOOD = "Written-By: Claude Opus 5.5 using Claude Code using Fichero Builder"
SPEC = "docs/contributor_manual/specs/a.md"
TEXT = """# A

- `a.thing` {tag} (#8649) — a thing.
- `a.other` [GAP] (#8649) — another.

## Plan steps

#### Step 1.1 — Build the thing (#8649)
- Behaviours: `a.thing`
- Files: `pkg/a.py`
- Done when: test_one_is_there, FooTests.test_two_is_there, BarTests.swift

#### Step 1.2 — Build the other (#8649)
- Behaviours: `a.other`
- Files: `pkg/b.py`
- Done when: test_never_written
"""
TESTS = "func test_one_is_there() {}\n"


def _git(repo, *a):
    return subprocess.run(["git", "-C", str(repo), *a], check=True, capture_output=True, text=True)


def _range(tmp_path, files: dict, trailer="Behaviour: a.thing\n", flip=True):
    """A base with the spec (a.thing open), then one commit flipping it to [OK] and writing `files`; (repo, commits)."""
    repo = tmp_path / "r"
    (repo / "docs/contributor_manual/specs").mkdir(parents=True)
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "noreply@anthropic.com")
    _git(repo, "config", "user.name", "Claude")
    (repo / "harness.toml").write_text("[check]\nmax_commits = 100\n")
    (repo / SPEC).write_text(TEXT.format(tag="[GAP]"))
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "base")
    _git(repo, "update-ref", "refs/remotes/origin/integration", "HEAD")
    base = _git(repo, "rev-parse", "HEAD").stdout.strip()
    if flip:
        (repo / SPEC).write_text(TEXT.format(tag="[OK]"))
    for name, text in files.items():
        (repo / name).parent.mkdir(parents=True, exist_ok=True)
        (repo / name).write_text(text)
    _git(repo, "add", "-A")
    (repo / ".git" / "msg").write_text(f"fix: x (#8649)\n\n{trailer}{GOOD}\n")
    _git(repo, "commit", "-q", "--allow-empty", "-F", ".git/msg")
    return repo, landed.commits_of(repo, base, "HEAD")


ALL = {"fichero/Tests/OneTests.swift": TESTS, "fichero/Tests/BarTests.swift": "x = 1\n", "fichero/Tests/FooTests.swift": "func test_two_is_there() {}\n"}


def test_a_flip_whose_done_when_tests_all_exist_is_clean(tmp_path):
    repo, commits = _range(tmp_path, ALL)
    assert landed.done_when_missing_message(repo, commits, "HEAD") == ""


def test_a_flip_naming_a_test_that_is_not_on_the_branch_is_red_naming_it(tmp_path):
    repo, commits = _range(tmp_path, {"fichero/Tests/OneTests.swift": TESTS})
    msg = landed.done_when_missing_message(repo, commits, "HEAD")
    assert "Done when" in msg and "FooTests.test_two_is_there" in msg and "BarTests.swift" in msg
    assert "test_one_is_there" not in msg and "Step 1.1" in msg


def test_a_step_whose_behaviour_is_not_flipped_is_not_asked(tmp_path):
    repo, commits = _range(tmp_path, {}, flip=False, trailer="")
    assert landed.done_when_missing_message(repo, commits, "HEAD") == ""  # Step 1.2's test_never_written is nobody's yet


def test_the_lane_ready_check_runs_it_in_the_same_words_also_under_the_ladder(tmp_path):
    for env in (None, {"FICHERO_LADDER_RUNGS": "1"}):
        repo, _c = _range(tmp_path / ("a" if env is None else "b"), {"fichero/Tests/OneTests.swift": TESTS})
        r = subprocess.run(["/bin/bash", str(SCRIPT), "--no-guards", "HEAD"], cwd=repo, capture_output=True, text=True,
                           env={**os.environ, "PATH": "/usr/bin:/bin", "FICHERO_PYTHON_BIN": sys.executable, **(env or {})})  # no swiftlint on the path: the fixture is no lint case
        assert r.returncode == 1 and "FAIL: done-when: " in r.stdout and "FooTests.test_two_is_there" in r.stdout, r.stdout
    repo, _c = _range(tmp_path / "c", ALL)
    r = subprocess.run(["/bin/bash", str(SCRIPT), "--no-guards", "HEAD"], cwd=repo, capture_output=True, text=True, env={**os.environ, "PATH": "/usr/bin:/bin", "FICHERO_PYTHON_BIN": sys.executable})
    assert r.returncode == 0 and "done-when" not in r.stdout, r.stdout
