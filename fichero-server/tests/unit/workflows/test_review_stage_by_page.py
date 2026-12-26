"""`etp.extract.a-review-model-judges-each-statement-by-page` (#7824): one review call per page, keep / fix / reject."""

from __future__ import annotations

import asyncio

from tests.integration._seedlib import seed

from fichero_server.db import db_manager
from fichero_server.llm import LLMConfig
from fichero_server.models import DocType, Document, FileType
from fichero_server.models.knowledge import EntityType, KnowledgeClaim, KnowledgeEntity
from fichero_server.workflows.runtime import build_initial_state
from fichero_server.workflows.tools import extract_svo_only as svo
from fichero_server.workflows.tools import statement_review as review

PAGE = "Matheo Roman pagó diez pesos a Lucio Perez. Matheo Roman firmó la escritura en la villa."
PAID = {"subject": "Matheo Roman", "verb": "pagó", "object": "diez pesos", "relation": "paid", "source_text": PAGE}
SIGNED = {"subject": "Matheo Roman", "verb": "firmó", "object": "la escritura", "relation": "signed", "source_text": PAGE}


def _run(tmp_path, monkeypatch, verdicts, *, library="review.fichero", reuse=None):
    """Run the claims step with a stub proposer and a stub reviewer; returns (claims, summary, review calls)."""
    monkeypatch.setenv("FICHERO_SKIP_DEFAULT_WORKFLOWS", "1")
    path = tmp_path / library
    if reuse is None:
        seed(path)
    db = db_manager.get_database(path)
    if reuse is None:
        db.save(Document(id="pg-7824", name="p.txt", doc_type=DocType.file, file_type=FileType.text, page_content=PAGE))
        db.save(KnowledgeEntity(id="e-7824", canonical_name="Matheo Roman", entity_type=EntityType.person,
                                source_document_ids=["pg-7824"]))
    calls: list[list[dict]] = []

    async def stub_proposer(page_text, llm_config, instructions, extraction_sem):
        return [dict(PAID), dict(SIGNED)]

    async def stub_reviewer(page_text, statements, llm_config, instructions, extraction_sem):
        calls.append(statements)
        return verdicts(statements)

    monkeypatch.setattr(svo, "_extract_page_claims", stub_proposer)
    monkeypatch.setattr(review, "_ask_reviewer", stub_reviewer)
    state = build_initial_state({"selected_doc_ids": ["pg-7824"]}, library_path=str(path))
    result = asyncio.run(svo.extract_svo_only(
        {"documents": [{"id": "pg-7824"}], "entity_types": "people", "review": True}, state,
        LLMConfig(provider="mock", model="mock")))
    return db.query(KnowledgeClaim, source_document_id="pg-7824"), result["summary"], calls


def _keep_all(statements):
    return [{"index": s["index"], "verdict": "keep", "reason_code": "supported", "reason": "the page says so"}
            for s in statements]


def test_one_call_reads_every_statement_of_the_page_and_keeps_are_stored_with_their_reason(tmp_path, monkeypatch):
    claims, _, calls = _run(tmp_path, monkeypatch, _keep_all)
    assert len(calls) == 1 and len(calls[0]) == 2
    assert len(claims) == 2
    for claim in claims:
        assert claim.metadata["review_verdict"] == "keep"
        assert claim.metadata["review_reason_code"] == "supported"
        assert claim.metadata["review_reason"] == "the page says so"


def test_a_rejected_statement_is_not_written_and_the_drop_says_why(tmp_path, monkeypatch):
    def verdicts(statements):
        return [{"index": statements[0]["index"], "verdict": "reject", "reason_code": "not_supported",
                 "reason": "nobody pays on this page"},
                {"index": statements[1]["index"], "verdict": "keep", "reason_code": "supported", "reason": "ok"}]

    claims, summary, _ = _run(tmp_path, monkeypatch, verdicts)
    assert len(claims) == 1
    dropped = [d for d in summary["dropped_subjects"] if "review" in d["reason"]]
    assert len(dropped) == 1 and "nobody pays on this page" in dropped[0]["reason"]


def test_a_fix_on_the_page_replaces_the_statement(tmp_path, monkeypatch):
    def verdicts(statements):
        return [{"index": statements[0]["index"], "verdict": "fix", "reason_code": "relation_wrong", "reason": "r",
                 "fix": {"verb": "pagó", "object": "diez pesos a Lucio Perez", "relation": "paid",
                         "source_text": "Matheo Roman pagó diez pesos a Lucio Perez"}},
                {"index": statements[1]["index"], "verdict": "keep", "reason_code": "supported", "reason": "ok"}]

    claims, _, _ = _run(tmp_path, monkeypatch, verdicts)
    assert "diez pesos a Lucio Perez" in {c.object_phrase for c in claims}
    assert {c.metadata["review_verdict"] for c in claims} == {"fix", "keep"}


def test_a_fix_that_is_not_on_the_page_is_refused_and_the_original_stands_unreviewed(tmp_path, monkeypatch):
    def verdicts(statements):
        return [{"index": statements[0]["index"], "verdict": "fix", "reason_code": "relation_wrong", "reason": "r",
                 "fix": {"verb": "pagó", "object": "cien ducados a Pedro", "relation": "paid", "source_text": "x"}},
                {"index": statements[1]["index"], "verdict": "keep", "reason_code": "supported", "reason": "ok"}]

    claims, _, _ = _run(tmp_path, monkeypatch, verdicts)
    by_object = {c.object_phrase: c for c in claims}
    assert "cien ducados a Pedro" not in by_object
    assert by_object["diez pesos"].metadata["review_verdict"] == "unreviewed"


def test_the_same_page_statements_and_versions_are_never_asked_twice(tmp_path, monkeypatch):
    _, _, first = _run(tmp_path, monkeypatch, _keep_all)
    _, _, second = _run(tmp_path, monkeypatch, _keep_all, reuse=True)
    assert len(first) == 1 and second == []


def test_without_the_review_input_no_second_model_is_asked(tmp_path, monkeypatch):
    monkeypatch.setattr(review, "REVIEW_VERSION", review.REVIEW_VERSION)  # the module exists and is importable
    assert review.review_requested({}) is False and review.review_requested({"review": True}) is True


def _fix_then_reject(statements):
    return [{"index": statements[0]["index"], "verdict": "fix", "reason_code": "relation_wrong", "reason": "r",
             "fix": {"verb": "pagó", "object": "diez pesos a Lucio Perez", "relation": "paid",
                     "source_text": "Matheo Roman pagó diez pesos a Lucio Perez"}},
            {"index": statements[1]["index"], "verdict": "reject", "reason_code": "not_supported",
             "reason": "no deed is signed here"}]


def test_a_stored_fix_and_a_stored_reject_are_applied_again_on_a_re_run_without_asking(tmp_path, monkeypatch):
    first, _, asked_first = _run(tmp_path, monkeypatch, _fix_then_reject)
    assert len(asked_first) == 1
    assert {c.object_phrase for c in first} == {"diez pesos a Lucio Perez"}
    second, summary, asked_second = _run(tmp_path, monkeypatch, _fix_then_reject, reuse=True)
    assert asked_second == []                      # the same page text, statements and versions are not asked again
    assert {c.object_phrase for c in second} == {"diez pesos a Lucio Perez"}
    assert {c.metadata["review_verdict"] for c in second} == {"fix"}
    rejected = [d for d in summary["dropped_subjects"] if "review" in d["reason"]]
    assert len(rejected) == 1 and "no deed is signed here" in rejected[0]["reason"]
