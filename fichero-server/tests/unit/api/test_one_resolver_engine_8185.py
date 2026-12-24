"""`source.store.one-resolver` (#8185, #4919): the engine has one resolver that returns a page's segments (ids,
geometry, kinds, parents, order and chosen readings), and the engine's consumers read through it.

Acceptance, on a truth-eligible page (every line has a reading a person made, so the training set admits it): after
an edit and its undo, every segment record the segments route, the page export and the training set each return is
matched by id, and for each id the geometry and the chosen reading are the same in every one of them. The training
set may hold fewer records, never other values.

WHY: three readers that each worked out a page's segments their own way could each be right on their own and still
disagree with each other; a model trained on one answer while the person corrected another learns the wrong lines.
"""

from __future__ import annotations

import pytest

from fichero_server.actions.registry import ActionContext, registry
from fichero_server.models import ActionAudit, Segment
from fichero_server.page_export import page_from_library
from fichero_server.training.kraken_set import PERSON, export_training_set
from fichero_server.training.line_pairs import lines_with_ids
from tests.unit.training.test_kraken_training_set import BOOT, PAGE, _page, notebook  # noqa: F401  (the fixture)

pytestmark = pytest.mark.source_model

SIZE = (400, 300)


def _lines(db, doc) -> list[Segment]:
    return sorted((s for s in db.query(Segment, document_id=doc.id) if s.kind == "line" and not s.deleted_at),
                  key=lambda s: s.id)


def _lines_of_pass(db, pass_id: str) -> list[str]:
    return [s.id for s in db.query(Segment, pass_id=pass_id) if s.kind == "line" and not s.deleted_at]


def _truth_page(client, db, tmp_path, folder):
    """An imported page whose every line a person has corrected."""
    page = _page(db, tmp_path, "SM_NPQ_C09_001", folder, size=SIZE)
    for index, line in enumerate(_lines(db, page)):
        r = client.post(f"/api/segments/{line.id}/correct", json={"text": f"linea {index} corregida"})
        assert r.status_code == 200, r.text
    return page


def _route(client, doc_id: str) -> dict[str, tuple]:
    body = client.get(f"/api/segments/document/{doc_id}").json()
    working = next(p["id"] for p in body["passes"] if p.get("working"))
    return {s["id"]: (s["anchor"]["rect"], s["anchor"]["polygon"], s["text"])
            for s in body["segments"] if s["pass_id"] == working and s["kind"] == "line"}


def _export(db, doc_id: str) -> dict[str, tuple]:
    page, _choices = page_from_library(db, doc_id)
    # The counting reading is a segment's first (`page_from_library` sorts it there).
    return {s.ref: (s.rect, s.polygon, next((text for kind, text in s.readings if kind == "transcription"), None))
            for s in page.segments if s.kind == "line"}


def _training(db, tmp_path, folder) -> dict[str, tuple]:
    out = tmp_path / "set"
    made = export_training_set(db, scope_ids=[folder.id], teacher=PERSON, held_out_ids=[], out_dir=out)
    (entry,) = made.pages
    xml = (out / entry.xml).read_text(encoding="utf-8")
    import re

    width, height = (float(re.search(f'{name}="([0-9.]+)"', xml).group(1)) for name in ("imageWidth", "imageHeight"))
    return {line_id: ([[round(x / width, 3), round(y / height, 3)] for x, y in polygon], text)
            for line_id, polygon, text in lines_with_ids(xml)}


def _outline(rect, polygon) -> list[list[float]]:
    """The shape a PAGE file can state: the polygon, or a rect's four corners (PAGE has no rect)."""
    if polygon is None:
        x, y, w, h = rect
        polygon = [[x, y], [x + w, y], [x + w, y + h], [x, y + h]]
    return [[round(px, 3), round(py, 3)] for px, py in polygon]


def _assert_one_answer(client, db, tmp_path, folder, doc_id: str) -> None:
    from fichero_server.formats.harness import xml_id

    route, export, training = _route(client, doc_id), _export(db, doc_id), _training(db, tmp_path, folder)
    assert route and set(export) == set(route), "the export holds the route's line records, matched by id"
    in_file = {xml_id(segment_id): segment_id for segment_id in route}  # a PAGE id cannot start with a digit
    assert set(training) <= set(in_file), "the training set may hold fewer records, never others"
    for segment_id, (rect, polygon, text) in route.items():
        assert export[segment_id] == (rect, polygon, text), f"export disagrees with the route on {segment_id}"
        if xml_id(segment_id) in training:
            assert training[xml_id(segment_id)] == (_outline(rect, polygon), text), \
                f"training set disagrees with the route on {segment_id}"


class TestEveryConsumerReadsTheSameRecords:
    def test_route_export_and_training_set_agree_after_an_edit_and_its_undo(
            self, client, db, tmp_path, notebook, monkeypatch):  # noqa: F811
        monkeypatch.setattr("fichero_server.training.held_out.SHARE", 10**9)  # the page is not drawn held out
        page = _truth_page(client, db, tmp_path, notebook)
        _assert_one_answer(client, db, tmp_path, notebook, page.id)

        line = _lines(db, page)[0]
        moved = line.anchor.model_copy(update={"rect": [0.05, 0.05, 0.3, 0.04], "polygon": None})
        registry.invoke(db, "segment.update", {"segment_id": line.id, "expected_version": line.version,
                                               "anchor": moved.model_dump(mode="json")},
                        ActionContext(actor="owner", library_path=str(db.path.parent)))
        _assert_one_answer(client, db, tmp_path, notebook, page.id)

        audit = [a for a in db.all(ActionAudit) if a.action_name == "segment.update"][-1]
        assert client.post(f"/api/actions/audit/{audit.id}/undo").status_code == 200
        _assert_one_answer(client, db, tmp_path, notebook, page.id)

    def test_they_agree_after_the_working_pass_changes_its_undo_and_a_reopen(
            self, client, db, tmp_path, notebook, test_package, monkeypatch):  # noqa: F811
        from fichero_server.db.manager import db_manager
        from fichero_server.models.segments import SegmentPass

        monkeypatch.setattr("fichero_server.training.held_out.SHARE", 10**9)
        page = _truth_page(client, db, tmp_path, notebook)
        (corrected,) = db.query(SegmentPass, document_id=page.id)
        another = PAGE.with_name("escriptorium_syriac_onb-syr1-0001.page.xml")  # a second pass: another reader's file
        registry.invoke(db, "format.import", {"document_id": page.id, "path": str(another)}, BOOT)
        (other,) = [p for p in db.query(SegmentPass, document_id=page.id) if p.id != corrected.id]

        owner = ActionContext(actor="owner", library_path=str(db.path.parent))
        registry.invoke(db, "pass.choose_working", {"document_id": page.id, "pass_id": other.id}, owner)
        route, export = _route(client, page.id), _export(db, page.id)
        assert route and route == export, "the route and the export read the newly chosen working pass alike"
        assert set(route).isdisjoint(set(_lines_of_pass(db, corrected.id)))

        audit = [a for a in db.all(ActionAudit) if a.action_name == "pass.choose_working"][-1]
        assert client.post(f"/api/actions/audit/{audit.id}/undo").status_code == 200
        db_manager.close_database(test_package)
        reopened = db_manager.get_database(test_package)
        _assert_one_answer(client, reopened, tmp_path, notebook, page.id)
        assert set(_route(client, page.id)) == set(_lines_of_pass(reopened, corrected.id)), \
            "after the undo and the reopen the corrected pass is the working one again"


class TestAPageWhoseConversionFailed:
    def test_it_is_served_its_provisional_segments_and_the_reason(self, client, db, monkeypatch):
        from fichero_server.api.routes.document import segment_conversion
        from tests.unit.api.test_one_store_authoritative_record_8185 import _convert, _page as _result_page

        doc, artifact = _result_page(db)

        def fail(*_args, **_kwargs):
            raise RuntimeError("box origins could not be written")

        monkeypatch.setattr(segment_conversion, "record_box_origins", fail)
        _convert(db, monkeypatch)

        body = client.get(f"/api/segments/document/{doc.id}").json()
        (served,) = body["passes"]
        assert served["provisional"] is True and served["source_artifact_id"] == artifact.id
        assert served["conversion_problem"] == "box origins could not be written", "the page says why it is unconverted"
        assert [s["provisional"] for s in body["segments"]] == [True, True]

    def test_the_route_reads_the_conversion_runs_once_however_many_results_the_page_has(self, client, db, monkeypatch):
        from fichero_server.media.ocr_geometry import OCRGeometryBox, OCRGeometryResult
        from fichero_server.models import Artifact
        from fichero_server.models.conversion import ConversionRun
        from tests.unit.api.test_one_store_authoritative_record_8185 import _page as _result_page

        doc, _first = _result_page(db)
        db.save(Artifact(document_id=doc.id, artifact_type="transcription", provider="kraken", content="x",
                         ocr_geometry=OCRGeometryResult(provider="kraken", text="x", boxes=[
                             OCRGeometryBox(text="x", bbox=[0.1, 0.5, 0.2, 0.05], level="line")])))
        asked = []
        query = db.query

        def counting(model, *args, **kwargs):
            asked.append(model)
            return query(model, *args, **kwargs)

        monkeypatch.setattr(db, "query", counting)
        body = client.get(f"/api/segments/document/{doc.id}").json()
        assert [p["provisional"] for p in body["passes"]] == [True, True]
        assert asked.count(ConversionRun) == 1, "one read of the runs for the page, not one per result"


class TestAPageWhoseArtifactIsOlderThanItsSegments:
    def test_it_is_served_its_segment_records_and_every_consumer_agrees(
            self, client, db, tmp_path, notebook, monkeypatch):  # noqa: F811
        from PIL import Image

        from fichero_server.models import Artifact, DocType, Document, FileType, Status
        from tests.unit.api.test_one_store_authoritative_record_8185 import _convert

        monkeypatch.setattr("fichero_server.training.held_out.SHARE", 10**9)
        photo = tmp_path / "photos" / "folio.jpg"
        photo.parent.mkdir(exist_ok=True)
        Image.new("RGB", SIZE, (220, 220, 210)).save(photo)
        page = Document(name="folio.jpg", doc_type=DocType.file, file_type=FileType.image, path=str(photo),
                        parent_id=notebook.id, status=Status.completed)
        db.save(page)
        from fichero_server.media.ocr_geometry import OCRGeometryBox, OCRGeometryResult

        artifact = Artifact(document_id=page.id, artifact_type="transcription", provider="qwen", content="a\nb",
                            ocr_geometry=OCRGeometryResult(provider="qwen", text="Anno domini\nquinto die", boxes=[
                                OCRGeometryBox(text="Anno domini", bbox=[0.1, 0.1, 0.6, 0.05], level="line"),
                                OCRGeometryBox(text="quinto die", bbox=[0.1, 0.2, 0.5, 0.05], level="line")]))
        db.save(artifact)
        assert _convert(db, monkeypatch).pages_converted == 1
        for index, line in enumerate(_lines(db, page)):
            assert client.post(f"/api/segments/{line.id}/correct", json={"text": f"linea {index}"}).status_code == 200
        owner = ActionContext(actor="owner", library_path=str(db.path.parent))
        line, second = _lines(db, page)
        moved = line.anchor.model_copy(update={"rect": [0.05, 0.05, 0.3, 0.04], "polygon": None})
        registry.invoke(db, "segment.update", {"segment_id": line.id, "expected_version": line.version,
                                               "anchor": moved.model_dump(mode="json"),
                                               "baseline": [[0.05, 0.085], [0.35, 0.085]]}, owner)
        registry.invoke(db, "segment.update", {"segment_id": second.id, "expected_version": second.version,
                                               "baseline": [[0.1, 0.24], [0.6, 0.24]]}, owner)

        assert db.get(Artifact, artifact.id).ocr_geometry.boxes[0].bbox == [0.1, 0.1, 0.6, 0.05], "the artifact is older"
        route = _route(client, page.id)
        assert set(route) == {s.id for s in _lines(db, page)}, "the page is served its segment records"
        assert route[line.id][0] == [0.05, 0.05, 0.3, 0.04], "the edited shape, not the artifact's box"
        _assert_one_answer(client, db, tmp_path, notebook, page.id)


class TestOneOrderEverywhere:
    def test_the_route_lists_a_pass_in_the_exports_box_order_not_the_order_it_was_drawn(self, client, db):
        from fichero_server.models import DocType, Document, FileType, Status
        from fichero_server.models.anchors import SourceAnchor

        doc = Document(name="drawn.jpg", doc_type=DocType.file, file_type=FileType.image, path="/p/drawn.jpg",
                       status=Status.completed)
        db.save(doc)
        pass_id = registry.invoke(db, "segment.pass_create", {"document_id": doc.id, "name": "drawn"}, BOOT).result["id"]
        drawn = []
        for i, y in enumerate([0.7, 0.4, 0.1]):  # drawn from the foot of the page up
            anchor = SourceAnchor(document_id=doc.id, rect=[0.1, y, 0.6, 0.05]).model_dump(mode="json")
            drawn.append(registry.invoke(db, "segment.create", {"document_id": doc.id, "pass_id": pass_id,
                                                                "kind": "line", "anchor": anchor}, BOOT).result["segment_ids"][0])
            registry.invoke(db, "representation.create", {"document_id": doc.id, "segment_id": drawn[-1],
                                                          "kind": "transcription", "content": f"line {i}"}, BOOT)

        body = client.get(f"/api/segments/document/{doc.id}", params={"pass_id": pass_id}).json()
        listed = [s["id"] for s in body["segments"]]
        exported = [s.ref for s in page_from_library(db, doc.id, pass_id=pass_id)[0].segments]
        assert listed == exported == list(reversed(drawn)), "down the page, in the route and the export alike"
        assert [s["text"] for s in body["segments"]] == ["line 2", "line 1", "line 0"]
