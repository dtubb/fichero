"""The crash-path fixture library (#8044): many PDFs, fonts named and never embedded."""

import importlib.util
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
SCRIPT = REPO / "test-fixtures" / "build_unembedded_pdf_library.py"


def _load():
    spec = importlib.util.spec_from_file_location("build_unembedded_pdf_library", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_pdf_names_a_font_and_embeds_none():
    pdf = _load().make_pdf(1, pages=3)
    assert pdf.startswith(b"%PDF-1.4")
    assert pdf.count(b"/Type /Page ") == 3
    assert b"/BaseFont /Futura-FixtureSans" in pdf
    for embedded in (b"/FontFile", b"/FontDescriptor"):
        assert embedded not in pdf


def test_pdf_xref_offsets_point_at_their_objects():
    pdf = _load().make_pdf(0)
    xref_at = int(re.search(rb"startxref\n(\d+)\n", pdf).group(1))
    assert pdf[xref_at:xref_at + 4] == b"xref"
    offsets = [int(m) for m in re.findall(rb"(\d{10}) 00000 n ", pdf)]
    assert offsets
    for number, offset in enumerate(offsets, start=1):
        assert pdf[offset:].startswith(f"{number} 0 obj".encode())


def test_build_writes_n_pdf_documents(tmp_path):
    module = _load()
    summary = module.build(tmp_path / "Crash.fichero", count=4)
    assert summary["count"] == 4
    assert len(summary["doc_ids"]) == 4
    files = sorted((tmp_path / "Crash.fichero" / "files").glob("crash-pdf-*.pdf"))
    assert len(files) == 4
    assert files[0].read_bytes().startswith(b"%PDF-")
