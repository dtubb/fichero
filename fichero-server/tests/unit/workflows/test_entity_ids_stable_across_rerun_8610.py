"""#8610: re-running the names step on the same pages keeps every entity it made (same id) and a person's edits.

Links, bookmarks and claims point at an entity id; a re-run that minted new ids left the Entities list opening 404s.
Invented names only."""

from __future__ import annotations

import fichero_server.api.routes.kg.nlp_draft_purge  # noqa: F401  (registers the purge action)
import fichero_server.api.routes.entity.entities  # noqa: F401
import fichero_server.api.routes.claim.links  # noqa: F401
import fichero_server.api.routes.kg.entity_curation  # noqa: F401
from fichero_server.importers import derivatives, nlp_draft
from fichero_server.knowledge.spacy_ner import EntitySpan
from fichero_server.models import DocType, Document, FileType
from fichero_server.models.knowledge import KnowledgeEntity
from fichero_server.workflows.tools import extractors
from tests.unit.spacy_caches import _no_spacy_pipeline_carried_between_tests  # noqa: F401

PAGE = "stable-ids-page"
ITEMS = [{"name": "Orla Vennick", "verb": "wrote", "object": "a ledger"},
         {"name": "Tamsin Quarle", "verb": "sold", "object": "a mill"}]


def _run(db, run_id):
    section = next(s for s in extractors._SECTIONS if s.get("schema_key") == "people")
    return extractors._write_kg_rows(db, section, ITEMS, PAGE, page_label="1", run_id=run_id, recipe_id="r")


def _page(db, tmp_path):
    db.save(Document(id=PAGE, name="p.txt", path=str(tmp_path / "p.txt"), doc_type=DocType.file,
                     file_type=FileType.text, page_content="Orla Vennick wrote a ledger. Tamsin Quarle sold a mill."))


def _ids(db):
    return {e.canonical_name: e.id for e in db.query(KnowledgeEntity)}


def test_running_names_twice_keeps_every_entity_id(db, tmp_path):
    _page(db, tmp_path)
    _run(db, "run-a")
    first = _ids(db)
    _run(db, "run-b")
    assert first and _ids(db) == first


def test_an_entity_a_person_edited_keeps_the_edit_after_a_rerun(db, tmp_path):
    _page(db, tmp_path)
    _run(db, "run-a")
    entity = next(e for e in db.query(KnowledgeEntity) if e.canonical_name == "Orla Vennick")
    entity.aliases = [*(entity.aliases or []), "Vennick, O."]
    entity.description = "Ledger keeper, checked by hand."
    db.save(entity)
    _run(db, "run-b")
    kept = db.get(KnowledgeEntity, entity.id)
    assert "Vennick, O." in kept.aliases and kept.description == "Ledger keeper, checked by hand."
    assert [e.id for e in db.query(KnowledgeEntity) if e.canonical_name == "Orla Vennick"] == [entity.id]


def test_a_reread_of_a_page_keeps_the_id_of_a_name_still_on_it(db, test_package, monkeypatch):
    """The names read again after a correction takes back untouched rows; a name the corrected text still holds is
    the same entity, not a new one."""
    real = nlp_draft.run_nlp_draft

    def first_word(text, language=None):
        word = text.split()[0]
        return [EntitySpan(text=word, fichero_type="location", start=0, end=len(word), label="GPE")]

    monkeypatch.setattr(nlp_draft, "run_nlp_draft", lambda db_, doc: real(
        db_, doc, ner_fn=first_word, svo_fn=lambda t, language=None: [], filter_fn=lambda p, t: (p, [])))
    doc = Document(name="q.md", doc_type=DocType.file, file_type=FileType.text, page_content="Quito 1810, venta.",
                   language="es")
    db.save(doc)
    derivatives._nlp_stage(doc.id, test_package)
    before = _ids(db)
    doc = db.get(Document, doc.id)
    doc.page_content = "Quito 1811, venta."
    db.save(doc)
    derivatives._nlp_stage(doc.id, test_package, after_correction=True)
    assert before and _ids(db) == before
