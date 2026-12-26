"""A W3C Web Annotation page is read into the one page model (#4946; `source.format.w3c-in`).

WHY: the engine wrote its lines as Web Annotations (`GET /api/iiif/iiif/lines/{id}`) and read
none back, so another project's annotation page, or our own export, could not become a pass.
If this regresses, an annotation page is refused on import, or arrives with a comment stored as
a reading of the ink, a shape invented for an annotation that states none, or pixels placed on
a page of unknown size.

The annotations below are written here, in the shapes two published IIIF Cookbook recipes use
(0306: an `xywh` FragmentSelector on a SpecificResource whose source is an object; 0261: an
SvgSelector holding a straight `path` in single-quoted attributes) and the shape the engine's
own lines page writes. No file is vendored: the cookbook states no licence.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

import fichero_server.api.main  # noqa: F401  (registers every action)
from fichero_server.actions.registry import registry
from fichero_server.formats import format_for, read_page
from fichero_server.formats.w3c_annotation import BODY_KEY, UNPLACED_KEY, read_annotations
from fichero_server.models import ContentRepresentation, DocType, Document, FileType, Segment, SegmentPass, Status
from tests.unit.api.test_page_text_follows_the_file import BOOT

pytestmark = pytest.mark.source_model

CANVAS = "https://example.org/iiif/book1/canvas/p1"
SIZE = (4000, 3000)
GEOREF = Path(__file__).parent / "fixtures" / "allmaps_paris_thin_plate_spline.georef.json"


def _flat(points) -> list[float]:
    return [value for point in points for value in point]


def _page(*items: dict) -> bytes:
    return json.dumps({"@context": "http://www.w3.org/ns/anno.jsonld", "id": f"{CANVAS}/annotations",
                       "type": "AnnotationPage", "items": list(items)}).encode()


def _comment_on_a_box() -> dict:
    return {"id": f"{CANVAS}/anno-1", "type": "Annotation", "motivation": "commenting",
            "body": {"type": "TextualBody", "language": "de", "format": "text/plain", "value": "Der Brunnen"},
            "target": {"type": "SpecificResource",
                       "source": {"id": CANVAS, "type": "Canvas",
                                  "partOf": [{"id": "https://example.org/iiif/book1/manifest", "type": "Manifest"}]},
                       "selector": {"type": "FragmentSelector", "conformsTo": "http://www.w3.org/TR/media-frags/",
                                    "value": "xywh=400,600,1200,900"}}}


def _tag_on_a_path() -> dict:
    return {"id": f"{CANVAS}/anno-2", "type": "Annotation", "motivation": "tagging",
            "body": {"type": "TextualBody", "value": "Brunnen", "language": "de", "format": "text/plain"},
            "target": {"type": "SpecificResource", "source": CANVAS, "selector": {
                "type": "SvgSelector",
                "value": "<svg xmlns='http://www.w3.org/2000/svg'><g><path d='M400.000000,300.000000 "
                         "L2000.000000,300.000000 L2000,1500 L400.000000,300.000000' /></g></svg>"}}}


def _line(ref: str, text: str | None, target) -> dict:
    """One line as `build_lines_annotation_page` writes it."""
    item = {"id": f"{CANVAS}/line/{ref}", "type": "Annotation", "motivation": "supplementing",
            "textGranularity": "line", "target": target}
    if text is not None:
        item["body"] = {"type": "TextualBody", "value": text, "format": "text/plain", "language": "es"}
        item["creator"] = {"type": "Person", "name": "historian"}
    return item


class TestItIsRecognisedByItsBytes:
    def test_an_annotation_page_is_this_format(self):
        assert format_for("lines.json", _page(_comment_on_a_box())).name == "w3c-annotation"

    def test_a_georeferencing_annotation_is_still_its_own_format(self):
        assert format_for(GEOREF.name, GEOREF.read_bytes()).name == "iiif-georef"


class TestShapes:
    def test_a_pixel_box_is_placed_on_the_page_whose_size_is_given(self):
        page = read_annotations(_page(_comment_on_a_box()), SIZE)
        [segment] = page.segments
        assert segment.rect == pytest.approx([400 / 4000, 600 / 3000, 1200 / 4000, 900 / 3000])
        assert segment.kind == "region"
        assert page.image_name == CANVAS

    def test_a_straight_svg_path_is_the_segments_outline(self):
        [segment] = read_annotations(_page(_tag_on_a_path()), SIZE).segments
        assert _flat(segment.polygon) == pytest.approx([0.1, 0.1, 0.5, 0.1, 0.5, 0.5])

    def test_a_percent_box_needs_no_page_size(self):
        item = _line("l1", "en la ciudad", f"{CANVAS}#xywh=pct:10,20,50,5")
        [segment] = read_page("w3c-annotation", _page(item)).segments
        assert segment.rect == pytest.approx([0.1, 0.2, 0.5, 0.05])

    def test_pixels_on_a_page_of_no_stated_size_are_refused_in_words(self):
        with pytest.raises(ValueError, match="pixels"):
            read_page("w3c-annotation", _page(_comment_on_a_box()))

    def test_the_size_a_target_states_is_used(self):
        item = _comment_on_a_box()
        item["target"]["source"].update(width=4000, height=3000)
        page = read_page("w3c-annotation", _page(item))
        assert page.image_size == SIZE
        assert page.segments[0].rect == pytest.approx([0.1, 0.2, 0.3, 0.3])

    def test_an_annotation_on_the_whole_canvas_is_kept_and_given_no_shape(self):
        whole = {**_comment_on_a_box(), "target": CANVAS}
        page = read_annotations(_page(whole, _tag_on_a_path()), SIZE)
        assert len(page.segments) == 1
        assert page.foreign[UNPLACED_KEY] == [whole]

    def test_a_curved_path_is_kept_and_given_no_shape(self):
        curved = _tag_on_a_path()
        curved["target"]["selector"]["value"] = "<svg><path d='M10,10 C20,20 40,20 50,10 Z'/></svg>"
        page = read_annotations(_page(curved), SIZE)
        assert page.segments == [] and page.foreign[UNPLACED_KEY] == [curved]


class TestAMalformedFileIsRefusedInWords:
    """Each of these was a TypeError or ZeroDivisionError (a 500 from the import) before; the route
    turns only a ValueError into a 422."""

    def test_a_granularity_that_is_not_a_word_gives_a_region(self):
        item = {**_line("l1", "x", f"{CANVAS}#xywh=pct:10,20,50,5"), "textGranularity": ["line"]}
        [segment] = read_page("w3c-annotation", _page(item)).segments
        assert (segment.kind, segment.kind_raw) == ("region", None)

    @pytest.mark.parametrize("baseline", [[5, 6], [["a", "b"]], [[1, 2, 3]], [[1, True]]])
    def test_a_baseline_that_is_not_pairs_of_numbers_is_refused(self, baseline):
        item = {**_line("l1", "x", f"{CANVAS}#xywh=400,600,1600,150"), "baseline": baseline}
        with pytest.raises(ValueError, match="baseline"):
            read_annotations(_page(item), SIZE)

    def test_a_target_that_states_a_size_of_zero_states_no_size(self):
        item = _comment_on_a_box()
        item["target"]["source"].update(width=0, height=0)
        with pytest.raises(ValueError, match="pixels"):
            read_page("w3c-annotation", _page(item))
        assert read_annotations(_page(item), SIZE).segments[0].rect == pytest.approx([0.1, 0.2, 0.3, 0.3])

    def test_a_page_size_of_zero_from_the_caller_is_no_size(self):
        with pytest.raises(ValueError, match="pixels"):
            read_annotations(_page(_comment_on_a_box()), (0, 0))

    def test_a_curved_path_on_a_page_of_no_size_is_kept_not_refused(self):
        curved = _tag_on_a_path()
        curved["target"]["selector"]["value"] = "<svg><path d='M10,10 C20,20 40,20 50,10 Z'/></svg>"
        page = read_page("w3c-annotation", _page(curved))
        assert page.segments == [] and page.foreign[UNPLACED_KEY] == [curved]

    def test_the_import_answers_422_for_a_bad_baseline(self, db, tmp_path):
        from fastapi import HTTPException

        doc = Document(name="p1", doc_type=DocType.file, file_type=FileType.image, path="/p/p1.jpg",
                       status=Status.completed, metadata={"width": SIZE[0], "height": SIZE[1]})
        db.save(doc)
        path = tmp_path / "lines.json"
        path.write_bytes(_page({**_line("l1", "x", f"{CANVAS}#xywh=400,600,1600,150"), "baseline": [5, 6]}))
        with pytest.raises(HTTPException) as refused:
            registry.invoke(db, "format.import", {"document_id": doc.id, "path": str(path)}, BOOT)
        assert refused.value.status_code == 422 and "baseline" in refused.value.detail


class TestTheGeoreferenceFormatIsLeftAsItWas:
    def test_a_straight_path_selector_is_still_no_mask_there(self):
        """The straight-path outline is this reader's; `iiif-georef` reads a polygon or a rect, as before."""
        from fichero_server.formats.iiif_georef import _svg_polygon

        path = {"type": "SvgSelector", "value": '<svg><path d="M0,0 L10,0 L10,10 Z"/></svg>'}
        assert _svg_polygon(path, 100, 100) is None


class TestText:
    def test_a_line_the_engine_wrote_comes_back_with_its_reading_maker_and_baseline(self):
        outline = {"type": "SpecificResource", "source": CANVAS, "selector": {
            "type": "SvgSelector",
            "value": '<svg xmlns="http://www.w3.org/2000/svg"><polygon points="400,300 2000,300 2000,450 400,450"/></svg>'}}
        first = {**_line("l1", "en la ciudad de Santa Fe", outline), "baseline": [[400, 420], [2000, 430]]}
        second = _line("l2", None, f"{CANVAS}#xywh=400,600,1600,150")
        page = read_annotations(_page(first, second), SIZE)
        one, two = page.segments
        assert (one.kind, two.kind) == ("line", "line")
        assert _flat(one.polygon) == pytest.approx([0.1, 0.1, 0.5, 0.1, 0.5, 0.15, 0.1, 0.15])
        assert _flat(one.baseline) == pytest.approx([0.1, 0.14, 0.5, 430 / 3000])
        assert one.readings == [("transcription", "en la ciudad de Santa Fe")]
        assert one.language == "es"
        assert one.reading_maker == {"type": "Person", "name": "historian"}
        assert two.rect == pytest.approx([0.1, 0.2, 0.4, 0.05])
        assert two.readings == [] and two.reading_maker is None

    def test_a_comment_is_kept_as_the_annotation_said_it_and_is_not_a_reading(self):
        [segment] = read_annotations(_page(_comment_on_a_box()), SIZE).segments
        assert segment.readings == []
        assert segment.foreign[BODY_KEY] == _comment_on_a_box()["body"]
        assert segment.foreign["w3c:motivation"] == "commenting"
        assert segment.foreign["w3c:id"] == f"{CANVAS}/anno-1"

    def test_a_word_and_a_glyph_keep_their_level(self):
        word = {**_line("w1", "ciudad", f"{CANVAS}#xywh=400,300,200,150"), "textGranularity": "word"}
        glyph = {**_line("g1", "c", f"{CANVAS}#xywh=400,300,40,150"), "textGranularity": "glyph"}
        assert [s.kind for s in read_annotations(_page(word, glyph), SIZE).segments] == ["word", "character"]


class TestItImportsAsAPass:
    def _document(self, db, **metadata) -> Document:
        doc = Document(name="p1", doc_type=DocType.file, file_type=FileType.image, path="/p/p1.jpg",
                       status=Status.completed, metadata=metadata)
        db.save(doc)
        return doc

    def test_the_lines_land_on_the_page_at_its_recorded_size(self, db, tmp_path):
        doc = self._document(db, width=SIZE[0], height=SIZE[1])
        path = tmp_path / "lines.json"
        path.write_bytes(_page(_line("l1", "en la ciudad", f"{CANVAS}#xywh=400,600,1600,150"),
                               _line("l2", None, f"{CANVAS}#xywh=400,900,1600,150"),
                               {**_comment_on_a_box(), "target": CANVAS}))
        registry.invoke(db, "format.import", {"document_id": doc.id, "path": str(path)}, BOOT)
        [pass_row] = [p for p in db.all(SegmentPass) if p.document_id == doc.id]
        segments = [s for s in db.all(Segment) if s.pass_id == pass_row.id]
        assert sorted(s.kind for s in segments) == ["line", "line"]
        texts = [r.content for r in db.all(ContentRepresentation) if r.segment_id in {s.id for s in segments}]
        assert texts == ["en la ciudad"]
        boxes = sorted(tuple(round(v, 4) for v in s.anchor.rect) for s in segments)
        assert boxes == [(0.1, 0.2, 0.4, 0.05), (0.1, 0.3, 0.4, 0.05)]

    def test_the_answer_counts_the_annotations_left_without_a_segment(self, db, tmp_path):
        """A whole-canvas note and a curved outline get no segment; the import says how many, never nothing."""
        from fichero_server.api.routes.document.format_import import ImportResponse

        doc = self._document(db, width=SIZE[0], height=SIZE[1])
        curved = {**_tag_on_a_path(), "target": {"source": CANVAS, "selector": {
            "type": "SvgSelector", "value": "<svg><path d='M0,0 C10,10 20,10 30,0 Z'/></svg>"}}}
        path = tmp_path / "lines.json"
        path.write_bytes(_page(_line("l1", "en la ciudad", f"{CANVAS}#xywh=400,600,1600,150"),
                               {**_comment_on_a_box(), "target": CANVAS}, curved))
        result = registry.invoke(db, "format.import", {"document_id": doc.id, "path": str(path)}, BOOT).result
        assert (result["segments"], result["annotations_left_out"]) == (1, 2)
        assert ImportResponse(**result).annotations_left_out == 2

    def test_a_page_whose_annotations_all_have_shapes_leaves_none_out(self, db, tmp_path):
        doc = self._document(db, width=SIZE[0], height=SIZE[1])
        path = tmp_path / "lines.json"
        path.write_bytes(_page(_line("l1", "en la ciudad", f"{CANVAS}#xywh=400,600,1600,150")))
        result = registry.invoke(db, "format.import", {"document_id": doc.id, "path": str(path)}, BOOT).result
        assert result["annotations_left_out"] == 0

    def test_pixels_on_a_page_of_no_recorded_size_are_refused_and_leave_no_pass(self, db, tmp_path):
        from fastapi import HTTPException

        doc = self._document(db)
        path = tmp_path / "lines.json"
        path.write_bytes(_page(_line("l1", "en la ciudad", f"{CANVAS}#xywh=400,600,1600,150")))
        with pytest.raises(HTTPException) as refused:
            registry.invoke(db, "format.import", {"document_id": doc.id, "path": str(path)}, BOOT)
        assert refused.value.status_code == 422 and "pixels" in refused.value.detail
        assert [p for p in db.all(SegmentPass) if p.document_id == doc.id] == []
