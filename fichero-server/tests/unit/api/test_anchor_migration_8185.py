"""`source.builds-on-the-anchor` (#8185): the other ways of saying "where" are retired onto `SourceAnchor`.

The box half (manager ruling 2026-12-24): a reader's box, addressed by `OCRGeometryBox`'s own place in its artifact's
block, is retired by conversion. Afterwards each box is a segment whose `SourceAnchor` holds the box's rectangle, its
words are a reading on that segment, and no live record is addressed by a box. The kept block stays as history and as
the source of the pass's text.

WHY: a box address is a position in a blob (a `legacy:` id); a record pointing at one points at something that does
not last.

Through the real paths: the whole-project conversion an open starts (`convert_project`) and the segments route.
"""

from __future__ import annotations

import pytest

from fichero_server.models import Artifact, ContentRepresentation, Segment
from tests.unit.api.test_one_store_authoritative_record_8185 import _convert, _page

pytestmark = pytest.mark.source_model


def _live(client, db, doc_id: str) -> dict:
    """What the page answers: the served segments, and every reading on it with the record it names."""
    body = client.get(f"/api/segments/document/{doc_id}").json()
    readings = sorted((r.segment_id, r.content) for r in db.query(ContentRepresentation, document_id=doc_id)
                      if r.retracted_at is None)
    return {"segments": [(s["id"], s["provisional"], s["anchor"]["rect"], s["text"]) for s in body["segments"]],
            "readings": readings}


class TestABoxIsRetiredByConversion:
    def test_after_conversion_no_live_record_is_addressed_by_a_box_and_a_second_run_and_a_reopen_change_nothing(
            self, client, db, test_package, monkeypatch):
        from fichero_server.db.manager import db_manager

        doc, artifact = _page(db)
        boxes = [(b.bbox, b.text) for b in artifact.ocr_geometry.boxes]
        served = _live(client, db, doc.id)["segments"]
        assert served and all(s[1] and s[0].startswith("legacy:") for s in served), "before: the page is its boxes"

        assert _convert(db, monkeypatch).pages_converted == 1
        after = _live(client, db, doc.id)
        rows = {r.id: r for r in db.query(Segment, document_id=doc.id) if r.deleted_at is None}
        assert [s[1] for s in after["segments"]] == [False, False], "no box is served"
        assert not any(s[0].startswith("legacy:") for s in after["segments"])
        assert [(rows[s[0]].anchor.rect, s[3]) for s in after["segments"]] == boxes, \
            "each box is a segment whose anchor holds its rectangle, and its words"
        assert all(segment_id in rows for segment_id, _ in after["readings"]), "every reading names a live segment"
        assert sorted(text for _, text in after["readings"]) == sorted(text for _, text in boxes)
        assert db.get(Artifact, artifact.id).ocr_geometry.boxes, "the kept block stays, as history"

        assert _convert(db, monkeypatch) is None, "a second run finds nothing to convert"
        assert _live(client, db, doc.id) == after, "a second run changes nothing"
        db_manager.close_database(test_package)
        reopened = db_manager.get_database(test_package)
        assert _live(client, reopened, doc.id) == after, "a reopened library answers the same"


# ---- The agent-note half (manager ruling 2026-12-24): `AgentNoteSourceAnchor` onto `SourceAnchor` --------------------

def _case_file_with_a_page(db):
    """A case file (a folder) holding a file whose one page has two read lines."""
    from fichero_server.actions.registry import ActionContext, registry
    from fichero_server.models import DocType, Document
    from fichero_server.models.anchors import SourceAnchor

    boot = ActionContext(actor="historian", library_path=None, is_bootstrap=True)
    folder = Document(name="Expediente 42", doc_type=DocType.folder)
    db.save(folder)
    doc = Document(name="Doc", doc_type=DocType.file, parent_id=folder.id)
    db.save(doc)
    page = Document(name="Page 1", doc_type=DocType.page, parent_id=doc.id)
    db.save(page)
    pass_id = registry.invoke(db, "segment.pass_create", {"document_id": page.id, "name": "read"}, boot).result["id"]
    lines = []
    for y, text in [(0.1, "vendo un negro"), (0.2, "en la ciudad de Quito")]:
        anchor = SourceAnchor(document_id=page.id, rect=[0.1, y, 0.6, 0.05]).model_dump(mode="json")
        lines.append(registry.invoke(db, "segment.create", {"document_id": page.id, "pass_id": pass_id, "kind": "line",
                                                            "anchor": anchor}, boot).result["segment_ids"][0])
        registry.invoke(db, "representation.create", {"document_id": page.id, "segment_id": lines[-1],
                                                      "kind": "transcription", "content": text}, boot)
    return folder, doc, page, lines


def _page_text(db, page_id: str) -> str:
    """The page's stored text: what an agent reads and measures a note's span on."""
    from fichero_server.models import Document

    return db.get(Document, page_id).page_content


def _note(anchor: dict) -> dict:
    return {"body": "a working note", "source_anchor": anchor, "actor": {"actor_id": "codex"}}


def _reading_of(db, segment_id: str):
    from fichero_server.api.routes.document.segment_readings import counting_readings

    return counting_readings(db, [db.get(Segment, segment_id)])[segment_id]


class TestAnAgentNoteIsAnchoredOnTheSource:
    def test_an_old_shaped_note_whose_span_lies_in_one_line_names_that_line_and_its_reading(self, client, db):
        _folder, doc, page, lines = _case_file_with_a_page(db)
        text = _page_text(db, page.id)
        start = text.index("Quito")
        created = client.post("/api/agent-memory", json=_note({
            "document_id": doc.id, "page_id": page.id, "expediente": "exp-42", "page_label": "Page 7",
            "char_start": start, "char_end": start + len("Quito")}))
        assert created.status_code == 200, created.text
        anchor = created.json()["source_anchor"]
        reading = _reading_of(db, lines[1])
        assert (anchor["document_id"], anchor["page_id"]) == (doc.id, page.id)
        assert (anchor["segment_id"], anchor["representation_id"]) == (lines[1], reading.id)
        assert reading.content[anchor["char_start"]:anchor["char_end"]] == "Quito", "the same span, on the reading"
        assert (anchor["expediente"], anchor["page_label"]) == ("exp-42", "Page 7"), "the case file and label kept"

    def test_a_span_across_two_lines_stays_on_the_page_with_its_span_and_no_segment(self, client, db):
        _folder, doc, page, _lines = _case_file_with_a_page(db)
        text = _page_text(db, page.id)
        span = (text.index("negro"), text.index("ciudad") + len("ciudad"))
        anchor = client.post("/api/agent-memory", json=_note({
            "document_id": doc.id, "page_id": page.id, "char_start": span[0], "char_end": span[1]})).json()["source_anchor"]
        assert (anchor["segment_id"], anchor["representation_id"]) == (None, None)
        assert (anchor["page_id"], anchor["char_start"], anchor["char_end"]) == (page.id, *span)

    def test_a_note_on_a_document_or_on_a_case_file_is_a_page_less_anchor_on_it(self, client, db):
        folder, doc, _page, _lines = _case_file_with_a_page(db)
        on_doc = client.post("/api/agent-memory", json=_note({"document_id": doc.id})).json()["source_anchor"]
        assert (on_doc["document_id"], on_doc["page_id"]) == (doc.id, None)
        on_case = client.post("/api/agent-memory", json=_note({"expediente": folder.id})).json()["source_anchor"]
        assert (on_case["document_id"], on_case["page_id"], on_case["expediente"]) == (folder.id, None, folder.id)
        by_name = client.post("/api/agent-memory", json=_note({"expediente": "Expediente 42"})).json()["source_anchor"]
        assert by_name["document_id"] == folder.id
        listed = client.get("/api/agent-memory", params={"expediente": "Expediente 42"}).json()
        assert listed["count"] == 1, "the case file still filters the notes"
        nowhere = client.post("/api/agent-memory", json=_note({"expediente": "Expediente 99"}))
        assert nowhere.status_code == 422 and "Expediente 99" in nowhere.json()["detail"]

    def test_a_stored_old_shaped_note_is_migrated_once_and_a_reopen_answers_the_same(
            self, client, db, test_package):
        from fichero_server.db.manager import db_manager
        from fichero_server.maintenance.agent_note_anchors import migrate_agent_note_anchors
        from fichero_server.models import AgentNote, AgentNoteActor, AgentNoteSourceAnchor
        from fichero_server.models.anchors import SourceAnchor

        _folder, doc, page, lines = _case_file_with_a_page(db)
        start = _page_text(db, page.id).index("negro")
        old = AgentNote(body="kept from before", actor=AgentNoteActor(actor_id="codex"),
                        source_anchor=AgentNoteSourceAnchor(page_id=page.id, char_start=start, char_end=start + 5))
        db.save(old)
        db.execute("DELETE FROM librarysettings WHERE id = 'agent_note_anchors_migrated'")  # a library from before

        assert migrate_agent_note_anchors(db) == 1
        anchor = db.get(AgentNote, old.id).source_anchor
        assert isinstance(anchor, SourceAnchor) and (anchor.document_id, anchor.segment_id) == (page.id, lines[0])
        assert _reading_of(db, lines[0]).content[anchor.char_start:anchor.char_end] == "negro"
        assert migrate_agent_note_anchors(db) == 0, "a second run changes nothing"
        db_manager.close_database(test_package)
        reopened = db_manager.get_database(test_package)
        assert reopened.get(AgentNote, old.id).source_anchor == anchor, "a reopened library answers the same"
        got = client.get(f"/api/agent-memory/{old.id}").json()["source_anchor"]
        assert (got["segment_id"], got["char_start"]) == (lines[0], anchor.char_start)

    def test_opening_a_library_from_before_moves_its_notes_onto_the_source(self, db, test_package):
        from fichero_server.db.manager import db_manager
        from fichero_server.models import AgentNote, AgentNoteActor, AgentNoteSourceAnchor
        from fichero_server.models.anchors import SourceAnchor

        folder, _doc, _page, _lines = _case_file_with_a_page(db)
        old = AgentNote(body="on the case file", actor=AgentNoteActor(actor_id="codex"),
                        source_anchor=AgentNoteSourceAnchor(expediente="Expediente 42", page_label="f. 3"))
        db.save(old)
        db.execute("DELETE FROM librarysettings WHERE id = 'agent_note_anchors_migrated'")  # a library from before

        db_manager.close_database(test_package)
        anchor = db_manager.get_database(test_package).get(AgentNote, old.id).source_anchor
        assert isinstance(anchor, SourceAnchor)
        assert (anchor.document_id, anchor.page_id, anchor.expediente, anchor.page_label) == (
            folder.id, None, "Expediente 42", "f. 3"), "a page-less anchor on the case file's folder, both kept"
