"""#8716 (local.reliable.predict-lock-wait-is-bounded): the DONE prediction's wait for the guards lock is bounded at 120 s."""
from __future__ import annotations

import pytest

from fichero_builder import check_tool, journal, queue, run


@pytest.fixture
def root(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "state")
    return tmp_path


def test_the_prediction_waits_120_seconds_for_the_guards_lock_by_default(root, monkeypatch):
    seen = []
    monkeypatch.setattr(run, "merge_refusal", lambda w, p, h: "")
    monkeypatch.setattr(run, "_on_current_base", lambda *a: "")
    monkeypatch.setattr(queue, "precheck", lambda r, w, h, pinned="": seen.append(journal.WAIT_LIMIT.get()) or (0, "ok"))
    monkeypatch.setattr(check_tool, "load", lambda p: object())
    monkeypatch.setattr(queue, "changed_files", lambda w, h, cfg: (None, None, []))
    monkeypatch.setattr(check_tool, "pinned_checks", lambda *a, **k: ([], "", ()))
    monkeypatch.setattr(check_tool, "diff_bound", lambda *a, **k: {"ok": True})
    assert run.PREDICT_LOCK_S == 120
    run.predict_red(root, root / "wt", "abc", root / "pin")
    assert seen == [120] and journal.WAIT_LIMIT.get() is None
