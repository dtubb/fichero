"""A step run on a IIIF folder fetches its pages' images instead of resolving to 0 processable files (#7040).
The pages are by-reference documents (no file, an Image API service); a recorded JPEG answers, nothing is fetched live."""

from __future__ import annotations

from io import BytesIO
from unittest.mock import MagicMock, patch

import pytest
from PIL import Image

from fichero_server.media import iiif_engine
from fichero_server.media.iiif_fetch import PoliteFetcher
from fichero_server.models import DocType, Document

HOST = "https://iiif.archive.example"


def _jpeg() -> bytes:
    buf = BytesIO()
    Image.new("RGB", (240, 360), (230, 225, 210)).save(buf, format="JPEG")
    return buf.getvalue()


def _library(pages):
    folder = Document(id="folder1", name="Volume", doc_type=DocType.folder, metadata={"iiif_source": f"{HOST}/m"})
    by_id = {folder.id: folder, **{p.id: p for p in pages}}
    db = MagicMock()
    db.get.side_effect = lambda _cls, doc_id: by_id.get(doc_id)
    db.query.side_effect = lambda _cls, parent_id=None, **_: pages if parent_id == folder.id else []
    return db


def _pages(count):
    return [
        Document(id=f"page{n}", name=f"f. {n}", doc_type=DocType.page, parent_id="folder1", sequence=n,
                 metadata={"iiif_service": f"{HOST}/img/{n}", "iiif_type": "Canvas"})
        for n in range(count)
    ]


async def _run(db, tmp_path):
    from fichero_server.workflows.tools.sources import files_tool

    with patch("fichero_server.workflows.tools.sources.db_manager") as manager:
        manager.get_database.return_value = db
        return await files_tool({}, {"selected_doc_ids": ["folder1"], "library_path": str(tmp_path / "Lib.fichero")},
                                MagicMock())


@pytest.mark.asyncio
async def test_a_iiif_folder_expands_to_its_pages_each_fetched_once(tmp_path, monkeypatch):
    asked: list[str] = []
    monkeypatch.setattr(iiif_engine, "_FETCHER", PoliteFetcher(get=lambda url, t: asked.append(url) or (200, {}, _jpeg()),
                                                               sleep=lambda s: None))
    db = _library(_pages(3))
    first = await _run(db, tmp_path)
    again = await _run(db, tmp_path)

    assert len(first["files"]) == 3 and all(f.endswith(".jpg") for f in first["files"])
    assert first["files"] == again["files"]
    assert len(asked) == 3 and all("/full/!" in url for url in asked)  # one request per page, none on the second run


@pytest.mark.asyncio
async def test_pages_the_source_does_not_give_hold_the_run_with_a_count(tmp_path, monkeypatch):
    def get(url, timeout):
        return (200, {}, _jpeg()) if "/img/0/" in url else (503, {}, b"")

    monkeypatch.setattr(iiif_engine, "_FETCHER", PoliteFetcher(get=get, sleep=lambda s: None))
    with pytest.raises(ValueError, match=r"2 of 3 pages of this IIIF folder could not be fetched from iiif.archive.example"):
        await _run(_library(_pages(3)), tmp_path)


@pytest.mark.asyncio
async def test_a_iiif_page_selected_directly_is_fetched_at_its_own_size_through_the_paced_fetcher(tmp_path, monkeypatch):
    """#8570: a page picked on its own (not through its folder) has no file but a parent folder; it took the
    parent-file-path branch and resolved to 0 files. It must be fetched like a page met in a folder."""
    from fichero_server.workflows.tools.sources import files_tool

    asked: list[str] = []
    monkeypatch.setattr(iiif_engine, "_FETCHER", PoliteFetcher(get=lambda url, t: asked.append(url) or (200, {}, _jpeg()),
                                                               sleep=lambda s: None))
    db = _library(_pages(3))
    with patch("fichero_server.workflows.tools.sources.db_manager") as manager:
        manager.get_database.return_value = db
        out = await files_tool({}, {"selected_doc_ids": ["page1"], "library_path": str(tmp_path / "Lib.fichero")}, MagicMock())

    assert len(out["files"]) == 1 and out["files"][0].endswith(".jpg")
    assert len(asked) == 1 and asked[0].startswith(f"{HOST}/img/1/full/!")
