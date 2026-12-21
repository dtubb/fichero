from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

import httpx
from typer.testing import CliRunner

from fichero_cli import __main__ as cli
from fichero_cli import FicheroClient
from fichero_server.db import db_manager
from fichero_server.llm import LLMConfig
from fichero_server.models import DocType, Document, FileType
from tests.pdf_writer import PdfPage, write_pdf
from fichero_server.workflows.tools.split_chapters import (
    ChapterRange,
    PdfPageText,
    _heading_starts_from_pages,
    detect_chapter_ranges,
    split_chapters,
    split_pdf_into_chapter_documents,
)


def test_detect_chapter_ranges_uses_pdf_outline(tmp_path: Path):
    pdf_path = tmp_path / "book.pdf"
    _write_pdf(
        pdf_path,
        pages=[
            ("Chapter 1", "Opening text"),
            ("Body", "More text"),
            ("Chapter 2", "Second text"),
            ("Body", "The end"),
        ],
        toc=[[1, "Chapter 1", 1], [1, "Chapter 2", 3]],
    )

    ranges = detect_chapter_ranges(pdf_path)

    assert ranges == [
        ChapterRange("Chapter 1", 1, 2, "outline"),
        ChapterRange("Chapter 2", 3, 4, "outline"),
    ]


def test_the_outline_and_page_count_are_read_without_pymupdf(tmp_path: Path, monkeypatch):
    """The chapter ranges come from the outline and the page count, read through pypdfium2 (#4609): PyMuPDF is not
    importable once the file is written."""
    pdf_path = tmp_path / "book.pdf"
    _write_pdf(
        pdf_path,
        pages=[("Chapter 1", "Opening"), ("Body", "More"), ("Chapter 2", "Second"), ("Body", "The end")],
        toc=[[1, "Chapter 1", 1], [2, "A section", 2], [1, "Chapter 2", 3]],
    )
    monkeypatch.setitem(sys.modules, "fitz", None)
    monkeypatch.setitem(sys.modules, "pymupdf", None)

    assert detect_chapter_ranges(pdf_path) == [
        ChapterRange("Chapter 1", 1, 1, "outline"),
        ChapterRange("A section", 2, 2, "outline"),
        ChapterRange("Chapter 2", 3, 4, "outline"),
    ]


def test_a_large_heading_starts_a_chapter_without_pymupdf(tmp_path: Path, monkeypatch):
    """With no outline, a page's text and its large top line are read through pypdfium2 (#4609)."""
    pdf_path = tmp_path / "book.pdf"
    write_pdf(pdf_path, [
        PdfPage(texts=[(72, 72, heading, 24)] * bool(heading)
                + [(72, 300 + 20 * row, f"body line {row} of the page", 11) for row in range(4)])
        for heading in ("The Beginning", None, "The Next Part")
    ])
    monkeypatch.setitem(sys.modules, "fitz", None)
    monkeypatch.setitem(sys.modules, "pymupdf", None)

    assert detect_chapter_ranges(pdf_path) == [
        ChapterRange("The Beginning", 1, 2, "large_heading"),
        ChapterRange("The Next Part", 3, 3, "large_heading"),
    ]


def test_the_chapter_split_reads_each_pages_text_as_the_import_does(tmp_path: Path):
    """Without an outline, each page's text comes from `PdfPages.text`, the import's reader (#4609): the drawn double
    space in "gamma  delta" reads as one."""
    from fichero_server.workflows.tools.split_chapters import _page_texts_from_pdf

    pdf_path = write_pdf(tmp_path / "spaced.pdf", [PdfPage(texts=[(72, 100, "gamma  delta")])])
    assert [page.text for page in _page_texts_from_pdf(pdf_path)] == ["gamma delta"]


def test_heading_heuristic_detects_chapter_and_roman_starts():
    pages = [
        PdfPageText(1, "preface", ("Preface",)),
        PdfPageText(2, "one", ("CHAPTER I", "The Beginning")),
        PdfPageText(3, "body", ("Body text",)),
        PdfPageText(4, "two", ("II", "The Next Part")),
    ]

    starts = _heading_starts_from_pages(pages)

    assert starts == [("CHAPTER I", 2, "heading"), ("II", 4, "heading")]


def test_split_pdf_into_chapter_documents_persists_and_replaces(tmp_path: Path):
    package_path = tmp_path / "book.fichero"
    (package_path / "lance").mkdir(parents=True)
    (package_path / "storage").mkdir()
    db = db_manager.get_database(package_path)

    pdf_path = tmp_path / "source.pdf"
    _write_pdf(
        pdf_path,
        pages=[
            ("Chapter 1", "Opening text"),
            ("Body", "More text"),
            ("Chapter 2", "Second text"),
        ],
        toc=[[1, "Chapter 1", 1], [1, "Chapter 2", 3]],
    )
    source_doc = Document(
        id="book-doc",
        name="source.pdf",
        path=str(pdf_path),
        doc_type=DocType.file,
        file_type=FileType.pdf,
    )
    db.save(source_doc)

    chapters = split_pdf_into_chapter_documents(db, source_doc)

    assert [doc.name for doc in chapters] == [
        "source.pdf - Chapter 1",
        "source.pdf - Chapter 2",
    ]
    assert chapters[0].doc_type == DocType.group
    assert chapters[0].parent_id == source_doc.id
    assert chapters[0].metadata["page_range"] == {"start": 1, "end": 2}
    assert chapters[0].metadata["basis"] == "outline"
    assert "Opening text" in (chapters[0].page_content or "")

    repeat = split_pdf_into_chapter_documents(db, source_doc)
    children = [
        doc
        for doc in db.query(Document, parent_id=source_doc.id)
        if doc.metadata.get("split_chapters_tool")
    ]
    assert len(repeat) == 2
    assert len(children) == 2


def test_split_chapters_workflow_tool_persists_from_selected_doc(tmp_path: Path):
    package_path = tmp_path / "book.fichero"
    (package_path / "lance").mkdir(parents=True)
    (package_path / "storage").mkdir()
    db = db_manager.get_database(package_path)

    pdf_path = tmp_path / "source.pdf"
    _write_pdf(
        pdf_path,
        pages=[("Chapter 1", "A"), ("Chapter 2", "B")],
        toc=[[1, "Chapter 1", 1], [1, "Chapter 2", 2]],
    )
    source_doc = Document(
        id="book-doc",
        name="source.pdf",
        path=str(pdf_path),
        doc_type=DocType.file,
        file_type=FileType.pdf,
    )
    db.save(source_doc)

    result = asyncio.run(
        split_chapters(
            inputs={},
            state={"library_path": str(package_path), "selected_doc_ids": ["book-doc"]},
            llm_config=LLMConfig(provider="openai", model="gpt-4o"),
        )
    )

    assert result["count"] == 2
    assert "source.pdf - Chapter 1" in result["text"]
    assert len(db.query(Document, parent_id=source_doc.id)) == 2


def test_client_split_chapters_runs_default_workflow():
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if request.url.path == "/api/workflows":
            return httpx.Response(
                200,
                # The real /api/workflows serves a full WorkflowResponse,
                # including the engine's run-eligibility answers (#3804).
                json={
                    "items": [
                        {
                            "id": "wf-split",
                            "name": "Split Chapters",
                            "description": "",
                            "provider": "",
                            "model": "",
                            "format": "nodes",
                            "nodes": [],
                            "edges": [],
                            "folder_path": "/",
                            "sort_order": 0,
                            "direct_runnable": True,
                        }
                    ]
                },
            )
        payload = json.loads(request.content)
        assert payload["workflow_id"] == "wf-split"
        assert payload["inputs"] == {"selected_doc_ids": ["doc-1"]}
        return httpx.Response(
            202,
            json={
                "thread_id": "thread-1",
                "workflow_id": "wf-split",
                "workflow_name": "Split Chapters",
                "status": "accepted",
                "stream_url": "/stream/thread-1",
            },
        )

    client = FicheroClient(
        base_url="http://test",
        token="token",
        library_path="/tmp/Lib.fichero",
        transport=httpx.MockTransport(handler),
    )
    result = client.split_chapters("doc-1")

    assert result.thread_id == "thread-1"
    assert [request.url.path for request in seen] == [
        "/api/workflows",
        "/api/workflow-execution/execute",
    ]


def test_docs_split_chapters_command_uses_client(monkeypatch):
    class FakeClient:
        calls: list[tuple[str, str]] = []

        def __init__(self, **kwargs):
            self.kwargs = kwargs

        def __enter__(self):
            return self

        def __exit__(self, *_exc):
            return False

        def split_chapters(self, doc_id: str) -> dict[str, str]:
            self.calls.append(("split_chapters", doc_id))
            return {"thread_id": "thread-1", "status": "accepted"}

    monkeypatch.setattr(cli, "FicheroClient", FakeClient)
    result = CliRunner().invoke(cli.app, ["docs", "split-chapters", "doc-1"])

    assert result.exit_code == 0
    assert FakeClient.calls == [("split_chapters", "doc-1")]


def _write_pdf(
    path: Path,
    *,
    pages: list[tuple[str, str]],
    toc: list[list[object]] | None = None,
) -> None:
    write_pdf(path, [PdfPage(texts=[(72, 72, heading, 20), (72, 110, body, 11)]) for heading, body in pages], toc=toc)


def test_split_chapters_resolves_a_library_relative_path(tmp_path: Path):
    """#4345: COPY-ingested docs store ``files/<name>.pdf``, not an absolute
    path. Opening the stored path directly only worked when the engine's CWD
    happened to be the library root — the live lane hit
    "no such file: 'files/test-doc-fixture-pdf.pdf'"."""
    package_path = tmp_path / "book.fichero"
    (package_path / "lance").mkdir(parents=True)
    (package_path / "storage").mkdir()
    (package_path / "files").mkdir()
    db = db_manager.get_database(package_path)

    _write_pdf(
        package_path / "files" / "book.pdf",
        pages=[("Chapter 1", "A"), ("Chapter 2", "B")],
        toc=[[1, "Chapter 1", 1], [1, "Chapter 2", 2]],
    )
    source_doc = Document(
        id="relative-book-doc",
        name="book.pdf",
        path="files/book.pdf",
        doc_type=DocType.file,
        file_type=FileType.pdf,
    )
    db.save(source_doc)

    chapters = split_pdf_into_chapter_documents(db, source_doc)

    assert [doc.metadata["chapter_title"] for doc in chapters] == [
        "Chapter 1",
        "Chapter 2",
    ]


def test_split_chapters_raises_when_the_source_pdf_cannot_be_resolved(tmp_path: Path):
    """An unresolvable path fails loudly instead of falling back to the raw
    stored string and surfacing as an opaque PDF-library error."""
    import pytest

    package_path = tmp_path / "book.fichero"
    (package_path / "lance").mkdir(parents=True)
    (package_path / "storage").mkdir()
    db = db_manager.get_database(package_path)

    source_doc = Document(
        id="missing-book-doc",
        name="gone.pdf",
        path="files/gone.pdf",
        doc_type=DocType.file,
        file_type=FileType.pdf,
    )
    db.save(source_doc)

    with pytest.raises(FileNotFoundError) as excinfo:
        split_pdf_into_chapter_documents(db, source_doc)

    assert "files/gone.pdf" in str(excinfo.value)
    assert "missing-book-doc" in str(excinfo.value)
