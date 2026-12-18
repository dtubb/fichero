"""Render PDF pages to PIL images through pypdfium2 (#7243).

The one place a PDF page becomes a picture, and the one module that imports pypdfium2: every call into PDFium is made
under ``PDFIUM_LOCK`` (`core/pdfium_lock.py`), because PDFium is not thread-safe (#8042).

Page sizes and renders follow the page's own rotation, so a
rotated page comes out in the orientation a viewer shows it.
"""

from __future__ import annotations

import functools
import logging
from pathlib import Path
from typing import TYPE_CHECKING

from fichero_server.core.pdfium_lock import PDFIUM_LOCK

logger = logging.getLogger(__name__)

if TYPE_CHECKING:
    from PIL import Image


def _locked(method):
    """Run a `PdfPages` method, or `page_words`, holding ``PDFIUM_LOCK`` (#8042)."""

    @functools.wraps(method)
    def wrapper(*args, **kwargs):
        with PDFIUM_LOCK:
            return method(*args, **kwargs)

    return wrapper


class PdfRenderError(RuntimeError):
    """The PDF could not be opened for rendering (unreadable, or it needs a password)."""


class LockedPage:
    """A pypdfium2 page whose every method call holds ``PDFIUM_LOCK`` (#8042)."""

    def __init__(self, page):
        self._page = page

    def __getattr__(self, name: str):
        attr = getattr(self._page, name)
        if not callable(attr):
            return attr

        @functools.wraps(attr)
        def call(*args, **kwargs):
            with PDFIUM_LOCK:
                return attr(*args, **kwargs)

        return call


class PdfPages:
    """An open PDF. ``render(index, scale)`` draws a page at ``scale`` pixels per point (72 dpi = 1.0)."""

    def __init__(self, path: str | Path):
        import pypdfium2 as pdfium

        self._path = str(path)
        try:
            with PDFIUM_LOCK:
                self._pdf = pdfium.PdfDocument(self._path)
        except (pdfium.PdfiumError, OSError) as exc:
            raise PdfRenderError(f"cannot open {Path(path).name} for rendering: {exc}") from exc

    @property
    def count(self) -> int:
        with PDFIUM_LOCK:
            return len(self._pdf)

    @_locked
    def text(self, index: int) -> str:
        """The page's text layer, lines ended by ``\\n``; an empty string for a page with none."""
        page = self._pdf[index]
        try:
            textpage = page.get_textpage()
            try:
                return textpage.get_text_range().replace("\r\n", "\n")
            finally:
                textpage.close()
        finally:
            page.close()

    def page_records(self, skip: set[int] | frozenset[int] = frozenset()) -> list[dict]:
        """One import record per page (1-based ``page_number``) not in ``skip``: its text layer, blank when it has none."""
        records = []
        for number in range(1, self.count + 1):
            if number in skip:
                continue
            try:
                content = self.text(number - 1)
            except Exception as exc:
                logger.debug("pdfium text extract failed for page %d: %s", number, exc)
                content = ""
            records.append({"page_number": number, "content": content, "is_blank": not content.strip()})
        return records

    @_locked
    def label(self, index: int) -> str:
        """The page's own label (``iv``, ``Front 3``); an empty string when the file gives it none."""
        return self._pdf.get_page_label(index)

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
    def annotations(self) -> list[list[tuple]]:
        """Each page's annotations in file order, a list for every page. One annotation is (subtype, box, quads,
        contents, author, created, colour): the PDF's own subtype name; its rectangle and the rectangle around
        each of its QuadPoints as (x0, y0, x1, y1) in points of the UNROTATED page, origin at its top-left corner,
        y growing downward; ``/Contents``, ``/T`` and ``/CreationDate`` (an empty string for one the file does not
        carry); and ``/C`` as (r, g, b) from 0 to 255, None when the annotation has no ``/C`` or pdfium cannot
        read it (a grey or CMYK ``/C`` comes back as RGB). Only the subtypes named below are given.

        pdfium answers no colour for an annotation that has an appearance stream, so the stream is dropped from
        the annotation in memory first. That is done on a second open of the file, closed before this returns,
        so this object's pages render as the file has them; nothing is written to the file."""
        import ctypes

        import pypdfium2 as pdfium
        import pypdfium2.raw as raw

        names = {
            raw.FPDF_ANNOT_TEXT: "Text", raw.FPDF_ANNOT_FREETEXT: "FreeText", raw.FPDF_ANNOT_SQUARE: "Square",
            raw.FPDF_ANNOT_CIRCLE: "Circle", raw.FPDF_ANNOT_HIGHLIGHT: "Highlight",
            raw.FPDF_ANNOT_UNDERLINE: "Underline", raw.FPDF_ANNOT_SQUIGGLY: "Squiggly",
            raw.FPDF_ANNOT_STRIKEOUT: "StrikeOut", raw.FPDF_ANNOT_INK: "Ink",
        }

        def string(annot, key: bytes) -> str:
            size = raw.FPDFAnnot_GetStringValue(annot, key, None, 0)
            buffer = ctypes.create_string_buffer(size)
            raw.FPDFAnnot_GetStringValue(annot, key, ctypes.cast(buffer, ctypes.POINTER(raw.FPDF_WCHAR)), size)
            return buffer.raw[: max(size - 2, 0)].decode("utf-16-le", "replace")

        pages: list[list[tuple]] = []
        scratch = pdfium.PdfDocument(self._path)
        try:
            for index in range(len(scratch)):
                page = scratch[index]
                try:
                    left, _bottom, _right, top = page.get_cropbox()
                    found = []
                    for position in range(raw.FPDFPage_GetAnnotCount(page)):
                        annot = raw.FPDFPage_GetAnnot(page, position)
                        try:
                            subtype = names.get(raw.FPDFAnnot_GetSubtype(annot))
                            rect = raw.FS_RECTF()
                            if subtype is None or not raw.FPDFAnnot_GetRect(annot, rect):
                                continue
                            quads = []
                            for quad_index in range(raw.FPDFAnnot_CountAttachmentPoints(annot)):
                                quad = raw.FS_QUADPOINTSF()
                                if raw.FPDFAnnot_GetAttachmentPoints(annot, quad_index, quad):
                                    xs = (quad.x1, quad.x2, quad.x3, quad.x4)
                                    ys = (quad.y1, quad.y2, quad.y3, quad.y4)
                                    quads.append((min(xs) - left, top - max(ys), max(xs) - left, top - min(ys)))
                            colour = None
                            if raw.FPDFAnnot_HasKey(annot, b"C"):
                                raw.FPDFAnnot_SetAP(annot, raw.FPDF_ANNOT_APPEARANCEMODE_NORMAL, None)
                                red, green, blue, alpha = (ctypes.c_uint() for _ in range(4))
                                if raw.FPDFAnnot_GetColor(annot, raw.FPDFANNOT_COLORTYPE_Color, red, green, blue, alpha):
                                    colour = (red.value, green.value, blue.value)
                            found.append((
                                subtype,
                                (rect.left - left, top - rect.top, rect.right - left, top - rect.bottom),
                                quads,
                                string(annot, b"Contents"),
                                string(annot, b"T"),
                                string(annot, b"CreationDate"),
                                colour,
                            ))
                        finally:
                            raw.FPDFPage_CloseAnnot(annot)
                    pages.append(found)
                finally:
                    page.close()
        finally:
            scratch.close()
        return pages

    @_locked
    def page(self, index: int) -> LockedPage:
        """Page ``index`` for a caller that works on the page itself (``page_words``, ``from_pdf_page``); the caller
        closes it."""
        return LockedPage(self._pdf[index])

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


@_locked
def page_words(page) -> tuple[float, float, int, list[tuple[float, float, float, float, str]]]:
    """``(display width, display height, /Rotate, words)`` of a page (one from ``PdfPages.page``, or any object with
    pypdfium2's page methods), read holding the lock.

    The size is the page as displayed (rotation applied). Each word is ``(x0, y0, x1, y1, text)`` in the UNROTATED
    page frame, in points, origin at the top-left of the crop box, which is what ``pdf_rect_to_display`` takes.
    Words are the runs of non-space characters of the page's text layer, in text-layer order."""
    if isinstance(page, LockedPage):
        page = page._page  # its own methods take the lock, which is held here already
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
