"""The page's current image: the edit chain applied, else the newest rendition, else the original (#6296).

`media/current_image.py` is the ONE answer every step that sends a page to a model reads. Tests drive it with a real
library and real pixels: a marker dot on the photograph must land on the same ink on the edited copy once a line's
fractions are carried through `media/frame_map.py`.
"""
from __future__ import annotations

import pytest
from PIL import Image, ImageDraw

from fichero_server.media.current_image import EDITED, ORIGINAL, RENDITION, current_page_image
from fichero_server.models import DocType, Document, FileType, ImageEditChain, NodeRegion, Rendition

W, H = 200, 100
DOT = (40, 30)  # on the photograph, in pixels
CROP = {"left": 20, "top": 10, "width": 120, "height": 80}
EDITS = [{"op": "crop", "page": 1, "params": CROP}, {"op": "rotate", "page": 1, "params": {"angle": 90}}]


def _page(db, tmp_path, name="page.png"):
    path = tmp_path / name
    image = Image.new("RGB", (W, H), "white")
    ImageDraw.Draw(image).rectangle([DOT[0] - 2, DOT[1] - 2, DOT[0] + 2, DOT[1] + 2], fill=(255, 0, 0))
    image.save(path)
    doc = Document(name=name, doc_type=DocType.file, file_type=FileType.image, path=str(path))
    db.save(doc)
    return doc


def _red_at(image_path, fraction):
    """Red within JPEG's error: the edited picture is a quality-90 JPEG (`importer.scale.edited-image-cache-is-bounded`, #6834)."""
    with Image.open(image_path) as image:
        x, y = round(fraction[0] * image.width), round(fraction[1] * image.height)
        r, g, b = image.convert("RGB").getpixel((min(x, image.width - 1), min(y, image.height - 1)))
        return r > 200 and g < 60 and b < 60


def _edit(db, doc, operations):
    for row in db.query(ImageEditChain, document_id=doc.id):
        db.delete(row)
    if operations:
        db.save(ImageEditChain(document_id=doc.id, operations=operations))


def test_a_page_with_no_edits_is_the_original(db, tmp_path):
    doc = _page(db, tmp_path)
    found = current_page_image(db, doc)
    assert found.kind == ORIGINAL and found.is_original
    assert found.path == str(tmp_path / "page.png") and found.to_image is None


def test_a_cropped_and_rotated_page_is_the_edited_image_and_a_line_follows_the_ink(db, tmp_path):
    doc = _page(db, tmp_path)
    _edit(db, doc, EDITS)

    found = current_page_image(db, doc)

    assert found.kind == EDITED and found.path != str(tmp_path / "page.png")
    with Image.open(found.path) as edited:
        assert edited.size == (80, 120)  # cropped to 120 x 80, then turned a quarter
    carried = found.to_image.carry([[DOT[0] / W, DOT[1] / H]])[0]
    assert _red_at(found.path, carried), carried  # the dot's fractions, carried, are on the dot
    assert not _red_at(found.path, [DOT[0] / W, DOT[1] / H])  # the photograph's own fractions are not
    back = found.photograph_map().carry([carried])[0]
    assert back == pytest.approx([DOT[0] / W, DOT[1] / H], abs=1e-6)


def test_undo_in_preview_changes_what_the_next_step_sends(db, tmp_path):
    doc = _page(db, tmp_path)
    _edit(db, doc, EDITS)
    edited = current_page_image(db, doc)
    with Image.open(edited.path) as a:  # read before the next edit: a later edit removes this version's file (#6834)
        assert a.size == (80, 120)
    _edit(db, doc, EDITS[:1])  # Undo the rotate: one edit is left
    cropped = current_page_image(db, doc)
    with Image.open(cropped.path) as b:
        assert b.size == (120, 80)
    _edit(db, doc, [])  # Undo the crop: none is left
    original = current_page_image(db, doc)

    assert len({edited.path, cropped.path}) == 2
    assert original.is_original and original.path == str(tmp_path / "page.png")


def test_a_same_frame_edit_leaves_the_lines_where_they_are(db, tmp_path):
    doc = _page(db, tmp_path)
    _edit(db, doc, [{"op": "enhance", "page": 1, "params": {"auto_levels": True}}])
    found = current_page_image(db, doc)
    assert found.kind == EDITED
    assert found.to_image.carry([[0.25, 0.5]])[0] == pytest.approx([0.25, 0.5])


def test_the_newest_rendition_is_read_when_there_is_no_edit(db, tmp_path):
    doc = _page(db, tmp_path)
    cut = tmp_path / "crop.png"
    Image.open(tmp_path / "page.png").crop((20, 10, 140, 90)).save(cut)
    db.save(Rendition(document_id=doc.id, role="crop", path=str(cut), pixel_width=120, pixel_height=80,
                      transform=NodeRegion(rect=[0.1, 0.1, 0.6, 0.8])))

    found = current_page_image(db, doc)

    assert found.kind == RENDITION and found.path == str(cut)
    assert _red_at(cut, found.to_image.carry([[DOT[0] / W, DOT[1] / H]])[0])


def test_a_person_edit_comes_before_a_rendition(db, tmp_path):
    doc = _page(db, tmp_path)
    cut = tmp_path / "crop.png"
    Image.open(tmp_path / "page.png").crop((20, 10, 140, 90)).save(cut)
    db.save(Rendition(document_id=doc.id, role="crop", path=str(cut), transform=NodeRegion(rect=[0.1, 0.1, 0.6, 0.8])))
    _edit(db, doc, EDITS[:1])

    assert current_page_image(db, doc).kind == EDITED


def test_a_rendition_whose_frame_is_not_known_is_passed_over_not_guessed(db, tmp_path):
    doc = _page(db, tmp_path)
    flat = tmp_path / "flat.png"
    Image.new("RGB", (W, H), "white").save(flat)
    db.save(Rendition(document_id=doc.id, role="flattened", path=str(flat),
                      transform=NodeRegion(rect=[0, 0, 1, 1], method="flatten")))
    turned = tmp_path / "turned.png"
    Image.new("RGB", (H, W), "white").save(turned)  # turned a quarter, and no transform says so
    db.save(Rendition(document_id=doc.id, role="rotated", path=str(turned)))

    assert current_page_image(db, doc).is_original


def test_prepared_rendition_in_the_pages_own_frame_is_read(db, tmp_path):
    doc = _page(db, tmp_path)
    prepared = tmp_path / "prepared.png"
    Image.open(tmp_path / "page.png").save(prepared)
    db.save(Rendition(document_id=doc.id, role="prepared", path=str(prepared)))

    found = current_page_image(db, doc)

    assert found.kind == RENDITION and found.path == str(prepared)
    assert found.to_image is None  # same pixels' frame: lines need no carrying


def test_a_turn_rendition_follows_its_recorded_angle(db, tmp_path):
    doc = _page(db, tmp_path)
    turned = tmp_path / "turned.png"
    Image.open(tmp_path / "page.png").transpose(Image.Transpose.ROTATE_90).save(turned)
    db.save(Rendition(document_id=doc.id, role="rotated", path=str(turned), pixel_width=H, pixel_height=W,
                      transform=NodeRegion(rect=[0, 0, 1, 1], method="turn", angle=90)))

    found = current_page_image(db, doc)

    assert found.kind == RENDITION
    assert _red_at(turned, found.to_image.carry([[DOT[0] / W, DOT[1] / H]])[0])


def test_a_pages_geometry_carried_to_the_edit_and_back_is_the_same_box(db, tmp_path):
    from fichero_server.media.ocr_geometry import OCRGeometryBox, OCRGeometryLevel, OCRGeometryResult

    doc = _page(db, tmp_path)
    _edit(db, doc, EDITS)
    found = current_page_image(db, doc)
    # what a finder measured on the EDITED image: one line, in that image's pixels
    polygon = [[10, 20], [60, 20], [60, 40], [10, 40]]
    box = OCRGeometryBox(text="", bbox=[10 / 80, 20 / 120, 50 / 80, 20 / 120], level=OCRGeometryLevel.LINE,
                         metadata={"polygon_px": polygon, "pixel_frame": {"width": 80, "height": 120}})
    result = OCRGeometryResult(text="", provider="kraken", boxes=[box], metadata={"pixel_frame": {"width": 80, "height": 120}})

    on_photograph = found.geometry_to_photograph(result)

    assert on_photograph.metadata["frame"] == "upright"
    assert on_photograph.metadata["pixel_frame"] == {"width": W, "height": H}
    xs = [p[0] for p in on_photograph.boxes[0].metadata["polygon_px"]]
    ys = [p[1] for p in on_photograph.boxes[0].metadata["polygon_px"]]
    # a 50 x 20 outline on the turned page is 20 wide and 50 tall on the cropped one, inside the cropped region of the photograph
    assert (max(xs) - min(xs), max(ys) - min(ys)) == pytest.approx((20, 50))
    assert min(xs) >= CROP["left"] and max(xs) <= CROP["left"] + CROP["width"]
    assert min(ys) >= CROP["top"] and max(ys) <= CROP["top"] + CROP["height"]


def _unmappable_chain(db, doc, monkeypatch):
    """A person's Remove background that crops the page: its box is not recorded, so the edit has no known frame."""
    import fichero_server.media.image_ops as image_ops

    monkeypatch.setattr(image_ops, "_remove_background", lambda image, params: image.crop((10, 10, 150, 90)))
    _edit(db, doc, [{"op": "remove_background", "page": 1, "params": {"method": "threshold"}}])


def test_a_chain_with_an_edit_of_unknown_frame_is_still_the_edited_image_for_a_whole_page_read(db, tmp_path, monkeypatch):
    doc = _page(db, tmp_path)
    _unmappable_chain(db, doc, monkeypatch)

    found = current_page_image(db, doc)

    assert found.kind == EDITED and found.frame_unknown
    with Image.open(found.path) as edited:
        assert edited.size == (140, 80)  # the person's edit, not the photograph


def test_a_step_that_needs_the_frame_reads_the_photograph_when_the_edits_frame_is_unknown(db, tmp_path, monkeypatch):
    doc = _page(db, tmp_path)
    _unmappable_chain(db, doc, monkeypatch)

    geometry = current_page_image(db, doc).for_geometry()

    assert geometry.is_original and geometry.path == str(tmp_path / "page.png") and geometry.to_image is None


def test_for_geometry_is_the_same_image_when_the_frame_is_known(db, tmp_path):
    doc = _page(db, tmp_path)
    _edit(db, doc, EDITS)
    found = current_page_image(db, doc)
    assert found.for_geometry() is found


def test_a_same_frame_rendition_at_half_size_is_scaled_so_a_line_cut_from_it_lands_on_the_ink(db, tmp_path):
    doc = _page(db, tmp_path)
    half = tmp_path / "half.png"
    Image.open(tmp_path / "page.png").resize((W // 2, H // 2)).save(half)
    db.save(Rendition(document_id=doc.id, role="enhanced", path=str(half)))

    found = current_page_image(db, doc)

    assert found.kind == RENDITION and found.path == str(half) and found.to_image is not None
    line = {"id": "l1", "polygon": [[DOT[0] - 4, DOT[1] - 4], [DOT[0] + 4, DOT[1] - 4], [DOT[0] + 4, DOT[1] + 4], [DOT[0] - 4, DOT[1] + 4]],
            "baseline": [[DOT[0] - 4, DOT[1]], [DOT[0] + 4, DOT[1]]]}
    (moved,), opened_in = found.carry_lines([line], "upright")
    xs = [p[0] for p in moved["polygon"]]
    ys = [p[1] for p in moved["polygon"]]
    assert opened_in is None
    assert (min(xs), max(xs), min(ys), max(ys)) == pytest.approx((DOT[0] / 2 - 2, DOT[0] / 2 + 2, DOT[1] / 2 - 2, DOT[1] / 2 + 2))
    assert max(xs) <= W // 2 and max(ys) <= H // 2  # inside the half-size picture, not past its edge


def test_a_half_size_rendition_that_keeps_the_photographs_orientation_tag_is_scaled_into_its_raw_pixels(db, tmp_path):
    photo = tmp_path / "tagged.jpg"
    raw = Image.new("RGB", (W, H), "white")  # raw pixels W x H, tag 6: upright it is H x W
    ImageDraw.Draw(raw).rectangle([38, 28, 42, 32], fill=(255, 0, 0))
    exif = Image.Exif()
    exif[0x0112] = 6
    raw.save(photo, exif=exif, quality=100)
    doc = Document(name="tagged", doc_type=DocType.file, file_type=FileType.image, path=str(photo))
    db.save(doc)
    half = tmp_path / "half.jpg"
    raw.resize((W // 2, H // 2)).save(half, exif=exif, quality=100)
    db.save(Rendition(document_id=doc.id, role="enhanced", path=str(half)))

    found = current_page_image(db, doc)

    # the dot is at raw (40, 30); upright (tag 6, a clockwise quarter) it is at (H - 30, 40); on the half-size raw picture (20, 15)
    upright_dot = [(H - 30) / H, 40 / W]
    on_half = found.to_image.carry([upright_dot])[0]
    assert (on_half[0] * W / 2, on_half[1] * H / 2) == pytest.approx((20, 15), abs=1)


def test_wide_chain_a_passed_over_rendition_is_a_row_with_its_reason_not_only_a_count(db, tmp_path):
    """`wide.chain.served-by-the-engine`: what `current_page_image` counts as `passed_over` is also served as rows (the rendition
    and why), and the chain's words say which rendition is read (`image_chain`, served at `/api/pages/{id}/image-chain`)."""
    from fichero_server.media.current_image import passed_over_renditions
    from fichero_server.media.image_chain import image_chain

    doc = _page(db, tmp_path)
    flat = tmp_path / "flat.png"
    Image.new("RGB", (W, H), "white").save(flat)
    db.save(Rendition(document_id=doc.id, role="flattened", path=str(flat),
                      transform=NodeRegion(rect=[0, 0, 1, 1], method="flatten")))

    ((row, why),) = passed_over_renditions(db, doc)
    assert row.role == "flattened" and "flattened" in why
    assert current_page_image(db, doc).passed_over == 1
    chain = image_chain(db, doc)
    assert chain["read_from"] == ORIGINAL and chain["steps"][0]["reads_this"] and chain["passed_over"][0]["why"] == why


def test_wide_faded_the_prepared_rendition_carries_its_own_transform_and_is_followed_as_the_pages_frame(db, tmp_path):
    """`wide.faded.find-lines-reads-the-clarified-copy`: Clarity's `prepared` rendition records the whole page as its transform
    like the other operations' renditions, so Find Lines segments it and its lines map back without a guess from its shape."""
    from fichero_server.recipes.prepare import prepare_pages

    path = tmp_path / "faded.png"
    image = Image.new("RGB", (W, H), (215, 215, 205))
    draw = ImageDraw.Draw(image)
    for y in range(10, 90, 12):
        for x in range(10, 190, 24):
            draw.rectangle([x, y, x + 14, y + 5], fill=(160, 160, 160))
    image.save(path)
    doc = Document(name="faded.png", doc_type=DocType.file, file_type=FileType.image, path=str(path))
    db.save(doc)

    assert prepare_pages(db, [doc.id], "run-1")["prepared"] == 1

    (made,) = [r for r in db.query(Rendition, document_id=doc.id) if r.role == "prepared"]
    assert made.transform is not None and made.transform.rect == [0.0, 0.0, 1.0, 1.0]
    found = current_page_image(db, doc)
    assert found.kind == RENDITION and found.to_image is not None
    assert found.to_image.carry([[0.25, 0.5]])[0] == pytest.approx([0.25, 0.5])
