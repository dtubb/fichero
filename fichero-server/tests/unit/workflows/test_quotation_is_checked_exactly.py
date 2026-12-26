"""A statement's quotation is checked exactly against the page (`etp.statement.quotation-is-checked-exactly`,
`etp.statement.ambiguous-and-unplaced-are-outcomes`, #7939).

Found once, the claim takes those offsets and its anchor is `exact`. Found more than once, the anchor is
`ambiguous`: no offsets are written and every candidate is kept. Not found, it is `unplaced`: the model's words
are kept and no offsets are written. A quotation that differs from the page by one accent is never `exact`.
Driven through the real writer (`_write_kg_rows`) against a real database.
"""

from __future__ import annotations

from fichero_server.workflows.tools.extractors import _write_kg_rows


PAGE = "Juan Pérez sold the mill to Ana Ruiz. Ana Ruiz paid ten ducats."


def _saved_claim(tmp_path, source_text):
    from fichero_server.db import Database
    from fichero_server.models import DocType, Document
    from fichero_server.models.knowledge import EntityType, KnowledgeClaim

    db = Database(tmp_path / "exact.fichero")
    db.save(Document(id="doc-1", name="page.pdf", doc_type=DocType.file))
    items = [{"name": "Ana Ruiz", "subject": "Ana Ruiz", "verb": "bought", "object": "the mill",
              "source_text": source_text}]
    _write_kg_rows(db, {"name": "people", "entity_type": EntityType.person}, items, "doc-1",
                   page_label="1", source_excerpt=PAGE, provider="fixture", model="fixture-v1",
                   grounding_text=PAGE)
    claims = list(db.query(KnowledgeClaim))
    assert len(claims) == 1
    return claims[0], claims[0].metadata or {}


def test_a_quotation_found_once_is_an_exact_anchor_at_its_offsets(tmp_path):
    claim, meta = _saved_claim(tmp_path, "sold the mill")
    assert meta["anchor_state"] == "exact"
    assert PAGE[claim.source_char_start:claim.source_char_end] == "sold the mill"


def test_a_name_that_occurs_twice_gives_an_ambiguous_anchor_with_two_candidates(tmp_path):
    claim, meta = _saved_claim(tmp_path, "Ana Ruiz")
    assert meta["anchor_state"] == "ambiguous"
    assert claim.source_char_start is None and claim.source_char_end is None
    candidates = meta["anchor_candidates"]
    assert len(candidates) == 2
    assert [PAGE[start:end] for start, end in candidates] == ["Ana Ruiz", "Ana Ruiz"]
    assert candidates[0][0] < candidates[1][0]


def test_a_quotation_not_on_the_page_is_unplaced_and_kept(tmp_path):
    claim, meta = _saved_claim(tmp_path, "the sluice wedged shut overnight")
    assert meta["anchor_state"] == "unplaced"
    assert claim.source_char_start is None
    assert meta["model_paraphrase"] == "the sluice wedged shut overnight"


def test_a_quotation_that_differs_by_one_accent_is_not_an_exact_anchor(tmp_path):
    _claim, meta = _saved_claim(tmp_path, "Juan Perez sold the mill")
    assert meta.get("anchor_state") != "exact"
