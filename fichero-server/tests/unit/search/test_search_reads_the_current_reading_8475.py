"""The search index follows a page's current reading (#8475, `search.reads-the-current-reading`): a new reading made current
is what a keyword search finds, and the words of the reading it replaced stop matching."""

from __future__ import annotations

from unittest.mock import patch

from fichero_server.db import Database
from fichero_server.models import DocType, Document, FileType

_OLD_READING = "The notary recorded the sale of a house to Bartolomeo, witness crescentijs of the ward. "
_NEW_READING = "The notary recorded the sale of a house to Bartolomeo, witness crescentiis of the ward. "


def _stub_vectors(texts, *, role="passage"):
    return [[1.0, 0.0, 0.0, 0.0]] * len(texts)


def _found(db: Database, word: str) -> list[str]:
    results, _total, _stats = db.search(word, limit=10, search_type="fulltext")
    return sorted(r.document_id for r in results)


def _embedded_page(tmp_path, text: str) -> tuple[Database, Document]:
    db = Database(tmp_path / "current_reading.duckdb")
    page = Document(
        id="page-1", name="page-1", doc_type=DocType.page, file_type=FileType.image, sequence=0, page_content=text,
    )
    db.save_many([page], new=True)
    with patch.object(db, "_embed_texts", side_effect=_stub_vectors):
        db.embed_many([page])
    return db, page


def test_a_word_only_in_the_new_reading_is_found_and_the_old_one_is_not(tmp_path) -> None:
    db, page = _embedded_page(tmp_path, _OLD_READING)
    assert _found(db, "crescentijs") == ["page-1"]

    page.page_content = _NEW_READING  # a new reading made current: the page's text is what it says now
    db.save(page)

    assert _found(db, "crescentiis") == ["page-1"]
    assert _found(db, "crescentijs") == []
    db.close()


def test_the_new_reading_stays_found_once_it_is_embedded_again(tmp_path) -> None:
    db, page = _embedded_page(tmp_path, _OLD_READING)
    page.page_content = _NEW_READING
    db.save(page)
    with patch.object(db, "_embed_texts", side_effect=_stub_vectors):
        db.embed_many([page])

    assert _found(db, "crescentiis") == ["page-1"]
    assert _found(db, "crescentijs") == []
    db.close()
