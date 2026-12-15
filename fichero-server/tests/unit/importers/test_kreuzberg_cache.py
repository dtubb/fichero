"""Coverage for kreuzberg cache environment routing."""

import os
import subprocess
import sys


def test_explicit_kreuzberg_cache_dir_is_preserved():
    env = os.environ.copy()
    env["KREUZBERG_CACHE_DIR"] = "/tmp/fichero-test-kreuzberg"
    result = subprocess.run(
        [sys.executable, "-c", "import os; import fichero_server.loaders.kreuzberg_cache; print(os.environ['KREUZBERG_CACHE_DIR'])"],
        check=True,
        capture_output=True,
        text=True,
        env=env,
    )
    assert result.stdout.strip() == "/tmp/fichero-test-kreuzberg"


def _import_probe(script: str) -> str:
    """Run `script` in a clean interpreter and return its stdout."""
    return subprocess.run(
        [sys.executable, "-c", script],
        check=True,
        capture_output=True,
        text=True,
        env=os.environ.copy(),
    ).stdout.strip()


def test_engine_startup_does_not_import_kreuzberg():
    """Engine startup must not pay for the extraction stack (2026-09-01).

    Importing the FastAPI app used to pull kreuzberg's 66 MB Rust binding and
    charset_normalizer — 114 modules, ~69 MB of reads — because
    `kreuzberg_cache` did that work at MODULE scope and `api.main` imports it
    for its cheap env-var side effect. That is pure launch latency: nothing in
    the extraction stack is needed until a document is actually extracted.

    This pins the fast path. If it fails, someone put the prewarm (or another
    `import kreuzberg`) back on the import path of `api.main`.
    """
    out = _import_probe(
        "import sys; import fichero_server.api.uds_transport;"
        " print('kreuzberg' in sys.modules, 'charset_normalizer' in sys.modules)"
    )
    assert out == "False False", f"extraction stack imported at engine startup: {out}"


def test_startup_still_routes_the_kreuzberg_cache_dir():
    """The CHEAP side effect stays at startup — only the costly half moved."""
    out = _import_probe(
        "import os; import fichero_server.api.uds_transport;"
        " print(bool(os.environ.get('KREUZBERG_CACHE_DIR')))"
    )
    assert out == "True"


def test_loaders_prewarm_before_any_kreuzberg_ffi():
    """The deadlock guard still fires — just later, and off the launch path.

    The 2026-08-09 freeze root: kreuzberg's sync Rust FFI holds the GIL while
    its worker threads lazily import Python modules, which deadlocks the whole
    engine. The fix requires pdfium bound and those modules cached BEFORE the
    first FFI call — an ordering guarantee, not a startup one. Every
    `import kreuzberg` in the engine sits inside a function in `pdf_loader` /
    `document_loader`, and both call `prewarm_for_extraction()` at their own
    module scope, which is strictly earlier.
    """
    for module in ("document_loader", "pdf_loader"):
        out = _import_probe(
            f"import sys; import fichero_server.loaders.{module};"
            " from fichero_server.loaders import kreuzberg_cache;"
            " print(kreuzberg_cache._PREWARMED, 'charset_normalizer' in sys.modules)"
        )
        assert out == "True True", f"{module} did not prewarm before FFI: {out}"


# ---- Kreuzberg's PDF work uses the pdfium the bundle ships, in process (#5650) ----------------------------------


def _probe_pdf(tmp_path):
    from fichero_server.loaders.kreuzberg_cache import _PROBE_PDF

    path = tmp_path / "probe.pdf"
    path.write_bytes(_PROBE_PDF)
    return path


def test_the_bundled_pdfium_is_resolved_beside_the_kreuzberg_package_without_importing_it():
    out = _import_probe(
        "import sys; from fichero_server.loaders import kreuzberg_cache as k;"
        " p = k.bundled_own_pdfium_path();"
        " print(p.name, p.parent.name, 'kreuzberg' in sys.modules)"
    )
    assert out == "kreuzberg_own_pdfium.dylib kreuzberg False"


def test_in_the_sandbox_the_bind_path_becomes_a_link_to_the_bundled_pdfium(tmp_path, monkeypatch):
    from fichero_server.loaders import kreuzberg_cache

    bundled = tmp_path / "bundle" / "kreuzberg_own_pdfium.dylib"
    bundled.parent.mkdir()
    bundled.write_bytes(b"own pdfium bytes")
    monkeypatch.setattr(kreuzberg_cache, "bundled_own_pdfium_path", lambda: bundled)
    monkeypatch.setenv("TMPDIR", str(tmp_path))
    monkeypatch.setenv("APP_SANDBOX_CONTAINER_ID", "app.fichero.fichero")

    kreuzberg_cache.prepare_pdfium()

    bind = tmp_path / "kreuzberg-pdfium" / "libpdfium.dylib"
    assert bind.is_symlink() and bind.resolve() == bundled.resolve()
    assert bind.stat().st_size == bundled.stat().st_size  # what Kreuzberg's size check reads


def test_in_the_sandbox_a_bundle_without_the_pdfium_says_so_and_turns_kreuzberg_off(tmp_path, monkeypatch):
    import pytest

    from fichero_server.loaders import kreuzberg_cache

    missing = tmp_path / "bundle" / "kreuzberg_own_pdfium.dylib"
    monkeypatch.setattr(kreuzberg_cache, "bundled_own_pdfium_path", lambda: missing)
    monkeypatch.setenv("TMPDIR", str(tmp_path))
    monkeypatch.setenv("APP_SANDBOX_CONTAINER_ID", "app.fichero.fichero")
    monkeypatch.setattr(kreuzberg_cache, "_KREUZBERG_PDF_USABLE", None)

    with pytest.raises(kreuzberg_cache.PdfiumNotBundled, match="kreuzberg_own_pdfium.dylib"):
        kreuzberg_cache.bind_bundled_pdfium()
    said = []

    class _Logger:
        def warning(self, message, *args):
            said.append(message % args)

        info = warning

    assert kreuzberg_cache.kreuzberg_pdf_usable(logger=_Logger()) is False
    assert any("kreuzberg_own_pdfium.dylib" in line for line in said), said
    assert not (tmp_path / "kreuzberg-pdfium").exists()


def test_in_the_sandbox_kreuzberg_extracts_in_process_and_loads_the_bundled_pdfium(tmp_path, monkeypatch):
    """The engine test: no worker is started, and the pdfium Kreuzberg maps is the bundle's file.

    The bundle's file is Kreuzberg's own pdfium, taken the way the staging script takes it. The bind path
    is a link to it, so Kreuzberg skips its own extraction; if it fell back to extracting, the bind path
    would be a regular file and the bundle's file would not be among the process's mapped libraries.
    """
    import sys

    import pytest

    if sys.platform != "darwin":
        pytest.fail("the bundled pdfium is a macOS library; this test runs on the engine-macos job")

    import importlib.util

    from fichero_server.loaders import kreuzberg_cache

    spec = importlib.util.spec_from_file_location(
        "place_kreuzberg_own_pdfium",
        os.path.join(os.path.dirname(__file__), "..", "..", "..", "..", "scripts", "place_kreuzberg_own_pdfium.py"),
    )
    placer = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(placer)
    bundled = tmp_path / "bundle" / "kreuzberg_own_pdfium.dylib"
    bundled.parent.mkdir()
    assert placer.extract_own_pdfium(tmp_path / "scratch", bundled) == 0

    monkeypatch.setattr(kreuzberg_cache, "bundled_own_pdfium_path", lambda: bundled)
    monkeypatch.setattr(kreuzberg_cache, "_KREUZBERG_PDF_USABLE", None)
    monkeypatch.setenv("TMPDIR", str(tmp_path / "tmp"))
    (tmp_path / "tmp").mkdir()
    monkeypatch.setenv("APP_SANDBOX_CONTAINER_ID", "app.fichero.fichero")

    def _no_worker(*_a, **_k):
        raise AssertionError("a worker process was started")

    monkeypatch.setattr(kreuzberg_cache, "_run_worker", _no_worker)
    monkeypatch.setattr(kreuzberg_cache, "_fork_worker", _no_worker)

    kreuzberg_cache.prepare_pdfium()
    assert kreuzberg_cache.kreuzberg_pdf_usable() is True
    kreuzberg_cache.extract_pdf_pages_subprocess(_probe_pdf(tmp_path))

    bind = tmp_path / "tmp" / "kreuzberg-pdfium" / "libpdfium.dylib"
    assert bind.is_symlink(), "Kreuzberg replaced the link with a pdfium of its own"
    mapped = subprocess.run(
        ["/usr/sbin/lsof", "-p", str(os.getpid()), "-Fn"], capture_output=True, text=True, check=False
    ).stdout
    assert os.path.realpath(bundled) in mapped, "Kreuzberg did not load the bundle's pdfium"
