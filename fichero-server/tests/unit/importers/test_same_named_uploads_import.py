"""Files of one name dropped together all import (#6831, #4579).

Spec: docs/contributor_manual/specs/importer/importer.md -- `importer.same-name.files-from-different-folders-both-import`.
Driven through `POST /api/documents/import-batch`, the route a remote client, the command line and the soak script use.
A layout file that could belong to two images of one name pairs with neither and is listed as unpaired with that reason.
"""
from __future__ import annotations

import io
from pathlib import Path

import fichero_server.api.main  # noqa: F401  (registers every action)
from fichero_server.models import Document, SegmentPass

ALTO = Path(__file__).resolve().parents[1] / "formats" / "fixtures" / "corpus" / "ajami_fulfulde_elit-wan-00130-001r.alto.xml"


def _jpeg(shade: int) -> bytes:
    from PIL import Image

    out = io.BytesIO()
    Image.new("RGB", (300, 400), (shade, shade, shade)).save(out, format="JPEG")
    return out.getvalue()


def _drop(client, files: list[tuple[str, bytes]]):
    return client.post(
        "/api/documents/import-batch",
        files=[("files", (name, data, "application/octet-stream")) for name, data in files],
    )


def test_two_uploads_of_one_name_make_two_pages(db, client):
    response = _drop(client, [("IMG_0001.jpg", _jpeg(10)), ("IMG_0001.jpg", _jpeg(200)), ("IMG_0002.jpg", _jpeg(90))])

    assert response.status_code == 200, response.text
    body = response.json()
    assert sorted(d["name"] for d in body["documents"]) == ["IMG_0001.jpg", "IMG_0001.jpg", "IMG_0002.jpg"]
    assert len({d["id"] for d in body["documents"]}) == 3
    assert body["failed"] == {}
    assert sorted(d.name for d in db.all(Document) if d.name.startswith("IMG_")) == ["IMG_0001.jpg", "IMG_0001.jpg", "IMG_0002.jpg"]


def test_names_that_differ_only_in_case_both_import(db, client):
    body = _drop(client, [("a.jpg", _jpeg(10)), ("A.JPG", _jpeg(200))]).json()
    assert sorted(d["name"] for d in body["documents"]) == ["A.JPG", "a.jpg"]


def test_two_images_of_one_name_and_a_layout_file_of_that_name_are_two_pages_and_one_unpaired_entry(db, client):
    body = _drop(client, [
        ("ELIT_WAN_00130_001r.jpg", _jpeg(10)),
        ("ELIT_WAN_00130_001r.jpg", _jpeg(200)),
        ("ELIT_WAN_00130_001r.xml", ALTO.read_bytes()),
    ]).json()

    names = sorted(d["name"] for d in body["documents"])
    assert names == ["ELIT_WAN_00130_001r.jpg", "ELIT_WAN_00130_001r.jpg", "ELIT_WAN_00130_001r.xml"], names
    assert body["imported_as_passes"] == []
    assert list(body["unpaired"]) == ["ELIT_WAN_00130_001r.xml"]
    assert "2 images" in body["unpaired"]["ELIT_WAN_00130_001r.xml"]
    image_ids = {d["id"] for d in body["documents"] if d["name"].endswith(".jpg")}
    assert not [p for p in db.all(SegmentPass) if p.document_id in image_ids]


def test_a_layout_file_beside_one_image_of_its_name_still_pairs(db, client):
    body = _drop(client, [("ELIT_WAN_00130_001r.jpg", _jpeg(10)), ("ELIT_WAN_00130_001r.xml", ALTO.read_bytes()),
                          ("x.jpg", _jpeg(50)), ("x.jpg", _jpeg(60))]).json()
    assert body["imported_as_passes"] == ["ELIT_WAN_00130_001r.xml"]
    assert body["unpaired"] == {}


def test_import_dropped_set_is_gone():
    from fichero_server.api.routes.document import documents

    assert not hasattr(documents, "import_dropped_set")


def test_a_layout_file_that_names_its_image_pairs_with_that_image(db, client):
    body = _drop(client, [("ELIT_WAN_00130_001r.xml", ALTO.read_bytes()), ("other.jpg", _jpeg(50)),
                          ("ELIT_WAN_00130_001r.jpg", _jpeg(10))]).json()
    assert body["imported_as_passes"] == ["ELIT_WAN_00130_001r.xml"]
    ids = {d["name"]: d["id"] for d in body["documents"]}
    assert sorted(ids) == ["ELIT_WAN_00130_001r.jpg", "other.jpg"]
    holders = {p.document_id for p in db.all(SegmentPass)}
    assert ids["ELIT_WAN_00130_001r.jpg"] in holders
    assert ids["other.jpg"] not in holders


def test_a_layout_file_that_names_twin_images_inside_pairs_with_neither(db, client):
    """The layout file's own name matches no image; the image it names inside is in the drop twice."""
    body = _drop(client, [("ELIT_WAN_00130_001r.jpg", _jpeg(10)), ("ELIT_WAN_00130_001r.jpg", _jpeg(200)),
                          ("layout-of-a-page.xml", ALTO.read_bytes())]).json()

    assert body["imported_as_passes"] == []
    assert list(body["unpaired"]) == ["layout-of-a-page.xml"]
    assert "2 images" in body["unpaired"]["layout-of-a-page.xml"]
    image_ids = {d["id"] for d in body["documents"] if d["name"].endswith(".jpg")}
    assert len(image_ids) == 2
    assert not [p for p in db.all(SegmentPass) if p.document_id in image_ids]


def _drop_folder(client, files: list[tuple[str, bytes]]):
    return client.post(
        "/api/documents/import-batch",
        files=[("files", (name, data, "application/octet-stream")) for name, data in files],
    )


def test_an_uploaded_folder_keeps_its_folders_and_same_named_files_in_different_folders(db, client):
    """#4579: a remote folder drop equals a local one: folder rows, and `a/p.jpg` beside `b/p.jpg`."""
    response = _drop_folder(client, [("Box/a/p.jpg", _jpeg(10)), ("Box/b/p.jpg", _jpeg(200)), ("Box/top.jpg", _jpeg(90))])

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["folder_id"]
    top = db.get(Document, body["folder_id"])
    assert top.name == "Box"
    names = {d.id: d.name for d in db.all(Document)}
    assert sorted(n for n in names.values() if n.endswith(".jpg")) == ["p.jpg", "p.jpg", "top.jpg"]
    folders = {d.name: d for d in db.all(Document) if d.name in ("a", "b")}
    assert set(folders) == {"a", "b"}
    assert all(f.parent_id == top.id for f in folders.values())
    assert {d.parent_id for d in db.all(Document) if d.name == "p.jpg"} == {folders["a"].id, folders["b"].id}


def test_an_uploaded_folder_refuses_a_path_that_climbs_or_is_absolute(db, client):
    for bad in ("Box/../x.jpg", "/etc/x.jpg"):
        assert _drop_folder(client, [(bad, _jpeg(10))]).status_code == 422, bad
    assert _drop_folder(client, [("A/x.jpg", _jpeg(1)), ("B/y.jpg", _jpeg(2))]).status_code == 422
    assert _drop_folder(client, [("A/x.jpg", _jpeg(1)), ("y.jpg", _jpeg(2))]).status_code == 422
