"""The recipe fixture matrix is the same bytes every time and every file is what its manifest says (#8267)."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
import wave
import zipfile
from pathlib import Path

import pytest
from PIL import Image

from fichero_server.media.pdf_render import PdfPages

_SPEC = importlib.util.spec_from_file_location("recipe_fixture_matrix", Path(__file__).parents[3] / "scripts" / "recipe_fixture_matrix.py")
matrix = importlib.util.module_from_spec(_SPEC)
sys.modules["recipe_fixture_matrix"] = matrix
_SPEC.loader.exec_module(matrix)


@pytest.fixture(scope="module")
def made(tmp_path_factory):
    root = tmp_path_factory.mktemp("matrix")
    return root, matrix.generate(root / "a"), matrix.generate(root / "b")


def test_two_generations_are_byte_identical(made):
    root, a, b = made
    assert a == b
    assert set(a["files"]) >= {"digital_single.pdf", "scanned_mixed.pdf", "exif_rotated.jpg", "frames3.tiff", "clean.png",
                               "faded.png", "blank.png", "rotated_page.png", "ledger.docx", "tone.wav", "silence.mp3"}
    for name in a["files"]:
        assert (root / "a" / name).read_bytes() == (root / "b" / name).read_bytes()


def test_the_manifest_hashes_match_the_files(made):
    root, manifest, _ = made
    assert json.loads((root / "a" / "manifest.json").read_text()) == manifest
    for name, entry in manifest["files"].items():
        assert hashlib.sha256((root / "a" / name).read_bytes()).hexdigest() == entry["sha256"]


def test_recipe_fixture_matrix_valid(made):
    import pypdfium2 as pdfium
    import pypdfium2.raw as pdfium_raw

    root, manifest, _ = made
    d = root / "a"
    with PdfPages(d / "digital_single.pdf") as single:  # the engine's reader, not PyMuPDF (#4609)
        assert single.count == 1 and "harvest ledger" in single.text(0)
    with PdfPages(d / "scanned_mixed.pdf") as mixed:
        sizes = [tuple(round(x) for x in mixed.size(i)) for i in range(mixed.count)]
        assert all(not mixed.text(i).strip() for i in range(mixed.count)), "a scanned page has no text layer"
    assert sizes == [tuple(s) for s in manifest["files"]["scanned_mixed.pdf"]["expect"]["page_sizes"]]
    assert len(set(sizes)) == 4
    scans = pdfium.PdfDocument(d / "scanned_mixed.pdf")
    assert all(any(True for _ in page.get_objects(filter=[pdfium_raw.FPDF_PAGEOBJ_IMAGE])) for page in scans), \
        "each scanned page holds an image"
    rotated = Image.open(d / "exif_rotated.jpg")
    assert rotated.getexif()[0x0112] == 6 and rotated.size == (560, 400)
    assert Image.open(d / "frames3.tiff").n_frames == 3
    assert Image.open(d / "clean.png").size == (400, 560)
    assert Image.open(d / "blank.png").convert("L").getextrema() == (245, 245)
    low, high = Image.open(d / "faded.png").convert("L").getextrema()
    assert 40 <= high - low <= 60
    assert Image.open(d / "rotated_page.png").size == (560, 400)
    for jpg in ("spread_dark_gutter.jpg", "spread_bright_gutter.jpg"):
        assert Image.open(d / jpg).size == (800, 560)
    with zipfile.ZipFile(d / "ledger.docx") as z:
        assert z.testzip() is None and "Ashford Ledger" in z.read("word/document.xml").decode()
    with wave.open(str(d / "tone.wav")) as w:
        assert (w.getframerate(), w.getnchannels(), w.getnframes()) == (16000, 1, 32000)
    mp3 = (d / "silence.mp3").read_bytes()
    assert mp3[:2] == b"\xff\xfb" and len(mp3) == 417 * manifest["files"]["silence.mp3"]["expect"]["frames"]


def test_no_private_material_is_claimed(made):
    assert made[1]["provenance"]["private_material"] == "none"
