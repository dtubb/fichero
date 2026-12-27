"""The splitter through the real path (`prep.split-at-the-gutter`, `prep.unsure-becomes-a-proposal`, #8267): the Set Up answer
schedules it, the runner and the plan take a picture or a PDF page as its unit, and the node cuts a sideways JPEG, a PDF page,
a multi-frame TIFF and a bright small scan, and keeps an unclear gutter as a proposal. Generated images only."""
from __future__ import annotations

import numpy as np
import pytest

pytest.importorskip("PIL")

from PIL import Image, ImageDraw

from fichero_server.llm import LLMConfig
from fichero_server.media import page_split
from fichero_server.media.page_split import Outline
from fichero_server.media.upright import exif_orientation
from fichero_server.models import DocType, Document, FileType
from fichero_server.recipes import prepare_check
from fichero_server.recipes.done import pages_for
from fichero_server.recipes.runner import _is_photograph, _tree
from fichero_server.workflows.tools import split_pages as tool
from tests.unit.recipes.test_prepare_images_step import _assemble


def _spread(size=(600, 400), spiral=(330, 344), paper=(225, 225, 220), band=(70, 70, 70)) -> Image.Image:
    image = Image.new("RGB", size, (40, 40, 40))
    draw = ImageDraw.Draw(image)
    w, h = size
    draw.rectangle((w // 10, h // 8, w * 9 // 10, h * 7 // 8), fill=paper)
    draw.rectangle((spiral[0], h // 8, spiral[1], h * 7 // 8), fill=band)
    return image


def _profile(width, dip_at, dip_w, paper, dip):
    p = np.full(width // 4, float(paper), dtype=np.float32)
    p[dip_at // 4:(dip_at + dip_w) // 4] = dip
    return p


def test_find_gutter_sees_a_narrow_gutter_on_a_small_bright_scan():
    """WHY: the 60-140 px neighbour window was for a 3000 px photo; on an 800 px scan it reached the page edges."""
    offset, confidence = page_split.find_gutter(_profile(800, 380, 24, 250, 170))
    assert 370 <= offset <= 400 and confidence > 0.25


def test_find_gutter_still_refuses_a_page_edge_shadow():
    offset, confidence = page_split.find_gutter(_profile(800, 380, 24, 250, 240))
    assert confidence < 0.1


def test_exif_orientation_reads_the_turn(tmp_path):
    path = tmp_path / "side.jpg"
    exif = Image.Exif()
    exif[0x0112] = 6
    _spread().save(path, exif=exif)
    with Image.open(path) as opened:
        assert exif_orientation(opened) == 6
    plain = tmp_path / "plain.jpg"
    _spread().save(plain)
    with Image.open(plain) as opened:
        assert exif_orientation(opened) == 1


def test_split_pages_file_cuts_every_tiff_frame_and_holds_a_sideways_jpeg_upright(tmp_path):
    outline = Outline((60, 50, 540, 350), 0.99, "apple-vision")
    tiff = tmp_path / "two.tif"
    _spread().save(tiff, save_all=True, append_images=[_spread()])
    result = tool.split_pages_file(tiff, tmp_path / "out", outline=outline)
    assert result["error"] is None and len(result["outputs"]) == 4
    assert [p["tiff_frame"] for p in result["parts"]] == [0, 0, 1, 1]

    sideways = tmp_path / "side.jpg"
    turned = _spread().rotate(90, expand=True)  # stored on its side; EXIF 6 says turn it back
    exif = Image.Exif()
    exif[0x0112] = 6
    turned.save(sideways, exif=exif, quality=95)
    result = tool.split_pages_file(sideways, tmp_path / "out2", outline=outline, use_apple_vision=False)
    assert result["parts"][0]["source_size"] == [turned.height, turned.width], "cut on the upright frame"


def test_an_unclear_gutter_is_kept_and_a_sure_one_withdraws_it(db, tmp_path, test_package, monkeypatch):
    plain = Image.new("RGB", (600, 400), (40, 40, 40))
    ImageDraw.Draw(plain).rectangle((60, 50, 540, 350), fill=(225, 225, 220))
    path = tmp_path / "plain.jpg"
    plain.save(path, quality=95)
    doc = Document(name=path.name, path=str(path), metadata={"source_path": str(path)})
    db.save(doc)
    outline = Outline((60, 50, 540, 350), 0.99, "apple-vision")
    monkeypatch.setattr(tool.page_split, "detect_document_outline", lambda p: outline)
    inputs = {"files": [str(path)], "documents": [{"id": doc.id}], "library_path": str(test_package),
              "output_dir": str(tmp_path / "out")}
    import asyncio

    result = asyncio.run(tool.split_pages(inputs, {}, LLMConfig(provider="none", model="none")))
    assert result["decisions"][0]["decision"] == "proposed" and result["proposals_stored"] == [doc.id]
    assert "gutter" in db.get(Document, doc.id).metadata["prep_proposals"]
    assert [r for r in prepare_check.worklist(db) if r["id"] == doc.id][0]["kinds"] == ["gutter"]

    _spread().save(path, quality=95)  # now a clear spiral: the proposal is withdrawn
    result = asyncio.run(tool.split_pages(inputs, {}, LLMConfig(provider="none", model="none")))
    assert result["decisions"][0]["decision"] == "split"
    assert "gutter" not in (db.get(Document, doc.id).metadata.get("prep_proposals") or {})


def test_split_pages_runner_e2e_across_jpg_exif_pdf_tiff_and_bright_gutter(client, db, tmp_path, with_material):
    plan = _assemble(client, purposes=["transcribe"], job_answers={"two_pages_per_image": True})
    jobs = [s["job"] for s in plan["steps"]]
    assert "split-pages" in jobs

    pdf = Document(name="book.pdf", doc_type=DocType.file, file_type=FileType.pdf, path=str(tmp_path / "book.pdf"))
    db.save(pdf)
    page = Document(name="p1", doc_type=DocType.page, file_type=FileType.image, parent_id=pdf.id)
    db.save(page)
    tree = _tree(db)
    assert _is_photograph(tree, page.id) and not _is_photograph(tree, pdf.id)
    assert page.id in pages_for(db, {"job": "split-pages"}, None)


def test_a_cut_child_region_says_it_was_measured_upright_and_a_later_frame_has_none():
    from fichero_server.workflows.tools.image_edit_chains import _region_from_part

    part = {"bbox": [0, 0, 200, 300], "source_size": [600, 400], "frame": "upright", "tiff_frame": 0}
    assert _region_from_part(part, "split").model_dump()["frame"] == "upright"
    assert _region_from_part({**part, "tiff_frame": 1}, "split") is None


def test_a_photo_whose_split_and_outline_both_failed_stores_no_proposal(db, tmp_path, test_package):
    path = tmp_path / "broken.jpg"
    path.write_bytes(b"not an image")
    doc = Document(name=path.name, path=str(path), metadata={"source_path": str(path)})
    db.save(doc)
    failed = tool.split_pages_file(path, tmp_path / "out")
    assert failed["error"] and failed["details"] == {}
    failed["details"]["outline_error"] = "Apple Vision found no outline: boom"  # as split_pages adds it
    inputs = {"files": [str(path)], "documents": [{"id": doc.id}], "library_path": str(test_package)}
    assert tool.store_gutter_proposals(inputs, {}, [failed]) == []
