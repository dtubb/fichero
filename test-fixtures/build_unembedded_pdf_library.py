#!/usr/bin/env python3
"""Build a synthetic library of many PDFs whose fonts are NOT embedded (#8044).

The 2026.12.17 crashes (#8041, #8042, #8043) came from opening a library full of
PDFs that name a font and carry no font program, so the renderer has to substitute
one for every page. This builds that library from nothing: every PDF is written by
hand (the PDFs are stdlib-only), each page names a font that no Mac has and has no FontFile.
Never real user data, never field notes, never a real archive.

Usage:
    PYTHONPATH=fichero-server/src python3 test-fixtures/build_unembedded_pdf_library.py OUT.fichero [--count N]

Prints one JSON line: {"path", "count", "folder_id", "doc_ids"}.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SEEDER = REPO / "fichero-server" / "scripts" / "seed_test_library.py"
FOLDER_ID = "crash-folder"
DEFAULT_COUNT = 120
PAGES_PER_PDF = 6
# Not a base-14 name and not installed anywhere: the viewer must substitute it.
FONT_NAMES = ("Garamond-FixtureSerif", "Futura-FixtureSans", "Caslon-FixtureOld", "Bodoni-FixtureDisplay")


def doc_id(index: int) -> str:
    return f"crash-pdf-{index:04d}"


def make_pdf(index: int, pages: int = PAGES_PER_PDF) -> bytes:
    """A valid PDF: one unembedded, non-standard font per document, text on every page."""
    font = FONT_NAMES[index % len(FONT_NAMES)]
    objs: list[bytes] = []  # object n is objs[n-1]
    kids = " ".join(f"{4 + 2 * p} 0 R" for p in range(pages))
    objs.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    objs.append(f"<< /Type /Pages /Kids [{kids}] /Count {pages} >>".encode())
    objs.append(
        f"<< /Type /Font /Subtype /TrueType /BaseFont /{font} /Encoding /WinAnsiEncoding "
        f"/FirstChar 32 /LastChar 32 /Widths [250] >>".encode()
    )
    for p in range(pages):
        page_no = 4 + 2 * p
        stream = (
            f"BT /F1 18 Tf 72 700 Td (Fixture {index} page {p + 1}: "
            f"the quick brown fox jumps over the lazy dog) Tj ET"
        ).encode()
        objs.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Resources << /Font << /F1 3 0 R >> >> /Contents {page_no + 1} 0 R >>".encode()
        )
        objs.append(b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream")
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for n, body in enumerate(objs, start=1):
        offsets.append(len(out))
        out += f"{n} 0 obj\n".encode() + body + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    for off in offsets:
        out += f"{off:010d} 00000 n \n".encode()
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return bytes(out)


def _load_seeder():
    spec = importlib.util.spec_from_file_location("seed_test_library", SEEDER)
    if spec is None or spec.loader is None:
        raise ImportError(f"could not load seeder at {SEEDER}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def build(path: Path, count: int = DEFAULT_COUNT) -> dict:
    if count < 1:
        raise ValueError("count must be at least 1")
    seeder = _load_seeder()
    seeder.seed(path)
    db = seeder.db_manager.get_database(path)
    db.save(seeder.Document(id=FOLDER_ID, name="Unembedded Fonts", doc_type=seeder.DocType.folder))
    ids = []
    for i in range(count):
        dst = path / "files" / f"{doc_id(i)}.pdf"
        dst.write_bytes(make_pdf(i))
        db.save(
            seeder.Document(
                id=doc_id(i),
                parent_id=FOLDER_ID,
                name=f"Unembedded {i:04d}.pdf",
                doc_type=seeder.DocType.file,
                file_type=seeder.FileType.pdf,
                status=seeder.Status.completed,
                path=str(dst.relative_to(path)),
            )
        )
        ids.append(doc_id(i))
    seeder.db_manager.close_all()
    return {"path": str(path), "count": count, "folder_id": FOLDER_ID, "doc_ids": ids}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", help="Path of the .fichero library to create (must not exist)")
    parser.add_argument("--count", type=int, default=DEFAULT_COUNT)
    args = parser.parse_args()
    out = Path(args.out)
    if out.exists():
        print(f"refusing to overwrite {out}", file=sys.stderr)
        return 2
    print(json.dumps(build(out, args.count)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
