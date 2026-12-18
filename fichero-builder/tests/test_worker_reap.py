"""#8091 (12-18 16:50: load 105 on the iMac, 32 leaked worker pytest runs 1-22 h old): a worker's test run has a wall-clock cap."""
from __future__ import annotations

import pytest

from fichero_builder import jail, journal, queue, worker_reap

PS = """\
  100     1 fichero-worker 1-02:00:00 /opt/py/bin/python -m pytest -q tests/test_a.py
  101   100 fichero-worker 1-01:59:58 /opt/py/bin/python -c from xdist import worker
  102   101 fichero-worker    05:00:00 sleep 100
  200     1 fichero-worker    02:00:00 /usr/local/bin/pytest -x fichero-server/tests
  300     1 fichero-worker       10:00 /opt/py/bin/python -m pytest -q tests/test_b.py
  400     1 fichero-builder   03:00:00 /opt/py/bin/python -m pytest -q tests
  500     1 fichero-worker    09:00:00 claude --model x
  600     1 fichero-worker    09:00:00 sh -c mkdir -p /wr/work-a/tmp && cd /wr/work-a && export TMPDIR=/wr/work-a/tmp PYTEST_ADDOPTS=--basetemp=/wr/work-a/tmp/pytest && tmux
  700     1 fichero-worker    09:00:00 /opt/py/bin/python3.12 -X dev -m pytest tests
  800     1 fichero-worker    09:00:00 /bin/zsh -c cd x && pytest -q tests
"""


def test_only_the_jail_users_pytest_runs_over_the_cap_go_with_everything_under_them():
    tops, kill = worker_reap.old_runs(PS, "fichero-worker")
    assert [t["pid"] for t in tops] == [100, 200, 700]
    assert sorted(kill) == [100, 101, 102, 200, 700], "the young run, the loop user's own run, a session and a shell naming pytest are left alone"
    assert worker_reap.seconds("1-02:00:00") == 93600 and worker_reap.seconds("10:00") == 600 and worker_reap.seconds("x") == -1


@pytest.fixture
def state(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    (tmp_path / "s").mkdir()
    return tmp_path


def test_the_loop_reaps_at_most_every_few_minutes_as_the_jail_user_with_one_row(state, monkeypatch):
    monkeypatch.setattr(jail, "load", lambda root: jail.Jail(user="fichero-worker", workroot="/wr"))
    monkeypatch.setattr(worker_reap, "table", lambda: PS)
    killed = []
    monkeypatch.setattr(queue, "kill_pids", lambda j, pids: killed.append((j.user, sorted(pids))))
    assert worker_reap.when_due(str(state)) == "3 reaped"
    assert killed == [("fichero-worker", [100, 101, 102, 200, 700])]
    row = [r for r in journal.read() if r["event"] == "worker-reap"][-1]
    assert row["runs"] == 3 and row["killed"] == 5 and row["oldest_h"] == 26.0
    assert worker_reap.when_due(str(state)) == "" and len(killed) == 1, "not again within EVERY_S"


def test_no_jail_means_nothing_is_reaped(state, monkeypatch):
    monkeypatch.setattr(jail, "load", lambda root: None)
    monkeypatch.setattr(worker_reap, "table", lambda: pytest.fail("no table read without a jail"))
    assert worker_reap.when_due(str(state)) == ""
