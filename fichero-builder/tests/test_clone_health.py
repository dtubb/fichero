"""#7761: the shared worker clone must be core.sharedRepository=group, said by the rules check."""
from __future__ import annotations

import subprocess

from fichero_builder import check_tool, clone_health


def _repo(tmp_path, shared=None):
    tmp_path.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    if shared:
        subprocess.run(["git", "-C", str(tmp_path), "config", "core.sharedRepository", shared], check=True)
    return str(tmp_path)


def test_a_clone_without_shared_repository_group_is_a_problem(tmp_path):
    assert "core.sharedRepository=group" in clone_health.problems(_repo(tmp_path))[0]


def test_a_group_shared_clone_is_fine(tmp_path):
    assert clone_health.problems(_repo(tmp_path, "group")) == []


def test_a_folder_that_is_not_a_clone_keeps_its_old_message(tmp_path):
    assert "is not a git repository" in clone_health.problems(str(tmp_path))[0]


def test_the_rules_check_reports_it(tmp_path):
    (tmp_path / "harness.toml").write_text(f'[check]\nengine_repo = "{_repo(tmp_path / "e")}"\n')
    assert any("core.sharedRepository" in p for p in check_tool.rules_problems(tmp_path))
