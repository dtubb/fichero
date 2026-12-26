"""#8269: opening Set Up from a library with many pages answers within a second, through the routes the sheet calls."""
from __future__ import annotations

import time

import pytest

from fichero_server.models import DocType, Document, FileType, Status

BUDGET_SECONDS = 1.0
PAGES = 300

ANSWERS = {"purpose": "transcribe", "languages": ["es"], "scripts": ["Latn"], "material": "handwriting",
           "pages": PAGES, "cloud_allowed": False, "ingest_mode": "link"}


@pytest.fixture
def many_pages(db, tmp_path):
    from PIL import Image

    docs = []
    for n in range(PAGES):
        path = tmp_path / f"folio-{n}.png"
        Image.new("RGB", (40, 40), (255, 255, 255)).save(path)
        docs.append(Document(name=path.name, doc_type=DocType.file, file_type=FileType.image, path=str(path),
                             status=Status.completed))
    db.save_many(docs)
    return docs


@pytest.mark.parametrize("route", ["/api/recipes/project", "/api/recipes/project/start"])
def test_the_routes_the_setup_sheet_opens_with_answer_within_the_budget(client, many_pages, route):
    recipe = client.post("/api/recipes/assemble", json={
        "purpose": "transcribe", "languages": ["es"], "scripts": ["Latn"], "mac_memory_gb": 16}).json()
    assert client.put("/api/recipes/project", json={"answers": ANSWERS, "recipe": recipe}).status_code == 200
    started = time.perf_counter()
    r = client.get(route)
    took = time.perf_counter() - started
    assert r.status_code == 200, r.text
    assert took < BUDGET_SECONDS, f"{route} took {took:.2f}s on {PAGES} pages"
