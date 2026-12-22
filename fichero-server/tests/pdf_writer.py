"""The tests' PDF writer (#4609): the PDFs a test needs, written from the standard library, without PyMuPDF.
An encrypted file is the one exception: its AES comes from `cryptography`, which the engine already depends on.

Usage::

    from tests.pdf_writer import PdfAnnotation, PdfPage, pdf_bytes, write_pdf

    write_pdf(tmp_path / "two.pdf", ["Page one", "Page two"])
    write_pdf(path, [PdfPage(texts=[(72, 144, "A word", 12)], size=(300, 420), rotation=90)])
    write_pdf(path, [PdfPage(annotations=[PdfAnnotation("Highlight", (50, 90, 250, 110), contents="a note")])])
    write_pdf(path, [PdfPage(rects=[(10, 10, 60, 40, (1, 0, 0))])], user_password="")

Text is set in Helvetica (not embedded), so it holds the characters of Windows-1252 only; another character
raises ``UnicodeEncodeError``.
"""

from __future__ import annotations

import hashlib
import math
import os
from dataclasses import dataclass, field
from pathlib import Path

#: The page size PyMuPDF's `new_page()` gave (A4 in points), which the tests' expectations were written against.
A4 = (595, 842)


#: The annotation subtypes that mark text: these are written with ``/QuadPoints``, one quad over the rectangle.
TEXT_MARKUP = ("Highlight", "Underline", "StrikeOut", "Squiggly")


@dataclass
class PdfAnnotation:
    """One annotation of a page. ``subtype`` is the PDF's own name (Highlight, Underline, StrikeOut, Squiggly,
    Text, FreeText). ``rect`` is (x0, y0, x1, y1) in points from the unrotated page's top-left corner.
    ``contents`` and ``author`` are ``/Contents`` and ``/T``, ``color`` is ``/C`` as (r, g, b) of 0..1; each is
    left out of the file when not given. Every annotation is written with an (empty) appearance stream."""

    subtype: str
    rect: tuple[float, float, float, float]
    contents: str = ""
    author: str = ""
    color: tuple[float, float, float] | None = None


@dataclass
class PdfPage:
    """One page. ``texts`` are (x, y, text), (x, y, text, font size) or (x, y, text, font size, turn): x and y
    in points from the page's top-left corner, y at the first line's baseline; a ``\\n`` in the text starts a
    line below; ``turn`` is in degrees counter-clockwise about (x, y), so 90 runs the text up the page. ``fill``
    paints the whole page in one (r, g, b) of 0..1. ``rects`` are filled rectangles as (x0, y0, x1, y1, (r, g, b))
    from the top-left corner. ``crop`` is the CropBox as (x0, y0, x1, y1) from the unrotated page's top-left corner,
    left out of the file when not given. ``annotations`` are the page's `PdfAnnotation`s in file order."""

    texts: list[tuple] = field(default_factory=list)
    size: tuple[float, float] | None = None
    rotation: int = 0
    fill: tuple[float, float, float] | None = None
    rects: list[tuple] = field(default_factory=list)
    crop: tuple[float, float, float, float] | None = None
    annotations: list[PdfAnnotation] = field(default_factory=list)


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
    for x0, y0, x1, y1, colour in page.rects:
        out.append("%g %g %g rg %g %g %g %g re f 0 g" % (*colour, x0, height - y1, x1 - x0, y1 - y0))
    for x, y, text, *rest in page.texts:
        size = rest[0] if rest else 11
        turn = math.radians(rest[1]) if len(rest) > 1 else 0.0
        cos, sin = round(math.cos(turn), 6) + 0.0, round(math.sin(turn), 6) + 0.0
        lines = [b"(" + _escaped(line.encode("cp1252")) + b") Tj" for line in text.split("\n")]
        start = "BT /F1 %g Tf %g TL %g %g %g %g %g %g Tm " % (size, size * 1.2, cos, sin, -sin, cos, x, height - y)
        out.append(start.encode() + b" T* ".join(lines) + b" ET")
    return b"\n".join(part if isinstance(part, bytes) else part.encode() for part in out)


def _annotation(note: PdfAnnotation, height: float, add) -> bytes:
    x0, top, x1, bottom = note.rect
    y0, y1 = height - bottom, height - top
    appearance = add(
        b"<< /Type /XObject /Subtype /Form /BBox [%g %g %g %g] /Length 0 >>\nstream\n\nendstream" % (x0, y0, x1, y1))
    body = b"<< /Type /Annot /Subtype /%s /Rect [%g %g %g %g] /AP << /N %d 0 R >>" % (
        note.subtype.encode(), x0, y0, x1, y1, appearance)
    if note.subtype in TEXT_MARKUP:
        body += b" /QuadPoints [%g %g %g %g %g %g %g %g]" % (x0, y1, x1, y1, x0, y0, x1, y0)
    if note.contents:
        body += b" /Contents " + _string(note.contents)
    if note.author:
        body += b" /T " + _string(note.author)
    if note.color is not None:
        body += b" /C [%g %g %g]" % note.color
    return body + b" >>"


def _hash_r6(password: bytes, salt: bytes, user_entry: bytes = b"") -> bytes:
    """The password hash of a revision 6 security handler (ISO 32000-2, algorithm 2.B)."""
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

    key = hashlib.sha256(password + salt + user_entry).digest()
    rounds = 0
    while True:
        cipher = Cipher(algorithms.AES(key[:16]), modes.CBC(key[16:32])).encryptor()
        block = cipher.update((password + key + user_entry) * 64) + cipher.finalize()
        key = (hashlib.sha256, hashlib.sha384, hashlib.sha512)[sum(block[:16]) % 3](block).digest()
        rounds += 1
        if rounds >= 64 and block[-1] <= rounds - 32:
            return key[:32]


def _encryption(user_password: str, owner_password: str):
    """AES-256 (/V 5 /R 6) for one file: the ``/Encrypt`` dictionary and the function that encrypts a stream."""
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

    def aes(key: bytes, data: bytes, mode) -> bytes:
        cipher = Cipher(algorithms.AES(key), mode).encryptor()
        return cipher.update(data) + cipher.finalize()

    file_key, salts = os.urandom(32), os.urandom(32)
    user, owner = user_password.encode(), owner_password.encode()
    zero = modes.CBC(bytes(16))
    u = _hash_r6(user, salts[:8]) + salts[:16]
    ue = aes(_hash_r6(user, salts[8:16]), file_key, zero)
    o = _hash_r6(owner, salts[16:24], u) + salts[16:32]
    oe = aes(_hash_r6(owner, salts[24:32], u), file_key, zero)
    # /P -4 (everything allowed), then all ones, T for encrypted metadata, "adb" and four free bytes.
    perms = aes(file_key, b"\xfc\xff\xff\xff\xff\xff\xff\xffTadb" + os.urandom(4), modes.ECB())
    entries = b" ".join(
        b"/%s <%s>" % (name, value.hex().encode())
        for name, value in ((b"U", u), (b"UE", ue), (b"O", o), (b"OE", oe), (b"Perms", perms))
    )
    body = (
        b"<< /Filter /Standard /V 5 /R 6 /Length 256 /P -4 /StmF /StdCF /StrF /StdCF"
        b" /CF << /StdCF << /CFM /AESV3 /AuthEvent /DocOpen /Length 32 >> >> " + entries + b" >>"
    )

    def encrypt(data: bytes) -> bytes:
        start, pad = os.urandom(16), 16 - len(data) % 16
        return start + aes(file_key, data + bytes([pad]) * pad, modes.CBC(start))

    return body, encrypt


def pdf_bytes(
    pages: list[str | PdfPage],
    *,
    size: tuple[float, float] = A4,
    info: dict[str, str] | None = None,
    page_labels: list[dict] | None = None,
    toc: list[list] | None = None,
    user_password: str | None = None,
    owner_password: str = "owner",
) -> bytes:
    """A PDF of ``pages`` as bytes. A string is a page of ``size`` with that text at (72, 72), empty for none.

    ``info`` is the info dictionary under its PDF keys (Title, Author, ...). ``page_labels`` are label ranges as
    dictionaries of ``startpage`` (from 0), ``prefix``, ``style`` (D, r, R, a, A) and ``firstpagenum``.
    ``toc`` is the outline in order as [level, title, page], level and page counted from 1.

    ``user_password`` (an empty string for a file that opens without one) encrypts the page contents with
    AES-256; ``owner_password`` is the file's other password. Only streams are encrypted, so a file with a
    string outside its pages (``info``, ``page_labels``, ``toc``, an annotation) raises ``ValueError``."""
    # ponytail: strings are not encrypted. To allow them, encrypt each in `_string` with the same function.
    encrypt_dict, encrypt = _encryption(user_password, owner_password) if user_password is not None else (b"", None)
    if encrypt and (info is not None or page_labels or toc or any(isinstance(page, PdfPage) and page.annotations for page in pages)):
        raise ValueError("this writer does not encrypt strings: an encrypted PDF takes pages of text and rectangles only")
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
        if encrypt:
            stream = encrypt(stream)
        content = add(b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream")
        annotations = [add(_annotation(note, height, add)) for note in page.annotations]
        crop_box = b""
        if page.crop is not None:
            x0, top, x1, bottom = page.crop
            crop_box = b" /CropBox [%g %g %g %g]" % (x0, height - bottom, x1, height - top)
        page_numbers.append(add(
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 %g %g]%s /Rotate %d /Contents %d 0 R"
            b" /Resources << /Font << /F1 3 0 R >> >> /Annots [%s] >>"
            % (width, height, crop_box, page.rotation, content, b" ".join(b"%d 0 R" % number for number in annotations))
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
        info_ref = add(
            b"<< " + b" ".join(b"/" + key.encode() + b" " + _string(value) for key, value in info.items()) + b" >>")
        trailer = b"/Size %d /Root 1 0 R /Info %d 0 R" % (len(objects) + 1, info_ref)
    if encrypt:
        encrypt_ref, file_id = add(encrypt_dict), os.urandom(16).hex().encode()
        trailer = b"/Size %d /Root 1 0 R /Encrypt %d 0 R /ID [<%s> <%s>]" % (len(objects) + 1, encrypt_ref, file_id, file_id)
    out = b"%PDF-2.0\n" if encrypt else b"%PDF-1.4\n"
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
