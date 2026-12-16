"""Render PDF pages to PIL images through pypdfium2 (#7243).

The one place a PDF page becomes a picture. Page sizes and renders follow the page's own rotation, so a
rotated page comes out in the orientation a viewer shows it.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from PIL import Image


class PdfRenderError(RuntimeError):
    """The PDF could not be opened for rendering (unreadable, or it needs a password)."""


class PdfPages:
    """An open PDF. ``render(index, scale)`` draws a page at ``scale`` pixels per point (72 dpi = 1.0)."""

    def __init__(self, path: str | Path):
        import pypdfium2 as pdfium

        try:
            self._pdf = pdfium.PdfDocument(str(path))
        except (pdfium.PdfiumError, OSError) as exc:
            raise PdfRenderError(f"cannot open {Path(path).name} for rendering: {exc}") from exc

    @property
    def count(self) -> int:
        return len(self._pdf)

    def info(self) -> dict[str, str]:
        """The PDF's info dictionary under its own keys (``Title``, ``Author``, ``Subject``, ``Keywords``,
        ``CreationDate``, ...); a key the file does not carry is an empty string."""
        return self._pdf.get_metadata_dict()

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

    def size(self, index: int) -> tuple[float, float]:
        """The page's width and height in points, as displayed (rotation applied)."""
        return self._pdf[index].get_size()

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

    def close(self) -> None:
        self._pdf.close()

    def __enter__(self) -> PdfPages:
        return self

    def __exit__(self, *exc) -> None:
        self.close()
