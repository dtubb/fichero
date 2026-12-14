"""Read a PDF's text, metadata, outline, page labels and word boxes (#4609).

pypdf reads text, metadata, outline and page labels; pypdfium2 reads word boxes (its text page gives one box per
character). Page pictures come from ``media/pdf_render.py``. PyMuPDF is not used anywhere in the engine.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any


class PdfFile:
    """An open PDF. ``text``, ``metadata``, ``outline`` and the page labels go through pypdf; ``pdfium_page`` opens
    the same file in pypdfium2 (once, on first use) for ``page_words``. Raises when the file is unreadable or needs
    a password; an encrypted file with the empty password opens."""

    def __init__(self, path: str | Path):
        from pypdf import PdfReader

        self.path = Path(path)
        self._reader = PdfReader(str(path))
        if self._reader.is_encrypted and not self._reader.decrypt(""):
            raise ValueError(f"{self.path.name} needs a password")
        self._pdfium: Any = None

    @property
    def page_count(self) -> int:
        return len(self._reader.pages)

    def text(self, index: int) -> str:
        """The text of page ``index`` (0-based), lines joined by newlines; empty for a page with no text layer."""
        return self._reader.pages[index].extract_text() or ""

    def metadata(self) -> dict[str, str]:
        """The info dictionary as ``title``/``author``/``subject``/``keywords``/``creator``/``producer``/
        ``creationDate``/``modDate``; a key the file does not carry is an empty string."""
        info = self._reader.metadata or {}

        def field(key: str) -> str:
            value = info.get(key)
            return "" if value is None else str(value)

        return {
            "title": field("/Title"),
            "author": field("/Author"),
            "subject": field("/Subject"),
            "keywords": field("/Keywords"),
            "creator": field("/Creator"),
            "producer": field("/Producer"),
            "creationDate": field("/CreationDate"),
            "modDate": field("/ModDate"),
        }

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

    def pdfium_page(self, index: int) -> Any:
        """Page ``index`` (0-based) as a pypdfium2 page; the caller closes it."""
        if self._pdfium is None:
            import pypdfium2 as pdfium

            self._pdfium = pdfium.PdfDocument(str(self.path), password="")
        return self._pdfium[index]

    def close(self) -> None:
        if self._pdfium is not None:
            self._pdfium.close()
            self._pdfium = None

    def __enter__(self) -> PdfFile:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()


def page_words(page: Any) -> tuple[float, float, int, list[tuple[float, float, float, float, str]]]:
    """``(display width, display height, /Rotate, words)`` of a pypdfium2 page.

    The size is the page as displayed (rotation applied). Each word is ``(x0, y0, x1, y1, text)`` in the UNROTATED
    page frame, in points, origin at the top-left of the crop box, which is what ``pdf_rect_to_display`` takes.
    Words are the runs of non-space characters of the page's text layer, in text-layer order."""
    width, height = page.get_size()
    rotation = int(page.get_rotation())
    left, _bottom, _right, top = page.get_cropbox()
    textpage = page.get_textpage()
    try:
        words: list[tuple[float, float, float, float, str]] = []
        current: list[tuple[float, float, float, float]] = []
        letters: list[str] = []

        def flush() -> None:
            if letters:
                words.append((
                    min(c[0] for c in current), min(c[1] for c in current),
                    max(c[2] for c in current), max(c[3] for c in current), "".join(letters),
                ))
            current.clear()
            letters.clear()

        for i in range(textpage.count_chars()):
            char = textpage.get_text_range(i, 1)
            if not char or char.isspace():
                flush()
                continue
            c_left, c_bottom, c_right, c_top = textpage.get_charbox(i)
            current.append((c_left - left, top - c_top, c_right - left, top - c_bottom))
            letters.append(char)
        flush()
    finally:
        textpage.close()
    return width, height, rotation, words
