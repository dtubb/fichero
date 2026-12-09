"""Test review I4: no builder test reads or writes the real state directory."""
from conftest import REAL_STATE

from fichero_builder import client, journal, queue


def test_a_test_that_sets_no_state_dir_gets_its_own_and_never_reads_the_real_hold_file():
    """2026-12-06: with `hold-trains` in the Pro's real state dir, a train test that set no STATE saw the hold and started nothing."""
    assert journal.STATE != REAL_STATE and REAL_STATE not in journal.STATE.parents
    assert not queue.train_hold().exists()
    import os
    assert os.environ[client.state_env()] == str(journal.STATE), "a subprocess a test starts uses the same dir"
