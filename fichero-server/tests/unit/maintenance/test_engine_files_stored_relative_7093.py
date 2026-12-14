"""#7093: a rendition the engine makes is stored relative to its package, so a copied or moved project finds it."""
from __future__ import annotations

from fichero_server.models import DocType, Document, FileType


def test_a_rendition_the_engine_makes_is_stored_package_relative(db, test_package, tmp_path):
    """WHY: the band's crop and a segment's picture were stored by absolute path, so a moved package lost them."""
    from PIL import Image

    from fichero_server.db.document_paths import package_file
    from fichero_server.media.region_crops import materialize_region_crop
    from fichero_server.models.anchors import NodeRegion

    source = tmp_path / "page.png"
    Image.new("RGB", (40, 80), "white").save(source)
    page = Document(name="page", path=str(source), doc_type=DocType.file, file_type=FileType.image)
    db.save(page)
    entry = Document(name="entry", parent_id=page.id, path=str(source), region_in_parent=NodeRegion(rect=[0.0, 0.0, 1.0, 0.5]))
    db.save(entry)

    rendition = materialize_region_crop(db, entry, test_package)

    assert rendition.path.startswith("files/")
    assert package_file(test_package, rendition.path).is_file()
