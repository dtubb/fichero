"""PDF /Annots import (bbox step 3's missing half, 2026-08-25): highlights
and notes made in Preview/Acrobat become Fichero annotations with normalized
node-frame anchors — the source's own annotation layer survives import."""

from unittest.mock import MagicMock

import fitz
import pytest

from fichero_server.importers.pdf_annotations import (
    extract_pdf_annotations,
    import_pdf_annotations,
)


@pytest.fixture()
def annotated_pdf(tmp_path):
    path = tmp_path / "marked.pdf"
    pdf = fitz.open()
    page = pdf.new_page(width=500, height=1000)
    page.insert_text((50, 100), "una linea de texto para resaltar")
    highlight = page.add_highlight_annot(fitz.Rect(50, 90, 250, 110))
    highlight.set_info(content="key passage", title="Daniel")
    highlight.update()
    note = page.add_text_annot(fitz.Point(400, 500), "check this date")
    note.update()
    pdf.save(path)
    pdf.close()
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
    pdf = fitz.open()
    pdf.new_page()
    pdf.save(path)
    pdf.close()
    assert extract_pdf_annotations(str(path)) == []
    assert import_pdf_annotations(MagicMock(), MagicMock(id="p"), str(path)) == 0


def test_an_underline_and_a_strike_keep_their_own_kinds(tmp_path):
    """Q6 (applied 2026-09-27): an underline or a strike made in Preview is a judgement, not a
    tint. The import used to fold both into "highlight", so a struck-out word came back
    highlighted -- the opposite of what the reader meant."""
    path = tmp_path / "judged.pdf"
    pdf = fitz.open()
    page = pdf.new_page(width=500, height=1000)
    page.insert_text((50, 100), "una linea subrayada")
    page.insert_text((50, 200), "una linea tachada")
    page.insert_text((50, 300), "una linea ondulada")
    page.add_underline_annot(fitz.Rect(50, 90, 250, 110)).update()
    page.add_strikeout_annot(fitz.Rect(50, 190, 250, 210)).update()
    page.add_squiggly_annot(fitz.Rect(50, 290, 250, 310)).update()
    pdf.save(path)
    pdf.close()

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
    pdf = fitz.open()
    for turn in (0, 90):
        page = pdf.new_page(width=500, height=1000)
        page.insert_text((50, 100), "una linea de texto para resaltar")
        highlight = page.add_highlight_annot(fitz.Rect(50, 90, 250, 110))
        highlight.set_info(content="key passage", title="Daniel")
        highlight.set_colors(stroke=(0, 1, 0))
        highlight.update()
        page.add_text_annot(fitz.Point(400, 500), "check this date").update()
        page.add_freetext_annot(fitz.Rect(100, 600, 300, 650), "typed on the page").update()
        page.set_rotation(turn)
    pdf.save(path)
    pdf.close()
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
    # 500x1000 page, marked (50,90)-(250,110) from the top-left; PyMuPDF pads the rectangle by up to five points a side.
    assert upright["rect"] == pytest.approx([0.1, 0.09, 0.4, 0.02], abs=0.02)
    assert upright["quads"] == [pytest.approx([0.1, 0.09, 0.4, 0.02], abs=1e-6)]
    # Turned a quarter the page shows 1000x500, and the mark runs down its right-hand side.
    assert turned["rect"] == pytest.approx([0.89, 0.1, 0.02, 0.4], abs=0.02)
    assert turned["quads"] == [pytest.approx([0.89, 0.1, 0.02, 0.4], abs=1e-6)]
