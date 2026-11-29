# ruff: noqa: F811
"""`activity.failure.partial-results-kept` (#6354, docs/contributor_manual/specs/compute/runner-reliability.md): what a run
finished before it paused is kept and said. A 402 on page 4 of 10 leaves the run paused; the three pages it read are still
read, the run's account counts them, and the failure's words say how many."""
from __future__ import annotations

import os

from fichero_server.llm import failure as failure_mod
from fichero_server.models import Document
from tests.unit.jobs.test_runs_are_jobs import (  # noqa: F401 -- fixtures are used by name
    _status, no_embedding_model, workflow,
)
from tests.unit.llm.test_pause_or_fail_is_the_tables_6675 import (  # noqa: F401 -- fixtures are used by name
    BAD_PAGE, PAGES, _Answer, _failure_of, _one_page_at_a_time, _run, pages10,
)

DONE = BAD_PAGE - 1


def test_a_402_on_page_4_of_10_keeps_the_three_pages_read_and_the_words_say_so(client, db, workflow, pages10, monkeypatch,
                                                                              tmp_path):
    # the routes answer only for a project in a folder the engine may open; the test's own folder is named as one
    monkeypatch.setenv("FICHERO_LIBRARY_ALLOWED_ROOTS", os.pathsep.join(
        [os.environ.get("FICHERO_LIBRARY_ALLOWED_ROOTS", ""), str(tmp_path)]).strip(os.pathsep))
    run, _model = _run(client, workflow, pages10, monkeypatch, lambda: _Answer(402, "402: Insufficient credits."))
    assert _status(client, run) == "paused"

    failure = _failure_of(client, run)
    assert failure["kind"] == "no-credit" and failure["pages_done"] == DONE and failure["pages_total"] == PAGES
    assert f"The {DONE} pages it finished are kept." in failure["words"]

    status = client.get(f"/api/workflow-execution/threads/{run}/status").json()
    assert status["account"]["pages_done"] == DONE, "the run's account counts the pages it finished"
    read = [d for d in (db.get(Document, p.id) for p in pages10) if (d.page_content or "").strip()]
    assert len(read) == DONE, "the pages read before the pause are still read"


def test_the_words_count_one_page_as_one_and_say_nothing_of_none():
    paused = failure_mod.credit_pause_failure({"provider": "openrouter", "cause": "out-of-credit"}).model_dump(mode="json")
    assert failure_mod.with_pages_kept(paused, 0, 10) == paused
    one = failure_mod.with_pages_kept(paused, 1, 10)
    assert one["words"].endswith("The 1 page it finished is kept.") and one["pages_done"] == 1 and one["pages_total"] == 10
    many = failure_mod.with_pages_kept(paused, 212, 500)
    assert many["words"].endswith("The 212 pages it finished are kept.")
