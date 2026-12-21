"""#8377: a run's pause log line says who or what paused it; "paused by user" only when a person did."""
from __future__ import annotations

from fichero_server.workflows.activity import paused_words


def test_a_person_pause_says_by_user():
    assert paused_words("Transcribe", "user") == "Workflow 'Transcribe' paused by user"


def test_a_global_pause_says_all_runs_paused_not_by_user():
    words = paused_words("Transcribe", "all")
    assert "waiting: all runs paused" in words
    assert "Continue All" in words
    assert "by user" not in words


def test_a_failure_pause_names_the_failure_not_a_person():
    words = paused_words("Transcribe", "failure", "OpenRouter refused the key (401)")
    assert "OpenRouter refused the key (401)" in words
    assert "by user" not in words


def test_a_wait_for_an_answer_says_so():
    assert paused_words("Transcribe", "answer") == "Workflow 'Transcribe' paused for a person's answer"


def _db_with_run(held_by):
    from types import SimpleNamespace

    row = (held_by,)
    return SimpleNamespace(execute_fetchone=lambda *_a, **_k: row)


def test_pause_why_branches(monkeypatch):
    from fichero_server.execution import jobs, pause_all
    from fichero_server.workflows.activity import pause_why

    monkeypatch.setattr(jobs, "_ensure", lambda _db: None)
    monkeypatch.setattr(jobs, "is_paused", lambda: False)
    assert pause_why(None, "r", "awaiting_review", None) == ("answer", "")
    assert pause_why(None, "r", "user_requested", {"words": "key refused"}) == ("failure", "key refused")
    assert pause_why(_db_with_run(pause_all.HELD_BY_PAUSE_ALL), "r", "user_requested", None) == ("all", "")
    assert pause_why(_db_with_run(None), "r", "user_requested", None) == ("user", "")
    monkeypatch.setattr(jobs, "is_paused", lambda: True)
    assert pause_why(_db_with_run(None), "r", "user_requested", None) == ("all", "")
