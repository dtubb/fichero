"""PDF /Annots import (bbox step 3's missing half, 2026-08-25): highlights
and notes made in Preview/Acrobat become Fichero annotations with normalized
node-frame anchors — the source's own annotation layer survives import."""

from unittest.mock import MagicMock

import pytest

from fichero_server.importers.pdf_annotations import (
    extract_pdf_annotations,
    import_pdf_annotations,
)
from tests.pdf_writer import PdfAnnotation, PdfPage, write_pdf


@pytest.fixture()
def annotated_pdf(tmp_path):
    path = tmp_path / "marked.pdf"
    write_pdf(path, [PdfPage(size=(500, 1000), texts=[(50, 100, "una linea de texto para resaltar")], annotations=[
        PdfAnnotation("Highlight", (50, 90, 250, 110), contents="key passage", author="Daniel"),
        PdfAnnotation("Text", (400, 500, 420, 520), contents="check this date"),
    ])])
    return str(path)


def test_extracts_normalized_topleft_fractions(annotated_pdf):
    annots = extract_pdf_annotations(annotated_pdf)
    kinds = sorted(a["kind"] for a in annots)
    assert kinds == ["highlight", "note"]

    highlight = next(a for a in annots if a["kind"] == "highlight")
    x, y, w, h = highlight["rect"]
    # 500x1000 page, rect ~(50,90)-(250,110): x ≈ 0.1, y ≈ 0.09, w ≈ 0.4.
    assert 0.05 < x < 0.15 and 0.05 < y < 0.13
    assert 0.3 < w < 0.5 and 0 < h < 0.1
    assert highlight["text"] == "key passage"
    assert highlight["author"] == "Daniel"
    assert highlight["quads"], "text markup carries its per-line quads"

    note = next(a for a in annots if a["kind"] == "note")
    assert note["text"] == "check this date"


def test_import_lands_on_the_page_child(annotated_pdf):
    db = MagicMock()
    saved = []
    db.save.side_effect = saved.append
    parent = MagicMock(id="parent-1")
    page_child = MagicMock(id="page-1")

    count = import_pdf_annotations(
        db, parent, annotated_pdf, page_children_by_index={0: page_child}
    )

    assert count == 2 == len(saved)
    for annotation in saved:
        assert annotation.document_id == "page-1"
        assert annotation.page_id == "page-1"
        assert annotation.anchor is not None
        assert annotation.anchor.rendition_id is None  # the node's own frame
    authors = {a.created_by for a in saved}
    assert "Daniel" in authors  # the PDF's own provenance survives


def test_unannotated_pdf_is_a_cheap_empty(tmp_path):
    path = tmp_path / "plain.pdf"
    write_pdf(path, [""])
    assert extract_pdf_annotations(str(path)) == []
    assert import_pdf_annotations(MagicMock(), MagicMock(id="p"), str(path)) == 0


def test_an_underline_and_a_strike_keep_their_own_kinds(tmp_path):
    """Q6 (applied 2026-09-27): an underline or a strike made in Preview is a judgement, not a
    tint. The import used to fold both into "highlight", so a struck-out word came back
    highlighted -- the opposite of what the reader meant."""
    path = tmp_path / "judged.pdf"
    write_pdf(path, [PdfPage(
        size=(500, 1000),
        texts=[(50, 100, "una linea subrayada"), (50, 200, "una linea tachada"), (50, 300, "una linea ondulada")],
        annotations=[
            PdfAnnotation("Underline", (50, 90, 250, 110)),
            PdfAnnotation("StrikeOut", (50, 190, 250, 210)),
            PdfAnnotation("Squiggly", (50, 290, 250, 310)),
        ],
    )])

    by_subtype = {a["subtype"]: a["kind"] for a in extract_pdf_annotations(str(path))}
    assert by_subtype == {"Underline": "underline", "StrikeOut": "strikethrough", "Squiggly": "underline"}

    db = MagicMock()
    saved = []
    db.save.side_effect = saved.append
    import_pdf_annotations(db, MagicMock(id="parent-1"), str(path))
    assert sorted(a.kind.value for a in saved) == ["strikethrough", "underline", "underline"]


def test_the_annotation_layer_is_read_without_pymupdf(tmp_path, monkeypatch):
    """#4609: kind, rectangle, quads, text, author and colour come through pypdfium2, on an upright page and on
    one turned a quarter; the colour is the annotation's own /C although it has an appearance stream."""
    import sys

    path = tmp_path / "coloured.pdf"
    write_pdf(path, [
        PdfPage(size=(500, 1000), rotation=turn, texts=[(50, 100, "una linea de texto para resaltar")], annotations=[
            PdfAnnotation("Highlight", (50, 90, 250, 110), contents="key passage", author="Daniel", color=(0, 1, 0)),
            PdfAnnotation("Text", (400, 500, 420, 520), contents="check this date"),
            PdfAnnotation("FreeText", (100, 600, 300, 650), contents="typed on the page"),
        ])
        for turn in (0, 90)
    ])
    monkeypatch.setitem(sys.modules, "fitz", None)
    monkeypatch.setitem(sys.modules, "pymupdf", None)

    annots = extract_pdf_annotations(str(path))

    assert [(a["page_index"], a["subtype"], a["kind"]) for a in annots] == [
        (0, "Highlight", "highlight"), (0, "Text", "note"), (0, "FreeText", "note"),
        (1, "Highlight", "highlight"), (1, "Text", "note"), (1, "FreeText", "note"),
    ]
    upright, turned = annots[0], annots[3]
    assert (upright["text"], upright["author"], upright["color"]) == ("key passage", "Daniel", "#00ff00")
    assert annots[1]["text"] == "check this date" and annots[1]["author"] is None
    assert annots[2]["color"] is None, "a free text without /C has no colour, not pdfium's default black"
    # 500x1000 page, marked (50,90)-(250,110) from the top-left.
    assert upright["rect"] == pytest.approx([0.1, 0.09, 0.4, 0.02], abs=1e-6)
    assert upright["quads"] == [pytest.approx([0.1, 0.09, 0.4, 0.02], abs=1e-6)]
    # Turned a quarter the page shows 1000x500, and the mark runs down its right-hand side.
    assert turned["rect"] == pytest.approx([0.89, 0.1, 0.02, 0.4], abs=1e-6)
    assert turned["quads"] == [pytest.approx([0.89, 0.1, 0.02, 0.4], abs=1e-6)]
