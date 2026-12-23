#!/usr/bin/env python3
"""The recipe fixture matrix (#8267, step 1 of the recipe-runner review's build plan): one file of every format a recipe
step meets, the same bytes every time, with a manifest that says what each file must contain. Nothing is read from a
private archive: the words are the lists below, the font is the SIL OFL Junicode the engine ships, the audio is synthetic.

    python fichero-server/scripts/recipe_fixture_matrix.py OUT_DIR

Writes OUT_DIR/<name> for each entry of `files()` and OUT_DIR/manifest.json (per file: SHA-256, format, expectations).

ponytail: no MP3 encoder ships with the engine, so the MP3 is valid MPEG-1 Layer III frames of digital silence, enough for
a format, duration and decode check; a spoken sample can replace it once a public-domain recording's provenance is recorded.
"""
from __future__ import annotations

import hashlib
import io
import json
import math
import struct
import sys
import wave
import zipfile
import zlib
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

FONT = Path(__file__).resolve().parents[1] / "src" / "fichero_server" / "resources" / "fonts" / "Junicode-Regular.otf"
LINES = ("Ada Aldwin wrote to Bertram Corrow at Ashford on 4 May 1841.",
         "The harvest ledger was sent to the parish council in Bramley.",
         "Clara Dunmere met Felix Farrow near the market bridge on 9 July 1852.")
PROVENANCE = {"text": "the three sentences in recipe_fixture_matrix.py (invented names)",
              "font": "Junicode, SIL Open Font License, shipped in fichero_server/resources/fonts",
              "audio": "a generated sine tone and digital silence", "private_material": "none"}
#: PDF page sizes in points: A4, US Letter, A4 landscape.
A4, LETTER, A4_LAND = (595, 842), (612, 792), (842, 595)
PX = (400, 560)  # the raster pages: small, since the matrix checks formats, not reading quality
EXIF_ORIENTATION = 0x0112


def _page(size: tuple[int, int] = PX, text: bool = True, bg: int = 245, ink: int = 20, lines: tuple[str, ...] = LINES) -> Image.Image:
    img = Image.new("L", size, bg)
    if text:
        draw = ImageDraw.Draw(img)
        font = ImageFont.truetype(str(FONT), max(10, size[0] // 22))
        for row, line in enumerate(lines):
            draw.text((size[0] // 12, size[1] // 10 + row * size[0] // 10), line, font=font, fill=ink)
    return img


def _save(img: Image.Image, fmt: str, **kw: object) -> bytes:
    out = io.BytesIO()
    img.save(out, fmt, **kw)
    return out.getvalue()


def _spread(gutter: int) -> Image.Image:
    """Two pages side by side, the gutter off centre, dark (a spiral binding's shadow) or bright (a flatbed)."""
    img = Image.new("L", (800, 560), 245)
    draw = ImageDraw.Draw(img)
    for x0, x1 in ((20, 330), (370, 780)):
        img.paste(_page((x1 - x0, 560)), (x0, 0))
    draw.rectangle((335, 0, 365, 560), fill=gutter)
    return img


def _pdf(pages: list[tuple[tuple[int, int], str | Image.Image]]) -> bytes:
    """A PDF written by hand (so the bytes never depend on a library's dates or ids): a string page is Helvetica text, an
    image page is a Flate-compressed 8-bit grey scan scaled to the page."""
    objs: list[bytes] = []

    def add(body: bytes) -> int:
        objs.append(body)
        return len(objs)

    add(b"")  # 1: catalog, filled in below
    add(b"")  # 2: pages, filled in below
    font = add(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    kids = []
    for (w, h), content in pages:
        if isinstance(content, str):
            stream = b"BT /F1 14 Tf 50 %d Td 18 TL " % (h - 80) + b" ".join(b"(%s) Tj T*" % ln.encode() for ln in content.split("\n")) + b" ET"
            res = b"/Font << /F1 %d 0 R >>" % font
        else:
            grey = content.convert("L")
            packed = zlib.compress(grey.tobytes(), 9)
            image = add(b"<< /Type /XObject /Subtype /Image /Width %d /Height %d /ColorSpace /DeviceGray /BitsPerComponent 8 "
                        b"/Filter /FlateDecode /Length %d >>\nstream\n%s\nendstream" % (grey.width, grey.height, len(packed), packed))
            stream = b"q %d 0 0 %d 0 0 cm /Im1 Do Q" % (w, h)
            res = b"/XObject << /Im1 %d 0 R >>" % image
        body = add(b"<< /Length %d >>\nstream\n%s\nendstream" % (len(stream), stream))
        kids.append(add(b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 %d %d] /Resources << %s >> /Contents %d 0 R >>" % (w, h, res, body)))
    objs[0] = b"<< /Type /Catalog /Pages 2 0 R >>"
    objs[1] = b"<< /Type /Pages /Count %d /Kids [%s] >>" % (len(kids), b" ".join(b"%d 0 R" % k for k in kids))
    out, offsets = bytearray(b"%PDF-1.4\n"), []
    for number, body in enumerate(objs, 1):
        offsets.append(len(out))
        out += b"%d 0 obj\n%s\nendobj\n" % (number, body)
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1) + b"".join(b"%010d 00000 n \n" % o for o in offsets)
    return bytes(out + b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objs) + 1, xref))


def _docx() -> bytes:
    """A DOCX written by hand (fixed zip dates): a heading, then dated paragraphs that name people and places."""
    def para(text: str, style: str = "") -> str:
        ppr = f'<w:pPr><w:pStyle w:val="{style}"/></w:pPr>' if style else ""
        return f"<w:p>{ppr}<w:r><w:t>{text}</w:t></w:r></w:p>"

    body = para("The Ashford Ledger", "Heading1") + "".join(para(line) for line in LINES)
    parts = {
        "[Content_Types].xml": '<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>',
        "_rels/.rels": '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>',
        "word/document.xml": '<?xml version="1.0" encoding="UTF-8"?><w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body>{body}</w:body></w:document>",
    }
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in parts.items():
            z.writestr(zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0)), data)
    return out.getvalue()


def _wav(seconds: int = 2, rate: int = 16000) -> bytes:
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(b"".join(struct.pack("<h", int(8000 * math.sin(2 * math.pi * 440 * i / rate))) for i in range(seconds * rate)))
    return out.getvalue()


def _mp3(seconds: int = 2) -> bytes:
    """MPEG-1 Layer III, 128 kbit/s, 44.1 kHz, mono: a 417-byte frame lasts 1152/44100 s; zeroed frames decode to silence."""
    frame = bytes([0xFF, 0xFB, 0x90, 0xC4]) + bytes(413)
    return frame * math.ceil(seconds * 44100 / 1152)


def _exif_rotated() -> bytes:
    """A JPEG whose pixels lie on their side and whose EXIF Orientation 6 says to turn it 90 degrees clockwise to read it."""
    exif = Image.Exif()
    exif[EXIF_ORIENTATION] = 6
    return _save(_page().rotate(90, expand=True), "JPEG", quality=90, exif=exif)


def files() -> dict[str, tuple[bytes, str, dict]]:
    """name -> (bytes, format, what a reader of the file must find)."""
    text = "\n".join(LINES)
    two_up = Image.new("L", (800, 560), 245)
    two_up.paste(_page((400, 560)), (0, 0))
    two_up.paste(_page((400, 560)), (400, 0))
    scans = [(A4, _page((595, 842))), (LETTER, _page((612, 792))), (A4_LAND, _page((842, 595))), ((800, 560), two_up)]
    frames = [_page(), _page(lines=LINES[1:]), _page(lines=LINES[2:])]
    return {
        "digital_single.pdf": (_pdf([(A4, text)]), "pdf", {"pages": 1, "page_sizes": [list(A4)], "text_layer": True, "text": text}),
        "scanned_mixed.pdf": (_pdf(scans), "pdf", {"pages": 4, "page_sizes": [list(s) for s, _ in scans], "text_layer": False,
                                                    "two_up_page": 4}),
        "spread_dark_gutter.jpg": (_save(_spread(40), "JPEG", quality=90), "jpeg", {"size": [800, 560], "gutter": "dark, x 335..365"}),
        "spread_bright_gutter.jpg": (_save(_spread(255), "JPEG", quality=90), "jpeg", {"size": [800, 560], "gutter": "bright, x 335..365"}),
        "exif_rotated.jpg": (_exif_rotated(), "jpeg", {"size": [PX[1], PX[0]], "exif_orientation": 6, "upright_size": list(PX), "text": text}),
        "frames3.tiff": (_save(frames[0], "TIFF", save_all=True, append_images=frames[1:]), "tiff", {"frames": 3, "size": list(PX)}),
        "clean.png": (_save(_page(), "PNG"), "png", {"size": list(PX), "contrast_spread": 225, "text": text}),
        "faded.png": (_save(_page(bg=200, ink=150), "PNG"), "png", {"size": list(PX), "contrast_spread": 50, "text": text}),
        "blank.png": (_save(_page(text=False), "PNG"), "png", {"size": list(PX), "blank": True}),
        "rotated_page.png": (_save(_page().rotate(90, expand=True), "PNG"), "png", {"size": [PX[1], PX[0]], "turned_degrees": 90, "text": text}),
        "ledger.docx": (_docx(), "docx", {"headings": ["The Ashford Ledger"], "paragraphs": list(LINES)}),
        "tone.wav": (_wav(), "wav", {"seconds": 2, "sample_rate": 16000, "channels": 1, "sample_width": 2}),
        "silence.mp3": (_mp3(), "mp3", {"frames": math.ceil(2 * 44100 / 1152), "sample_rate": 44100, "bitrate_kbps": 128}),
    }


def generate(out: Path) -> dict:
    """Write every fixture and the manifest into `out`; returns the manifest."""
    out.mkdir(parents=True, exist_ok=True)
    entries = {}
    for name, (data, kind, expect) in files().items():
        (out / name).write_bytes(data)
        entries[name] = {"sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data), "format": kind, "expect": expect}
    manifest = {"provenance": PROVENANCE, "files": entries,
                "matrix_sha256": hashlib.sha256("".join(f"{n}:{e['sha256']}" for n, e in entries.items()).encode()).hexdigest()}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    return manifest


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    print(generate(Path(sys.argv[1]))["matrix_sha256"])
