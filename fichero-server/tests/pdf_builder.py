"""Write small real PDFs for tests, with pypdf (no PyMuPDF).

``make_pdf(path, pages)`` writes one page per entry of ``pages``. A page is a ``Page``: its size, its text runs
(``Run``: ``x``/``y`` of the baseline measured from the TOP-left of the page, as a reader draws it, plus the string, the
size and ``upward``, which draws the text a quarter turn counterclockwise so it runs up the unrotated page), its ``/Rotate`` and its annotations (``Annot``, rectangle measured from the top-left too). ``outline`` rows are
``(level, title, 1-based page)``; ``labels`` is ``(first page index, style, prefix, start)``; ``metadata`` keys are the
info-dictionary names without the slash (``Title``, ``Author``, ...).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from pypdf import PdfWriter
from pypdf.generic import (
    ArrayObject,
    DictionaryObject,
    FloatObject,
    NameObject,
    NumberObject,
    StreamObject,
    TextStringObject,
)


@dataclass
class Run:
    x: float
    y: float
    text: str
    size: float = 11.0
    upward: bool = False


@dataclass
class Annot:
    """``subtype`` is the PDF name without the slash (``Highlight``, ``Text``, ...). ``rect`` is (x0, y0, x1, y1) from
    the top-left. Text markup gets one quad covering the rect. ``appearance`` gives the annotation a normal appearance
    stream (``/AP /N``) that fills its rect, as the annotations a PDF editor writes carry."""

    subtype: str
    rect: tuple[float, float, float, float]
    contents: str = ""
    author: str = ""
    color: tuple[float, float, float] | None = None
    appearance: bool = False


@dataclass
class Page:
    runs: list[Run] = field(default_factory=list)
    width: float = 595.0
    height: float = 842.0
    rotation: int = 0
    annots: list[Annot] = field(default_factory=list)


def _escape(text: str) -> bytes:
    return text.encode("latin-1", "replace").replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")


def make_pdf(
    path: str | Path,
    pages: list[Page] | int = 1,
    *,
    outline: list[tuple[int, str, int]] | None = None,
    labels: list[tuple[int, str, str, int]] | None = None,
    metadata: dict[str, str] | None = None,
    user_password: str | None = None,
    owner_password: str = "owner",
) -> Path:
    """Write the PDF and return its path. An int ``pages`` is that many empty default pages."""
    if isinstance(pages, int):
        pages = [Page() for _ in range(pages)]
    writer = PdfWriter()
    font = writer._add_object(DictionaryObject({
        NameObject("/Type"): NameObject("/Font"),
        NameObject("/Subtype"): NameObject("/Type1"),
        NameObject("/BaseFont"): NameObject("/Helvetica"),
    }))
    for spec in pages:
        page = writer.add_blank_page(spec.width, spec.height)
        if spec.runs:
            content = b"".join(
                (b"BT /F1 %f Tf 0 1 -1 0 %f %f Tm (%s) Tj ET\n" if run.upward else b"BT /F1 %f Tf %f %f Td (%s) Tj ET\n")
                % (run.size, run.x, spec.height - run.y, _escape(run.text))
                for run in spec.runs
            )
            stream = StreamObject()
            stream.set_data(content)
            page[NameObject("/Contents")] = writer._add_object(stream)
            page[NameObject("/Resources")] = DictionaryObject({
                NameObject("/Font"): DictionaryObject({NameObject("/F1"): font}),
            })
        if spec.rotation:
            page[NameObject("/Rotate")] = NumberObject(spec.rotation)
        annots = ArrayObject()
        for annot in spec.annots:
            x0, y0, x1, y1 = annot.rect
            low, high = spec.height - y1, spec.height - y0
            entry = DictionaryObject({
                NameObject("/Type"): NameObject("/Annot"),
                NameObject("/Subtype"): NameObject(f"/{annot.subtype}"),
                NameObject("/Rect"): ArrayObject(FloatObject(v) for v in (x0, low, x1, high)),
            })
            if annot.contents:
                entry[NameObject("/Contents")] = TextStringObject(annot.contents)
            if annot.author:
                entry[NameObject("/T")] = TextStringObject(annot.author)
            if annot.color:
                entry[NameObject("/C")] = ArrayObject(FloatObject(v) for v in annot.color)
            if annot.subtype in ("Highlight", "Underline", "Squiggly", "StrikeOut"):
                entry[NameObject("/QuadPoints")] = ArrayObject(
                    FloatObject(v) for v in (x0, high, x1, high, x0, low, x1, low)
                )
            if annot.appearance:
                form = StreamObject()
                form.set_data(b"0 0 %f %f re f\n" % (x1 - x0, high - low))
                form.update({
                    NameObject("/Type"): NameObject("/XObject"),
                    NameObject("/Subtype"): NameObject("/Form"),
                    NameObject("/BBox"): ArrayObject(FloatObject(v) for v in (0, 0, x1 - x0, high - low)),
                })
                entry[NameObject("/AP")] = DictionaryObject({NameObject("/N"): writer._add_object(form)})
            annots.append(writer._add_object(entry))
        if annots:
            page[NameObject("/Annots")] = annots
    parents: dict[int, object] = {}
    for level, title, number in outline or []:
        parents[level] = writer.add_outline_item(title=title, page_number=number - 1, parent=parents.get(level - 1))
    for first, style, prefix, start in labels or []:
        writer.set_page_label(first, len(pages) - 1, style=(style if style.startswith("/") else f"/{style}") if style else None, prefix=prefix or None, start=start)
    if metadata:
        writer.add_metadata({f"/{key}": value for key, value in metadata.items()})
    if user_password is not None:
        writer.encrypt(user_password, owner_password, algorithm="AES-256")
    with open(path, "wb") as handle:
        writer.write(handle)
    return Path(path)
