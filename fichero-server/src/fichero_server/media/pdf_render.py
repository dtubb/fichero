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

    def size(self, index: int) -> tuple[float, float]:
        """The page's width and height in points, as displayed (rotation applied)."""
        return self._pdf[index].get_size()

    def render(self, index: int, scale: float = 1.0) -> Image.Image:
        page = self._pdf[index]
        try:
            return page.render(scale=scale).to_pil().convert("RGB")
        finally:
            page.close()

    def close(self) -> None:
        self._pdf.close()

    def __enter__(self) -> PdfPages:
        return self

    def __exit__(self, *exc) -> None:
        self.close()
