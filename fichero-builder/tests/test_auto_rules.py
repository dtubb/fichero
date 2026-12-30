"""An alert a rule can answer is answered by the rule: one `alert-answer` row naming it."""
from __future__ import annotations

import pytest

from fichero_builder import check_tool, journal, net_outage, queue, work
from test_queue_verb import state as qstate  # noqa: F401  the queue verb tests' fixture


@pytest.fixture
def state(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    return tmp_path


def _answers():
    return {r["id"]: r for r in journal.read() if r["event"] == "alert-answer"}


@pytest.mark.parametrize("rule, why", [
    ("hosted-ci", "hosted CI check build at abcdef123 failed on its infrastructure twice: it is not run, never red"),
    ("hosted-ci", "the merge train t7 is red on hosted CI: a, b; its steps wait again"),
    ("runner-down", "the check runner imac is unreachable; the tests ran here; one alert for this outage"),
    ("watchdog", "watchdog sent-silent: no output for 40 min; action: nudged"),
])
def test_an_alert_a_rule_can_answer_is_answered_by_the_rule(state, rule, why):
    aid = queue.alert("-", "s", why, "ev", [])
    assert _answers()[aid]["rule"] == rule and _answers()[aid]["ok"]


def test_an_outside_tree_move_is_answered_by_its_rule_and_a_second_step_seeing_it_adds_no_alert(state):
    """#6893: the step goes on (the stray write was not in its tree); the move is one alert, answered by `outside-tree-moved`."""
    moved = ["/w/jail-root: r1 clean -> r9 dirty 1"]
    aid = queue.stray_alert("m1", "1.1", moved)
    assert _answers()[aid]["rule"] == "outside-tree-moved"
    assert queue.stray_alert("m1", "1.2", moved) == aid, "the same move seen by another step is that alert, not a new one"
    assert len([r for r in journal.read() if r["event"] == "alert"]) == 1


def test_the_hosted_ci_spend_warning_stays_open(state):
    aid = queue.alert("-", "s", "hosted CI has used 80 of its 100 minutes this month (80%): one alert", "ev", [])
    assert aid not in _answers()


def test_an_alert_no_rule_covers_stays_open(state):
    aid = queue.alert("l", "1.1", "the check is red at abc", "ev", ["retry"])
    assert aid not in _answers()


def test_a_report_only_security_alert_is_answered_and_another_rung_is_not(state):
    check_tool._rung_alert("security", "security (report-only) would be red: a finding")
    check_tool._rung_alert("ui", "ui (report-only) would be red: x")
    ans = list(_answers().values())
    assert [a["rule"] for a in ans] == ["report-only-security"] and ans[0]["id"].startswith("harness-rung-security")


def test_five_runs_of_one_report_only_security_finding_set_raise_one_alert_and_a_changed_set_raises_another(state):
    """#8718 (local.reliable.one-alert-per-cause): the auto-dismissed alert used to count as answered, so each run re-alerted."""
    for _ in range(5):
        check_tool._rung_alert("security", "security (report-only) would be red: a finding")
    assert len([r for r in journal.alert_rows() if r.get("event") == "alert"]) == 1
    check_tool._rung_alert("security", "security (report-only) would be red: another finding")
    assert len([r for r in journal.alert_rows() if r.get("event") == "alert"]) == 2


def test_a_watchdog_alert_with_no_session_to_nudge_stays_for_a_person(state):
    why = "watchdog sent-silent: no output for 40 min; action: none: no live session to nudge (x); the step is sent with no session, a person's call"
    aid = queue.alert("-", "s", why, "ev", [])
    assert aid not in _answers()


def test_a_runner_that_answers_again_is_answered_by_the_runner_back_rule(state):
    check_tool._outages().parent.mkdir(parents=True)
    check_tool._outages().write_text('{"imac": {"alert": "check-remote-1"}}')
    check_tool._remote_back("imac")
    assert _answers()["check-remote-1"]["rule"] == "runner-back"


def test_a_rebase_refusal_is_retried_once_by_the_rule_and_the_second_is_the_managers(qstate):  # noqa: F811
    import test_queue_verb as tq
    tq.lane(qstate)
    assert tq.run(tq.Fake(rebase="rebase could not finish")) == 0
    rows = [r for r in journal.read() if r.get("rule") == "rebase-boilerplate"]
    assert len(rows) == 1 and rows[0]["state"] == "retry", "retried once, by the rule, with a journal row"
    assert tq.steps()["1.2"]["state"] == "blocked", "the second refusal blocks as before"


def test_ten_steps_hit_by_one_network_outage_raise_one_alert(state, monkeypatch):
    """#8634: 24 steps failed to start in one outage and each was a person's alert."""
    monkeypatch.setattr(net_outage, "_LAST", [0.0])
    for i in range(10):
        assert net_outage.requeue(queue.alert, lambda *a: None, "l", {"step": f"1.{i}"}, "the network is down: the rebase onto origin/integration did not run: Could not resolve host")
    assert len([r for r in journal.read() if r["event"] == "alert"]) == 1


def test_a_rebase_that_met_the_network_down_is_queued_again_not_blocked(qstate):  # noqa: F811
    import dataclasses

    import test_queue_verb as tq
    tq.lane(qstate)
    net_outage._LAST[0] = 0.0
    fake, said = tq.Fake(), ["the network is down: the rebase onto origin/integration did not run: Could not resolve host"] * 3
    fake.procs = dataclasses.replace(fake.procs, rebase=lambda lane: (_ for _ in ()).throw(RuntimeError(said.pop())) if said else "")  # three ticks down, then the network is back
    assert tq.run(fake) == 0
    assert tq.steps()["1.2"]["state"] == "landed" and not [r for r in journal.read() if r.get("rule") == "rebase-boilerplate"]
    assert len([r for r in journal.read() if r["event"] == "alert"]) == 1, "three failed ticks, one alert"


def test_a_done_step_whose_check_chain_rebase_met_the_network_down_is_checked_again_never_blocked(qstate):  # noqa: F811
    """#8634: the check-and-land rebase fails in an outage; it is no environment red that blocks after one retry, no conflict: the done
    step waits and its next tick checks it again; four failed chains are one alert, and the step lands when the network is back."""
    import test_queue_verb as tq
    tq.lane(qstate)
    net_outage._LAST[0] = 0.0
    down = {"ok": False, "kind": "error", "why": f"{work.NETWORK_DOWN}: the rebase onto origin/integration did not run: Could not resolve host"}
    assert tq.run(tq.Fake(chains={"1.1": [dict(down) for _ in range(4)]})) == 0
    assert tq.steps()["1.1"]["state"] == "landed" and tq.steps()["1.2"]["state"] == "landed"
    assert not [r for r in journal.read() if r.get("rule") == "environment-red-retries"]
    assert len([r for r in journal.read() if r["event"] == "alert"]) == 1, "four failed chains, one alert"
