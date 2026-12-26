"""`plan.cursor.committed-line` (docs/contributor_manual/specs/harness/building-fichero-locally.md): the build cursor is one
`# cursor: <name>` comment line of milestones.txt, read only by `target_milestones.cursor`. Invented milestone names only."""
from __future__ import annotations

import pytest

from fichero_builder import order, target_milestones

LIST = "# a comment\n# parked: Bugs - *\nfirst-thing\nsecond-thing\nthird-thing\n"


def _repo(tmp_path, text):
    path = tmp_path / target_milestones.PATH
    path.parent.mkdir(parents=True)
    path.write_text(text, encoding="utf-8")
    return tmp_path


def test_the_cursor_is_the_committed_line_else_the_first_name(tmp_path):
    assert target_milestones.cursor(_repo(tmp_path / "a", LIST)) == "first-thing"
    assert target_milestones.cursor(_repo(tmp_path / "b", "# cursor: second-thing\n" + LIST)) == "second-thing"


def test_a_cursor_off_the_list_raises(tmp_path):
    with pytest.raises(ValueError, match="not-a-milestone"):
        target_milestones.cursor(_repo(tmp_path, "# cursor: not-a-milestone\n" + LIST))


def test_at_or_before_is_the_names_up_to_the_cursor(tmp_path):
    assert target_milestones.through_cursor(_repo(tmp_path / "a", "# cursor: second-thing\n" + LIST)) == ["first-thing", "second-thing"]
    assert target_milestones.through_cursor(_repo(tmp_path / "b", LIST)) == ["first-thing"]


def test_a_rewrite_of_the_order_keeps_the_cursor_line(tmp_path):
    text = order.rewrite("# cursor: second-thing\n" + LIST, ["third-thing", "first-thing", "second-thing"], ["Bugs - *"])
    assert "# cursor: second-thing" in text.splitlines()
    assert target_milestones.cursor(_repo(tmp_path, text)) == "second-thing"
    assert target_milestones.through_cursor(tmp_path) == ["third-thing", "first-thing", "second-thing"]
