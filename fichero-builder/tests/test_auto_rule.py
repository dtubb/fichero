"""local.queue.auto-rule-at-raise (#8639): a routine alert is answered in code by a rule of harness.toml [auto_rule], with no model;
a never-class or uncovered alert is appended once to the manager's inbox. The tests use the real harness.toml table."""
from __future__ import annotations

from pathlib import Path

import pytest

from fichero_builder import answer_session, brief_tool, journal, queue

REAL = Path(__file__).resolve().parents[2] / "harness.toml"
REBASE = "rebase onto origin/integration stopped on a conflict in fichero/x.py"
EMPTY = "1.1..abc is empty: nothing to check"


@pytest.fixture
def state(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    monkeypatch.setattr(brief_tool, "fetch_issue", lambda n, **kw: {"number": n, "title": "", "body": "", "comments": []})
    (tmp_path / "root").mkdir()
    (tmp_path / "root" / "harness.toml").write_text(REAL.read_text())
    (tmp_path / "b1").write_text("brief")
    queue.add("ln", str(tmp_path / "wt"), "1.1", str(tmp_path / "b1"), [7])
    queue.add("ln", str(tmp_path / "wt"), "1.2", str(tmp_path / "b1"), [8])
    return tmp_path


def _set(state, step_index: int = 0, **fields):
    with journal.Lock("queue"):
        lanes = queue.load()
        lanes[0]["steps"][step_index].update(fields)
        queue.save(lanes)


def _alert(what: str, actions: list[str], lane: str = "ln", step: str = "1.1") -> str:
    return queue.alert(lane, step, what, "", actions)


def _sweep(state) -> list[str]:
    return answer_session.sweep(state / "root", ask=lambda *a: pytest.fail("the rules answer in code: no model is asked"))


def _answers() -> list[dict]:
    return [r for r in journal.read() if r["event"] == "answer"]


def _inbox() -> list[str]:
    f = journal.STATE / "manager" / "auto" / "inbox.txt"
    return f.read_text().splitlines() if f.exists() else []


def test_the_table_names_the_five_rules_and_the_never_class(state):
    from fichero_builder import auto_rule
    table = auto_rule.table(state / "root")
    assert {"rebase-conflict", "empty-range", "land-sweep", "simplify-note", "waited-landed", "red-on-base"} <= set(table)
    assert "what" in table["never"], "the never class is named by a pattern"


def test_a_rebase_conflict_is_retried_once_per_head(state):
    _set(state, head="a" * 40)
    aid = _alert(REBASE, ["retry", "park"])
    assert _sweep(state) == [aid]
    row = _answers()[-1]
    assert (row["id"], row["action"], row["rule"], row["head"]) == (aid, "retry", "rebase-conflict", "a" * 40)

    _alert(REBASE, ["retry", "park"])  # the same head conflicts again: a person's call
    assert _sweep(state) == []
    assert _answers()[-1]["action"] == "to-manager" and _answers()[-1]["rule"] == ""

    _set(state, head="b" * 40)  # a new head gets its one retry
    third = _alert(REBASE, ["retry", "park"])
    assert _sweep(state) == [third]
    assert (_answers()[-1]["action"], _answers()[-1]["rule"], _answers()[-1]["head"]) == ("retry", "rebase-conflict", "b" * 40)


def test_the_empty_range_is_retried_first_and_parked_second_on_the_same_step(state):
    first = _alert(EMPTY, ["retry", "park"])
    assert _sweep(state) == [first]
    assert (_answers()[-1]["action"], _answers()[-1]["rule"]) == ("retry", "empty-range")

    second = _alert(EMPTY, ["retry", "park"])
    assert _sweep(state) == [second]
    assert (_answers()[-1]["action"], _answers()[-1]["rule"]) == ("park", "empty-range")


def test_a_land_sweep_or_simplify_note_alert_is_dismissed(state):
    sweep = queue.alert("land", "sweep", "/tmp/wt-x kept: its patch could not be written (disk full)", "", [])
    note = _alert("a Simplify note of 1.1 was not filed: gh refused", [], lane="ln", step="1.1")
    assert set(_sweep(state)) == {sweep, note}
    assert {r["action"] for r in _answers() if r["id"] in (sweep, note)} == {"dismiss"}
    assert {r["rule"] for r in _answers() if r["id"] in (sweep, note)} == {"land-sweep", "simplify-note"}


def test_a_wait_on_a_step_that_has_landed_is_released(state):
    aid = _alert("ln/1.2 has waited 5.0 h for ln/1.1 (landed) (held by train-1)", ["resume", "release"], step="1.2")
    assert _sweep(state) == [aid]
    assert (_answers()[-1]["action"], _answers()[-1]["rule"]) == ("release", "waited-landed")


def test_a_wait_on_a_step_still_in_flight_is_not_released(state):
    aid = _alert("ln/1.2 has waited 5.0 h for ln/1.1 (queued) (held by train-1)", ["resume", "release"], step="1.2")
    assert _sweep(state) == []
    assert _answers()[-1]["id"] == aid and _answers()[-1]["action"] == "to-manager"


def test_a_red_on_base_step_is_approved(state):
    _set(state, approve_kind="red-on-base")
    aid = _alert("ln 1.1 is red: tests/test_x.py::test_y", ["approve", "send-back"])
    assert _sweep(state) == [aid]
    assert (_answers()[-1]["action"], _answers()[-1]["rule"]) == ("approve", "red-on-base")


def test_a_red_that_is_not_red_on_base_is_not_approved(state):
    _set(state, approve_kind="weakened-tests")
    aid = _alert("ln 1.1 is red: tests/test_x.py::test_y", ["approve", "send-back"])
    assert _sweep(state) == []
    assert _answers()[-1]["id"] == aid and _answers()[-1]["action"] == "to-manager"


def test_a_never_class_alert_is_escalated_even_when_a_rule_matches(state):
    aid = _alert(REBASE.replace("fichero/x.py", "harness.toml"), ["retry", "park"])
    assert _sweep(state) == []
    row = _answers()[-1]
    assert (row["id"], row["action"], row["rule"]) == (aid, "to-manager", "never")
    assert any(aid in line for line in _inbox())


def test_an_uncovered_alert_is_appended_once_to_the_manager_inbox(state):
    aid = _alert("something new went wrong in the loop", ["retry"])
    assert _sweep(state) == []
    assert _sweep(state) == []
    lines = [line for line in _inbox() if aid in line]
    assert len(lines) == 1 and "something new went wrong" in lines[0]
