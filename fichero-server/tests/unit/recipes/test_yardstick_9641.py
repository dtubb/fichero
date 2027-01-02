"""`agent-setup.yardstick.reading` / `.extraction` (#9641): the yardstick's pages are frozen with a hash and never
trained on; the extraction yardstick says what is left for a person to check; an agent cannot mark a page checked or
curate a yardstick statement."""
from __future__ import annotations

import pytest

from fichero_server.actions import action_classes
from fichero_server.actions.action_classes import ActionClass, action_class
from fichero_server.actions.registry import ActionContext, registry
from fichero_server.knowledge.page_checked import new_mark, put_mark
from fichero_server.models import DocType, Document, FileType, Status
from fichero_server.models.knowledge import ClaimCurationState, KnowledgeClaim
from fichero_server.models.readings import ChoiceNeedsAPerson
from fichero_server.recipes.samples import MIN_ITEMS, yardstick_status
from fichero_server.training import held_out
from fichero_server.training.student_examples import names_examples

A_MODEL = ActionContext(actor="runner", run_id="run-1", is_bootstrap=True)
A_PERSON = ActionContext(actor="historian", library_path=None, is_bootstrap=True)


def test_yardstick_pages_are_frozen_and_never_trained_on(db):
    kept, yard = (Document(name=f"p{i}.png", doc_type=DocType.file, file_type=FileType.image) for i in (1, 2))
    db.save(kept)
    db.save(yard)
    assert held_out.yardstick_ids(db) == []
    frozen = held_out.freeze_yardstick(db, [yard.id])
    assert held_out.yardstick_ids(db) == [yard.id] and len(frozen["sha256"]) == 64
    assert held_out.is_held_out(db, yard.id) and not held_out.is_held_out(db, kept.id)

    # the gate every set builder asks (`test_every_set_builder_refuses_held_out`) leaves the yardstick page out
    records = [{"page_id": i, "teacher": "t", "text": "Pedro", "mentions": []} for i in (kept.id, yard.id)]
    made, left = names_examples(records, is_held_out=lambda page_id: held_out.is_held_out(db, page_id))
    assert [e.page_id for e in made] == [kept.id] and left == {"held_out": 1}

    held_out.freeze_yardstick(db, [yard.id, kept.id])  # it may grow to meet a floor
    with pytest.raises(ValueError, match="cannot lose"):
        held_out.freeze_yardstick(db, [kept.id])
    path = held_out._path(db).with_name(held_out.YARDSTICK_FILE)
    path.write_text(path.read_text().replace(yard.id, "other"), encoding="utf-8")
    with pytest.raises(ValueError, match="does not match its hash"):
        held_out.yardstick_ids(db)


def _page_with_claims(db, name, claims, marked):
    doc = Document(name=name, doc_type=DocType.file, file_type=FileType.image, status=Status.completed,
                   page_content="Pedro Ruiz compró una casa.")
    db.save(doc)
    for i in range(claims):
        db.save(KnowledgeClaim(text="t", source_document_id=doc.id, predicate_verb=f"v{i}", subject_entity_id="e1",
                               object_entity_id="e2", curation_state=ClaimCurationState.curated))
    if marked:
        put_mark(db, doc, "statements", new_mark(db, doc, "historian"))
    return doc


def test_extraction_yardstick_says_what_is_left_to_check(db):
    done = _page_with_claims(db, "done.png", MIN_ITEMS, marked=True)
    open_ = _page_with_claims(db, "open.png", 3, marked=False)
    held_out.freeze_yardstick(db, [done.id, open_.id])

    status = yardstick_status(db)
    by_name = {p["name"]: p for p in status["pages"]}
    assert by_name["open.png"]["measures"] == "precision only" and by_name["open.png"]["key"] == "from a machine draft"
    assert by_name["open.png"]["statements"] == 3 and by_name["done.png"]["checked"]["statements"]
    assert "open.png: check the statements" in status["left_to_check"]
    assert "open.png: check the names" in status["left_to_check"]
    # 50 checked statements but on one page: under the 2-page floor, so not measured, and the sentence says how many
    assert status["statements"]["measured"] is False
    assert "Ask the person to check 1 more page" in status["statements"]["sentence"]
    assert status["names"]["items"] == 0 and status["names"]["measured"] is False


def test_an_agent_cannot_mark_a_page_checked_or_curate_the_yardstick(db):
    doc = _page_with_claims(db, "p.png", 1, marked=False)
    held_out.freeze_yardstick(db, [doc.id])
    for name in ("page.mark_checked", "page.unmark_checked", "page.restore_checked", "claim.batch_curation",
                 "claim.transition", "entity.batch_curation"):
        assert name in action_classes.PROTECTED
        assert action_class(next(r for r in registry.all() if r.name == name)) is ActionClass.PROTECTED
    claim = db.query(KnowledgeClaim, source_document_id=doc.id)[0]
    with pytest.raises(ChoiceNeedsAPerson):
        registry.invoke(db, "page.mark_checked", {"document_id": doc.id, "work": "statements"}, A_MODEL)
    with pytest.raises(ChoiceNeedsAPerson):
        registry.invoke(db, "claim.transition", {"claim_id": claim.id, "to_state": "rejected"}, A_MODEL)
    with pytest.raises(ChoiceNeedsAPerson):
        registry.invoke(db, "claim.batch_curation", {"claim_ids": [claim.id], "curation_state": "rejected"}, A_MODEL)
    assert db.get(KnowledgeClaim, claim.id).curation_state is ClaimCurationState.curated
    assert yardstick_status(db)["pages"][0]["checked"] == {"names": False, "statements": False}

    registry.invoke(db, "page.mark_checked", {"document_id": doc.id, "work": "statements"}, A_PERSON)
    assert yardstick_status(db)["pages"][0]["checked"]["statements"]
