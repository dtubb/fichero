"""PDFium is called by one thread at a time (#8042).

The 2026-12-17 crash: three threads inside ``FPDF_LoadPage`` built PDFium's installed-font map at once and the engine
died with SIGSEGV. The stress runs in a child process so a segfault fails the test instead of killing pytest.
"""

from __future__ import annotations

import ast
import os
import subprocess
import sys
from pathlib import Path

from _scan_files import scan_rglob


SRC = Path(__file__).resolve().parents[3] / "src" / "fichero_server"
FIXTURES = Path(__file__).resolve().parents[4] / "test-fixtures" / "files"

_STRESS = r"""
import sys, threading
from contextlib import nullcontext
if sys.argv[1] == "unlocked":
    import fichero_server.core.pdfium_lock as lock
    lock.PDFIUM_LOCK = nullcontext()  # the lock removed: pdf_render takes the name at import
from fichero_server.media.pdf_render import PdfPages

paths = sys.argv[2:]
with PdfPages(paths[0]) as pdf:  # a single-threaded warm-up: the race needs no fresh process
    pdf.render(0, 0.5)

def work(n):
    for i in range(40):
        with PdfPages(paths[(n + i) % len(paths)]) as pdf:
            pdf.render(i % pdf.count, 0.5)
            pdf.text(0)

threads = [threading.Thread(target=work, args=(n,)) for n in range(3)]
for t in threads:
    t.start()
for t in threads:
    t.join()
print("survived")
"""


def _stress(mode: str) -> subprocess.CompletedProcess:
    env = {**os.environ, "PYTHONPATH": os.pathsep.join(sys.path)}
    pdfs = [str(FIXTURES / "sample.pdf"), str(FIXTURES / "multipage.pdf")]
    return subprocess.run([sys.executable, "-c", _STRESS, mode, *pdfs], env=env, capture_output=True, text=True, timeout=300)


def test_threads_rendering_pdfs_with_fonts_do_not_crash():
    for _ in range(3):
        done = _stress("locked")
        assert done.returncode == 0 and "survived" in done.stdout, (done.returncode, done.stderr[-500:])


def test_the_stress_is_red_without_the_lock():
    crashed = [_stress("unlocked").returncode != 0 for _ in range(5)]
    assert any(crashed), "the stress never crashed with the lock removed: it proves nothing"


#: The only modules that may name pypdfium2: the wrapper that holds the lock, and the one that copies pypdfium2's
#: dylib beside Kreuzberg's binding (it loads no PDF).
_ALLOWED = {"media/pdf_render.py", "loaders/kreuzberg_cache.py"}


def _names_pdfium(tree: ast.AST) -> list[int]:
    lines = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import) and any(a.name.split(".")[0] == "pypdfium2" or a.name.startswith("pypdfium2_raw") for a in node.names):
            lines.append(node.lineno)
        elif isinstance(node, ast.ImportFrom) and (node.module or "").split(".")[0] in {"pypdfium2", "pypdfium2_raw"}:
            lines.append(node.lineno)
        elif isinstance(node, ast.Attribute) and node.attr.startswith("FPDF"):
            lines.append(node.lineno)
        elif isinstance(node, ast.Name) and node.id.startswith("FPDF"):
            lines.append(node.lineno)
    return lines


def test_no_module_outside_the_lock_wrapper_imports_pypdfium2_or_calls_fpdf():
    offenders = []
    for path in scan_rglob(SRC, "*.py"):
        rel = path.relative_to(SRC).as_posix()
        if rel in _ALLOWED:
            continue
        for line in _names_pdfium(ast.parse(path.read_text(), filename=str(path))):
            offenders.append(f"{rel}:{line}")
    assert not offenders, f"PDFium is reached only through PdfPages (core/pdfium_lock.py): {offenders}"


def test_the_guard_sees_a_direct_import():
    assert _names_pdfium(ast.parse("import pypdfium2 as p\nfrom pypdfium2 import raw\nraw.FPDF_LoadPage(1)"))


def test_the_async_guard_holds_the_same_lock():
    import asyncio

    from fichero_server.core import pdfium_lock

    async def run():
        async with pdfium_lock.async_pdfium():
            assert pdfium_lock.PDFIUM_LOCK.locked()
        assert not pdfium_lock.PDFIUM_LOCK.locked()

    asyncio.run(run())
