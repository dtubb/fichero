"""Unit tests for scripts/check_spec_step_format.py (#8649, `plan.waves.step-format`).

Every `#### Step N.M — <title>` in a spec changed since the base ref carries `Files:` and `Done when:` (`After:` optional);
a spec the change does not touch is never failed.
"""

from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

_SCRIPT = Path(__file__).resolve().parents[4] / "scripts" / "check_spec_step_format.py"
_SPEC = importlib.util.spec_from_file_location("check_spec_step_format", _SCRIPT)
assert _SPEC and _SPEC.loader
_mod = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = _mod
_SPEC.loader.exec_module(_mod)  # type: ignore[attr-defined]

SPECS = "docs/contributor_manual/specs"
OLD = "# A\n\n## Plan steps\n\n#### Step 1.1 — Old step\n- Behaviours: `a.b`\n- Size: S\n"
GOOD = "\n#### Step 1.2 — New step\n- Files: `x.py`\n- After: Step 1.1\n- Done when: test_x\n"


def _git(repo, *a):
    return subprocess.run(["git", "-C", str(repo), *a], check=True, capture_output=True, text=True)


def _repo(tmp_path, specs: dict, after: dict):
    """A base commit holding `specs`, a ref origin/integration at it, then a commit writing `after`."""
    (tmp_path / SPECS).mkdir(parents=True)
    _git(tmp_path, "init", "-q")
    _git(tmp_path, "config", "user.email", "noreply@anthropic.com")
    _git(tmp_path, "config", "user.name", "Claude")
    for n, t in specs.items():
        (tmp_path / SPECS / n).write_text(t)
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-qm", "base", "--allow-empty")
    _git(tmp_path, "update-ref", "refs/remotes/origin/integration", "HEAD")
    for n, t in after.items():
        (tmp_path / SPECS / n).write_text(t)
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-qm", "change", "--allow-empty")
    return tmp_path


def test_a_changed_spec_with_a_step_missing_files_or_done_when_fails(tmp_path):
    bad = OLD + "\n#### Step 1.2 — New step\n- Files: `x.py`\n\n#### Step 1.3 — Other\n- Done when: test_y\n"
    repo = _repo(tmp_path, {"a.md": OLD}, {"a.md": bad})
    out = _mod.problems(repo, "origin/integration")
    assert len(out) == 2
    assert "Step 1.2" in out[0] and "Done when:" in out[0]
    assert "Step 1.3" in out[1] and "Files:" in out[1]


def test_a_changed_spec_with_complete_steps_passes_and_after_is_optional(tmp_path):
    repo = _repo(tmp_path, {"a.md": OLD}, {"a.md": OLD + GOOD + "\n#### Step 1.3 — No after\nFiles: `y.py`\nDone when: test_y\n"})
    assert _mod.problems(repo, "origin/integration") == []


def test_an_untouched_old_spec_is_not_failed(tmp_path):
    repo = _repo(tmp_path, {"a.md": OLD, "b.md": OLD}, {"b.md": OLD + GOOD})
    assert _mod.problems(repo, "origin/integration") == []


def test_an_old_step_of_a_changed_spec_is_not_failed_but_an_edited_one_is(tmp_path):
    repo = _repo(tmp_path, {"a.md": OLD}, {"a.md": OLD + GOOD})
    assert _mod.problems(repo, "origin/integration") == []  # the old step is unchanged
    repo2 = _repo(tmp_path / "x", {"a.md": OLD}, {"a.md": OLD.replace("Size: S", "Size: M")})
    assert len(_mod.problems(repo2, "origin/integration")) == 1  # edited: now it must carry the lines


def test_no_base_and_no_specs_fails_never_a_clean_read_of_nothing(tmp_path):
    """#4382: a guardrail whose input is missing must fail. An empty tree has no base ref and no spec: exit non-zero."""
    import os

    env = {k: v for k, v in os.environ.items() if k != "FICHERO_SPEC_BASE"}
    done = subprocess.run([sys.executable, str(_SCRIPT), str(tmp_path)], capture_output=True, text=True, env=env)
    assert done.returncode != 0, done.stdout


def test_scaffolds_and_a_missing_base_are_handled(tmp_path):
    repo = _repo(tmp_path, {}, {"_TEMPLATE.md": OLD})
    assert _mod.problems(repo, "origin/integration") == []  # `_` files are scaffolds
    out = _mod.problems(repo, "origin/nope")
    assert out and "origin/nope" in out[0]  # never a clean read of nothing
