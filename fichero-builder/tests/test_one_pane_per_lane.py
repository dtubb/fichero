"""local.run.one-pane-per-lane (manager 2026-12-08: 75 `claude` processes on the iMac, 18 over a day old, 9 live sessions)."""
from __future__ import annotations

import types

from fichero_builder import journal, queue

J = types.SimpleNamespace(user="w", sudo="sudo", workroot="/w")
TABLE = "10 1\n11 10\n12 11\n20 1\n21 20\n"  # pane 10 runs a shell, its claude 11 and a tool 12 (own group); pane 20 is another lane's


def _world(monkeypatch, windows, panes):
    """A fake tmux (window listing, pane pids) and process table; returns the calls it saw and the pids killed."""
    calls, killed = [], []

    def tmux(j, *a):
        calls.append(a)
        if a[0] == "list-windows":
            return "".join(f"{w}\t{n}\n" for w, n in windows)
        if a[0] == "list-panes":
            return panes.get(a[2], "")
        return ""
    monkeypatch.setattr(queue, "tmux_as_worker", tmux)
    monkeypatch.setattr(queue, "process_table", lambda: TABLE)
    monkeypatch.setattr(queue, "kill_pids", lambda j, pids: killed.extend(pids))
    return calls, killed


def test_replaced_session_kills_old_pane(monkeypatch):
    """The window goes, and so does everything under its pane, which a window's SIGHUP did not end."""
    calls, killed = _world(monkeypatch, [], {"@1": "10\n"})
    queue.reap_window(J, "@1")
    assert ("kill-window", "-t", "@1") in calls
    assert sorted(killed) == [10, 11, 12], "the pane's whole process tree, not another lane's"


def test_tick_reaps_orphan_panes(monkeypatch, tmp_path):
    monkeypatch.setattr(journal, "STATE", tmp_path)
    windows = [("@1", "a"), ("@2", "a"), ("@3", "b"), ("@4", "gone"), ("@5", "ext")]
    calls, killed = _world(monkeypatch, windows, {"@1": "10\n", "@2": "20\n", "@3": "30\n"})
    lanes = [{"id": "a", "feed": "/f", "steps": [{"step": "1", "state": "sent"}]},  # live: its older duplicate window goes
             {"id": "b", "feed": "", "steps": [{"step": "1", "state": "landed"}]},  # no session expected: its window goes
             {"id": "c", "feed": "", "steps": [{"step": "1", "state": "queued"}]},  # starting now (a handle): left alone
             {"id": "ext", "kind": "external", "pane": "%9", "feed": "", "steps": []}]  # a person's pane
    windows.append(("@6", "c"))
    queue.reap_orphan_panes(J, lanes, {"c"})
    assert [a[2] for a in calls if a[0] == "kill-window"] == ["@1", "@3"]
    assert 10 in killed and 20 not in killed
