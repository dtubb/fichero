"""#2507: a failed source-save during document-fetch must surface, not be masked.

execute_document_fetch fetched a URL and optionally saved it as a Layer-1
source. The save was wrapped in `except Exception: pass`, so a DB-write failure
left source_id=None while the response still said success with no error — the
caller believed the page was saved when it wasn't. The fix logs loudly and
reports the save failure in the response error.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

from tests.pdf_builder import Page, Run, make_pdf
import pytest

from fichero_server.models import DocType, Document


@pytest.fixture(autouse=True)
def _temp_dir_is_an_import_root(monkeypatch):
    """A saved page is staged in the temp dir and checked against the import roots; a test run's is not one by default."""
    import os
    import tempfile

    monkeypatch.setenv(
        "FICHERO_LIBRARY_ALLOWED_ROOTS",
        os.pathsep.join(p for p in (os.environ.get("FICHERO_LIBRARY_ALLOWED_ROOTS", ""), tempfile.gettempdir()) if p),
    )


class _FakeResp:
    text = "<title>Example</title><body>hi</body>"
    headers = {"content-type": "text/html"}


def _pdf_bytes(pages: list[str]) -> bytes:
    import tempfile
    from pathlib import Path

    with tempfile.TemporaryDirectory() as tmp:
        return make_pdf(Path(tmp) / "f.pdf", [Page(runs=[Run(72, 72, text)]) for text in pages]).read_bytes()


def _patch_fetch_ok():
    """Bypass SSRF gates + the real HTTP GET so only the save path is exercised."""
    return [
        patch(
            "fichero_server.api.routes.research.tools._is_sandbox_violation",
            AsyncMock(return_value=False),
        ),
        patch(
            "fichero_server.api.routes.research.tools._is_safe_url",
            AsyncMock(return_value=(True, "")),
        ),
        patch(
            "fichero_server.api.routes.research.tools._safe_http_get",
            AsyncMock(return_value=_FakeResp()),
        ),
    ]


def test_save_failure_is_reported_not_silently_swallowed(client, db, monkeypatch):
    real_save = db.save

    def _failing_save(obj, *a, **k):
        # Only the fetched web-page source save blows up; everything else real.
        if isinstance(obj, Document) and obj.doc_type == DocType.file:
            raise RuntimeError("disk full")
        return real_save(obj, *a, **k)

    monkeypatch.setattr(db, "save", _failing_save)

    ctxs = _patch_fetch_ok()
    for c in ctxs:
        c.start()
    try:
        r = client.post(
            "/api/research/tools/document-fetch",
            json={"url": "https://example.com", "project_id": "p1", "create_as_source": True},
        )
    finally:
        for c in ctxs:
            c.stop()

    assert r.status_code == 200
    data = r.json()
    # Fetch still succeeded...
    assert data["success"] is True
    # ...but the save failure is surfaced, not masked.
    assert data["source_id"] is None
    assert data["error"] and "failed to save as source" in data["error"]


def test_successful_save_has_no_error(client, db):
    ctxs = _patch_fetch_ok()
    for c in ctxs:
        c.start()
    try:
        r = client.post(
            "/api/research/tools/document-fetch",
            json={"url": "https://example.com", "project_id": "p1", "create_as_source": True},
        )
    finally:
        for c in ctxs:
            c.stop()

    assert r.status_code == 200
    data = r.json()
    assert data["success"] is True
    assert data["source_id"]  # a real id
    assert data["error"] is None


def test_browser_save_pdf_imports_document_and_page_children(client, db):
    pdf_bytes = _pdf_bytes(["Marshall went to Istmina.", "Page two."])

    class _PdfResp:
        content = pdf_bytes
        headers = {"content-type": "application/pdf"}

    ctxs = [
        patch(
            "fichero_server.api.routes.research.tools._is_sandbox_violation",
            AsyncMock(return_value=False),
        ),
        patch(
            "fichero_server.api.routes.research.tools._is_safe_url",
            AsyncMock(return_value=(True, "")),
        ),
        patch(
            "fichero_server.api.routes.research.tools._safe_http_get",
            AsyncMock(return_value=_PdfResp()),
        ),
    ]
    for c in ctxs:
        c.start()
    try:
        r = client.post(
            "/api/research/tools/browser-save",
            json={
                "url": "https://example.com/archive/book.pdf",
                "project_id": "project-1",
            },
        )
    finally:
        for c in ctxs:
            c.stop()

    assert r.status_code == 200
    data = r.json()
    assert data["success"] is True
    assert data["document_name"] == "book.pdf"
    parent = db.get(Document, data["document_id"])
    assert parent is not None
    assert parent.file_type.value == "pdf"
    assert parent.metadata["source_url"] == "https://example.com/archive/book.pdf"
    children = db.query(Document, parent_id=parent.id, doc_type=DocType.page)
    assert [child.sequence for child in children] == [1, 2]


def test_browser_save_goes_through_the_one_file_body(client, db, monkeypatch):
    """The save calls `import_file_impl`: the import-root check runs on the staged path and the name is the
    URL's, not the temp name."""
    from fichero_server.api.routes.ingest import core

    checked: list[str] = []
    real_check = core._validate_ingest_path
    monkeypatch.setattr(core, "_validate_ingest_path", lambda raw: (checked.append(raw), real_check(raw))[1])

    class _PdfResp:
        content = _pdf_bytes(["One."])
        headers = {"content-type": "application/pdf"}

    ctxs = [
        patch("fichero_server.api.routes.research.tools._is_sandbox_violation", AsyncMock(return_value=False)),
        patch("fichero_server.api.routes.research.tools._is_safe_url", AsyncMock(return_value=(True, ""))),
        patch("fichero_server.api.routes.research.tools._safe_http_get", AsyncMock(return_value=_PdfResp())),
    ]
    for c in ctxs:
        c.start()
    try:
        r = client.post(
            "/api/research/tools/browser-save",
            json={"url": "https://example.com/archive/one.pdf", "project_id": "p1"},
        )
    finally:
        for c in ctxs:
            c.stop()

    assert r.json()["success"] is True, r.text
    assert r.json()["document_name"] == "one.pdf"
    assert len(checked) == 1 and "fichero_browser_save" in checked[0]


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
