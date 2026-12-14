"""
Route the kreuzberg extraction cache to ~/Library/Caches/com.fichero.fichero/kreuzberg/
so it stays out of the working directory of whichever process invokes it.

Without this shim, kreuzberg writes its msgpack/meta cache to `.kreuzberg/`
relative to cwd — which means running the backend or tests from the repo
root leaves `.kreuzberg/` polluting `git status` (#589).

Import this module for its side effect **before** importing or calling
kreuzberg. `document_loader` and `pdf_loader` both import it at the top
so any callsite that triggers an extraction has the env var set.
"""

import os
import shutil
from pathlib import Path

# ~/Library/Caches per Apple HIG: this is regenerable derived data, not user
# content. OS may prune it under disk pressure; Time Machine skips it.
_KREUZBERG_CACHE = (
    Path.home() / "Library" / "Caches" / "com.fichero.fichero" / "kreuzberg"
)

# One-time migration from the previous Application Support location.
# Safe to remove this block after 0.0.3 ships.
_LEGACY_CACHE = (
    Path.home()
    / "Library"
    / "Application Support"
    / "com.fichero.fichero"
    / "kreuzberg"
)
if _LEGACY_CACHE.exists() and not _KREUZBERG_CACHE.exists():
    _KREUZBERG_CACHE.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(_LEGACY_CACHE), str(_KREUZBERG_CACHE))

# Only set if the operator hasn't already overridden via env — respects
# explicit user config (e.g. tests pointing to a tmpdir).
if not os.environ.get("KREUZBERG_CACHE_DIR"):
    _KREUZBERG_CACHE.mkdir(parents=True, exist_ok=True)
    os.environ["KREUZBERG_CACHE_DIR"] = str(_KREUZBERG_CACHE)


# ---------------------------------------------------------------------------
# pdfium quarantine strip (#4555, live-diagnosed 2026-08-09 on the sandboxed
# Dev Embedded engine).
#
# kreuzberg's Rust core binds libpdfium.dylib from a per-user extraction dir
# ($TMPDIR/kreuzberg-pdfium/). In a SANDBOXED engine that extraction is
# written with com.apple.quarantine — and Gatekeeper refuses dlopen of
# quarantined, non-notarized code with "library load disallowed by system
# policy" NO MATTER what entitlements the process holds (live-proven: the
# rung-2 {app-sandbox, inherit, disable-library-validation} signature still
# failed; stripping the xattr + a fresh process loaded pdfium and the same
# scanned PDF extracted cleanly). Every PDF then imported with page images
# but no extracted text.
#
# Two levers, both idempotent, both best-effort:
#  1. If the extraction is already there (persists across spawns), strip the
#     quarantine BEFORE kreuzberg's first bind in this process — a failed
#     bind is cached per-process, so post-failure stripping only helps the
#     NEXT spawn.
#  2. If it is not there yet, pre-place the wheel's own bundled
#     libpdfium.dylib and strip the copy — the extractor accepts an existing
#     file, so the quarantined first-extraction never happens.
# ---------------------------------------------------------------------------


def _strip_quarantine(path: Path) -> None:
    # ctypes, not os.removexattr: the os-module xattr API is LINUX-ONLY —
    # on macOS Python it does not exist, so the first draft of this fix was
    # a silent no-op (caught by the unit test). libc's removexattr is the
    # real call; in-process, so no subprocess for the sandbox to police.
    import ctypes
    import ctypes.util

    try:
        libc = ctypes.CDLL(ctypes.util.find_library("c"), use_errno=True)
        libc.removexattr(str(path).encode(), b"com.apple.quarantine", 0)
    except Exception:
        pass  # not quarantined / no libc — both fine


def _is_quarantined(path: Path) -> bool:
    """Whether `path` exists and carries com.apple.quarantine (libc getxattr; macOS only)."""
    import ctypes
    import ctypes.util

    if not path.exists():
        return False
    try:
        libc = ctypes.CDLL(ctypes.util.find_library("c"), use_errno=True)
        return libc.getxattr(str(path).encode(), b"com.apple.quarantine", None, 0, 0, 0) >= 0
    except Exception:
        return False


def _place_from_pypdfium2(target: Path, logger=None) -> bool:
    """Copy pypdfium2's wheel dylib beside kreuzberg's binding, dev-venv only.

    Returns True when the file exists on exit. Refuses quietly when the
    directory is not writable (a sealed bundle — the build step owns that
    case) or pypdfium2 is absent (the dependency now pins it, but an old
    venv may predate that).
    """
    try:
        if not os.access(str(target.parent), os.W_OK):
            return False
        import pypdfium2_raw  # noqa: PLC0415 — resolve the wheel's dylib

        source = Path(pypdfium2_raw.__file__).parent / "libpdfium.dylib"
        if not source.exists():
            return False
        shutil.copy2(source, target)
        _strip_quarantine(target)
        if logger:
            logger.info(
                "pdfium: placed %s beside kreuzberg's binding (dev venv self-heal)",
                source,
            )
        return True
    except Exception as exc:
        if logger:
            logger.warning("pdfium: dev-venv placement failed: %s", exc)
        return False


def _bind_path() -> Path:
    """Where kreuzberg extracts and binds pdfium: `std::env::temp_dir()/kreuzberg-pdfium/` (kreuzberg 4.x
    `pdf/bundled.rs`; there is no setting for another path)."""
    return Path(os.environ.get("TMPDIR", "/tmp")) / "kreuzberg-pdfium" / "libpdfium.dylib"


def _sandboxed() -> bool:
    from fichero_server.security.security_scoped_access import _engine_is_sandboxed

    return _engine_is_sandboxed()


BUNDLED_OWN_PDFIUM_NAME = "kreuzberg_own_pdfium.dylib"


class PdfiumNotBundled(RuntimeError):
    """The app bundle carries no Kreuzberg pdfium at the path the engine looks in."""


def bundled_own_pdfium_path() -> Path:
    """Where the bundle keeps Kreuzberg's own pdfium (placed by `scripts/place_kreuzberg_own_pdfium.py`):
    beside the kreuzberg package, found without importing it (an import binds the FFI)."""
    import importlib.util

    spec = importlib.util.find_spec("kreuzberg")
    if spec is None or not spec.submodule_search_locations:
        raise PdfiumNotBundled("the kreuzberg package is not installed, so there is no bundled pdfium to use")
    return Path(next(iter(spec.submodule_search_locations))) / BUNDLED_OWN_PDFIUM_NAME


def bind_bundled_pdfium(logger=None) -> Path:
    """Make Kreuzberg's bind path a symlink to the bundle's own pdfium; return the bundled file.

    Kreuzberg keeps an existing file at the bind path when its size is within 1% of its own pdfium's and
    loads it instead of extracting (and quarantining) a copy. The bundled file is that pdfium, byte for byte,
    signed with the app. Raises PdfiumNotBundled, naming the path, when the bundle does not have it.
    """
    bundled = bundled_own_pdfium_path()
    if not bundled.is_file():
        raise PdfiumNotBundled(
            f"the app bundle has no Kreuzberg pdfium at {bundled}; "
            "scripts/place_kreuzberg_own_pdfium.py places it when the engine is staged"
        )
    bind = _bind_path()
    bind.parent.mkdir(parents=True, exist_ok=True)
    if bind.is_symlink() and bind.resolve() == bundled.resolve():
        return bundled
    if bind.exists() or bind.is_symlink():
        bind.unlink()
    bind.symlink_to(bundled)
    if logger:
        logger.info("pdfium: %s links to the bundled %s", bind, bundled)
    return bundled


def _remove_quarantined_bind(logger=None) -> None:
    """Delete a quarantined pdfium a sandboxed engine left at the bind path (it wrote it, so it may
    delete it). Left there, anything that loads it raises macOS's "libpdfium.dylib Not Opened" dialog
    (seen 2026-10-10 at 07:53, a copy written at 00:09 by the hard-link fallback)."""
    bind = _bind_path()
    if _is_quarantined(bind):
        try:
            bind.unlink()
            if logger:
                logger.info("pdfium: removed a quarantined copy at %s", bind)
        except OSError as exc:
            if logger:
                logger.warning("pdfium: could not remove the quarantined copy at %s: %s", bind, exc)


def prepare_pdfium(logger=None) -> None:
    """Point kreuzberg's pdfium bind path at the SIGNED bundled dylib.

    A HARDLINK, not a copy and not a symlink (live-iterated 2026-08-09,
    three failure modes measured on the sandboxed Dev Embedded engine):
    - a COPY written by the sandboxed engine is quarantined by its own
      write, and the sandbox refuses to REMOVE com.apple.quarantine, so a
      copy can never be made loadable from inside;
    - a SYMLINK got the engine KILLED OUTRIGHT at dlopen — no Python
      traceback, no faulthandler output, the AMFI hard-kill signature;
    - the entitlement alone (disable-library-validation) did not unblock
      the quarantined copy.
    A hardlink shares the INODE of the wheel's own dylib inside the signed
    app bundle: no quarantine xattr can exist on it separately, dlopen sees
    a regular file at the path kreuzberg binds, and the extractor skips its
    doomed quarantined write because the path exists.
    """
    if _sandboxed():
        _remove_quarantined_bind(logger)
        try:
            bind_bundled_pdfium(logger)
        except (PdfiumNotBundled, OSError) as exc:
            if logger:
                logger.warning("pdfium: %s", exc)
        return
    try:
        import kreuzberg  # noqa: PLC0415 — resolve the wheel's location

        bundled = Path(kreuzberg.__file__).parent / "libpdfium.dylib"
        if not bundled.exists():
            # DEV VENV self-heal (2026-09-04, Daniel's "libpdfium.dylib Not
            # Opened" dialog): the kreuzberg wheel ships NO dylib — the
            # build places pypdfium2's copy beside the binding in the BUNDLE
            # (place_pdfium_for_kreuzberg.py), but a pip venv never ran that
            # step, so the Rust binding extracted a quarantined copy at
            # runtime and Gatekeeper refused it. When the site-packages dir
            # is writable (every dev venv; never a sealed bundle, which has
            # the file already), do the same placement here, sourcing from
            # the pypdfium2 wheel this project now depends on.
            placed = _place_from_pypdfium2(bundled, logger)
            if not placed:
                if logger:
                    logger.warning(
                        "pdfium: no bundled libpdfium.dylib and no pypdfium2 "
                        "source to place — kreuzberg PDF extraction will fail "
                        "closed to the pypdf fallback"
                    )
                return
        tmpdir = Path(os.environ.get("TMPDIR", "/tmp"))
        target_dir = tmpdir / "kreuzberg-pdfium"
        target = target_dir / "libpdfium.dylib"
        target_dir.mkdir(parents=True, exist_ok=True)
        try:
            if target.stat().st_ino == bundled.stat().st_ino:
                return  # already hardlinked to the bundle
        except OSError:
            pass
        if target.exists() or target.is_symlink():
            # A previous run's quarantined extraction, or the symlink shape
            # that got the process AMFI-killed.
            target.unlink()
        try:
            os.link(bundled, target)
        except OSError:
            # Cross-volume (hardlink impossible): last resort is the copy;
            # it may be quarantined, in which case only entitled builds load.
            shutil.copy2(bundled, target)
            _strip_quarantine(target)
            if _is_quarantined(target):
                target.unlink()  # never leave a quarantined dylib where something can load it
                return
        if logger:
            logger.info("pdfium bind path hardlinked to bundled dylib: %s", target)
    except Exception as exc:  # pragma: no cover - defensive
        if logger:
            logger.warning("pdfium preparation failed (PDF text extraction may degrade): %s", exc)


import sys  # noqa: E402 — deliberate: runs after prepare_pdfium is defined


# ---------------------------------------------------------------------------
# kreuzberg PDF usability gate (2026-08-09, the freeze root).
#
# kreuzberg's PDF path is a SYNC Rust-FFI call that does not release the GIL.
# When its pdfium bind hangs (the quarantined-extraction dance above), every
# Python thread stops — event loop included — so the WHOLE ENGINE freezes,
# /api/health goes dark, and the app watchdog SIGKILLs it: the silent engine
# deaths and multi-minute UI stalls Daniel hit all evening.
#
# The gate probes kreuzberg's PDF extraction ONCE, in a SUBPROCESS with a
# hard timeout — a hang or a kill in the probe can never touch the engine.
# When the probe fails, callers skip kreuzberg for PDFs (pypdf still extracts
# text layers; scans import as page images pending OCR) instead of gambling
# the process on it.
# ---------------------------------------------------------------------------

_KREUZBERG_PDF_USABLE: bool | None = None

# A minimal one-page PDF, enough to force the pdfium bind.
_PROBE_PDF = (
    b"%PDF-1.1\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n"
    b"2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n"
    b"3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 100 100]>>endobj\n"
    b"trailer<</Root 1 0 R>>\n%%EOF"
)


def kreuzberg_pdf_usable(logger=None) -> bool:
    """True when kreuzberg can bind pdfium in this installation."""
    global _KREUZBERG_PDF_USABLE
    if _KREUZBERG_PDF_USABLE is not None:
        return _KREUZBERG_PDF_USABLE
    import subprocess
    import tempfile

    if _sandboxed():
        # Kreuzberg always extracts its own pdfium to $TMPDIR, which the sandbox quarantines (macOS then shows
        # "libpdfium.dylib Not Opened"). The bundle ships that pdfium, signed, and the bind path links to it,
        # so Kreuzberg loads it and extracts nothing. No probe and no worker: the sandboxed stub cannot start
        # one (it hung 60 s, 2026-10-10 00:10); the extraction runs in process on a thread.
        try:
            bind_bundled_pdfium(logger)
            _KREUZBERG_PDF_USABLE = True
        except (PdfiumNotBundled, OSError) as exc:
            _KREUZBERG_PDF_USABLE = False
            if logger:
                logger.warning("kreuzberg PDF extraction off in the sandboxed app: %s", exc)
        return _KREUZBERG_PDF_USABLE
    bind = _bind_path()
    if _is_quarantined(bind):
        # The sandbox could neither hard-link the bundled pdfium here nor strip the quarantine from its copy,
        # and a quarantined pdfium wedges the bind: the probe below would hang its full 60 s on every run
        # before the pypdf split took over (seen 2026-10-10 in the Dev Embedded app). Go straight to pypdf.
        _KREUZBERG_PDF_USABLE = False
        if logger:
            logger.warning("kreuzberg PDF extraction off for this run: its pdfium copy at %s is quarantined "
                           "(text-layer PDFs extract via pypdf)", bind)
        return _KREUZBERG_PDF_USABLE
    try:
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as f:
            f.write(_PROBE_PDF)
            probe_path = f.name
        returncode, stderr = _run_worker(
            _worker_env({**os.environ, "FICHERO_PDFIUM_PROBE_PDF": probe_path}),
            timeout=60,
        )
        _KREUZBERG_PDF_USABLE = returncode == 0
        if not _KREUZBERG_PDF_USABLE and logger:
            logger.warning(
                "kreuzberg PDF probe failed (rc=%s) — scanned-PDF text "
                "extraction disabled for this run; text-layer PDFs still "
                "extract via pypdf. stderr tail: %s",
                returncode,
                (stderr or b"")[-300:].decode(errors="replace"),
            )
    except subprocess.TimeoutExpired:
        _KREUZBERG_PDF_USABLE = False
        if logger:
            logger.warning(
                "kreuzberg PDF probe HUNG (>60s) — pdfium bind wedge; "
                "kreuzberg disabled for PDFs this run (the engine stays alive)"
            )
    except Exception as exc:  # pragma: no cover - defensive
        _KREUZBERG_PDF_USABLE = False
        if logger:
            logger.warning("kreuzberg PDF probe errored: %s — disabled", exc)
    return _KREUZBERG_PDF_USABLE


# ---------------------------------------------------------------------------
# Extraction prewarm (2026-08-09 freeze fixes, moved off the launch path
# 2026-09-01). Both halves are wedge fixes that must precede kreuzberg's FFI;
# neither needs to happen at engine startup. See the function's docstring.
# ---------------------------------------------------------------------------
_PREWARMED = False


def prewarm_for_extraction() -> None:
    """Do the two things that must happen BEFORE kreuzberg's FFI ever runs.

    Both used to run at module scope, which put them on the ENGINE LAUNCH path:
    `api.main` imports this module for its cheap env-var side effect, and paid
    ~1s (cold: more) to import kreuzberg and charset_normalizer for work that
    only matters once a document is actually extracted (Daniel, 2026-09-01:
    "launch is still slower than I would like").

    Deferring them is safe because it does not weaken the invariant either one
    exists for. The invariant is "done before the first kreuzberg FFI call",
    NOT "done at startup": every `import kreuzberg` in the engine lives inside
    a function in `pdf_loader` / `document_loader`, and BOTH of those modules
    call this at their own import — which is strictly earlier, and neither is
    imported at engine startup. Idempotent, so the second caller is free.
    """
    global _PREWARMED
    if _PREWARMED:
        return
    _PREWARMED = True

    # pdfium bind path — see prepare_pdfium's own docstring for the ladder.
    if sys.platform == "darwin":
        prepare_pdfium()

    # kreuzberg's Rust pipeline calls back into Python from FFI threads, and
    # those callbacks LAZILY import modules (charset_normalizer.api was caught
    # mid-import at the 2026-08-09 freeze). A lazy import from an FFI callback
    # deadlocks: the sync FFI entry holds the GIL while its worker needs the
    # import lock — every thread in the engine stops, health goes dark, the
    # watchdog SIGKILLs. Importing them here, single-threaded and ahead of the
    # first extraction, means the callback only ever finds cached modules.
    # Best-effort: a missing module just falls out.
    for _lazy in ("charset_normalizer", "charset_normalizer.api"):
        try:
            __import__(_lazy)
        except Exception:  # noqa: S112 — absence is kreuzberg's problem, not fatal
            pass


def _worker_command() -> list[str]:
    """The dev/venv out-of-process worker invocation (`python -m`).

    Only reached from `_run_worker`'s dev branch: sys.executable IS a real
    python there (sys.base_prefix would escape the venv to a bare interpreter
    with no kreuzberg). The shipped bundle no longer re-execs its app stub —
    it fork()s instead (see `_fork_worker`), because the sandboxed stub cannot
    launch as a grandchild.
    """
    import sys

    return [str(Path(sys.executable)), "-m", "fichero_server._pdfium_probe"]


def _worker_env(env: dict) -> dict:
    env = dict(env)
    env["BRIEFCASE_MAIN_MODULE"] = "fichero_server._pdfium_probe"
    return env


def run_worker_from_env() -> int:
    """The kreuzberg worker body — reads its mode from the env, returns an
    exit code. Shared by BOTH out-of-process shapes so each does exactly one
    measured thing:
      • dev/venv: `python -m fichero_server._pdfium_probe` (a real child python)
      • shipped bundle: a fork()ed child of the engine (see `_fork_worker`)

    Modes (env-driven):
      - FICHERO_KREUZBERG_EXTRACT_INPUT/_OUTPUT: extract per-page records and
        write {"pages": [...]} JSON to the output path.
      - FICHERO_PDFIUM_PROBE_PDF: bind pdfium by extracting the probe PDF; 0 on
        success (the availability gate).
    """
    import json

    extract_in = os.environ.get("FICHERO_KREUZBERG_EXTRACT_INPUT")
    extract_out = os.environ.get("FICHERO_KREUZBERG_EXTRACT_OUTPUT")
    probe = os.environ.get("FICHERO_PDFIUM_PROBE_PDF")

    # Bind pdfium and pre-import the FFI-callback deps BEFORE touching kreuzberg
    # (prepare_pdfium's hardlink is idempotent; see prewarm's docstring).
    prewarm_for_extraction()

    import kreuzberg

    if extract_in and extract_out:
        cfg = kreuzberg.ExtractionConfig(pages=kreuzberg.PageConfig(extract_pages=True))
        result = kreuzberg.extract_file_sync(extract_in, None, cfg)
        with open(extract_out, "w", encoding="utf-8") as f:
            json.dump({"pages": result.pages or []}, f, default=str)
        return 0

    if probe:
        kreuzberg.extract_file_sync(probe, None, kreuzberg.ExtractionConfig())
        return 0

    print("no mode env set", file=sys.stderr)
    return 64


def _fork_worker(env: dict, timeout: int) -> tuple[int, bytes]:
    """Bundle out-of-process shape: run the worker in a fork()ed child.

    WHY FORK, NOT RE-EXEC (root cause, #4555 / 2026-09-06): the shipped engine
    has no standalone python — the only way to re-exec was its own Briefcase
    app STUB with BRIEFCASE_MAIN_MODULE. But the notarized DMG re-signs that
    stub with `{app-sandbox, inherit}` (FicheroEngine.entitlements, since the
    2026-08-27 "one sandbox everywhere" ruling). `com.apple.security.inherit`
    is SINGLE-LEVEL: the engine is already an inherit child of the sandboxed
    app, so re-execing the stub makes a SECOND-level inherit grandchild that
    can never establish its sandbox — it wedges in `_libsecinit_appsandbox`
    (a >60s hang in the real container; a SIGTRAP from an unsandboxed parent),
    before Python starts. The probe then always times out → kreuzberg disabled
    → pypdf split → no searchable text. (Dev works via `python -m`; Dev Embedded
    worked because its engine is COPIED unsandboxed — so #4555, validated there
    2026-08-09, never saw this; only the sandboxed DMG channel hits it.)

    fork() does NOT execve, so dyld initializers and `_libsecinit_appsandbox`
    never re-run: the child stays in the engine's already-established sandbox
    (kernel-inherited across fork, no entitlement needed) and gets the SAME
    process isolation #4555 wants — a hung pdfium bind costs the child its life
    at `timeout`, never the engine's. Blast radius is confined: the child only
    reads a PDF and writes a temp JSON, never the DB or shared state, and any
    child failure already degrades to the pypdf split, exactly as today.

    UNVERIFIED IN A SEALED BUNDLE until the next DMG rebuild — the fork path is
    proven functionally in the dev venv, and the sandbox-hang avoidance is
    sound by construction (no exec ⇒ no libsecinit), but the notarized channel
    can only be confirmed by a rebuilt, re-signed DMG.

    Returns (returncode, stderr_bytes); raises subprocess.TimeoutExpired on
    timeout, matching the dev subprocess path so callers are unchanged.
    """
    import multiprocessing
    import subprocess

    def _entry() -> None:
        code = 70
        try:
            os.environ.update(env)
            code = run_worker_from_env()
        except BaseException:  # noqa: BLE001 — report, then die with a nonzero code
            import traceback

            traceback.print_exc()
        os._exit(code)

    ctx = multiprocessing.get_context("fork")
    proc = ctx.Process(target=_entry)
    proc.start()
    proc.join(timeout)
    if proc.is_alive():
        proc.terminate()
        proc.join(5)
        if proc.is_alive():
            proc.kill()
            proc.join(5)
        raise subprocess.TimeoutExpired(cmd="fork:_pdfium_probe", timeout=timeout)
    return (proc.exitcode or 0), b""


def _run_worker(env: dict, timeout: int) -> tuple[int, bytes]:
    """Run the kreuzberg worker out-of-process for THIS layout.

    Dev/venv re-execs a real python (`python -m`); the shipped bundle CANNOT
    re-exec its own `{app-sandbox, inherit}` stub as a grandchild (it hangs in
    `_libsecinit_appsandbox` — see `_fork_worker`), so it fork()s instead.
    Returns (returncode, stderr_bytes); raises subprocess.TimeoutExpired.
    """
    import subprocess

    exe = Path(sys.executable)
    if exe.name.lower().startswith("python"):
        proc = subprocess.run(
            _worker_command(), capture_output=True, timeout=timeout, env=env,
        )
        return proc.returncode, (proc.stderr or b"")
    return _fork_worker(env, timeout)


class KreuzbergSubprocessError(RuntimeError):
    """The out-of-process kreuzberg extraction failed (rc, timeout, bad JSON)."""


def _extract_pdf_pages_in_process(path, timeout: int) -> list:
    """Per-page kreuzberg extraction on a thread of this process (the sandboxed app starts no worker).

    `prewarm_for_extraction` has already cached the modules Kreuzberg's FFI callbacks import. The bind path
    links to the bundled pdfium, so the FFI loads the signed copy.
    """
    from concurrent.futures import ThreadPoolExecutor
    from concurrent.futures import TimeoutError as FutureTimeout

    prewarm_for_extraction()

    def _run() -> list:
        import kreuzberg

        cfg = kreuzberg.ExtractionConfig(pages=kreuzberg.PageConfig(extract_pages=True))
        return kreuzberg.extract_file_sync(str(path), None, cfg).pages or []

    pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="kreuzberg-pdf")
    try:
        return pool.submit(_run).result(timeout=timeout)
    except FutureTimeout as exc:
        raise KreuzbergSubprocessError(f"kreuzberg extraction did not finish in {timeout}s") from exc
    except Exception as exc:
        raise KreuzbergSubprocessError(f"kreuzberg extraction failed: {exc}") from exc
    finally:
        pool.shutdown(wait=False)


def extract_pdf_pages_subprocess(path, timeout: int = 300) -> list:
    """Per-page kreuzberg extraction, OUT OF PROCESS (#4555).

    The in-process call deadlocked the whole engine (sync FFI holds the GIL
    while callbacks lazily import C extensions — charset_normalizer one
    faulthandler dump, uuid_utils the next; the list does not converge).
    A child does the extraction and hands back JSON; a hang costs the child
    its life at `timeout`, never the engine's.
    """
    import json
    import subprocess
    import tempfile

    if _sandboxed():
        return _extract_pdf_pages_in_process(path, timeout)

    with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as out:
        out_path = out.name
    env = {
        **os.environ,
        "FICHERO_KREUZBERG_EXTRACT_INPUT": str(path),
        "FICHERO_KREUZBERG_EXTRACT_OUTPUT": out_path,
    }
    try:
        returncode, stderr = _run_worker(_worker_env(env), timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        raise KreuzbergSubprocessError(
            f"kreuzberg worker timed out after {timeout}s (killed; engine unharmed)"
        ) from exc
    if returncode != 0:
        tail = (stderr or b"")[-400:].decode(errors="replace")
        raise KreuzbergSubprocessError(
            f"kreuzberg worker rc={returncode}: {tail}"
        )
    try:
        with open(out_path, encoding="utf-8") as f:
            return json.load(f).get("pages") or []
    except (OSError, ValueError) as exc:
        raise KreuzbergSubprocessError(f"worker output unreadable: {exc}") from exc
    finally:
        try:
            os.unlink(out_path)
        except OSError:
            pass
