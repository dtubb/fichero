"""#6019: a thumbnail that was made is found by the next ask (get_thumbnail), and ensure_thumbnail takes the hit path."""

from pathlib import Path

from PIL import Image


def _jpg_doc(db, test_package, tmp_path):
    from fichero_server.importers.ingest import IngestMode, ingest_file

    source = tmp_path / "page.jpg"
    Image.new("RGB", (1600, 1200), "white").save(source, "JPEG")
    return ingest_file(source, mode=IngestMode.LINK, db=db, package_path=Path(test_package),
                       extract_text=False, auto_embed=False)


def test_a_made_thumbnail_is_found_next_time(db, test_package, tmp_path):
    from fichero_server.db.storage import ensure_thumbnail, get_thumbnail

    doc = _jpg_doc(db, test_package, tmp_path)
    package = Path(test_package)
    made = ensure_thumbnail(doc, package_path=package, db=db)
    assert made is not None
    assert get_thumbnail(doc, package_path=package, db=db) == made, "the hit-check does not find what was just made"
    mtime = made.stat().st_mtime_ns
    assert ensure_thumbnail(doc, package_path=package, db=db) == made
    assert made.stat().st_mtime_ns == mtime, "the second ask rewrote the thumbnail"


def test_an_alias_that_vanishes_between_the_exists_check_and_the_stat_is_a_miss_not_a_500(db, test_package, tmp_path, monkeypatch):
    """#8413: `alias_path.exists() and alias_path.stat()` raised FileNotFoundError when a sweep removed the alias between the two."""
    from fichero_server.db.storage import _resolve_thumbnail_cache_candidate, _thumb_path, ensure_thumbnail

    doc = _jpg_doc(db, test_package, tmp_path)
    package = Path(test_package)
    made = ensure_thumbnail(doc, package_path=package, db=db)
    assert made is not None
    alias = _thumb_path(doc.id, package)
    made.unlink(missing_ok=True)
    alias.unlink(missing_ok=True)
    real_exists = Path.exists
    monkeypatch.setattr(Path, "exists", lambda self, **kw: True if self == alias else real_exists(self, **kw))

    cache, _alias, _source, _ns = _resolve_thumbnail_cache_candidate(doc, package, db)

    assert cache is None, "a vanished alias is not adopted; the thumbnail is made again"
