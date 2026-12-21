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
