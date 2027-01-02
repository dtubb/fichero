"""PDF page splitting, and the cleanup of a PDF whose page import failed (#9508).

Kept out of ingest.py, which is at its size baseline. ingest.py re-exports these names, so callers and tests keep
importing them from there.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import TYPE_CHECKING, Any

from fichero_server.db.document_teardown import descendant_document_ids, remove_document_subtree
from fichero_server.models import Document, Status

if TYPE_CHECKING:
    from fichero_server.db import Database

logger = logging.getLogger(__name__)


class _KreuzbergUnavailableError(RuntimeError):
    """Kreuzberg is not installed for PDF page extraction."""


class _KreuzbergExtractionError(RuntimeError):
    """Kreuzberg failed while extracting PDF pages."""


def _kreuzberg_pdf_pages(path: Path) -> list[dict[str, Any]]:
    """Extract per-page records from a PDF via Kreuzberg.

    Returns a list of page dicts (``page_number``, ``content``, ``is_blank``,
    …). Missing Kreuzberg and extractor failures raise distinct internal
    errors so callers can surface the real reason instead of collapsing them
    into "no pages" (#3135).
    """
    # GATE FIRST (2026-08-09 freeze root): kreuzberg's sync FFI holds the
    # GIL, so a hanging pdfium bind freezes the WHOLE engine — health goes
    # dark and the watchdog SIGKILLs it. The gate probed PDF extraction in a
    # throwaway subprocess; if that failed, do not gamble the process.
    from fichero_server.loaders.kreuzberg_cache import (
        KreuzbergSubprocessError,
        extract_pdf_pages_subprocess,
        kreuzberg_pdf_usable,
    )

    if not kreuzberg_pdf_usable(logger=logger):
        raise _KreuzbergUnavailableError(
            "pdfium probe failed — kreuzberg disabled for PDFs this run"
        )
    # OUT OF PROCESS (2026-08-10): the in-process extract_file_sync
    # deadlocked the whole engine — its sync FFI holds the GIL while worker
    # callbacks lazily import C extensions (charset_normalizer one
    # faulthandler dump, uuid_utils the next). The child pays for any hang
    # with its own life at the timeout; the engine never stops serving.
    try:
        return extract_pdf_pages_subprocess(path)
    except KreuzbergSubprocessError as exc:
        raise _KreuzbergExtractionError(str(exc)) from exc


def _page_records_have_text(records: list[dict[str, Any]]) -> int:
    """How many of these page records carry non-empty text."""
    return sum(1 for record in records if (record.get("content") or "").strip())


def _choose_pdf_page_records(
    kreuzberg_records: list[dict[str, Any]],
    pdfium_records: list[dict[str, Any]],
    kreuzberg_reason: str = "returned no pages",
) -> tuple[list[dict[str, Any]], str | None]:
    """Pick the usable split, and say when the first extractor failed (#4555).

    "No pages" is not the only way Kreuzberg fails. The shipped app extracts
    its bundled pdfium to ``Data/tmp/kreuzberg-pdfium/`` and dlopens it, which
    Gatekeeper blocks; extraction then returns the right NUMBER of page records
    with EMPTY content. The old gate was ``not page_records``, false in that
    case, so the pdfium fallback never ran: every page was stamped
    ``is_blank: true``, the PDF had no searchable text, and per-page
    transcription had nothing to work from.

    The distinction that must be preserved is a genuine SCAN, which also has no
    text layer and for which ``is_blank: true`` is the correct answer. The two
    are told apart by asking pdfium. Text where Kreuzberg found none means
    Kreuzberg failed; no text from either means the page really is imagery and
    NOTHING should be reported as broken — a warning on every scan trains
    everyone to ignore the warning that matters.

    Returns ``(records, reason)`` where a non-nil ``reason`` is the loud line
    the caller must log.
    """
    kreuzberg_text = _page_records_have_text(kreuzberg_records)
    pdfium_text = _page_records_have_text(pdfium_records)

    if not kreuzberg_records:
        if pdfium_records:
            return pdfium_records, f"Kreuzberg {kreuzberg_reason}"
        return [], None

    if kreuzberg_text > 0:
        return kreuzberg_records, None

    # Kreuzberg returned pages but no text on any of them.
    if pdfium_text > 0:
        return pdfium_records, (
            f"Kreuzberg returned {len(kreuzberg_records)} page(s) with NO text "
            f"on any of them; pdfium recovered text on {pdfium_text}/"
            f"{len(pdfium_records)} page(s)"
        )

    # Both agree: no text layer. That is a fact about the pages, not a defect.
    # Keep Kreuzberg's records — they may carry per-page artifacts pdfium never
    # produced.
    return kreuzberg_records, None


def _descendant_ids_or_none(db: "Database", root_id: str) -> list[str]:
    """The descendants of ``root_id`` for the error path, where a failed read must not replace the original error (#9508)."""
    try:
        return descendant_document_ids(db, root_id)
    except Exception as exc:
        logger.error("Could not list the pages of a failed PDF: %s", exc)
        return []


def discard_failed_pdf(db: "Database", doc: Document, copy: Path | None) -> None:
    """Remove a PDF whose import failed: its pages, everything hanging off them and off it, its row and its library copy (#9508).

    The whole tree goes in one transaction, so a failure part-way leaves it as it was. Then the PDF row is kept and
    marked failed, so its pages still have a parent and no page of a failed file reads as done.
    """
    try:
        with db.transaction():
            remove_document_subtree(db, descendant_document_ids(db, doc.id))
    except Exception as exc:
        logger.error("Could not remove failed PDF %s; marking it failed: %s", doc.name, exc)
        # The rollback keeps the pages the earlier batches committed; none of them may read as done under a failed file.
        for doc_id in _descendant_ids_or_none(db, doc.id):
            page = db.get_committed(Document, doc_id)
            if page is None or page.id == doc.id:
                continue
            page.status = Status.failed
            try:
                db.save(page)
            except Exception as save_exc:
                logger.error("Could not mark page %s failed: %s", page.id, save_exc)
        doc.status = Status.failed
        try:
            db.save(doc)
        except Exception as save_exc:
            logger.error("Could not mark failed PDF %s: %s", doc.name, save_exc)
        return
    if copy is not None:
        try:
            copy.unlink(missing_ok=True)
        except OSError as exc:
            logger.warning("Could not remove copy of failed PDF %s: %s", copy, exc)


def _library_copy_of(db: "Database", doc: Document) -> Path | None:
    """The library copy a COPY or MOVE import stored for ``doc``, when it lies under the library's package (#9508).

    A link or a copy outside the package is not ours to delete; returns None for it.
    """
    if (doc.metadata or {}).get("ingest_mode") not in ("copy", "move") or not doc.path:
        return None
    root = Path(db.path).parent.resolve()
    candidate = Path(doc.path)
    if not candidate.is_absolute():
        candidate = root / candidate
    candidate = candidate.resolve()
    return candidate if candidate.is_relative_to(root) else None


def import_annotations_best_effort(db: "Database", doc: Document, content_path: Path, created_pages: list[Any] | None) -> None:
    """The PDF's own annotation layer survives import (bbox step 3, 2026-08-25): highlights and notes made in Preview or
    Acrobat land as Annotation rows on their page children, with node-frame anchors. Best-effort: a torn /Annots never
    fails the ingest that carries the pages."""
    from fichero_server.importers.pdf_annotations import import_pdf_annotations

    try:
        pages_by_index = {
            index: page for index, page in enumerate(created_pages or []) if not isinstance(page, dict)
        }
        import_pdf_annotations(db, doc, str(content_path), page_children_by_index=pages_by_index)
    except Exception as annot_exc:
        logger.warning("PDF annotation-layer import failed for %s: %s", content_path, annot_exc)


def save_pdf_parent(db: "Database", doc: Document, path: Path) -> None:
    """Save a PDF's parent row marked incomplete until its pages are all committed (#9508).

    A crash before `finish_pdf_pages` leaves the row marked: dedup does not count it, and the next import of the file
    first removes it with its pages.
    """
    stale = db.execute_fetchall(
        "SELECT id FROM documents WHERE json_extract_string(metadata, '$.pages_incomplete') = 'true' "
        "AND json_extract_string(metadata, '$.source_path') = ?",
        [str(path)],
    )
    copies: list[Path] = []
    for (doc_id,) in stale:
        stale_doc = db.get_committed(Document, doc_id)
        copy = _library_copy_of(db, stale_doc) if stale_doc is not None else None
        remove_document_subtree(db, descendant_document_ids(db, doc_id))
        if copy is not None:
            copies.append(copy)
    for copy in copies:
        try:
            copy.unlink(missing_ok=True)
        except OSError as exc:
            logger.warning("Could not remove the copy of an interrupted import %s: %s", copy, exc)
    doc.metadata["pages_incomplete"] = True
    db.save(doc)


def finish_pdf_pages(db: "Database", doc: Document, content_path: Path, created_pages: list[Any] | None) -> None:
    """Import the PDF's annotation layer, then clear the incomplete mark in its own transaction (#9508)."""
    import_annotations_best_effort(db, doc, content_path, created_pages)
    with db.transaction():
        doc.metadata["pages_incomplete"] = False
        db.save(doc)
