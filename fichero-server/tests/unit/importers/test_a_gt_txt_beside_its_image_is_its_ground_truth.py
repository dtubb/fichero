"""A `NAME.gt.txt` beside its image `NAME.*` is that image's ground-truth transcription (#9509).

WHY: Kraken-style ground truth sets (CATMuS Medieval, Riksarkivet Fraktur, OpenPecha Betsug
Tibetan) lay out `0000.jpg` + `0000.gt.txt`. Before this, the `.gt.txt` stem `0000.gt` matched no
image, so every transcript imported as a document of its own: 100 lines gave 203 documents, and
the report named nothing as unpaired. The `.gt` is part of the suffix, not the stem.
"""

from __future__ import annotations

import io
import os
import tempfile
from pathlib import Path

import fichero_server.api.routes.ingest  # noqa: F401  (registers import.folder)
from fichero_server.actions.registry import ActionContext, registry
from fichero_server.api.routes.document.segment_readings import document_text
from fichero_server.importers.interchange_pairing import plan_pairs
from fichero_server.models import Document
from fichero_server.models.segments import SegmentPass

LINES = {
    "0000": "ein lantz vnd ſein wort",
    "0001": "der herr ſprach zu im",
    "0002": "vnd ſie ſchwiegen alle",
}


def _jpeg(size=(400, 60)) -> bytes:
    from PIL import Image

    buffer = io.BytesIO()
    Image.new("L", size, 255).save(buffer, format="JPEG")
    return buffer.getvalue()


def _drop(db, folder: Path) -> dict:
    ctx = ActionContext(actor="historian", library_path=str(Path(db.path).parent), is_bootstrap=True)
    return registry.invoke(db, "import.folder", {"path": str(folder)}, ctx).result


def _assert_three_pages_with_their_text(db) -> None:
    documents = [d for d in db.all(Document) if d.name.endswith(".jpg")]
    # Exactly the three pages: no `.gt.txt` is a document of its own (folders are not counted here).
    assert not [d for d in db.all(Document) if d.name.endswith(".txt")]
    assert sorted(d.name for d in documents) == [f"{stem}.jpg" for stem in LINES]
    for stem, text in LINES.items():
        [page] = [d for d in documents if d.name == f"{stem}.jpg"]
        assert text in document_text(db, page.id).text
    # Each transcript is a ground-truth pass on its own image.
    passes = [p for p in db.all(SegmentPass) if p.ground_truth]
    assert sorted(db.get(Document, p.document_id).name for p in passes) == [f"{stem}.jpg" for stem in LINES]


def test_three_gt_pairs_in_a_folder_import_as_three_pages_with_their_text(db, tmp_path, monkeypatch):
    # The folder import refuses a path outside an allowed root; the temp folder is one for this test.
    roots = [os.environ.get("FICHERO_LIBRARY_ALLOWED_ROOTS", ""), str(tmp_path), str(tmp_path.resolve())]
    monkeypatch.setenv("FICHERO_LIBRARY_ALLOWED_ROOTS", os.pathsep.join(r for r in roots if r))
    folder = tmp_path / "lines"
    folder.mkdir()
    for stem, text in LINES.items():
        (folder / f"{stem}.jpg").write_bytes(_jpeg())
        (folder / f"{stem}.gt.txt").write_text(text + "\n", encoding="utf-8")

    result = _drop(db, folder)

    assert sorted(result["interchange"]["imported_as_passes"]) == sorted(f"{stem}.gt.txt" for stem in LINES)
    assert result["interchange"]["unpaired"] == {}
    _assert_three_pages_with_their_text(db)


def test_three_gt_pairs_dropped_together_import_as_three_pages_with_their_text(client, db, tmp_path, monkeypatch):
    # The library lives under tmp_path, and the staged upload under the temp dir: the engine opens only allowed roots.
    roots = [os.environ.get("FICHERO_LIBRARY_ALLOWED_ROOTS", ""), str(tmp_path), str(tmp_path.resolve()), tempfile.gettempdir()]
    monkeypatch.setenv("FICHERO_LIBRARY_ALLOWED_ROOTS", os.pathsep.join(r for r in roots if r))
    files = []
    for stem, text in LINES.items():
        files.append(("files", (f"{stem}.jpg", _jpeg(), "image/jpeg")))
        files.append(("files", (f"{stem}.gt.txt", (text + "\n").encode("utf-8"), "text/plain")))

    r = client.post("/api/documents/import-batch", files=files)

    assert r.status_code in (200, 201), r.text
    body = r.json()
    assert sorted(body["imported_as_passes"]) == sorted(f"{stem}.gt.txt" for stem in LINES)
    assert body["unpaired"] == {}
    _assert_three_pages_with_their_text(db)


def test_a_gt_txt_pairs_with_the_image_of_its_stem_whatever_the_image_suffix(tmp_path):
    image = tmp_path / "0000.tif"
    image.write_bytes(b"not read here")
    gt = tmp_path / "0000.gt.txt"
    gt.write_text(LINES["0000"] + "\n", encoding="utf-8")

    plan = plan_pairs([image, gt])

    assert plan.pairs == {gt: image}
    assert plan.formats == {gt: "plain-text"}
