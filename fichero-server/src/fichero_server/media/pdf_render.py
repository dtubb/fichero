"""Render PDF pages to PIL images through pypdfium2 (#7243).

The one place a PDF page becomes a picture, and the one module that imports pypdfium2: every call into PDFium is made
under ``PDFIUM_LOCK`` (`core/pdfium_lock.py`), because PDFium is not thread-safe (#8042).

Page sizes and renders follow the page's own rotation, so a
rotated page comes out in the orientation a viewer shows it.
"""

from __future__ import annotations

import functools
from pathlib import Path
from typing import TYPE_CHECKING

from fichero_server.core.pdfium_lock import PDFIUM_LOCK

if TYPE_CHECKING:
    from PIL import Image


def _locked(method):
    """Run a `PdfPages` method holding ``PDFIUM_LOCK``: no two threads are ever inside PDFium together (#8042)."""

    @functools.wraps(method)
    def wrapper(*args, **kwargs):
        with PDFIUM_LOCK:
            return method(*args, **kwargs)

    return wrapper


class PdfRenderError(RuntimeError):
    """The PDF could not be opened for rendering (unreadable, or it needs a password)."""


class PdfPages:
    """An open PDF. ``render(index, scale)`` draws a page at ``scale`` pixels per point (72 dpi = 1.0)."""

    def __init__(self, path: str | Path):
        import pypdfium2 as pdfium

        try:
            with PDFIUM_LOCK:
                self._pdf = pdfium.PdfDocument(str(path))
        except (pdfium.PdfiumError, OSError) as exc:
            raise PdfRenderError(f"cannot open {Path(path).name} for rendering: {exc}") from exc

    @property
    def count(self) -> int:
        with PDFIUM_LOCK:
            return len(self._pdf)

    def info(self) -> dict[str, str]:
        """The PDF's info dictionary under its own keys (``Title``, ``Author``, ``Subject``, ``Keywords``,
        ``CreationDate``, ...); a key the file does not carry is an empty string."""
        with PDFIUM_LOCK:
            return self._pdf.get_metadata_dict()

    @_locked
    def text(self, index: int) -> str:
        """The page's text layer, lines ended by ``\\n``; an empty string for a page with none."""
        page = self._pdf[index]
        try:
            textpage = page.get_textpage()
            try:
                return textpage.get_text_bounded().replace("\r\n", "\n")
            finally:
                textpage.close()
        finally:
            page.close()

    @_locked
    def outline(self) -> list[tuple[int, str, int]]:
        """The PDF's outline in file order as (level, title, page), level and page counted from 1; an entry
        that points at no page of this file is left out."""
        rows = []
        for mark in self._pdf.get_toc():
            dest = mark.get_dest()
            index = dest.get_index() if dest is not None else None
            if index is not None:
                rows.append((mark.level + 1, mark.get_title(), index + 1))
        return rows

    @_locked
    def label(self, index: int) -> str:
        """The page's own label (``iv``, ``Front 3``); an empty string when the file gives it none."""
        return self._pdf.get_page_label(index)

    @_locked
    def sized_runs(self, index: int) -> list[tuple[str, float, float]]:
        """The page's text as runs of one font size within a line: (text, font size in points, how far the
        top of the run's first character is below the top of the page, in points of the unrotated page)."""
        import pypdfium2.raw as raw

        page = self._pdf[index]
        try:
            page_top = page.get_cropbox()[3]
            textpage = page.get_textpage()
            try:
                runs: list[tuple[str, float, float]] = []
                chars: list[str] = []
                size = top = 0.0
                for i in range(textpage.count_chars()):
                    code = raw.FPDFText_GetUnicode(textpage, i)
                    char = "\n" if code < 32 or 0xD800 <= code <= 0xDFFF else chr(code)
                    char_size = raw.FPDFText_GetFontSize(textpage, i)
                    if chars and (char == "\n" or (not char.isspace() and char_size != size)):
                        runs.append(("".join(chars), size, top))
                        chars = []
                    if char == "\n" or (not chars and char.isspace()):
                        continue
                    if not chars:
                        size, top = char_size, page_top - textpage.get_charbox(i)[3]
                    chars.append(char)
                if chars:
                    runs.append(("".join(chars), size, top))
                return runs
            finally:
                textpage.close()
        finally:
            page.close()

    @_locked
    def rotation(self, index: int) -> int:
        """The page's ``/Rotate``: 0, 90, 180 or 270."""
        return self._pdf[index].get_rotation()

    @_locked
    def words(self, index: int) -> list[tuple[float, float, float, float, str]]:
        """The page's text layer as words in file order: (x0, y0, x1, y1, text) in points of the UNROTATED page,
        origin at its top-left corner, y growing downward. pdfium gives characters; a word is a run of them
        between the separators it reports (spaces and line ends, those it infers from a gap included), and its
        box is the union of its characters' boxes."""
        import pypdfium2.raw as raw

        page = self._pdf[index]
        try:
            left, _bottom, _right, top = page.get_cropbox()
            textpage = page.get_textpage()
            try:
                words: list[tuple[float, float, float, float, str]] = []
                units: list[int] = []
                box = (0.0, 0.0, 0.0, 0.0)
                for i in range(textpage.count_chars() + 1):
                    code = raw.FPDFText_GetUnicode(textpage, i) if i < textpage.count_chars() else 0
                    if code <= 32 or code >= 0xFFFE or chr(code).isspace():
                        if units:
                            # pdfium hands back UTF-16 units: a character outside the basic plane is two of them.
                            text = "".join(map(chr, units)).encode("utf-16", "surrogatepass").decode("utf-16", "replace")
                            words.append((box[0] - left, top - box[3], box[2] - left, top - box[1], text))
                            units = []
                        continue
                    x0, y0, x1, y1 = textpage.get_charbox(i, loose=True)
                    box = (min(box[0], x0), min(box[1], y0), max(box[2], x1), max(box[3], y1)) if units else (x0, y0, x1, y1)
                    units.append(code)
                return words
            finally:
                textpage.close()
        finally:
            page.close()

    @_locked
    def size(self, index: int) -> tuple[float, float]:
        """The page's width and height in points, as displayed (rotation applied)."""
        return self._pdf[index].get_size()

    @_locked
    def render(
        self, index: int, scale: float = 1.0, region: tuple[float, float, float, float] | None = None
    ) -> Image.Image:
        """Draw a page; ``region`` is (x, y, w, h) as fractions of the displayed page, drawing only that part."""
        page = self._pdf[index]
        try:
            crop = (0, 0, 0, 0)
            if region is not None:
                width, height = page.get_size()
                x, y, w, h = region
                crop = (x * width, (1 - y - h) * height, (1 - x - w) * width, y * height)
            return page.render(scale=scale, crop=crop).to_pil().convert("RGB")
        finally:
            page.close()

    @_locked
    def close(self) -> None:
        self._pdf.close()

    def __enter__(self) -> PdfPages:
        return self

    def __exit__(self, *exc) -> None:
        self.close()
