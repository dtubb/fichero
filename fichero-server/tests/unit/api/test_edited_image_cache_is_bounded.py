"""An edited page keeps one cached picture: a later saved edit removes the earlier one (#6834).

Spec: docs/contributor_manual/specs/importer/importer.md -- `importer.scale.edited-image-cache-is-bounded`.
"""

from __future__ import annotations

from datetime import timedelta

from PIL import Image

from fichero_server.db.storage import resolve_edited_source
from fichero_server.models import Document, FileType, ImageEditChain


def _crop(width: int) -> list[dict]:
    return [{"op": "crop", "page": 1, "params": {"left": 0, "top": 0, "width": width, "height": 10}}]


def test_three_edits_leave_one_cached_file(db):
    source = db.path.parent / "files" / "source.png"
    source.parent.mkdir(exist_ok=True)
    Image.new("RGB", (20, 10), "red").save(source)
    doc = Document(name="source.png", path=str(source), file_type=FileType.image)
    db.save(doc)
    chain = ImageEditChain(document_id=doc.id, operations=_crop(8))
    db.save(chain)

    for width in (8, 6, 4):
        chain = next(iter(db.query(ImageEditChain, document_id=doc.id)))
        chain.operations = _crop(width)
        chain.updated_at = chain.updated_at + timedelta(seconds=width)
        db.save(chain)
        made = resolve_edited_source(doc, db)
        assert Image.open(made).size == (width, 10)

    cached = list((db.path.parent / "storage" / "edited" / doc.id[:2]).glob(f"{doc.id}__p1__*.png"))
    assert cached == [made]
