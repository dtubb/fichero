"""The tests' PDF writer (#4609): the PDFs a test needs, written from the standard library, without PyMuPDF.

Usage::

    from tests.pdf_writer import PdfPage, pdf_bytes, write_pdf

    write_pdf(tmp_path / "two.pdf", ["Page one", "Page two"])
    write_pdf(path, [PdfPage(texts=[(72, 144, "A word", 12)], size=(300, 420), rotation=90)])

Text is set in Helvetica (not embedded), so it holds the characters of Windows-1252 only; another character
raises ``UnicodeEncodeError``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

#: The page size PyMuPDF's `new_page()` gave (A4 in points), which the tests' expectations were written against.
A4 = (595, 842)


@dataclass
class PdfPage:
    """One page. ``texts`` are (x, y, text) or (x, y, text, font size): x and y in points from the page's
    top-left corner, y at the first line's baseline; a ``\\n`` in the text starts a line below. ``fill`` paints
    the whole page in one (r, g, b) of 0..1. ``annotations`` are PDF dictionaries as written in the file."""

    texts: list[tuple] = field(default_factory=list)
    size: tuple[float, float] | None = None
    rotation: int = 0
    fill: tuple[float, float, float] | None = None
    annotations: list[bytes] = field(default_factory=list)


def _string(text: str) -> bytes:
    """A PDF text string: plain when ASCII, else UTF-16 with its byte-order mark."""
    data = text.encode("ascii") if text.isascii() else b"\xfe\xff" + text.encode("utf-16-be")
    return b"(" + _escaped(data) + b")"


def _escaped(data: bytes) -> bytes:
    return data.replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)").replace(b"\r", b"\\r")


def _content(page: PdfPage, width: float, height: float) -> bytes:
    out = []
    if page.fill is not None:
        out.append("%g %g %g rg 0 0 %g %g re f 0 g" % (*page.fill, width, height))
    for x, y, text, *rest in page.texts:
        size = rest[0] if rest else 11
        lines = [b"(" + _escaped(line.encode("cp1252")) + b") Tj" for line in text.split("\n")]
        start = "BT /F1 %g Tf %g TL %g %g Td " % (size, size * 1.2, x, height - y)
        out.append(start.encode() + b" T* ".join(lines) + b" ET")
    return b"\n".join(part if isinstance(part, bytes) else part.encode() for part in out)


def pdf_bytes(
    pages: list[str | PdfPage],
    *,
    size: tuple[float, float] = A4,
    info: dict[str, str] | None = None,
    page_labels: list[dict] | None = None,
    toc: list[list] | None = None,
) -> bytes:
    """A PDF of ``pages`` as bytes. A string is a page of ``size`` with that text at (72, 72), empty for none.

    ``info`` is the info dictionary under its PDF keys (Title, Author, ...). ``page_labels`` are label ranges as
    dictionaries of ``startpage`` (from 0), ``prefix``, ``style`` (D, r, R, a, A) and ``firstpagenum``.
    ``toc`` is the outline in order as [level, title, page], level and page counted from 1."""
    objects: list[bytes] = [b"", b"", b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>"]

    def add(body: bytes) -> int:
        objects.append(body)
        return len(objects)

    page_numbers = []
    for page in pages:
        if isinstance(page, str):
            page = PdfPage(texts=[(72, 72, page)] if page else [])
        width, height = page.size or size
        stream = _content(page, width, height)
        content = add(b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream")
        annotations = [add(body) for body in page.annotations]
        page_numbers.append(add(
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 %g %g] /Rotate %d /Contents %d 0 R"
            b" /Resources << /Font << /F1 3 0 R >> >> /Annots [%s] >>"
            % (width, height, page.rotation, content, b" ".join(b"%d 0 R" % number for number in annotations))
        ))
    catalog = b"<< /Type /Catalog /Pages 2 0 R"
    if page_labels:
        ranges = b" ".join(
            b"%d << /S /%s /P %s /St %d >>"
            % (label["startpage"], label.get("style", "D").encode(), _string(label.get("prefix", "")), label.get("firstpagenum", 1))
            for label in page_labels
        )
        catalog += b" /PageLabels << /Nums [%s] >>" % ranges
    if toc:
        catalog += b" /Outlines %d 0 R" % _outline(toc, page_numbers, add, objects)
    objects[0] = catalog + b" >>"
    objects[1] = b"<< /Type /Pages /Kids [%s] /Count %d >>" % (
        b" ".join(b"%d 0 R" % number for number in page_numbers), len(page_numbers))
    trailer = b"/Size %d /Root 1 0 R" % (len(objects) + 1)
    if info is not None:
        trailer += b" /Info %d 0 R" % add(
            b"<< " + b" ".join(b"/" + key.encode() + b" " + _string(value) for key, value in info.items()) + b" >>")
        trailer = b"/Size %d /Root 1 0 R /Info %d 0 R" % (len(objects) + 1, len(objects))
    out = b"%PDF-1.4\n"
    offsets = []
    for number, body in enumerate(objects, 1):
        offsets.append(len(out))
        out += b"%d 0 obj\n" % number + body + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    out += b"".join(b"%010d 00000 n \n" % offset for offset in offsets)
    return out + b"trailer\n<< " + trailer + b" >>\nstartxref\n%d\n%%%%EOF\n" % xref


def _outline(toc: list[list], page_numbers: list[int], add, objects: list[bytes]) -> int:
    """Write the outline's objects and return the number of its root."""
    root = add(b"")
    numbers = [add(b"") for _ in toc]
    parents: list[int] = []  # the entry's parent as an index into `toc`, -1 for the root
    open_at: dict[int, int] = {}  # level -> the last entry seen at that level
    for index, (level, _title, _page) in enumerate(toc):
        parents.append(open_at.get(level - 1, -1) if level > 1 else -1)
        open_at[level] = index
        for deeper in [key for key in open_at if key > level]:
            del open_at[deeper]

    def ref(index: int) -> bytes:
        return b"%d 0 R" % (numbers[index] if index >= 0 else root)

    # The root first, then each entry in order: an entry's own body is written before its children's links are added.
    for parent in sorted({-1, *parents}):
        children = [index for index, value in enumerate(parents) if value == parent]
        for place, index in enumerate(children):
            _level, title, page = toc[index]
            body = b"<< /Title %s /Parent %s /Dest [%d 0 R /Fit]" % (_string(title), ref(parent), page_numbers[page - 1])
            if place:
                body += b" /Prev " + ref(children[place - 1])
            if place + 1 < len(children):
                body += b" /Next " + ref(children[place + 1])
            objects[numbers[index] - 1] = body
        links = b" /First %s /Last %s /Count %d" % (ref(children[0]), ref(children[-1]), len(children))
        if parent == -1:
            objects[root - 1] = b"<< /Type /Outlines" + links + b" >>"
        else:
            objects[numbers[parent] - 1] += links
    for index in range(len(toc)):
        objects[numbers[index] - 1] += b" >>"
    return root


def write_pdf(path: str | Path, pages: list[str | PdfPage], **options) -> Path:
    """Write `pdf_bytes(pages, **options)` to ``path`` and return it."""
    path = Path(path)
    path.write_bytes(pdf_bytes(pages, **options))
    return path
