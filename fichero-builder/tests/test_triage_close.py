"""dev-workflows.tool.triage --close (manager 2026-11-04): the one close outside a landing, owner-approved, its reason as the comment."""
from __future__ import annotations

import json
import shlex
import sys

import pytest

from fichero_builder import __main__ as cli
from fichero_builder import journal


@pytest.fixture
def gh(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    log = tmp_path / "gh.log"
    g = tmp_path / "gh"
    g.with_suffix(".py").write_text(f"import json, sys\nopen({str(log)!r}, 'a').write(json.dumps(sys.argv[1:]) + chr(10))\n")
    g.write_text(f"#!/bin/sh\nexec {shlex.quote(sys.executable)} {shlex.quote(str(g.with_suffix('.py')))} \"$@\"\n")
    g.chmod(0o755)
    return g, log


def go(g, *extra):
    return cli.main(["triage", "--gh", str(g), "--state", str(journal.STATE), *extra])


def test_close_is_refused_without_owner_approval_or_a_reason_and_calls_no_gh(gh, capsys):
    g, log = gh
    assert go(g, "--close", "6025", "--reason", "not reproducible") == 1
    assert go(g, "--close", "6025", "--owner-approved") == 1
    assert not log.exists() and "needs --owner-approved" in capsys.readouterr().out


def test_an_approved_close_is_one_gh_call_with_the_reason_as_the_comment_and_one_row(gh):
    g, log = gh
    assert go(g, "--close", "6025", "--reason", "Not reproducible: no traceback since 10-22 (owner)", "--owner-approved") == 0
    calls = [json.loads(x) for x in log.read_text().splitlines()]
    assert calls[0][:3] == ["issue", "view", "6025"] and "labels" in calls[0], "#8414: the labels are read first"
    (call,) = [c for c in calls if c[1] == "close"]
    assert call[:5] == ["issue", "close", "6025", "--reason", "not planned"] and call[5] == "--comment"
    assert call[6].startswith("Not reproducible: no traceback since 10-22 (owner)") and "owner-approved" in call[6]
    (row,) = [r for r in journal.read() if r["event"] == "triage"]
    assert row["what"] == "close" and row["issue"] == 6025 and row["close_as"] == "not-planned" and row["dry"] is False
    assert go(g, "--close", "6026", "--reason", "a duplicate of #6025", "--as", "duplicate", "--owner-approved", "--dry") == 0
    assert len(log.read_text().splitlines()) == 2, "--dry calls no gh"


def test_a_move_is_a_milestone_edit_and_a_comment_with_the_reason_and_one_row_never_a_close(gh, capsys):
    """Manager 2026-11-05: #4917 and #5759 belong in other milestones; there was no harness way to move one issue."""
    g, log = gh
    assert go(g, "--move", "4917", "--to", "multiuser-always-on") == 1 and not log.exists(), "no reason: refused, no gh"
    assert go(g, "--move", "4917", "--to", "multiuser-always-on", "--reason", "Multi-user work, not the sharing milestone (manager)") == 0
    calls = [json.loads(x) for x in log.read_text().splitlines()]
    assert calls[0] == ["issue", "edit", "4917", "--milestone", "multiuser-always-on"]
    assert calls[1][:4] == ["issue", "comment", "4917", "--body"] and calls[1][4].startswith("Multi-user work, not the sharing milestone (manager)")
    assert not any(c[1] == "close" for c in calls), "a move never closes"
    (row,) = [r for r in journal.read() if r["event"] == "triage"]
    assert row["what"] == "move" and row["issue"] == 4917 and row["milestone"] == "multiuser-always-on"


def test_an_approved_close_of_a_needs_your_test_issue_is_held(gh, capsys):
    """#8414 rule (1): `builder triage --close` claims no done work, so a needs-your-test issue is held: only the owner's tick closes it."""
    g, log = gh
    g.with_suffix(".py").write_text(g.with_suffix(".py").read_text() + "print('needs-your-test' if 'labels' in sys.argv else '')\n")
    assert go(g, "--close", "6025", "--reason", "not planned (owner)", "--owner-approved") == 0
    calls = [json.loads(x) for x in log.read_text().splitlines()]
    assert not [c for c in calls if c[1] == "close"] and "held" in capsys.readouterr().out
    assert [r["what"] for r in journal.read() if r["event"] == "triage"] == ["held"]


def test_a_close_of_an_issue_an_open_bullet_owns_is_held_and_names_the_bullet(gh, monkeypatch):
    """plan.close.not-done-needs-no-open-bullet (#8622): `builder triage --close N --as duplicate` holds while an open bullet owns N."""
    from fichero_builder import closure
    monkeypatch.setattr(closure, "owning", lambda *a, **k: {6025: [("plan.x", "[GAP]")]})
    g, log = gh
    assert go(g, "--close", "6025", "--reason", "Duplicate of #6100", "--as", "duplicate", "--owner-approved") == 0
    calls = [json.loads(x) for x in log.read_text().splitlines()]
    assert not [c for c in calls if c[:2] == ["issue", "close"]], "held: no close call"
    row = [r for r in journal.read() if r["event"] == "triage"][-1]
    assert row["what"] == "held" and "plan.x" in row.get("held_by", "")
