"""#7817: a cited issue number that resolves to no issue fails the check before any train; one already pushed lands with a warning."""
from __future__ import annotations

import os
import types

import pytest

from fichero_builder import check_tool, journal, landed, work


@pytest.fixture
def fake_gh(tmp_path):
    """A gh that knows issues 7 and 8 and says what the real one says of any other number."""
    gh = tmp_path / "gh"
    gh.write_text('#!/bin/sh\nlog="$(dirname "$0")/calls"\necho "$@" >> "$log"\n'
                  'case "$3" in 7|8) echo "[]";; *) echo "GraphQL: Could not resolve to an issue or pull request with the number of $3." >&2; exit 1;; esac\n')
    os.chmod(gh, 0o755)
    return str(gh)


def _cited(*numbers):
    commit = {"sha": "abcdef1234", "subject": "fix: x", "tests": [], "files": [], "message": ""}
    return [{"kind": "fixes", "number": n, "rest": "", "commit": commit} for n in numbers]


def test_a_cited_number_that_resolves_to_no_issue_is_listed_before_the_train(monkeypatch, fake_gh):
    monkeypatch.setattr(landed, "cited_issues", lambda *a: _cited(7, 9999, 9999, 8))
    assert landed.unresolved_issues("/r", "b", "h", fake_gh) == [9999]


def test_a_gh_failure_that_is_not_a_missing_number_judges_nothing(monkeypatch, tmp_path):
    gh = tmp_path / "gh"
    gh.write_text("#!/bin/sh\necho 'dial tcp: i/o timeout' >&2\nexit 1\n")
    os.chmod(gh, 0o755)
    monkeypatch.setattr(landed, "cited_issues", lambda *a: _cited(9999))
    assert landed.unresolved_issues("/r", "b", "h", str(gh)) == []


def test_the_check_fails_on_an_unresolved_number_before_any_rung(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    monkeypatch.setattr(work, "check_since", lambda *a: "since")
    monkeypatch.setattr(landed, "unresolved_issues", lambda *a: [9999])
    monkeypatch.setattr(check_tool, "ladder_over", lambda *a, **k: pytest.fail("a rung ran"))
    r = work.do_check(types.SimpleNamespace(name="l", pinned="/p", ids=[]), "/r", "integration", "h", str(tmp_path / "l.json"))
    assert r["ok"] is False and r["failed"] == "issues" and "#9999" in r["rungs"][0]["stderr_tail"]


def test_a_pushed_landing_with_an_unresolved_number_warns_and_never_refuses(fake_gh, monkeypatch):
    monkeypatch.setattr("fichero_builder.steps.ensure_labels", lambda *a: None)
    done = landed.update_issues(fake_gh, _cited(9999, 7), "integration", "abcdef1234")
    assert any(d.startswith("WARNING #9999 does not resolve") for d in done) and any(d.startswith("#7 labelled landed") for d in done)
