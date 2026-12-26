"""A redo of find-statements replaces the step's earlier statements on the page, those written before runs were
recorded included (#8485, `source.recipe.redo-replaces-the-steps-earlier-output`).

The rows made before #8482 carry no run, so a run could not tell them from a person's; they were kept forever and
every redo added near-copies beside them. The origin a step-made row does carry (`created_by="extractor"`, a workflow
provenance, no curation by a person) now names them. Invented names only.
"""

from __future__ import annotations

from fichero_server.models import DocType, Document, FileType
from fichero_server.models.knowledge import ClaimCurationState, KnowledgeClaim, ProvenanceKind
from fichero_server.workflows.tools import extractors
from tests.unit.spacy_caches import _no_spacy_pipeline_carried_between_tests  # noqa: F401

PAGE = "redo-page-1"
NEW = [("Orla Vennick", "wrote", "a ledger"), ("Tamsin Quarle", "sold", "a mill")]


def _page(db, tmp_path):
    db.save(Document(id=PAGE, name="page-1.txt", path=str(tmp_path / "page-1.txt"), doc_type=DocType.file,
                     file_type=FileType.text, page_content="Orla Vennick wrote a ledger. Tamsin Quarle sold a mill."))


def _old_row(db, subject, **fields):
    """A statement as an earlier engine wrote it: made by the step, no run in its metadata."""
    claim = KnowledgeClaim(text=f"{subject} did a thing", source_document_id=PAGE, source_page_label="1",
                           svo_subject=subject, subject_canonical=subject, predicate_verb="did", svo_verb="did",
                           created_by="extractor", provenance_kind=ProvenanceKind.workflow, **fields)
    db.save(claim)
    return claim.id


def _redo(db, run_id):
    section = next(s for s in extractors._SECTIONS if s.get("schema_key") == "people")
    items = [{"name": n, "verb": v, "object": o} for n, v, o in NEW]
    return extractors._write_kg_rows(db, section, items, PAGE, page_label="1", run_id=run_id, recipe_id="recipe-1")[1]


def _live(client):
    return {c["id"] for c in client.get("/api/claims", params={"source_document_id": PAGE}).json()["items"]}


def test_a_redo_leaves_the_new_rows_and_the_person_made_ones_only(client, db, tmp_path):
    _page(db, tmp_path)
    year = _old_row(db, "1779")
    named = _old_row(db, "Ibo Rastrel")
    made = KnowledgeClaim(text="Kept by hand", source_document_id=PAGE, source_page_label="1")  # no step made it
    db.save(made)
    person = made.id
    confirmed = _old_row(db, "Pell Orrin", curation_state=ClaimCurationState.curated)

    new = _redo(db, "run-1")

    assert _live(client) == {*new, person, confirmed}
    assert db.get(KnowledgeClaim, year) is not None and db.get(KnowledgeClaim, named) is not None  # kept as history
    assert db.get(KnowledgeClaim, year).metadata["superseded_by_run"] == "run-1"


def test_a_second_redo_leaves_the_count_unchanged(client, db, tmp_path):
    _page(db, tmp_path)
    _old_row(db, "1779")

    first = _redo(db, "run-1")
    live_after_first = _live(client)
    second = _redo(db, "run-2")

    assert set(second) == set(first) and _live(client) == live_after_first
