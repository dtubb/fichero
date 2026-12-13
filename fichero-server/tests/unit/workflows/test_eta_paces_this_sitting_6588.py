"""The time left is paced by the pages done in this sitting, never by days since the run first started (`activity.summary.eta-basis`).

Spec: docs/contributor_manual/specs/ui/activity-pane.md. A run started days ago, resumed now with 91 pages left, says nothing
until three pages are done in this sitting, then its own pace; a pause ends the sitting.
"""
from __future__ import annotations

from datetime import timedelta

from fichero_server.core.timeutil import utc_now
from fichero_server.workflows import run_account as ra
from fichero_server.workflows.run_account import RunAccount


def _account(done: int, left: int, state: str = "running") -> RunAccount:
    return RunAccount(state=state, pages_total=done + left, pages_done=done, pages_failed=0, pages_left=left,
                      pages_done_in_order=done)


def test_no_estimate_until_three_pages_are_done_in_this_sitting():
    now = utc_now()
    assert ra.sitting_estimate(_account(2, 91), now - timedelta(seconds=40), 0, now) is None
    assert ra.sitting_estimate(_account(3, 91), now - timedelta(seconds=30), 0, now) == 910.0


def test_pages_done_before_the_sitting_do_not_count_as_its_pace():
    now = utc_now()
    # 500 pages were done days ago; 3 more in the last 30 s: 10 s a page, 91 left.
    assert ra.sitting_estimate(_account(503, 91), now - timedelta(seconds=30), 500, now) == 910.0


def test_a_run_seen_first_now_has_no_estimate_and_a_pause_ends_the_sitting():
    ra._SITTINGS.clear()
    now = utc_now()
    first = _account(40, 91)
    ra._estimate_for_this_sitting("t1", first, now)
    assert first.estimate_seconds_left is None
    later = _account(44, 87)
    ra._estimate_for_this_sitting("t1", later, now + timedelta(seconds=40))
    assert later.estimate_seconds_left == round(40 / 4 * 87, 1)
    ra._estimate_for_this_sitting("t1", _account(44, 87, "paused"), now + timedelta(seconds=50))
    days = now + timedelta(days=3)
    resumed = _account(44, 87)
    ra._estimate_for_this_sitting("t1", resumed, days)
    assert resumed.estimate_seconds_left is None
