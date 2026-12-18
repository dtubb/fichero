"""Read a PDF's text, metadata, outline and page labels with pypdf (#4609).

Word boxes, page sizes and pictures come from ``PdfPages`` in ``media/pdf_render.py`` (pypdfium2). PyMuPDF is not used
anywhere in the engine.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

__all__ = ["PdfFile"]


class PdfFile:
    """An open PDF read through pypdf: ``text``, ``metadata``, ``outline`` and the page labels. Raises when the file
    is unreadable or needs a password; an encrypted file with the empty password opens."""

    def __init__(self, path: str | Path):
        from pypdf import PdfReader

        self.path = Path(path)
        self._reader = PdfReader(str(path))
        if self._reader.is_encrypted and not self._reader.decrypt(""):
            raise ValueError(f"{self.path.name} needs a password")

    @property
    def page_count(self) -> int:
        return len(self._reader.pages)

    def text(self, index: int) -> str:
        """The text of page ``index`` (0-based), lines joined by newlines; empty for a page with no text layer."""
        return self._reader.pages[index].extract_text() or ""

    def metadata(self) -> dict[str, str]:
        """The info dictionary under the PDF's own keys (``Title``, ``Author``, ``Subject``, ``Keywords``,
        ``Creator``, ``Producer``, ``CreationDate``, ``ModDate``); a key the file does not carry is an empty string."""
        info = self._reader.metadata or {}
        keys = ("Title", "Author", "Subject", "Keywords", "Creator", "Producer", "CreationDate", "ModDate")
        return {key: "" if info.get(f"/{key}") is None else str(info[f"/{key}"]) for key in keys}

    def pages(self) -> list[Any]:
        """The pypdf pages, for a caller that reads a page's boxes, rotation or annotations."""
        return list(self._reader.pages)

    def annotations(self, page: Any) -> list[Any]:
        """The annotation dictionaries of a pypdf page, indirect references resolved."""
        return [ref.get_object() for ref in page.get("/Annots") or []]

    def has_page_labels(self) -> bool:
        """True when the file defines page labels (a ``/PageLabels`` tree), as opposed to numbering pages 1, 2, 3."""
        return "/PageLabels" in self._reader.trailer["/Root"]

    def page_label(self, index: int) -> str:
        """The label of page ``index`` (0-based); the 1-based page number when the file defines none."""
        return str(self._reader.page_labels[index])

    def outline(self) -> list[tuple[int, str, int]]:
        """The bookmarks as ``(level, title, 1-based page)`` rows in document order, level 1 for a top-level
        entry. A bookmark whose destination is not a page of the file is left out."""
        from pypdf.errors import PyPdfError

        rows: list[tuple[int, str, int]] = []

        def walk(items: list[Any], level: int) -> None:
            for item in items:
                if isinstance(item, list):
                    walk(item, level + 1)
                    continue
                try:
                    page = int(self._reader.get_destination_page_number(item)) + 1
                except (PyPdfError, KeyError, ValueError, TypeError, IndexError):  # a bookmark pointing nowhere is not a row; the rest of the outline stands
                    continue
                if page > 0:
                    rows.append((level, str(item.title or ""), page))

        walk(list(self._reader.outline or []), 1)
        return rows

    def close(self) -> None:
        self._reader.close()

    def __enter__(self) -> PdfFile:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()
