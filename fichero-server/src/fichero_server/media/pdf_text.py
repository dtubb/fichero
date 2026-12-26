"""``PdfFile``: an open PDF for the readers that want its page count, info dictionary and outline (#4609).

It is a ``PdfPages`` (``media/pdf_render.py``, pypdfium2): text, labels, word boxes, lines, sizes, pictures,
metadata and the outline all come through that one reader. Neither PyMuPDF nor pypdf is used in the engine.
"""

from __future__ import annotations

from pathlib import Path

from fichero_server.media.pdf_render import PdfPages

__all__ = ["PdfFile"]


class PdfFile(PdfPages):
    """An open PDF. Raises ``PdfRenderError`` when the file is unreadable and ``PdfPasswordError`` (a ``ValueError``)
    when it needs a password; an encrypted file with the empty password opens."""

    def __init__(self, path: str | Path):
        super().__init__(path)
        self.path = Path(path)

    @property
    def page_count(self) -> int:
        return self.count
