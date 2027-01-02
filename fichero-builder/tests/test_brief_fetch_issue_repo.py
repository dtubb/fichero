"""fetch_issue never asks the API for repos//issues/N: it reads the repository from the given folder, or says why not."""
import os
import stat
from pathlib import Path

import pytest

from fichero_builder import brief_tool


def _fake_gh(tmp_path: Path, repo_out: str) -> str:
    gh = tmp_path / "gh"
    log = tmp_path / "calls.log"
    gh.write_text(
        "#!/bin/sh\n"
        f'echo "$PWD $*" >> {log}\n'
        'if [ "$1" = repo ]; then printf "%s" "' + repo_out + '"; exit 0; fi\n'
        'case "$*" in *comments*) echo "[]"; exit 0;; esac\n'
        'echo "{\\"number\\": 1, \\"title\\": \\"t\\", \\"body\\": \\"\\"}"\n'
    )
    gh.chmod(gh.stat().st_mode | stat.S_IEXEC)
    return str(gh)


def test_an_unknown_repository_is_named_not_sent_as_an_empty_path(tmp_path):
    gh = _fake_gh(tmp_path, "")
    with pytest.raises(RuntimeError, match="could not tell the repository"):
        brief_tool.fetch_issue(8957, gh=gh, cwd=str(tmp_path))
    assert "repos//issues" not in (tmp_path / "calls.log").read_text()


def test_the_repository_is_read_in_the_given_folder(tmp_path):
    work = tmp_path / "repo"
    work.mkdir()
    gh = _fake_gh(tmp_path, "owner/name")
    brief_tool.fetch_issue(1, gh=gh, cwd=str(work))
    calls = (tmp_path / "calls.log").read_text().splitlines()
    assert calls[0].startswith(str(work.resolve())) or calls[0].startswith(str(work))
    assert any("repos/owner/name/issues/1" in c for c in calls)


def test_with_no_folder_given_the_module_checkout_is_used(tmp_path, monkeypatch):
    gh = _fake_gh(tmp_path, "owner/name")
    monkeypatch.chdir(tmp_path)  # a cwd that is not a repository, like the loop's state folder
    brief_tool.fetch_issue(1, gh=gh)
    first = (tmp_path / "calls.log").read_text().splitlines()[0]
    assert first.startswith(str(Path(brief_tool.__file__).resolve().parents[2]))
