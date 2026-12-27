"""conductor.ready-check (#8560): the ready check runs the builder's own `spec-touched` and `diff-bound` rungs over the same range, so a
step it calls READY does not bounce at those rungs; the ladder, which runs both itself, says so and the ready check skips them."""
import os
import subprocess
import sys
from pathlib import Path

SCRIPT = next(p for p in Path(__file__).resolve().parents if (p / "scripts" / "lane_ready_check.sh").exists()) / "fichero-builder" / "fichero_builder" / "scripts" / "lane_ready_check.sh"
GOOD = "Written-By: Claude Opus 5.5 using Claude Code using Fichero Builder"
SPEC = "docs/contributor_manual/specs/a.md"


def _git(repo, *a):
    return subprocess.run(["git", "-C", str(repo), *a], check=True, capture_output=True, text=True)


def _ready(tmp_path, files: dict, env: dict | None = None):
    """A base with a spec bullet naming pkg/a.txt by its line (a .py file would need the repo's lint.py), then one commit writing `files`; the ready check's exit code and output."""
    repo = tmp_path / "r"
    (repo / "pkg").mkdir(parents=True)
    (repo / "docs/contributor_manual/specs").mkdir(parents=True)
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "noreply@anthropic.com")
    _git(repo, "config", "user.name", "Claude")
    (repo / "harness.toml").write_text("[check]\nmax_commits = 100\n")
    (repo / SPEC).write_text("# A\n\n- `a.thing` [OK] (#8560) — a thing, built at `pkg/a.txt:1`.\n")
    (repo / "pkg/a.txt").write_text("a\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "base")
    _git(repo, "update-ref", "refs/remotes/origin/integration", "HEAD")
    for name, text in files.items():
        (repo / name).parent.mkdir(parents=True, exist_ok=True)
        (repo / name).write_text(text)
    _git(repo, "add", "-A")
    (repo / ".git" / "msg").write_text(f"fix: x (#8560)\n\n{GOOD}\n")
    _git(repo, "commit", "-q", "-F", ".git/msg")
    r = subprocess.run(["/bin/bash", str(SCRIPT), "--no-guards", "HEAD"], cwd=repo, capture_output=True, text=True,
                       env={**os.environ, "FICHERO_PYTHON_BIN": sys.executable, **(env or {})})
    return r.returncode, r.stdout


def test_a_change_to_a_file_a_spec_bullet_names_without_its_spec_is_not_ready_with_the_spec_touched_message(tmp_path):
    rc, out = _ready(tmp_path / "a", {"pkg/a.txt": "b\n"})
    assert rc == 1 and "FAIL: spec-touched:" in out and SPEC in out, out
    rc, out = _ready(tmp_path / "b", {"pkg/a.txt": "b\n", SPEC: "# A\n\n- `a.thing` [OK] (#8560) — a thing, changed, built at `pkg/a.txt:1`.\n"})
    assert rc == 0, out


def test_a_diff_over_the_bound_is_not_ready_with_its_size(tmp_path):
    rc, out = _ready(tmp_path, {f"pkg/f{i}.txt": "x\n" for i in range(30)})
    assert rc == 1 and "FAIL: diff-bound: diff bound: 30 files, over 25" in out, out


def test_the_ladders_own_ready_rung_skips_both_since_it_runs_them_itself(tmp_path):
    rc, out = _ready(tmp_path, {f"pkg/f{i}.txt": "x\n" for i in range(30)}, env={"FICHERO_LADDER_RUNGS": "1"})
    assert rc == 0, out


def test_the_ladders_ready_rung_passes_the_skip_since_its_own_rungs_follow(monkeypatch, tmp_path):
    from fichero_builder import check_tool
    seen = {}
    monkeypatch.setattr(check_tool, "_run", lambda name, argv, root, t, cfg, extra=None, **k: seen.update(name=name, extra=extra) or {"ok": True})
    check_tool.ready(tmp_path, check_tool.Config(ready=("scripts/lane_ready_check.sh", "--no-guards", "HEAD")))
    assert seen == {"name": "ready", "extra": {"FICHERO_LADDER_RUNGS": "1"}}
    assert {"diff-bound", "spec-touched"} <= set(check_tool.RUNGS), "the ladder runs both rungs itself"


def _flip(tmp_path, trailer: str, env=None):
    """A base with an open spec bullet, then one commit that flips it to [OK], with `trailer` in its message."""
    repo = tmp_path / "r"
    (repo / "docs/contributor_manual/specs").mkdir(parents=True)
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "noreply@anthropic.com")
    _git(repo, "config", "user.name", "Claude")
    (repo / "harness.toml").write_text("[check]\nmax_commits = 100\n")
    (repo / SPEC).write_text("# A\n\n- `a.thing` [GAP] (#8649) — a thing.\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "base")
    _git(repo, "update-ref", "refs/remotes/origin/integration", "HEAD")
    (repo / SPEC).write_text("# A\n\n- `a.thing` [OK] (#8649) — a thing.\n")
    _git(repo, "add", "-A")
    (repo / ".git" / "msg").write_text(f"fix: x (#8649)\n\n{trailer}{GOOD}\n")
    _git(repo, "commit", "-q", "-F", ".git/msg")
    r = subprocess.run(["/bin/bash", str(SCRIPT), "--no-guards", "HEAD"], cwd=repo, capture_output=True, text=True,
                       env={**os.environ, "FICHERO_PYTHON_BIN": sys.executable, **(env or {})})
    return r.returncode, r.stdout


def test_a_commit_flipping_a_spec_bullet_to_ok_without_a_behaviour_trailer_is_not_ready_with_the_landings_message(tmp_path):
    """#8649: the landing's spec-clean rule runs at the check, in its words, also under the ladder (which runs the other two rungs itself)."""
    for env in (None, {"FICHERO_LADDER_RUNGS": "1"}):
        rc, out = _flip(tmp_path / ("a" if env is None else "b"), "", env)
        assert rc == 1 and "FAIL: spec-clean: a commit flips a spec bullet to [OK]/[BUILT] without a `Behaviour: <id>` trailer:" in out and "a.thing" in out, out
    rc, out = _flip(tmp_path / "c", "Behaviour: a.thing\n")
    assert rc == 0 and "spec-clean" not in out, out
