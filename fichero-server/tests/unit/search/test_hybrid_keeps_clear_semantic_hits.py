"""Hybrid keeps a page found by meaning alone when its cosine stands clear of the project's own noise level, under
the keyword pages (#6787, `search.hybrid.meaning-survives-a-weak-keyword-hit`,
`search.hybrid.floor-is-the-projects-own`).

The query vector is [1, 0, 0, 0]; a page's vector is built from the cosine the test wants it to have.
"""

from __future__ import annotations

import math
from unittest.mock import patch

from fichero_server.db import Database
from fichero_server.models import DocType, Document, FileType

_QUERY = "who sold the land by the river"
_KEYWORD_PAGE = "The river was low in the spring and the cart crossed it twice."
_DEED = "Escritura de venta de un solar junto al rio, otorgada ante el escribano."
_NOISE = "Cuenta de gastos del mes, pagados en plata a los peones de la hacienda."


def _vector(cos: float) -> list[float]:
    return [cos, math.sqrt(1.0 - cos * cos), 0.0, 0.0]


def _build(tmp_path, noise_cosine: float, deed_cosine: float = 0.85) -> Database:
    db = Database(tmp_path / "hybrid.duckdb")
    texts = {"keyword": _KEYWORD_PAGE, "deed": _DEED}
    texts.update({f"noise{i:02d}": _NOISE + f" Folio {i}." for i in range(30)})
    pages = [
        Document(
            id=page_id, name=page_id, doc_type=DocType.page, file_type=FileType.image,
            sequence=i, page_content=text,
        )
        for i, (page_id, text) in enumerate(texts.items())
    ]
    db.save_many(pages, new=True)
    cosines = {"keyword": 0.60, "deed": deed_cosine}

    def _vectors(ts: list[str], *, role: str = "passage") -> list[list[float]]:
        out = []
        for t in ts:
            if t.startswith(_KEYWORD_PAGE[:20]):
                out.append(_vector(cosines["keyword"]))
            elif t.startswith(_DEED[:20]):
                out.append(_vector(cosines["deed"]))
            else:
                out.append(_vector(noise_cosine))
        return out

    with patch.object(db, "_embed_texts", side_effect=_vectors):
        db.embed_many(pages)
    return db


def _hybrid(db: Database) -> list[str]:
    with patch.object(db, "_embed_text", return_value=[1.0, 0.0, 0.0, 0.0]):
        results, _total, _stats = db.search(_QUERY, limit=10, search_type="hybrid", min_score=0.55)
    return [r.document_id for r in results]


def test_a_clear_meaning_only_page_stays_under_the_keyword_page(tmp_path) -> None:
    db = _build(tmp_path, noise_cosine=0.69)

    assert _hybrid(db) == ["keyword", "deed"]
    db.close()


def test_a_page_not_clear_of_the_projects_noise_is_not_shown(tmp_path) -> None:
    db = _build(tmp_path, noise_cosine=0.86)

    assert _hybrid(db) == ["keyword"]
    db.close()


def test_the_same_cosine_is_kept_or_dropped_by_the_projects_own_noise(tmp_path) -> None:
    (tmp_path / "quiet").mkdir()
    (tmp_path / "loud").mkdir()
    quiet = _build(tmp_path / "quiet", noise_cosine=0.69, deed_cosine=0.80)
    loud = _build(tmp_path / "loud", noise_cosine=0.78, deed_cosine=0.80)

    assert "deed" in _hybrid(quiet)
    assert "deed" not in _hybrid(loud)
    quiet.close()
    loud.close()
