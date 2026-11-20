"""#6752: a page that comes back near Kraken's ~200-line cap says so (kraken-scripts-eval finding 4). Fakes, no Kraken."""
from __future__ import annotations

from fichero_server.execution import jobs
from fichero_server.llm import kraken_runtime as kr


def test_the_cap_warning_names_the_count_and_the_fix(monkeypatch):
    said: list[str] = []
    monkeypatch.setattr(jobs, "note_call_log", said.append)
    kr._say_line_cap(202)
    assert len(said) == 1 and "202 lines" in said[0] and "200" in said[0] and "regions" in said[0]


def test_the_threshold_sits_under_the_lowest_capped_count_measured():
    assert kr.LINE_CAP_NEAR <= 181
