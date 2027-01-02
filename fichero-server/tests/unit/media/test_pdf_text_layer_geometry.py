"""A PDF's text layer already carries its geometry; stop discarding it (#4418).

`pdf_loader.py` called `page.get_text()` — which flattens to a string and drops
every rectangle at the moment of extraction. `get_text("words")` returns the
identical text WITH coordinates, already in the file, at no cost. So for a
born-digital PDF (and every scan someone already OCR'd elsewhere) text regions
need no model, no workflow and no new pipeline.

These run against a REAL PDF built in the fixture, not a stub, because the
whole point is what the PDF reader actually returns. Nothing here skips: no
network, no model, no provider key.
"""

from __future__ import annotations
import contextlib

from pathlib import Path

import pytest

from fichero_server.media.ocr_geometry import (
    PDF_TEXT_LAYER_FLAG,
    OCRGeometryLevel,
    from_pdf_text_layer,
)
from fichero_server.media.pdf_render import PdfPages
from tests.pdf_writer import PdfPage, write_pdf

_WORDS = "Marshall surveyed the Choco river in 1842"

#: The box of each word of `_WORDS` set at (72, 144) in 12 pt Helvetica, as PyMuPDF 1.28.2 read it
#: (`page.get_text("words")`): (x0, y0, x1, y1) in points from the unrotated page's top-left corner. Recorded
#: when these tests stopped importing PyMuPDF (#4609); it read the same boxes from a page written by
#: `tests.pdf_writer` as from one it wrote itself.
_PYMUPDF_WORD_BOXES = [
    (72.0, 131.1, 117.34, 147.59),
    (120.67, 131.1, 169.36, 147.59),
    (172.69, 131.1, 189.37, 147.59),
    (192.71, 131.1, 227.39, 147.59),
    (230.72, 131.1, 254.05, 147.59),
    (257.39, 131.1, 266.72, 147.59),
    (270.06, 131.1, 296.75, 147.59),
]


@pytest.fixture
def text_layer_pdf(tmp_path: Path) -> Path:
    """A one-page PDF with a real text layer."""
    return write_pdf(tmp_path / "born-digital.pdf", [PdfPage(texts=[(72, 144, _WORDS, 12)])])


@pytest.fixture
def scanned_pdf(tmp_path: Path) -> Path:
    """A one-page PDF with NO text layer — the scan case."""
    return write_pdf(tmp_path / "scanned.pdf", [""])


class TestGeometryIsRecovered:
    def test_every_word_gets_a_box(self, text_layer_pdf: Path):
        with PdfPages(text_layer_pdf) as pdf:
            result = from_pdf_text_layer(pdf, 0)

        assert len(result.boxes) == len(_WORDS.split()), (
            "the text layer's words were not recovered as regions — the "
            "geometry is in the file and was being discarded (#4418)"
        )
        assert [box.text for box in result.boxes] == _WORDS.split()

    def test_boxes_are_word_level_and_provenanced(self, text_layer_pdf: Path):
        """A region's provenance matters as much as the region: a PDF text
        layer is not a recognition result and must not look like one."""
        with PdfPages(text_layer_pdf) as pdf:
            result = from_pdf_text_layer(pdf, 0)

        assert result.provider == "pymupdf"
        for box in result.boxes:
            assert box.level == OCRGeometryLevel.WORD
            assert box.provider == "pymupdf"
            assert box.source == "pdf_text_layer"
            assert box.page_index == 0
            assert box.confidence is None, (
                "a text layer has no confidence to report; inventing 1.0 "
                "would claim a certainty nothing measured"
            )


class TestTheCoordinateSpace:
    def test_all_boxes_are_normalised_page_relative(self, text_layer_pdf: Path):
        """The load-bearing constraint. Image-prep produces several renditions
        of one page, so geometry in any rendition's pixels is wrong against
        all the others. Fractions survive every rendition and zoom level."""
        with PdfPages(text_layer_pdf) as pdf:
            result = from_pdf_text_layer(pdf, 0)

        for box in result.boxes:
            x, y, width, height = box.bbox
            assert 0.0 <= x <= 1.0 and 0.0 <= y <= 1.0
            assert width > 0.0 and height > 0.0
            assert x + width <= 1.000001
            assert y + height <= 1.000001
            assert box.coordinate_space == "normalized"

    def test_geometry_is_independent_of_rendition_size(self, text_layer_pdf: Path):
        """The regression this space exists to prevent: rendering the same
        page at a different DPI must not move a single region."""
        with PdfPages(text_layer_pdf) as pdf:
            baseline = [box.bbox for box in from_pdf_text_layer(pdf, 0).boxes]
            # A rendition at 4x — the pixel dimensions change completely.
            picture = pdf.render(0, 4.0)
            assert picture.width > pdf.size(0)[0] * 3
            again = [box.bbox for box in from_pdf_text_layer(pdf, 0).boxes]

        assert baseline == again, (
            "page-relative geometry changed when a different rendition was "
            "produced — it is not rendition-independent (#4418)"
        )

    def test_boxes_are_ordered_down_the_page_not_up(self, text_layer_pdf: Path):
        """Top-left origin, y growing downward — the contract the model
        documents and what image/W3C space expects. PDF's native space is
        bottom-left, so getting this backwards is the easy mistake."""
        with PdfPages(text_layer_pdf) as pdf:
            result = from_pdf_text_layer(pdf, 0)
            # Text was inserted at y=144 on a ~792pt-tall page: nearer the top.
            assert pdf.size(0)[1] > 400

        for box in result.boxes:
            assert box.bbox[1] < 0.5, (
                "text placed near the top of the page reported as being in "
                "the lower half — the y axis is flipped"
            )


class TestTextAndBoxesStayLinked:
    def test_char_spans_index_into_the_result_text(self, text_layer_pdf: Path):
        """Spans are defined as offsets into the owning artifact's content, so
        building both from the same word stream keeps them exact by
        construction rather than by hoping two extractions agree."""
        with PdfPages(text_layer_pdf) as pdf:
            result = from_pdf_text_layer(pdf, 0)

        assert result.text == _WORDS
        for box in result.boxes:
            assert box.char_start is not None and box.char_end is not None
            assert result.text[box.char_start : box.char_end] == box.text


class TestNoTextLayerIsReportedHonestly:
    def test_scanned_page_reports_geometry_unavailable(self, scanned_pdf: Path):
        """"No text layer" must not look like "recognised nothing".

        Both produce zero boxes. Only the flag distinguishes them, and the
        overlay needs that difference to say "geometry unavailable" instead of
        rendering an empty page that implies recognition failed.
        """
        with PdfPages(scanned_pdf) as pdf:
            result = from_pdf_text_layer(pdf, 0)

        assert result.boxes == []
        assert result.metadata[PDF_TEXT_LAYER_FLAG] is False
        assert result.text == ""

    def test_text_layer_page_reports_the_flag_true(self, text_layer_pdf: Path):
        with PdfPages(text_layer_pdf) as pdf:
            result = from_pdf_text_layer(pdf, 0)

        assert result.metadata[PDF_TEXT_LAYER_FLAG] is True

    def test_a_page_without_dimensions_raises(self):
        """Fail loudly rather than emitting geometry normalised against zero."""

        class _NoSize:
            def size(self, _index):
                return (0.0, 0.0)

        with pytest.raises(ValueError, match="no usable dimensions"):
            from_pdf_text_layer(_NoSize(), 0)


class TestGeometryIsPersistedAtIngest:
    """Capturing geometry is only useful if it survives the import."""

    @staticmethod
    def _ingest(pdf_path: Path):
        from fichero_server.importers.ingest import (
            PDF_TEXT_GEOMETRY_ARTIFACT,
            _create_pdf_page_children,
        )
        from fichero_server.models import Artifact, Document, DocType

        saved: list = []

        class FakeDB:
            @contextlib.contextmanager
            def transaction(self):
                yield  # a clean exit commits; an exception through it rolls back (#9508)
            def save(self, row):
                saved.append(row)

            def get(self, *_args, **_kwargs):
                return None

            def execute_fetchall(self, *_args, **_kwargs):
                return []  # no earlier PDF left incomplete (#9508)
            def query(self, *_args, **_kwargs):
                return []

            def embed(self, *_args, **_kwargs):
                return False

        parent = Document(name=pdf_path.name, doc_type=DocType.file)
        _create_pdf_page_children(parent, pdf_path, FakeDB())
        geometry_artifacts = [
            row
            for row in saved
            if isinstance(row, Artifact)
            and row.artifact_type == PDF_TEXT_GEOMETRY_ARTIFACT
        ]
        return geometry_artifacts

    def test_a_born_digital_page_lands_a_geometry_artifact(
        self, text_layer_pdf: Path
    ):
        artifacts = self._ingest(text_layer_pdf)

        assert len(artifacts) == 1, (
            "importing a PDF with a text layer produced no geometry artifact "
            "— the coordinates are in the file and are still being dropped"
        )
        geometry = artifacts[0].ocr_geometry
        assert geometry is not None
        assert len(geometry.boxes) == len(_WORDS.split())
        assert geometry.metadata[PDF_TEXT_LAYER_FLAG] is True
        assert artifacts[0].provider == "pymupdf"

    def test_a_scanned_page_lands_an_explicit_unavailable_record(
        self, scanned_pdf: Path
    ):
        """Absence of the artifact means "never processed"; presence with the
        flag false means "this page has no geometry". Writing nothing for a
        scan would collapse those two into one indistinguishable state."""
        artifacts = self._ingest(scanned_pdf)

        assert len(artifacts) == 1
        geometry = artifacts[0].ocr_geometry
        assert geometry is not None
        assert geometry.boxes == []
        assert geometry.metadata[PDF_TEXT_LAYER_FLAG] is False

    def test_geometry_failure_never_fails_the_import(self, text_layer_pdf: Path):
        """Geometry is a bonus on the import path. A page that cannot be read
        must cost its own artifact, not the whole import."""
        import fichero_server.importers.ingest as ingest_module
        from fichero_server.models import Document, DocType

        saved: list = []

        class FakeDB:
            @contextlib.contextmanager
            def transaction(self):
                yield  # a clean exit commits; an exception through it rolls back (#9508)
            def save(self, row):
                saved.append(row)

            def get(self, *_args, **_kwargs):
                return None

            def execute_fetchall(self, *_args, **_kwargs):
                return []  # no earlier PDF left incomplete (#9508)
            def query(self, *_args, **_kwargs):
                return []

            def embed(self, *_args, **_kwargs):
                return False

        def _explode(*_args, **_kwargs):
            raise RuntimeError("geometry backend exploded")

        original = ingest_module._save_pdf_text_layer_geometry
        ingest_module._save_pdf_text_layer_geometry = _explode
        try:
            parent = Document(name=text_layer_pdf.name, doc_type=DocType.file)
            with pytest.raises(RuntimeError):
                ingest_module._create_pdf_page_children(
                    parent, text_layer_pdf, FakeDB()
                )
        finally:
            ingest_module._save_pdf_text_layer_geometry = original

        # And with the real (internally guarded) helper, a broken page is
        # swallowed: pages are still created.
        parent = Document(name=text_layer_pdf.name, doc_type=DocType.file)
        pages = ingest_module._create_pdf_page_children(
            parent, text_layer_pdf, FakeDB()
        )
        assert pages, "the import must still produce page children"


class TestRotatedPages:
    """A ``/Rotate 90`` page renders rotated but reports words UNROTATED.

    PyMuPDF hands back two coordinate systems on one page and never says so:
    ``page.rect`` (and every pixmap) is the rotated view, while
    ``get_text("words")`` stays in unrotated page space. Normalising the second
    by the first drew every overlay box ninety degrees out of true — boxes
    sideways across the page the user is looking at.
    """

    @staticmethod
    def _rotated_pdf(tmp_path: Path, rotation: int) -> Path:
        page = PdfPage(texts=[(72, 144, _WORDS, 12)], size=(400, 600), rotation=rotation)
        return write_pdf(tmp_path / f"rotated-{rotation}.pdf", [page])

    @pytest.mark.parametrize("rotation", [0, 90, 180, 270])
    def test_boxes_land_inside_the_rendered_page(self, tmp_path: Path, rotation: int):
        path = self._rotated_pdf(tmp_path, rotation)
        with PdfPages(path) as pdf:
            result = from_pdf_text_layer(pdf, 0)
            assert pdf.rotation(0) == rotation
        # The picture the overlay is drawn on: the 400 x 600 page as a viewer shows it.
        display_w, display_h = (600, 400) if rotation in (90, 270) else (400, 600)
        # Where a point of the unrotated page is on that picture.
        turned = {
            0: lambda x, y: (x, y),
            90: lambda x, y: (600 - y, x),
            180: lambda x, y: (400 - x, 600 - y),
            270: lambda x, y: (y, 400 - x),
        }[rotation]
        # Every box, mapped back to display points, must match the rect
        # PyMuPDF read for that word, turned with the page.
        # Along the line the two agree to half a point; across it pdfium's
        # box is the shorter one (about 2 pt at this size: the two read the
        # font's ascent and descent differently), so it lies inside PyMuPDF's.
        assert len(result.boxes) == len(_PYMUPDF_WORD_BOXES)
        for box, (x0, y0, x1, y1) in zip(result.boxes, _PYMUPDF_WORD_BOXES):
            (ax, ay), (bx, by) = turned(x0, y0), turned(x1, y1)
            x, y, w, h = (side * scale for side, scale in zip(box.bbox, (display_w, display_h) * 2))
            left, top = min(ax, bx), min(ay, by)
            assert left - 0.5 <= x <= left + 2.5 and top - 0.5 <= y <= top + 2.5
            assert abs(bx - ax) - 4 <= w <= abs(bx - ax) + 0.5
            assert abs(by - ay) - 4 <= h <= abs(by - ay) + 0.5

    def test_rotation_changes_the_answer(self, tmp_path: Path):
        """Guard against a fix that is a no-op: 90° must NOT equal 0°."""
        boxes = {}
        for rotation in (0, 90):
            with PdfPages(self._rotated_pdf(tmp_path, rotation)) as pdf:
                boxes[rotation] = [tuple(b.bbox) for b in from_pdf_text_layer(pdf, 0).boxes]
        assert boxes[0] and boxes[90]
        assert boxes[0] != boxes[90]

    def test_a_nonsense_rotation_raises_rather_than_guessing(self):
        from fichero_server.media.ocr_geometry import pdf_rect_to_display

        with pytest.raises(ValueError, match="multiple of 90"):
            pdf_rect_to_display(45, 400.0, 600.0, 1.0, 2.0, 3.0, 4.0)


class TestWordsAreReadThroughPdfium:
    """#4609: the words and their rectangles come from pypdfium2, which gives characters, not words."""

    def test_the_words_and_their_boxes_are_read_without_pymupdf(self, text_layer_pdf: Path, monkeypatch):
        import sys

        from fichero_server.media.pdf_render import PdfPages

        monkeypatch.setitem(sys.modules, "fitz", None)
        monkeypatch.setitem(sys.modules, "pymupdf", None)
        with PdfPages(text_layer_pdf) as pdf:
            words = pdf.words(0)
            assert pdf.rotation(0) == 0

        assert [word[4] for word in words] == _WORDS.split()
        # Inserted at x=72 with its baseline 144 pt below the top: top-left origin, in points.
        x0, y0, x1, y1, _text = words[0]
        assert x0 == pytest.approx(72, abs=1) and x0 < x1
        assert y0 < 144 < y1 and y1 - y0 < 20
        assert [word[0] for word in words] == sorted(word[0] for word in words)

    def test_a_rotated_page_gives_its_rotation_and_unrotated_boxes(self, tmp_path: Path):
        from fichero_server.media.pdf_render import PdfPages

        with PdfPages(TestRotatedPages._rotated_pdf(tmp_path, 0)) as upright:
            want = upright.words(0)
        with PdfPages(TestRotatedPages._rotated_pdf(tmp_path, 90)) as turned:
            assert turned.rotation(0) == 90
            assert turned.words(0) == want

    def test_a_page_with_no_text_layer_has_no_words(self, scanned_pdf: Path):
        from fichero_server.media.pdf_render import PdfPages

        with PdfPages(scanned_pdf) as pdf:
            assert pdf.words(0) == []


def test_a_turned_page_whose_text_reads_upright_keeps_every_line_end(tmp_path: Path):
    """A landscape page stored turned (/Rotate 90) with its text drawn to read upright: pdfium's read of the
    text inside the page box lost the end of a line there and joined two words ("betaline2")."""
    lines = [(x, 300, f"line{number} alpha beta", 12, 90) for number, x in enumerate((100, 140, 180))]
    path = write_pdf(tmp_path / "landscape.pdf", [PdfPage(texts=lines, size=(400, 600), rotation=90)])

    with PdfPages(path) as pdf:
        assert pdf.text(0).splitlines() == ["line0 alpha beta", "line1 alpha beta", "line2 alpha beta"]
        assert [word[4] for word in pdf.words(0)] == ["line0", "alpha", "beta", "line1", "alpha", "beta", "line2", "alpha", "beta"]
