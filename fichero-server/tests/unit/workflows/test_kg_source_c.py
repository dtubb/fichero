"""`kg.statement.source-is-the-line` (#8577): a statement is written with the anchor to the line it was read from."""

from __future__ import annotations

from fichero_server.models import DocType, Document, PageLineMap
from fichero_server.models.knowledge import EntityType, KnowledgeClaim
from fichero_server.workflows.tools._entity_writer import save_claim, upsert_entity
from fichero_server.actions.page_text_cache import _sha

TEXT = "Alfa Beta pagó diez pesos.\nGamma Delta firmó el recibo."
FIRST = "Alfa Beta pagó diez pesos."
SECOND = "Gamma Delta firmó el recibo."


def _page_with_reading_order(db):
    page = Document(id="pg-8577", name="page", doc_type=DocType.page, page_content=TEXT)
    db.save(page)
    second_at = TEXT.index(SECOND)
    db.save(PageLineMap(id=page.id, text_sha=_sha(TEXT), lines=[
        {"segment_id": "seg-one", "char_start": 0, "char_end": len(FIRST), "representation_id": "rep-one"},
        {"segment_id": "seg-two", "char_start": second_at, "char_end": len(TEXT), "representation_id": None},
    ]))
    return page


def test_span_without_anchor_is_anchored_through_the_line_map(db):
    page = _page_with_reading_order(db)
    who = upsert_entity(db, canonical_name="Gamma Delta", entity_type=EntityType.person)
    start = TEXT.index("firmó")
    claim_id = save_claim(
        db, text="Gamma Delta firmó el recibo", source_document_id=page.id, entity_ids=[who],
        source_excerpt=TEXT, source_char_start=start, source_char_end=len(TEXT),
        subject_canonical="Gamma Delta", predicate_verb="firmó", object_phrase="el recibo",
    )
    anchor = db.get(KnowledgeClaim, claim_id).source_anchor
    assert anchor is not None and anchor.segment_id == "seg-two"
    assert anchor.char_start == start - TEXT.index(SECOND)


def test_a_given_anchor_is_kept(db):
    from fichero_server.models.anchors import SourceAnchor

    page = _page_with_reading_order(db)
    given = SourceAnchor(document_id=page.id, segment_id="seg-given", char_start=0, char_end=3)
    claim_id = save_claim(
        db, text="Alfa Beta pagó diez pesos", source_document_id=page.id, source_excerpt=TEXT,
        source_char_start=0, source_char_end=len(FIRST), source_anchor=given,
        subject_canonical="Alfa Beta", predicate_verb="pagó", object_phrase="diez pesos",
    )
    assert db.get(KnowledgeClaim, claim_id).source_anchor.segment_id == "seg-given"


def test_a_page_whose_text_changed_gets_no_wrong_line(db):
    page = _page_with_reading_order(db)
    page.page_content = TEXT + " (corregido)"
    db.save(page)
    claim_id = save_claim(
        db, text="Alfa Beta pagó diez pesos", source_document_id=page.id, source_excerpt=TEXT,
        source_char_start=0, source_char_end=len(FIRST),
        subject_canonical="Alfa Beta", predicate_verb="pagó", object_phrase="diez pesos",
    )
    assert db.get(KnowledgeClaim, claim_id).source_anchor is None


def test_excerpt_is_never_the_statements_own_predicate():
    import inspect

    from fichero_server.workflows.tools import extractors

    source = inspect.getsource(extractors._write_kg_rows)
    assert "verbatim_source_text or predicate or" not in source
