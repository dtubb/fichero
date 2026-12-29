"""#8712 (perf-sweep.warnings.ratchet): a diff that raises the Xcode warning baseline is refused by the ladder's since-guards rung.

The guard named no baseline before this: `check_xcode_warning_ratchet.py --check-baseline` existed but no rung called it, so a commit
that raised a count passed. The rung compares the baseline at the merge base with its copy at head, in the repo, not the scratch tree."""
import json
import subprocess
from pathlib import Path

from fichero_builder import check_tool

BASELINE = "scripts/xcode_warning_baseline.json"


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", *args],
                          capture_output=True, text=True, check=True).stdout.strip()


def _repo_with_baselines(tmp_path: Path, old: dict, new: dict | None) -> tuple[Path, str]:
    """A repo whose base commit holds `old` as the baseline; the head commit holds `new` (or no baseline at all when None)."""
    repo = tmp_path / "repo"
    (repo / "scripts").mkdir(parents=True)
    _git(tmp_path, "init", "-q", str(repo))
    (repo / BASELINE).write_text(json.dumps(old))
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "base")
    base = _git(repo, "rev-parse", "HEAD")
    if new is None:
        _git(repo, "rm", "-q", BASELINE)
    else:
        (repo / BASELINE).write_text(json.dumps(new))
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "head")
    return repo, base


def _run(repo, base, changed):
    return check_tool.since_guards(repo, base, changed, check_tool.Config(), repo=repo, head="HEAD")


def test_a_baseline_edit_that_raises_a_count_is_refused(tmp_path):
    repo, base = _repo_with_baselines(tmp_path, {"mac": {"Sendable: X": 1}}, {"mac": {"Sendable: X": 2}})
    r = _run(repo, base, [BASELINE])
    assert r["ok"] is False
    assert "REFUSED" in r["results"][0]["stdout_tail"] + r["results"][0]["stderr_tail"]


def test_a_new_kind_in_the_baseline_is_refused(tmp_path):
    repo, base = _repo_with_baselines(tmp_path, {"mac": {}}, {"mac": {"linker": 1}})
    assert _run(repo, base, [BASELINE])["ok"] is False


def test_a_lowered_baseline_passes(tmp_path):
    repo, base = _repo_with_baselines(tmp_path, {"mac": {"linker": 2}}, {"mac": {"linker": 1}})
    assert _run(repo, base, [BASELINE])["ok"] is True


def test_deleting_the_baseline_is_refused(tmp_path):
    repo, base = _repo_with_baselines(tmp_path, {"mac": {"linker": 2}}, None)
    assert _run(repo, base, [BASELINE])["ok"] is False


def test_a_diff_that_does_not_touch_the_baseline_runs_no_baseline_check(tmp_path):
    repo, base = _repo_with_baselines(tmp_path, {"mac": {}}, {"mac": {"linker": 1}})
    r = _run(repo, base, ["fichero/x.swift"])
    assert r["skipped"] is True and r["results"] == []
