"""Kraken's neural line segmenter, as a geometry provider behind the OCR seam.

Kraken finds LINES — a polygon and a baseline per written line — and reads
nothing. That is the point. Apple Vision reads well and localises badly on
historical hands: measured 2026-09-04 on Caciques 533r (17th-century Spanish
secretary hand, ~30 lines), macOS 26's document request found 6 lines and
7 words while Kraken found 33 line polygons with baselines in 13.4s. On modern
cursive the two agree closely and Apple is faster, so this is not a better
engine; it is the engine that still works on the material an archive is made
of.

## #4959 (2026-09-20): Kraken ships INSIDE the engine bundle, not a runtime
## install, and runs IN-PROCESS, not a child process

There used to be a separate venv, built and pip-installed the first time
someone asked for it. Two things killed that design:

* Building it with `venv.EnvBuilder` copied or symlinked `sys.executable` —
  inside the sandboxed app that IS the signed `Fichero Server` stub, and the
  sandbox refuses the copy outright (`[Errno 1] Operation not permitted`).
* Even a venv that avoided that would fail one step later: a sandboxed app's
  own write is quarantined, and macOS refuses to `dlopen` a quarantined
  native library. Kraken's missing dependencies (scikit-image, shapely,
  coremltools, lxml) are native code. `fichero-server/pyproject.toml`
  already records this exact lesson for `libpdfium.dylib`.
* It is also forbidden outright on the Mac App Store tier (Guideline 2.5.2:
  no downloading/installing/executing code that changes the app's
  functionality — model WEIGHTS are data and are fine; Kraken's own code is
  not).

So Kraken is installed at BUILD time — `scripts/install_kraken_into_engine_
bundle.py`, called from `scripts/release-all.sh` after the engine bundle
stages and before signing, reading its pinned version and missing-package
list from `pyproject.toml`'s `[tool.fichero.kraken_bundle]` table (ONE place)
— and ships signed and notarized with the app, same as torch (already in the
bundle via pykeen). `is_installed()` now means exactly "is `kraken`
importable" — there is nothing left to provision.

A SECOND design also fell, one ruling later: routing every call through a
`kraken_worker.py` child process, spawned by re-executing the app's own
signed stub via `FICHERO_RUN_MODULE`. Proven broken (2026-09-20, live test)
before it shipped: that re-exec is a subprocess of the ALREADY
sandboxed-inherit-child engine process — the exact shape `_libsecinit_
appsandbox` hangs on (#4555, `kreuzberg_cache.py::_fork_worker`'s docstring:
a second-level `com.apple.security.inherit` grandchild can never establish
its own sandbox). `fork()` was considered and rejected too: this engine
process already has torch loaded (via pykeen), and forking that and then
importing lightning/torch again in the child is the textbook unsafe case.

So Kraken runs IN-PROCESS, through the ONE seam below (`_kraken_call`) — the
old isolation bought nothing once torch was already loaded in this same
process anyway. Two rules this module still keeps:

* Its output speaks the existing ``OCRGeometryResult`` vocabulary — normalized
  top-left boxes, a named pixel frame, a carried ``rendition_id`` — so nothing
  downstream can tell a Kraken box from an Apple one.
* `import kraken` (and `htrmopo`) happens LAZILY, only inside `_kraken_call`'s
  own callees — never at module import — so importing this module never pays
  the cost and never requires Kraken to be installed (engine start-up time,
  and the packaging import test, are unaffected).
"""

from __future__ import annotations

import ctypes
import re
import ctypes.util
import contextlib
import contextvars
import functools
import importlib
import importlib.metadata
import importlib.util
import json
import logging
import warnings
import os
import sys
import threading
import time
from pathlib import Path
from typing import Any, Callable, TypeVar

from fichero_server.core.atomic_json import card_lock, write_json_atomic
from fichero_server.db.paths import model_store_root
from fichero_server.execution.throttle import MemoryShortError
from fichero_server.media.ocr_geometry import (
    OCRGeometryBox,
    OCRGeometryLevel,
    OCRGeometryResult,
    OCRGeometryStatus,
    geometry_unavailable,
)

logger = logging.getLogger(__name__)

from fichero_server.core.no_model_in_get import ModelWorkInGet  # noqa: E402

_T = TypeVar("_T")


class ReadLine(str):
    """A line Kraken read: its text, and how sure Kraken was of it (#5707: the readings written onto a page's lines
    kept no certainty, so #5694's bar never fired on a real run). A `str`, so every caller that reads text is
    unchanged."""

    confidence: float | None
    char_confidences: list[float] | None
    #: Where each character starts along the line's baseline, 0 to 1 (`segment-editor.char-positions-kept`); None when
    #: the reader gave no cuts.
    char_positions: list[float] | None

    def __new__(cls, text: str, *, confidence: float | None = None, char_confidences: list[float] | None = None,
                char_positions: list[float] | None = None):
        made = super().__new__(cls, text)
        made.confidence, made.char_confidences, made.char_positions = confidence, char_confidences, char_positions
        return made


def char_positions(record: object) -> list[float] | None:
    """`segment-editor.char-positions-kept`: where each character of a Kraken baseline record starts along its
    baseline, as a fraction of the baseline's length, from the record's raw cuts (each a (start, end) distance along
    the baseline in pixels). None, never a guess, when the record has no cuts, or not one per character."""
    cuts = getattr(record, "_cuts", None)
    length = float(getattr(record, "_bl_length", 0.0) or 0.0)
    text = str(getattr(record, "prediction", "") or "")
    if not cuts or length <= 0 or len(cuts) != len(text):
        return None
    try:
        starts = [min(float(cut[0]), float(cut[1])) for cut in cuts]
    except (TypeError, ValueError, IndexError):
        return None
    return [round(min(max(start / length, 0.0), 1.0), 4) for start in starts]

#: Kraken's pinned version and its missing-package list live in
#: `pyproject.toml`'s `[tool.fichero.kraken_bundle]` table -- the build step
#: and the packaging test read that table directly. This module deliberately
#: does NOT duplicate it: `runtime_status()` below reports whatever is
#: ACTUALLY importable (`importlib.metadata`), so a status report can never
#: drift from what really shipped in a given build.

_PROVIDER = "kraken"
_MODEL = "blla"

# =============================================================================
# Kraken model catalog (#4671 follow-up — Daniel's "No models found")
# =============================================================================
#
# Two kinds of Kraken model:
#
# * SEGMENTATION — finding the lines. `blla` is Kraken's built-in neural
#   segmenter and ships INSIDE the package, so it needs no separate download;
#   it is "installed" exactly when Kraken itself is importable. This is what
#   Fichero's OCR-geometry seam uses today.
#
# * RECOGNITION (HTR/OCR) — reading the lines. These are separate `.mlmodel`
#   files retrieved by DOI with `kraken get <DOI>` (stored under
#   ~/.local/share/htrmopo). A short HARDCODED shortlist of known-good general
#   Latin-script models, measured from Zenodo. Fichero does not yet run a
#   Kraken recognition pass — this makes the models installable so the picker
#   is populated and the pieces are in place.
#
# CURATION IS PROVISIONAL: these are sensible general Latin-script options, NOT
# a considered pick for Daniel's Spanish 1870-1930 court hand. He knows the
# paleography; the shortlist is flagged for his call and this table is the one
# place to edit it.
KRAKEN_RECOGNITION_MODELS: dict[str, dict[str, object]] = {
    "kraken-mccatmus": {
        "doi": "10.5281/zenodo.13788177",
        "display_name": "McCATMuS (multi-script HTR)",
        "size_bytes": 16_173_802,
        "note": "General transcription of handwritten, printed and typewritten "
                "documents, 16th-21st century, multi-script. A broad Latin-script "
                "starting point; not tuned for any one hand.",
    },
    "kraken-catmus-medieval": {
        "doi": "10.5281/zenodo.12743230",
        "display_name": "CATMuS Medieval",
        "size_bytes": 16_332_989,
        "note": "Medieval manuscripts in Latin script (Old/Middle French, Latin, "
                "Spanish and other languages).",
    },
}

_MODEL_DATA_DIRNAME = "kraken-models"


def _kraken_data_dir(home: Path | None = None) -> Path:
    """Where HTR model downloads and their markers live -- DATA, unlike the
    old `kraken-runtime`: this directory holds nothing that needs to be
    signed or notarized, so it stays an ordinary app-state directory."""
    override = os.environ.get("FICHERO_KRAKEN_DATA_DIR")
    if override:
        return Path(override).expanduser()
    return model_store_root(home) / _MODEL_DATA_DIRNAME


def recognition_model_dir(home: Path | None = None) -> Path:
    """Where completed recognition-model installs are recorded (our markers)."""
    return _kraken_data_dir(home) / "recognition"


def recognition_data_home(home: Path | None = None) -> Path:
    """XDG_DATA_HOME we point `kraken get` at, so the .mlmodel lands in OUR tree.

    `kraken get` writes to ``$XDG_DATA_HOME/htrmopo/<uuid>/`` with an opaque
    UUID dir. Rather than reverse-map DOI→uuid, we make that base a directory we
    own, then scan it for the fetched ``.mlmodel`` — a deterministic path under
    the app's control instead of the user's global ``~/.local/share``.
    """
    return _kraken_data_dir(home) / "htr-data"


def _global_marker_path(model_id: str, home: Path | None = None) -> Path:
    return recognition_model_dir(home) / f"{model_id}.installed"


def _marker_path(model_id: str, home: Path | None = None) -> Path:
    """A reader's record: the global store's marker, else, for a reader Fichero trained, its record
    inside an open project (#5539; `training.project_models`), else the global path (not there)."""
    marker = _global_marker_path(model_id, home)
    if not marker.exists() and model_id.startswith(TRAINED_READER_PREFIX):
        from fichero_server.training.project_models import find_kraken_record

        return find_kraken_record(model_id) or marker
    return marker


def is_recognition_model_installed(model_id: str, home: Path | None = None) -> bool:
    """Whether a recognition model has been fetched whole: our marker, and for a downloaded reader its file is there,
    nothing half-fetched (`*.part`) sits beside it, and it is the size the download recorded
    (`source.model.partial-download-is-not-installed`, #5857). A partial download is never offered as installed."""
    marker = _marker_path(model_id, home)
    if not marker.exists():
        return False
    if model_id.startswith(TRAINED_READER_PREFIX):
        return True  # a reader Fichero trained lands whole from its job; it is not downloaded
    return not recognition_download_problem(model_id, home)


def recognition_download_problem(model_id: str, home: Path | None = None) -> str | None:
    """Why a downloaded reader is not whole, in words, or None when it is: its file missing, a `.part` beside it, or
    a size other than the one recorded."""
    marker = _marker_path(model_id, home)
    try:
        record = json.loads(marker.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return "its record is unreadable"
    path = record.get("model_path")
    if not path:
        return None
    file = Path(marker.parent / path)
    if not file.is_file():
        return "its model file is missing"
    if any(file.parent.glob("*.part")):
        return "its download did not finish"
    recorded = record.get("bytes")
    if isinstance(recorded, int) and recorded and file.stat().st_size != recorded:
        return "its file is not the size that was downloaded"
    return None


def recognition_partial_bytes(model_id: str, home: Path | None = None) -> int:
    """How much of an unfinished download is on disk (its `.part` files); 0 when none."""
    folder = recognition_data_home(home) / model_id
    return sum(p.stat().st_size for p in folder.rglob("*.part")) if folder.is_dir() else 0


def recognition_model_path(model_id: str, home: Path | None = None) -> str | None:
    """Filesystem path to a downloaded recognition ``.mlmodel``, or None.

    Reads the path recorded at download time. None means "not downloaded (or the
    fetch could not be located)" — the caller must say so rather than run
    kraken against a path that is not there.
    """
    marker = _marker_path(model_id, home)
    if not marker.exists():
        return None
    # The one installed check (`is_recognition_model_installed`): a stale marker over a partial download, a missing file
    # or a file of another size than the download recorded resolves to nothing, so no path (a run, Start, the
    # evaluation, training) picks a reader that is not whole (`source.model.partial-download-is-not-installed`, #5857).
    if not is_recognition_model_installed(model_id, home):
        return None
    try:
        data = json.loads(marker.read_text(encoding="utf-8"))
    except Exception:
        return None
    path = data.get("model_path")
    # A record inside a project names its file relative to itself, so a moved project still finds it.
    return str(marker.parent / path) if path else None


def recognition_model_bytes(model_id: str, home: Path | None = None) -> int:
    """The size on disk of an installed reader's model file (a folder's files summed); 0 when it is not there
    (#5617: a downloaded reader's size is its file's when its record does not state one)."""
    path = recognition_model_path(model_id, home)
    if not path:
        return 0
    p = Path(path)
    try:
        if p.is_dir():
            return sum(f.stat().st_size for f in p.rglob("*") if f.is_file())
        return p.stat().st_size if p.is_file() else 0
    except OSError:
        return 0


#: A Kraken reader's weights run to megabytes; a model file under this is empty or cut short (#5617).
SMALLEST_READER_BYTES = 1024


def recognition_model_problem(model_id: str, home: Path | None = None) -> str | None:
    """Why an installed reader cannot read, in words, or None when its model file is there and not empty (#5617,
    `source.find.broken-reader-unusable`). Read on listing, so a broken reader is never offered to a step."""
    path = recognition_model_path(model_id, home)
    if not path or not Path(path).exists():
        return "the model file is missing"
    size = recognition_model_bytes(model_id, home)
    if size == 0:
        return "the model file is empty"
    if size < SMALLEST_READER_BYTES:
        return f"the model file is empty ({size} bytes; a reader's weights run to megabytes)"
    return None


#: A Kraken reader named by its record in Kraken's model repository (HTRMoPo, on Zenodo), not only
#: the catalogue's short list: `kraken-zenodo-<record number>` (#5388 follow-up, 2026-10-03).
_ZENODO_READER = re.compile(r"^kraken-zenodo-(\d+)$")


def repository_listing() -> dict[str, dict[str, object]]:
    """Kraken's model repository as `kraken list` reads it: htrmopo's listing of Zenodo's `ocr_models`
    community, {doi: {"v0"|"v1": record}} (#5519, `recipes.discovery`). Network: many requests on a
    first call (htrmopo caches what it read); call only when the person asked and egress allows it."""
    from htrmopo import get_listing

    return get_listing()


#: A Kraken reader hosted on Hugging Face (`library_name: kraken`): `kraken-hf-<owner>--<repo>`
#: (`source.onboard.model-search-kraken-on-hub`).
_HUB_READER = re.compile(r"^kraken-hf-([A-Za-z0-9_.-]{1,96}?)--([A-Za-z0-9_.-]{1,96})$")


def reader_id_for_hub(repo: str) -> str:
    """The model id under which a Hugging Face Kraken repository is downloaded and run. A name holding `--` could not be
    read back from its id, so it has none."""
    owner, _, name = repo.partition("/")
    if not owner or not name or "--" in owner or "--" in name or "/" in name:
        raise ValueError(f"{repo!r} has no reader id (owner/name without '--')")
    return f"kraken-hf-{owner}--{name}"


def hub_files(repo: str) -> list[dict[str, object]]:
    """The one model file of a Kraken repository on Hugging Face, as [{url, size, revision}]: the URL is pinned to the commit
    the Hub answered with (`revision`), never `main`, so the file that was read is the file that downloads. Raises, before
    anything downloads, when the Hub says the repository is not a Kraken model or holds other than one `.mlmodel` or
    `.safetensors` file. Network."""
    from urllib.parse import quote

    import requests

    found = requests.get(f"https://huggingface.co/api/models/{repo}", params={"blobs": "true"}, timeout=60)
    found.raise_for_status()
    info = found.json()
    if "kraken" not in (info.get("tags") or []) and info.get("library_name") != "kraken":
        raise ValueError(f"{repo} is not a Kraken model on Hugging Face")
    revision = str(info.get("sha") or "main")
    files = [{"url": f"https://huggingface.co/{repo}/resolve/{revision}/{quote(str(s['rfilename']))}", "size": s.get("size"),
              "revision": revision}
             for s in info.get("siblings") or [] if str(s["rfilename"]).endswith((".mlmodel", ".safetensors"))]
    if len(files) != 1:
        raise ValueError(f"{repo} holds {len(files)} model files; Fichero reads a repository with exactly one "
                         "(.mlmodel or .safetensors), and downloads nothing from this one")
    return files


def reader_id_for_doi(doi: str) -> str:
    """The model id under which a repository reader's DOI is downloaded and run."""
    return f"kraken-zenodo-{str(doi).rsplit('.', 1)[-1]}"


#: A reader Fichero trained (`compute.tune.model-comes-back-as-a-card`, #5398): `kraken-trained-<job>`.
#: It is never downloaded; it lands from its training job with a card naming where it came from.
TRAINED_READER_PREFIX = "kraken-trained-"


def trained_reader_card(model_id: str | None, home: Path | None = None) -> dict[str, object] | None:
    """The card a landed trained reader carries (its provenance), or None."""
    if not (model_id or "").startswith(TRAINED_READER_PREFIX):
        return None
    marker = _marker_path(str(model_id), home)
    try:
        card = json.loads(marker.read_text(encoding="utf-8")).get("trained")
    except (OSError, ValueError):
        return None
    return card if isinstance(card, dict) else None


def trained_readers(home: Path | None = None) -> list[tuple[str, dict[str, object]]]:
    """Every landed trained reader, (model id, card), newest first."""
    from fichero_server.training.project_models import open_project_kraken_ids

    found = []
    ids = [m.name[: -len(".installed")] for m in recognition_model_dir(home).glob(f"{TRAINED_READER_PREFIX}*.installed")]
    for model_id in dict.fromkeys(ids + open_project_kraken_ids()):  # the global copy first, then open projects'
        card = trained_reader_card(model_id, home)
        if card is not None:
            found.append((model_id, card))
    return sorted(found, key=lambda row: str(row[1].get("trained_at", "")), reverse=True)


def recognition_spec(model_id: str | None) -> dict[str, object] | None:
    """The catalogue entry for ``model_id``, a repository reader's {doi}, or a trained reader's
    {trained: card}; None for anything else."""
    if model_id in KRAKEN_RECOGNITION_MODELS:
        return KRAKEN_RECOGNITION_MODELS[model_id]
    match = _ZENODO_READER.match(model_id or "")
    if match:
        return {"doi": f"10.5281/zenodo.{match.group(1)}"}
    hub = _HUB_READER.match(model_id or "")
    if hub:
        return {"hf": f"{hub.group(1)}/{hub.group(2)}"}
    from fichero_server.llm.trocr_runtime import repo_of

    if (trocr := repo_of(model_id)) is not None:  # a TrOCR model: downloaded by the same job, loaded by trocr_runtime
        return {"trocr": trocr}
    card = trained_reader_card(model_id)
    return {"trained": card} if card is not None else None


def resolve_recognition_model(model_ref: str) -> tuple[str, str | None]:
    """(filesystem path, catalog id) for a recognition-model reference.

    A catalog id ("kraken-mccatmus") resolves to the app's downloaded copy; a
    literal ``.mlmodel`` path is used as-is. Raises a clear, actionable error
    when a catalog model is not installed or a path is missing — never returns a
    path that is not there (the caller must say "install it", not run against
    nothing). One source of truth for both the workflow seam and any node.
    """
    if recognition_spec(model_ref):
        resolved = recognition_model_path(model_ref)
        if not resolved:
            problem = recognition_download_problem(model_ref) if _marker_path(model_ref).exists() else None
            if problem:  # a partial download is said in words, and Start fetches the rest (#5857)
                raise RuntimeError(
                    f"The Kraken reader {recognition_display_name(model_ref)} was not downloaded whole ({problem}): "
                    "Start downloads the rest before the steps that read with it, or Settings › Models downloads it now."
                )
            # By its name, never its id; Start fetches it itself, so never "download it first" (#5801).
            raise RuntimeError(
                f"The Kraken reader {recognition_display_name(model_ref)} is not on this Mac yet: Start downloads "
                "it before the steps that read with it, or Settings › Models downloads it now."
            )
        return resolved, model_ref
    if not model_ref:
        raise RuntimeError(
            "Kraken recognition needs a model — a catalog id (e.g. "
            "'kraken-mccatmus') or a path to a .mlmodel."
        )
    if not Path(model_ref).exists():
        raise RuntimeError(f"Kraken recognition model not found: {model_ref}")
    return model_ref, None


def remove_recognition_model(model_id: str, home: Path | None = None) -> None:
    """Forget a recognition model (drops our marker; htrmopo cache is kraken's)."""
    marker = _marker_path(model_id, home)
    if marker.exists():
        marker.unlink()


class KrakenRuntimeMissingError(RuntimeError):
    """Raised when Kraken segmentation is asked of a build without Kraken.

    Should be unreachable in a real release (Kraken is bundled, always
    importable) — this is a genuine "something is wrong with this build"
    signal, not a "go install it" prompt any more.
    """


class KrakenSegmentationError(RuntimeError):
    """Raised when the segmenter ran and did not return usable geometry."""


class KrakenMemoryUnavailableError(MemoryShortError):
    """Raised when the machine cannot safely run Kraken right now (#4987). A `MemoryShortError`: the
    job lane waits on it and runs the page again when memory allows, it never fails a job (#5524).

    "Know before running": Kraken shares this process with the rest of the
    engine (#4959), so its peak memory IS the engine's peak memory, and it
    is measured (`agent-work/reviews/kraken-memory-4987.md`, 2026-09-20, M1
    16 GB) to settle into a 2.3-3.6 GB peak band per page and NOT give that
    memory back afterward. A message a non-programmer can act on: what
    Kraken needs, what is free right now, and that closing other apps or
    waiting will help.
    """


# #4987: the declared need: ONE named constant, measured, not guessed.
# Measured 2026-09-20 on an M1 MacBook Pro (16 GB): a page peaks at 2.3 to
# 3.6 GB resident once warm (agent-work/reviews/kraken-memory-4987.md). The
# floor is what the machine must have AVAILABLE, which is not the same number:
# in that same measurement every run SUCCEEDED with 3.3 to 5.5 GB available
# (rows C, E and I ran at 3.3 to 3.9 GB), because macOS compresses and pages
# other work while memory pressure is normal. A 4 GB floor would have refused
# runs the measurement itself completed, and on a 16 GB laptop in ordinary use
# would refuse most of the time. So: pressure must be NORMAL (the real safety
# signal) and at least 2.5 GB must be available (the report's own minimum).
# Override with the environment variable for a machine where this is wrong.
_DEFAULT_KRAKEN_MEMORY_NEED_BYTES = int(2.5 * 1024**3)
_MEMORY_NEED_ENV_VAR = "FICHERO_KRAKEN_MEMORY_NEED_MB"

# kern.memorystatus_vm_pressure_level values (Apple's dispatch_source
# memorypressure levels; verified live via `sysctl kern.memorystatus_vm_
# pressure_level` and the matching ctypes read, 2026-09-20).
_PRESSURE_NORMAL = 1
_PRESSURE_CRITICAL = 4

# Mach `host_statistics64` — the public struct layout from Apple's
# <mach/vm_statistics.h>, reproduced here only because ctypes needs a field
# layout to read into; no subprocess, no new dependency.
_HOST_VM_INFO64 = 4


class _VMStatistics64(ctypes.Structure):
    _fields_ = [
        ("free_count", ctypes.c_uint32),
        ("active_count", ctypes.c_uint32),
        ("inactive_count", ctypes.c_uint32),
        ("wire_count", ctypes.c_uint32),
        ("zero_fill_count", ctypes.c_uint64),
        ("reactivations", ctypes.c_uint64),
        ("pageins", ctypes.c_uint64),
        ("pageouts", ctypes.c_uint64),
        ("faults", ctypes.c_uint64),
        ("cow_faults", ctypes.c_uint64),
        ("lookups", ctypes.c_uint64),
        ("hits", ctypes.c_uint64),
        ("purges", ctypes.c_uint64),
        ("purgeable_count", ctypes.c_uint32),
        ("speculative_count", ctypes.c_uint32),
        ("decompressions", ctypes.c_uint64),
        ("compressions", ctypes.c_uint64),
        ("swapins", ctypes.c_uint64),
        ("swapouts", ctypes.c_uint64),
        ("compressor_page_count", ctypes.c_uint32),
        ("throttled_count", ctypes.c_uint32),
        ("external_page_count", ctypes.c_uint32),
        ("internal_page_count", ctypes.c_uint32),
        ("total_uncompressed_pages_in_compressor", ctypes.c_uint64),
    ]


_HOST_VM_INFO64_COUNT = ctypes.sizeof(_VMStatistics64) // ctypes.sizeof(ctypes.c_int)


def _kraken_memory_need_bytes() -> int:
    """The declared need, overridable per-machine via env var (MB)."""
    override = os.environ.get(_MEMORY_NEED_ENV_VAR)
    if override:
        try:
            return int(float(override) * 1024 * 1024)
        except ValueError:
            logger.warning(
                "%s=%r is not a number; using the default", _MEMORY_NEED_ENV_VAR, override
            )
    return _DEFAULT_KRAKEN_MEMORY_NEED_BYTES


#: What a page needs free while its models are already in memory: the page's own image, segmentation maps and line
#: crops (`_PAGE_BYTES` is the budget for a page read at once, this is the floor to START one). The cold figure
#: (`_kraken_memory_need_bytes`) also pays to load blla and the reader; a resident page does not. Provisional,
#: measured nowhere yet: the per-page log line (`kraken page ...`) and the benchmark will say if it is wrong.
_RESIDENT_WORKING_NEED_BYTES = 768 * 1024**2


#: The models the next call will use, by kind -> key (None: any key): set by the entry points that know them, read by
#: `kraken_need_bytes`. A page that finds lines needs the line finder; one that reads also needs its reader. Unset: both.
_WANTED: contextvars.ContextVar[dict[str, str | None]] = contextvars.ContextVar(
    "kraken_wanted", default={"segment": "blla", "read": None})


#: The page the next segmentation reads, in megapixels of the network's input (`network_megapixels`); None: not known.
_PAGE_MEGAPIXELS: contextvars.ContextVar[float | None] = contextvars.ContextVar("kraken_page_megapixels", default=None)

#: Kraken's blla scales every page to this height, whatever the scan's size (kraken/blla.mlmodel input spec).
_NETWORK_HEIGHT = 1800
#: Measured 2026-11-19 (iMac M4, convolutions banded): peak = 0.5 GB + 0.6 GB per megapixel of the network's input
#: (a portrait page 1.9 GB, a two-page spread 3.4 GB).
_NETWORK_BASE_BYTES = int(0.5 * 1024**3)
_NETWORK_BYTES_PER_MEGAPIXEL = int(0.6 * 1024**3)


def network_megapixels(width: int, height: int) -> float:
    """The network's input in megapixels for a `width` x `height` page: Kraken scales the height to 1800 and keeps the ratio."""
    return width * _NETWORK_HEIGHT / height * _NETWORK_HEIGHT / 1e6


def kraken_models_resident() -> bool:
    """Whether every model the next call will use is in memory now, with the key it will ask for: the call loads
    nothing (a held line finder with no reader, or another reader, still loads one)."""
    return all(kind in _RESIDENT and (key is None or _RESIDENT[kind][0] == key) for kind, key in _WANTED.get().items())


def kraken_need_bytes() -> int:
    """What the next Kraken page needs free to start: the working need alone when every model it uses is already
    resident (`kraken_models_resident`), the cold-load figure (`_kraken_memory_need_bytes`, 2.5 GB) otherwise. For work
    that IS the next Kraken page only: the page guard, the page fan-out, the reader's batch and `model_need` for a
    loaded Kraken. NOT the shared floor other heavy work asks (`throttle.heavy_work_need_bytes` stays cold)."""
    return max(_page_need_bytes(), _reader_peak_bytes())


def _reader_peak_bytes() -> int:
    """The measured peak of the reader the next call reads with (`readers.memory.guard-knows-the-reader`): its card's
    `memory_gb`; 0 when the call names no reader or no shipped card names it, or the environment sets the figure."""
    path = _WANTED.get().get("read")
    if not path or os.environ.get(_MEMORY_NEED_ENV_VAR):
        return 0
    from fichero_server.recipes.cards import reader_peak_bytes

    return reader_peak_bytes(path) or 0


def _page_need_bytes() -> int:
    cold = _kraken_memory_need_bytes()
    megapixels = _PAGE_MEGAPIXELS.get()
    if megapixels is not None and not os.environ.get(_MEMORY_NEED_ENV_VAR):  # the page's own size, not the flat figure
        working = int(_NETWORK_BYTES_PER_MEGAPIXEL * megapixels)
        return max(_RESIDENT_WORKING_NEED_BYTES, working) if kraken_models_resident() else _NETWORK_BASE_BYTES + working
    return min(cold, _RESIDENT_WORKING_NEED_BYTES) if kraken_models_resident() else cold


def _available_memory_bytes(
    *,
    free_percent: Callable[[], int | None] | None = None,
    physical_bytes: Callable[[], int | None] | None = None,
    reclaimable_bytes: Callable[[], int | None] | None = None,
) -> int | None:
    """THE reading of what this Mac can hand out without crashing (#5537): what macOS itself counts
    as free, the number `memory_pressure` prints as "System-wide memory free percentage", times the
    Mac's physical memory. That percentage is the sysctl `kern.memorystatus_level`, which the kernel
    keeps from its pageable pages -- the Mach `host_statistics64` fields `free_count + active_count +
    inactive_count + speculative_count`, i.e. everything that is neither wired nor already
    compressed: file-backed pages it can drop, purgeable pages it can empty, and app pages the
    compressor can squeeze (checked live 2026-10-06, M1 Pro 16 GB: level 39%, those four fields
    37.5%). The older reading, free + inactive + speculative only (`_mach_reclaimable_bytes`),
    left the compressor out: on the 8 GB Air it said 2.2 GB free while `memory_pressure` said 64%,
    and every 3B vision load was refused. The larger of the two is used (the Mach reading stands in
    when the sysctl cannot be read). The real crash guard is pressure (`_memory_pressure_level`):
    CRITICAL refuses whatever this says. Readers are injectable for tests; ``None`` when nothing
    can be read."""
    percent = (free_percent or _memory_free_percent)()
    total = (physical_bytes or _physical_memory_bytes)()
    raw = (reclaimable_bytes or _mach_reclaimable_bytes)()
    readings = [r for r in (total * percent // 100 if percent is not None and total else None, raw)
                if r is not None]
    return max(readings) if readings else None


def _sysctl_int(name: bytes, ctype: Any = ctypes.c_int) -> int | None:
    """One integer sysctl, read in-process (no subprocess); None when it cannot be read."""
    try:
        libc = ctypes.CDLL("libc.dylib")
        value = ctype(0)
        size = ctypes.c_size_t(ctypes.sizeof(value))
        if libc.sysctlbyname(name, ctypes.byref(value), ctypes.byref(size), None, 0) != 0:
            return None
    except Exception:  # noqa: BLE001 — a missing sysctl must degrade, not crash
        return None
    return int(value.value)


def _memory_free_percent() -> int | None:
    """`kern.memorystatus_level`: macOS's own free percentage (what `memory_pressure` prints)."""
    return _sysctl_int(b"kern.memorystatus_level")


def _physical_memory_bytes() -> int | None:
    """`hw.memsize`: this Mac's physical memory."""
    return _sysctl_int(b"hw.memsize", ctypes.c_uint64)


def _mach_reclaimable_bytes() -> int | None:
    """Free + inactive + speculative pages: memory macOS can hand out without compressing anything.

    #4987 follow-up: `psutil` is NOT in the shipped bundle's dependency
    closure. Checked directly (`pip show psutil` against the dev venv,
    2026-09-20): its only `Required-by` are `briefcase` (the BUILD tool,
    never bundled) and `flufl.lock` (itself unused anywhere in this
    project's own source) — no runtime package this engine ships pulls it
    in. Using it here would make this exact guard raise
    `ModuleNotFoundError` in the one build it exists to protect.

    In-process only — NO subprocess (`vm_stat` was tried and rejected: this
    module has its own hard, tested rule against ever shelling out or
    provisioning a runtime, `test_kraken_runtime_never_shells_out_or_
    provisions_a_runtime`, for the same sandboxing reasons #4555 already
    forced this module in-process in the first place). Calls the public
    Mach host API directly via ctypes — `host_statistics64`, the same
    mechanism `psutil` itself uses on macOS, and the same
    `ctypes.CDLL(ctypes.util.find_library("System"))` technique this
    project's own `kraken_timing.py` measurement script already uses for
    QoS. Cross-checked live against `psutil.virtual_memory().available`,
    2026-09-20: within ~1.3% (`(free + inactive + speculative) pages`,
    reading slightly LOW — the safer direction for a refuse-below-threshold
    guard).

    Sysctl names alone (`vm.page_free_count` etc., no `host_statistics64`)
    were tried first and rejected: macOS keeps almost nothing in `free` and
    parks most reclaimable memory in `inactive`, which has no equivalent
    sysctl — a free+speculative-only reading came in at ~117 MB against
    psutil's ~3.7 GB on the same machine at the same moment, ~97% low —
    unusably conservative, not just "safer".

    Returns ``None`` on any failure (non-macOS, the Mach call itself
    failing) — callers must decide what "unknown" means; this never
    guesses a number.
    """
    if sys.platform != "darwin":  # off macOS find_library shells out (ldconfig, gcc) and can hang under a fork (ci.python-tiers)
        return None
    try:
        libsystem = ctypes.CDLL(ctypes.util.find_library("System"))
    except OSError:
        return None
    try:
        host_port = libsystem.mach_host_self()
        page_size = ctypes.c_uint64(0)
        if libsystem.host_page_size(host_port, ctypes.byref(page_size)) != 0:
            return None
        vm_stat = _VMStatistics64()
        count = ctypes.c_uint32(_HOST_VM_INFO64_COUNT)
        kr = libsystem.host_statistics64(
            host_port, _HOST_VM_INFO64, ctypes.byref(vm_stat), ctypes.byref(count)
        )
        if kr != 0:
            return None
    except Exception:  # noqa: BLE001 — a platform surprise here must degrade, not crash
        return None
    free_pages = vm_stat.free_count + vm_stat.inactive_count + vm_stat.speculative_count
    return free_pages * page_size.value


def _memory_pressure_level() -> int | None:
    """macOS ``kern.memorystatus_vm_pressure_level`` via one sysctl read
    (no subprocess — a single syscall through ctypes, not "shelling out on
    every call", per #4987). 1=normal, 2=warn, 4=critical. ``None`` if
    unavailable (non-macOS, or the sysctl name doesn't resolve)."""
    try:
        libc = ctypes.CDLL("libc.dylib")
    except OSError:
        return None
    value = ctypes.c_int(0)
    size = ctypes.c_size_t(ctypes.sizeof(value))
    try:
        ret = libc.sysctlbyname(
            b"kern.memorystatus_vm_pressure_level",
            ctypes.byref(value),
            ctypes.byref(size),
            None,
            0,
        )
    except Exception:  # noqa: BLE001 — a missing/renamed sysctl must degrade, not crash
        return None
    return value.value if ret == 0 else None


def assert_memory_available_for_kraken(
    *,
    available_bytes: Callable[[], int | None] | None = None,
    pressure_level: Callable[[], int | None] | None = None,
) -> None:
    """Refuse BEFORE any kraken/torch import if this machine cannot safely
    run one Kraken call right now (#4987).

    Checked on EVERY call, not once at startup: the moment a queued page is
    about to run is what counts, not when it was queued.

    The decision is `throttle.memory_short`, the SAME function and number the
    job lane's throttle uses before it hands out a job (#5524): the two checks
    used to differ (pressure at warn there, 2.5 GB free here), so the throttle
    released a job this guard then failed at 2.3 GB free.

    ``available_bytes``/``pressure_level`` are injectable so a test never
    depends on the real machine's memory or pressure — pass a lambda
    returning a fixed number instead of the real macOS reader.
    """
    from fichero_server.execution import throttle

    reason = throttle.memory_short(available_bytes=available_bytes or _available_memory_bytes,
                                   pressure_level=pressure_level or _memory_pressure_level, need_bytes=kraken_need_bytes(),
                                   paging_now=throttle.paging_now_on_this_mac if pressure_level is None else (lambda: False))  # the throttle's paging rule too (#6075), unless the caller supplies the readings
    if reason is not None:
        raise KrakenMemoryUnavailableError(
            f"{reason}. Close other apps, or wait for other work to finish; a queued job waits on its own.")


def is_installed() -> bool:
    """Whether Kraken can actually segment: is it importable at all.

    #4959: there is nothing left to "install" at runtime -- Kraken ships in
    the bundle or it does not. `find_spec` (not a real import) so checking
    status never pays torch/lightning's import cost.
    """
    return importlib.util.find_spec("kraken") is not None


#: The native library Kraken's segmenter loads first (blla's scipy.ndimage, with numpy): importing it says whether
#: Kraken can run here, without paying torch's import (#5684: scipy's dylib would not load and status said available).
_NATIVE_PROBE = "scipy.ndimage"
CANNOT_LOAD = ("Kraken's maths library would not load on this Mac, so lines and regions cannot be found. "
               "Restart Fichero, or reinstall.")


@functools.lru_cache(maxsize=1)
def _libraries_load() -> bool:
    """Whether the native libraries Kraken needs load in this process; the technical text goes to the log."""
    try:
        importlib.import_module(_NATIVE_PROBE)
    except (ImportError, OSError) as exc:
        logger.warning("Kraken cannot load %s here: %s", _NATIVE_PROBE, exc)
        return False
    return True


def runtime_status() -> dict[str, object]:
    installed = is_installed()
    version: str | None = None
    if installed:
        try:
            version = importlib.metadata.version("kraken")
        except importlib.metadata.PackageNotFoundError:
            version = None
    loads = installed and _libraries_load()
    return {
        "installed": installed,
        "loads": loads,
        "kraken_version": version,
        "reason": None
        if loads
        else CANNOT_LOAD
        if installed
        else (
            "Kraken is not bundled in this build — this is a packaging problem, "
            "not something to install from Settings."
        ),
    }


def require_installed() -> None:
    if not is_installed():
        raise KrakenRuntimeMissingError(str(runtime_status()["reason"]))


# =============================================================================
# THE SEAM (#4959) — every actual Kraken call passes through here, and only
# here. See the module docstring for why in-process, not a subprocess.
# =============================================================================

class _PageGate:
    """The seam's gate (`source.read.two-pages-at-once`): `page(n)` lets up to `n` pages in at once; taking it whole
    (`acquire`, `with gate:`; the model lane unloading Kraken, `local_inference`) waits for every page and holds new
    ones off. `locked()` is True while any page runs or it is held whole. Named `_INFERENCE_LOCK`, which it replaces."""

    def __init__(self) -> None:
        self._cond = threading.Condition()
        self._active = 0
        self._whole = False
        self._wanting_whole = 0
        self.last_allowed: int | None = None  # the pages-at-once the newest page was admitted under (reader copies follow it)

    @contextlib.contextmanager
    def page(self, allowed: int = 1):
        with self._cond:
            self.last_allowed = max(1, allowed)
            while self._whole or self._wanting_whole or self._active >= max(1, allowed):
                self._cond.wait()
            self._active += 1
        try:
            yield
        finally:
            with self._cond:
                self._active -= 1
                self._cond.notify_all()

    def acquire(self, blocking: bool = True) -> bool:
        with self._cond:
            if not blocking and (self._whole or self._active):
                return False
            self._wanting_whole += 1
            try:
                while self._whole or self._active:
                    self._cond.wait()
            finally:
                self._wanting_whole -= 1
            self._whole = True
            return True

    def release(self) -> None:
        with self._cond:
            self._whole = False
            self._cond.notify_all()

    def pages_inside(self) -> int:
        with self._cond:
            return self._active

    def locked(self) -> bool:
        with self._cond:
            return self._whole or self._active > 0

    def held_beside(self, queued: int) -> bool:
        """Held whole, or by more pages than the `queued` ones the job queue itself is running (the model lane's own
        pages must not read as a page outside the queue)."""
        with self._cond:
            return self._whole or self._active > queued

    def __enter__(self) -> "_PageGate":
        self.acquire()
        return self

    def __exit__(self, *exc: object) -> None:
        self.release()


_INFERENCE_LOCK = _PageGate()

#: Held at two until #5929 closes and an M4 run at N=4 is clean. #5929 is torch's MPS destructor faulting when a process
#: EXITS, after every row has printed (the M4 crash reports), not a fault in threads; whether N may rise on the bench
#: evidence alone or waits for the exit fix is the manager's call. Then delete this and the `min` below, and N is the
#: performance cores as the owner ruled (#5931, `source.read.pages-at-once-scales`).
PAGES_AT_ONCE_GATE_5929 = 2


def threads_each(cores: int, pages_at_once: int) -> int:
    """The threads each page reads on under a plan of `pages_at_once`: the cores shared by the pages the plan lets in,
    never by the pages inside now (`activity.lane.torch-threads-set-once-per-plan`, #6229)."""
    return max(1, cores // max(1, pages_at_once))


def _run_setting(knob: str) -> Any:
    """What the person set for Kraken in the Models window (`models.settings.run-knobs`); None when unset."""
    from fichero_server.llm.model_run_settings import run_settings

    return run_settings("kraken")[knob]


def reading_threads(cores: int, pages_at_once: int) -> int:
    """The threads each page reads on: the person's setting, else `threads_each`."""
    return _run_setting("threads") or threads_each(cores, pages_at_once)


def reading_device() -> str:
    """The reader's device: the environment's override, else the person's Kraken setting, else the global preference."""
    from fichero_server.core.compute_preferences import DEVICES, compute_preferences

    if os.environ.get("FICHERO_COMPUTE_DEVICE", "").strip().lower() in DEVICES:
        return compute_preferences()["device"]
    return _run_setting("device") or compute_preferences()["device"]


#: torch's threads as the Kraken seam last set them, and the torch they were set on: one pool for the whole process, so
#: every page inside reads on it, and it is set again only when the plan changes (#6229).
_THREADS_NOW: int | None = None
_THREADS_SET_ON: object = None
#: held across the check, the set and the cache write, so two pages under different plans can't leave the cache saying
#: one count while torch runs at the other (#6242).
_THREADS_LOCK = threading.Lock()


def threads_reading_now() -> int | None:
    """The threads the pages inside the gate read on now, for the run's status (#6240); None while no Kraken page is
    inside (a step on another engine, or between pages)."""
    # ponytail: process-wide, so a non-Kraken run beside another run's Kraken page shows that page's threads
    return _THREADS_NOW if _INFERENCE_LOCK.pages_inside() else None


def pages_at_once(person: bool) -> int:
    """`pages_at_once_and_why`'s number."""
    return pages_at_once_and_why(person)[0]


def pages_at_once_and_why(person: bool) -> tuple[int, str | None]:
    """How many pages may be read at once, and when it is one, which hold makes it so, in words the run's grey line
    shows as sent (`recipes-run.memory.gate-shown`, #6217); None when more than one may go.

    How many pages may be read at once (`source.read.pages-at-once-scales`): on a Mac, the performance cores (gated at two
    until #5929), held down by what the free memory carries (`page_fan_out`: 1.5 GB a page beyond the model, so one on an
    8 GB Mac), for a person-started run on the fast priority; one for every automatic or background run, and one on a
    cluster task or in a container (its parallelism is array tasks, `source.read.threads-fit-the-machine`)."""
    from fichero_server.core.compute_preferences import priority_for
    from fichero_server.core.cores import cores_available, is_a_mac_pipeline_host
    from fichero_server.execution.jobs import RESUMING_WORDS, resuming_gently
    from fichero_server.execution.throttle import memory_is_busy, paging_now_on_this_mac

    if resuming_gently():
        return 1, RESUMING_WORDS
    if memory_is_busy() and paging_now_on_this_mac():  # paging now under pressure: one page at a time, whoever asked (#6075)
        return 1, "the Mac is paging"
    if priority_for(person) != "fast":
        return 1, "a run that started by itself reads in the background"
    cores, source = cores_available()
    if not is_a_mac_pipeline_host(source):
        return 1, "this machine reads one page at a time"
    n = page_fan_out(_run_setting("pages_at_once") or min(cores, PAGES_AT_ONCE_GATE_5929))
    return n, None if n > 1 else "the free memory holds one page"


#: The environment variables the thread pools around torch read when they load.
_THREAD_POOL_ENV = ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS")


def bound_native_thread_pools(threads: int) -> None:
    """Cap the OpenMP and BLAS pools at the lane's thread count (#5846): torch's own count does not reach them, so a
    page could run ~every core while the person works. `setdefault`: a person's own setting wins."""
    import os

    for name in _THREAD_POOL_ENV:
        os.environ.setdefault(name, str(max(1, threads)))


class _CoremlPredictWarning(logging.Filter):
    """coremltools says "You will not be able to run predict() on this Core ML model" when its native predictor does not
    load. Fichero never runs a Core ML model through it: Kraken reads with torch on the CPU (`torch_accelerator`), so
    the warning names a backend that is not in use. Dropped, with this as its cause."""

    def filter(self, record: logging.LogRecord) -> bool:
        return "run predict() on this Core ML model" not in record.getMessage()


def quiet_coreml_warning() -> None:
    """Attach the filter to the coremltools logger (made here if coremltools is not imported yet, so the filter is in
    place for its first message) and to every coremltools child logger that exists."""
    names = {"coremltools"} | {n for n in logging.root.manager.loggerDict if n.startswith("coremltools.")}
    for name in names:
        logger_ = logging.getLogger(name)
        if not any(isinstance(f, _CoremlPredictWarning) for f in logger_.filters):
            logger_.addFilter(_CoremlPredictWarning())
    # coremltools 9 says it with `warnings.warn`, earlier ones through logging: same line, same cause (see
    # `_CoremlPredictWarning`: Kraken reads with torch on the CPU, never through Core ML's predictor).
    warnings.filterwarnings("ignore", message=r".*run predict\(\) on this Core ML model.*")


#: macOS QoS class per priority (`core/background_compute`): what the page's thread ran at.
_QOS = {"fast": "user-initiated", "balanced": "utility", "background": "background"}


def set_page_priority(person: bool) -> tuple[str, str, int]:
    """Set this thread's priority for one page: (priority, the QoS class it got, the cores to use). Automatic Kraken
    reading that the THROTTLE put at the lowest class (the Mac is used or a build runs) goes at utility QoS with the
    same few threads (owner ruling 2026-10-20, `activity.throttle.use-means-slower`). A person's own Settings choice of
    background, every other priority and all other automatic work are untouched."""
    from fichero_server.core.compute_preferences import apply_to_this_thread, priority_for
    from fichero_server.execution.throttle import decide

    priority = priority_for(person)
    lifted = priority == "background" and not person and decide(person).priority == "background"
    cores = apply_to_this_thread(priority, lift_to_utility=lifted)
    return priority, "utility" if lifted else _QOS.get(priority, "?"), cores


def _log_page(total: float) -> None:
    """One INFO line per page: what each stage took and the priority it ran at (the speed review, 2026-10-19)."""
    def secs(name: str) -> str:
        return f"{float(_PAGE.get(name, 0.0)):.1f}s"

    priority = str(_PAGE.get("priority", "?"))
    logger.info("kraken page %s: load %s segment %s recognise %s total %.1fs | priority=%s qos=%s threads=%s "
                "person=%s throttle=%s", _PAGE.get("name", "?"), secs("load"), secs("segment"), secs("recognise"),
                total, priority, str(_PAGE.get("qos") or _QOS.get(priority, "?")), _PAGE.get("threads", "?"),
                "yes" if _PAGE.get("person") else "no", _PAGE.get("throttle", "?"))


def _kraken_call(op: Callable[[], _T]) -> _T:
    """`_kraken_call_once`, marked on the job's model lane as one live call: a Kraken page says nothing while it reads
    (about 39 s on the M4, minutes on a 4-core Mac), so a job that reads pages directly (Check lines, Evaluate models)
    is slow, not stuck, and its slot is not released beside a live read (#6213, review 2026-10-27)."""
    jobs_module = sys.modules.get("fichero_server.execution.jobs")
    with jobs_module._live_call() if jobs_module else contextlib.nullcontext():
        return _kraken_call_once(op)


def _kraken_call_once(op: Callable[[], _T]) -> _T:
    """Run one Kraken operation in-process, one at a time, off the main
    thread (callers already dispatch through `asyncio.to_thread`, same as
    every other CPU-bound provider in this engine — see `vision_base.py`).

    ponytail: this exists — kraken (with the torch/lightning/coremltools it
    drags in) shares this process with the rest of the engine now, guarded
    by ONE lock so two pages can never double the memory. If a crash or a
    memory blow-up ever shows up here, move `op()` into a worker process;
    this is the one place to change it.
    """
    from fichero_server.core.no_model_in_get import forbid_in_get

    forbid_in_get("a Kraken read")
    require_installed()
    outcome: list[object] = []
    # Read here, on the job's own thread: the thread below is new and has no job. A page of a run the person started
    # goes flat out; the Mac on battery slows it (#5819, `activity.throttle.use-means-slower`).
    jobs_module = sys.modules.get("fichero_server.execution.jobs")
    person = bool(jobs_module and jobs_module.current_job_is_a_persons())
    wanted = _WANTED.get()  # likewise: the thread below starts with no context
    page_megapixels = _PAGE_MEGAPIXELS.get()
    allowed = pages_at_once(person)  # two for a person's run when memory holds two, else one

    def _throttled() -> None:
        _WANTED.set(wanted)
        _PAGE_MEGAPIXELS.set(page_megapixels)
        _PAGE.clear()  # this page's notes: each page's own thread keeps its own
        try:
            # #4987 "know before running": checked INSIDE the lock, before
            # ANY kraken/torch import — a queued second call must see the
            # machine's state at the moment IT is about to run, not the
            # (possibly much rosier) state when it was first queued, since
            # measured Kraken memory is not released between calls within
            # a session. A refusal here costs nothing: no import has
            # happened yet.
            assert_memory_available_for_kraken()

            # The throttle is set on a thread this seam OWNS and that ends with
            # the call. Callers arrive on `asyncio.to_thread`'s POOLED workers;
            # a QoS class set on one of those would outlive this call and slow
            # whatever unrelated request that worker serves next.
            # The person's compute priority (core/compute_preferences.py): balanced, the default,
            # is UTILITY, not background, because someone is waiting for this page (measured:
            # 23 s at utility against 426 s at background for one page, #4959); fast drops the
            # throttle; background yields to everything.
            from fichero_server.execution.throttle import decide

            priority, qos, cores = set_page_priority(person)
            threads = reading_threads(cores, allowed)
            _PAGE.update(priority=priority, qos=qos, threads=threads, person=person, throttle=decide(person).action)
            _note_threads_chosen(threads, allowed)
            # The other thread pools (OpenMP, the BLAS libraries) read these when torch first loads, so they are
            # bound before the import: `set_num_threads` below only bounds torch's own pool (#5846).
            bound_native_thread_pools(threads)
            if not _reads_in_child():  # a child caps its own torch (`kraken_child.serve`): the engine imports none
                _cap_torch_threads(threads)
            began = time.perf_counter()
            result = op()
            _log_page(time.perf_counter() - began)
            outcome.append((True, result))
        except BaseException as exc:  # noqa: BLE001 — re-raised on the caller's thread
            outcome.append((False, exc))

    with _INFERENCE_LOCK.page(allowed):
        worker = threading.Thread(target=_throttled, name="kraken-inference", daemon=True)
        worker.start()
        worker.join()
    _release_when_idle()
    ok, value = outcome[0]  # type: ignore[misc]
    if not ok:
        raise value  # type: ignore[misc]
    return value  # type: ignore[return-value]


def _cap_torch_threads(threads: int) -> None:
    global _THREADS_NOW, _THREADS_SET_ON
    quiet_coreml_warning()  # before the first load: the warning is said while torch/kraken import (#5846)
    try:
        import torch

        # Process-wide in torch: balanced never pegs the machine, fast may. Once per plan, not per page (#6229).
        with _THREADS_LOCK:
            if (_THREADS_SET_ON, _THREADS_NOW) != (torch, threads):
                torch.set_num_threads(threads)
                _THREADS_SET_ON, _THREADS_NOW = torch, threads
        try:
            torch.set_num_interop_threads(1)  # one page at a time: no inter-op parallelism to pay for
        except RuntimeError:
            pass  # torch allows it once, before any parallel work: a later call is already bound
        quiet_coreml_warning()
    except (ImportError, RuntimeError):
        # Narrow on purpose: a throttle that crashes the work is
        # worse than an unthrottled page, but nothing else may be
        # hidden here.
        logger.warning("could not cap torch threads for kraken", exc_info=True)


def _note_threads_chosen(threads: int, pipelines: int) -> None:
    """The numbers chosen for this page, in the run's Activity details: where the cores came from, how many, how many pages
    at once, and the torch threads each gets (`source.read.threads-fit-the-machine`, #5953)."""
    from fichero_server.core.cores import cores_available
    from fichero_server.execution import jobs

    cores, source = cores_available()
    try:
        jobs.note_call_log(f"Threads: {threads} torch thread{'s' if threads != 1 else ''} a page; {cores} cores "
                           f"available ({source}), {pipelines} page{'s' if pipelines != 1 else ''} at once")
    except Exception:  # noqa: BLE001 -- a note never fails a page
        logger.debug("could not note the thread numbers", exc_info=True)


def _field(item: object, name: str) -> object:
    return item.get(name) if isinstance(item, dict) else getattr(item, name, None)


def _raw_lines(segmentation: object) -> list[dict[str, object]]:
    """Each line Kraken found: its baseline, its outline and the id of the region it sits in (None when
    Kraken put it in none), in Kraken's order."""
    raw = getattr(segmentation, "lines", None)
    if raw is None and isinstance(segmentation, dict):
        raw = segmentation.get("lines", [])
    out: list[dict[str, object]] = []
    for line in raw or []:
        baseline, boundary = _field(line, "baseline"), _field(line, "boundary")
        regions = _field(line, "regions") or []
        base = [[float(x), float(y)] for x, y in (baseline or [])]
        polygon = [[float(x), float(y)] for x, y in (boundary or [])]
        entry: dict[str, object] = {"baseline": base, "polygon": polygon, "region": str(regions[0]) if regions else None}
        if len(polygon) < 3 and len(base) >= 2:
            # Kraken could not build this line's polygon (it stores None, `TopologyException: side location conflict`):
            # the line keeps its baseline, boxed, so it is still read (`recipes-run.kraken.no-silent-line-loss`).
            entry["polygon"], entry["boxed"] = _box_round(base), True
        out.append(entry)
    return out


def _box_round(baseline: list[list[float]]) -> list[list[float]]:
    """A box round a baseline: its extent, and `_BOX_HEIGHT_RATIO` of its length above and below it, at least `_BOX_MIN_PX`.
    ponytail: a ratio of the baseline's length, not the page's measured line height; measure it if boxes cut text."""
    xs, ys = [p[0] for p in baseline], [p[1] for p in baseline]
    pad = max(_BOX_MIN_PX, _BOX_HEIGHT_RATIO * (max(xs) - min(xs)))
    x0, x1, y0, y1 = min(xs), max(xs), min(ys) - pad, max(ys) + pad
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]


_BOX_HEIGHT_RATIO = 0.06
_BOX_MIN_PX = 12.0


def boxed_lines(lines: list[dict[str, object]]) -> int:
    """How many of a page's lines had no outline from Kraken and were boxed from their baselines."""
    return sum(1 for line in lines if line.get("boxed"))


def _say_boxed(count: int) -> None:
    from fichero_server.execution import jobs

    jobs.note_call_log(boxed_words(count))  # a no-op outside a job's slot


#: Kraken's line finder drops skeletons past 400 endpoints (`vectorize_lines(max_endpoints=400)`), so a dense page comes
#: back with 181-202 lines whatever its height (kraken-scripts-eval finding 4). A page this near the cap probably lost lines.
#: ponytail: said, not fixed; cutting the page into regions or tiles first is the fix and has no code yet.
LINE_CAP_NEAR = 180


def _say_line_cap(count: int) -> None:
    if _IN_CHILD:  # the engine says it, from the page's result (`_in_child`)
        return
    from fichero_server.execution import jobs

    jobs.note_call_log(line_cap_words(count))  # a no-op outside a job's slot


def line_cap_words(count: int) -> str:
    return (f"{count} lines found; Kraken stops at about 200 per page, so a dense page may have lost lines "
            "(cut it into regions first)")


def boxed_words(count: int) -> str:
    return f"{count} line{'' if count == 1 else 's'} had no outline; boxed from their baselines"


def _raw_regions(segmentation: object) -> list[dict[str, object]]:
    """The regions Kraken's segmenter found (#5487: they were thrown away), each `{"id", "type",
    "polygon"}`, by type then in Kraken's order. A line names its region by this id (`_raw_lines`)."""
    raw = getattr(segmentation, "regions", None)
    if raw is None and isinstance(segmentation, dict):
        raw = segmentation.get("regions")
    out: list[dict[str, object]] = []
    for kind, regions in (raw or {}).items():
        for region in regions or []:
            boundary = _field(region, "boundary") or []
            out.append({"id": str(_field(region, "id")), "type": str(kind),
                        "polygon": [[float(x), float(y)] for x, y in boundary]})
    return out


#: A page's direction (`language_policy` and setup's `directions`) as Kraken's segmenter takes it: the shape of the
#: lines it looks for and the order it puts them in (`source.onboard.direction-chosen`, #5728). Left to right is its
#: own default; a direction it has no word for (boustrophedon, follows-baseline) is left to that default too.
KRAKEN_TEXT_DIRECTIONS = {"rtl": "horizontal-rl", "ttb": "vertical-rl", "ttb-lr": "vertical-lr"}


def text_direction(direction: str | None) -> dict[str, str]:
    """`blla.segment`'s keyword for the page's direction; nothing for left to right or none known."""
    return {"text_direction": KRAKEN_TEXT_DIRECTIONS[direction]} if direction in KRAKEN_TEXT_DIRECTIONS else {}


from fichero_server.media.upright import FRAME_UPRIGHT, mark, open_in_frame, upright, upright_size  # noqa: E402,F401  (one frame; media/upright.py)


#: True in a Kraken child (`kraken_child.serve`): its notes for the person are the engine's to say.
_IN_CHILD = False

#: The raw reads a page can ask of a child, by name.
PAGE_OPS = {"segment": "_segment_raw", "recognize": "_recognize_raw", "read_given": "_read_given_raw"}

#: Stands in `_RESIDENT` for a model a child holds, so the memory guard, the embedder's release and the idle release see it.
_IN_A_CHILD = object()


def _reads_in_child() -> bool:
    from fichero_server.llm import kraken_child

    return kraken_child.in_use()


def _page_op(name: str, *args: Any) -> Any:
    """One raw read, here or in a Kraken child (`kraken_child`): the engine's thread waits for the child, and what the child
    loaded is recorded in `_RESIDENT` so the guards and releases see it."""
    if not _reads_in_child():
        return globals()[PAGE_OPS[name]](*args)
    from fichero_server.llm import kraken_child

    priority, qos = str(_PAGE.get("priority", "balanced")), str(_PAGE.get("qos", ""))
    result, notes = kraken_child.call(
        name, args, threads=int(_PAGE.get("threads") or 1), priority=priority,
        lifted=priority == "background" and qos == "utility", keep=_INFERENCE_LOCK.last_allowed or 1)
    _PAGE.update(**notes)
    for kind, key in _WANTED.get().items():
        if key is not None:
            _RESIDENT[kind] = (key, _IN_A_CHILD)
    if name == "segment" and len(result["lines"]) >= LINE_CAP_NEAR:  # type: ignore[index]
        _say_line_cap(len(result["lines"]))  # type: ignore[index]
    return result


def _segment_raw(image_path: str | Path, direction: str | None = None) -> dict[str, object]:
    _shim_cross_for_2d()
    from PIL import Image
    from kraken import blla

    _page_is(image_path)
    with Image.open(image_path) as image:
        image = upright(image)
        model = _segmenter()
        with _stage("segment"):
            segmentation = blla.segment(image, model=model, **text_direction(direction))
        width, height = image.width, image.height
    lines = _raw_lines(segmentation)
    if len(lines) >= LINE_CAP_NEAR:
        _say_line_cap(len(lines))
    return {"width": width, "height": height, "lines": lines, "regions": _raw_regions(segmentation),
            "boxed_lines": boxed_lines(lines)}


#: One resident model per kind ("segment", "read"), kept between pages: every page used to reload
#: the line finder and the reader from disk. Loading once and reusing it is the "load a model once,
#: group work by model" rule (ai/local-runtimes.md); a different model for the same kind replaces
#: it, and `release_resident_models` frees both before another heavy model loads. Only touched
#: inside `_kraken_call`'s single lock, so no second lock is needed.
_RESIDENT: dict[str, tuple[str, object]] = {}


#: The page being read: its name, what each stage took (seconds) and the priority it ran at. Touched only inside
#: `_kraken_call`'s lock (one page at a time), logged as one line when the page ends.
class _PageNotes(threading.local):
    """The notes of the page this thread is reading: each page's own thread keeps its own (two pages at once)."""

    def __init__(self) -> None:
        self.notes: dict[str, object] = {}

    def get(self, name: str, default: object = None) -> object:
        return self.notes.get(name, default)

    def update(self, **more: object) -> None:
        self.notes.update(more)

    def clear(self) -> None:
        self.notes.clear()

    def __setitem__(self, name: str, value: object) -> None:
        self.notes[name] = value


_PAGE = _PageNotes()


@contextlib.contextmanager
def _stage(name: str):
    """Add the time spent in this stage to the page being read (`load`, `segment`, `recognise`)."""
    start = time.perf_counter()
    try:
        yield
    finally:
        _PAGE[name] = float(_PAGE.get(name, 0.0)) + time.perf_counter() - start  # type: ignore[arg-type]


def _page_is(image_path: str | Path) -> None:
    _PAGE["name"] = Path(str(image_path)).name


_LOAD_LOCK = threading.RLock()


def _resident(kind: str, key: str, load: Callable[[], object]) -> object:
    with _LOAD_LOCK:  # two pages asking at the same moment load a model once
        return _resident_locked(kind, key, load)


def _resident_locked(kind: str, key: str, load: Callable[[], object]) -> object:
    held = _RESIDENT.get(kind)
    if held is not None and held[0] == key:
        return held[1]
    _RESIDENT.pop(kind, None)  # drop the old one before loading its replacement
    _release_the_embedder()
    # One line per load, countable with the unloads (`model-lane:`), so a reload per page shows (#5846).
    logger.info("model-lane: load kraken %s %s (%s)", kind, key,
                "replacing the one held" if held is not None else "none held")
    from fichero_server.core.perf import model_load

    with _stage("load"), model_load(f"kraken {kind} {key}"):
        model = load()
    _RESIDENT[kind] = (key, model)
    return model


#: How long a Kraken load waits for an embed that holds the search model before the page is deferred, and how often it looks.
EMBED_FINISH_WAIT_SECONDS = 5.0
EMBED_FINISH_POLL_SECONDS = 0.05


def _release_the_embedder() -> None:
    """The embedder and Kraken are never loaded together (owner rule 2026-11-19): free the embedder before a Kraken
    model loads; while an embed holds it, wait (a `MemoryShortError`, so the lane runs the page again later)."""
    embeddings = sys.modules.get("fichero_server.db.embeddings")
    if embeddings is None:
        return
    embeddings.release_idle_embedders(idle_seconds=0, reason="Kraken loads")
    # An embed holds the model for a page's worth of text: wait for it here, and take the model the moment it lets go,
    # not on the lane's next look five seconds later (#7208). Past the wait the page is deferred as before.
    give_up = time.monotonic() + EMBED_FINISH_WAIT_SECONDS
    while embeddings._EMBEDDER_CACHE and time.monotonic() < give_up:
        time.sleep(EMBED_FINISH_POLL_SECONDS)
        embeddings.release_idle_embedders(idle_seconds=0, reason="Kraken loads")
    if embeddings._EMBEDDER_CACHE:
        raise KrakenMemoryUnavailableError("An embed is using the search model; Kraken waits for it to finish.")


def release_for_the_embedder() -> None:
    """The other half: free Kraken's resident models before the embedder loads. While a page is running (the gate is
    held or a run has pages in flight) raise `MemoryShortError` so the embed waits."""
    if not _RESIDENT:
        return
    if _a_run_has_pages_in_flight() or not _INFERENCE_LOCK.acquire(blocking=False):
        raise MemoryShortError("Kraken is reading a page; the search model waits for it to finish.")
    try:
        release_resident_models("the embedder loads")
    finally:
        _INFERENCE_LOCK.release()


def release_resident_models(reason: str = "unspecified") -> None:
    """Free Kraken's resident models (before another heavy model loads, and when idle). Collected at
    once: a reader's line-extraction pool (two spawned processes) is only terminated when the reader
    itself is collected (Kraken's own `weakref.finalize`). `reason` is logged: one `model-lane: unload` line each."""
    import gc

    if _RESIDENT:
        logger.info("model-lane: unload kraken (%s)", reason)
        from fichero_server.core.perf import model_unloaded

        model_unloaded("kraken")
    _RESIDENT.clear()
    from fichero_server.llm import kraken_child

    kraken_child.close_all()  # the models a child holds leave with it
    gc.collect()
    torch = sys.modules.get("torch")
    if torch is not None and torch.backends.mps.is_available():
        torch.mps.empty_cache()  # a reader that ran on the GPU (`device: gpu`) gives its buffers back


#: Kraken's readers are let go after this long without a page (#5529): a bake-off or a check ends and
#: nothing else asks for Kraken, so its reader, the line finder and the reader's two line-extraction
#: processes stayed in the engine until the next model switch on the lane -- which a job with no
#: model (`evaluate-models`, `check-lines`) never causes. Long enough that a run's pages, which come
#: one after another, keep the reader they share (loading one takes seconds).
MODEL_IDLE_GRACE_SECONDS = 120.0
_idle_timer: threading.Timer | None = None


def _release_when_idle() -> None:
    """(Re)arm the one idle timer; called under `_INFERENCE_LOCK` after every call."""
    global _idle_timer
    if _idle_timer is not None:
        _idle_timer.cancel()
    _idle_timer = threading.Timer(MODEL_IDLE_GRACE_SECONDS, _release_if_idle)
    _idle_timer.daemon = True
    _idle_timer.start()


def _a_run_has_pages_in_flight() -> bool:
    from fichero_server.execution import jobs

    return jobs._kraken_pages_in_flight()


def _release_if_idle() -> None:
    if not _INFERENCE_LOCK.acquire(blocking=False):
        return  # a page is running: it re-arms the timer when it ends
    try:
        if _a_run_has_pages_in_flight():
            _release_when_idle()  # the run is still going (a slow page is not an idle spell, #6178): look again later
            return
        release_resident_models("idle")
    finally:
        _INFERENCE_LOCK.release()


def reader_batch_size() -> int:
    """How many lines the reader sends through at once: one (#5854, `source.read.batch-of-one`). A batch pads every
    line crop to the widest in it: on a 33-line page batch 1 took 3.0 s, 8 took 5.5 s, 16 took 43.5 s (M4). Memory
    could only ever shrink it below one, so it no longer enters (#5758's bound is met by one line at a time)."""
    return _run_setting("batch_size") or 1


#: What each page read at once holds beyond the model: its image, the segmenter's maps, the lines' crops (measured
#: loosely: 4 pages at once took the engine's footprint to 19 GB on a 16 GB Mac, #5758).
_PAGE_BYTES = 1536 * 1024**2


def page_fan_out(cap: int) -> int:
    """How many pages may be read at once: `cap`, or fewer when this Mac's spare memory (beyond the model's own
    need) holds fewer pages, never below one (#5758, `user-machine-always-useful`). Unknown memory reads one."""
    available = _available_memory_bytes()
    if available is None:
        return 1
    return max(1, min(cap, (available - kraken_need_bytes()) // _PAGE_BYTES))


def _reader_config(config_cls: Callable[..., object]) -> object:
    """The reader's device, as the person chose (`torch_accelerator`: auto is the CPU, #5529). Kraken's
    "auto" was slower than either per page (measured 2026-10-03 on a Sergio notebook half-page:
    auto 28 s, CPU 13 s, MPS 11 s, with the model already loaded)."""
    from fichero_server.core.compute_preferences import torch_accelerator

    # num_line_workers=0: Kraken's default (2) extracts lines in a multiprocessing Pool, whose semaphore the
    # app sandbox refuses ("[Errno 1] Operation not permitted"), so every reader failed in the app and worked
    # in a terminal (2026-10-10). 0 is Kraken's own in-process path; training already runs with --workers 0.
    config = config_cls(accelerator=torch_accelerator(reading_device()), device=1, num_line_workers=0)
    if hasattr(config, "batch_size"):  # bounded by the memory the Mac has now, not Kraken's own default (#5758)
        config.batch_size = reader_batch_size()
    return config


def _segmenter(base_path: str | None = None) -> object:
    """Kraken's line finder, loaded once: the built-in blla base, or (with `base_path`) the newer 2026 base (zenodo
    22879549, #6751), which `TorchVGSLModel.load_model` cannot read (KeyError 'hyper_params') and
    `kraken.tasks.SegmentationTaskModel` can. Both are banded; a different base replaces the resident one."""
    from importlib import resources

    def load() -> object:
        if base_path is None:
            from kraken.lib import vgsl

            model = vgsl.TorchVGSLModel.load_model(resources.files("kraken").joinpath("blla.mlmodel"))
            _band_convolutions(model, _SEGMENTER_BAND_ROWS)
        else:
            from kraken.tasks import SegmentationTaskModel

            model = SegmentationTaskModel.load_model(base_path)
            if not _band_convolutions(getattr(model, "model", model), _SEGMENTER_BAND_ROWS):
                raise KrakenSegmentationError(f"No convolution to band in the segmentation base {base_path}.")
        return model

    return _resident("segment", base_path or "blla", load)


#: Output rows each 3x3 / 7x7 convolution of the line finder computes at once. Measured 2026-11-19 on a portrait page
#: (M4): 32 rows peak 1.9 GB against 3.8 GB unbanded, 16 and 64 rows were larger, the lines and polygons identical.
_SEGMENTER_BAND_ROWS = 32


class _BandedConv:
    """The same convolution done `rows` output rows at a time, so torch's im2col buffer is a band's, not the page's."""

    def __new__(cls, conv: object, rows: int) -> object:
        import torch
        import torch.nn.functional as functional

        class Banded(torch.nn.Module):
            def __init__(self) -> None:
                super().__init__()
                self.conv, self.rows = conv, rows

            def forward(self, x):
                c = self.conv
                (kh, _kw), (sh, _sw), (ph, pw) = c.kernel_size, c.stride, c.padding
                x = functional.pad(x, (pw, pw, ph, ph))
                out_h = (x.shape[2] - kh) // sh + 1
                parts = [functional.conv2d(x[:, :, r * sh:(min(r + self.rows, out_h) - 1) * sh + kh, :],
                                           c.weight, c.bias, stride=c.stride)
                         for r in range(0, out_h, self.rows)]
                return torch.cat(parts, dim=2)

        return Banded()


def _band_convolutions(model: object, rows: int) -> int:
    """Wrap every non-1x1, non-dilated `Conv2d` in the model's layers (`layer.co`) so it runs in bands of `rows`
    output rows; the arithmetic is the same, so the output is. Returns how many were wrapped."""
    import torch

    wrapped = 0
    for layer in model.nn.children():
        co = getattr(layer, "co", None)
        if isinstance(co, torch.nn.Conv2d) and co.kernel_size != (1, 1) and co.dilation == (1, 1):
            layer.co = _BandedConv(co, rows)
            wrapped += 1
    return wrapped


def _line_confidence(record: object) -> float | None:
    """Kraken's confidence for a line it read: the mean of its characters' (#5500); None when it gives none."""
    values = [float(c) for c in (getattr(record, "confidences", None) or [])]
    return round(sum(values) / len(values), 4) if values else None


class _ReaderPool:
    """The readers pages read through (`runtime.kraken.no-reader-copy-per-page`, #5952). Kraken keeps a page's state on the
    model object (`_len`, `_line_iter`, the scales, its line-extraction pool), so two pages at once through one object clobber
    each other ("list index out of range", M4 2026-10-19; a shallow copy still failed one run in three): each page in
    flight needs a reader of its own. It used to be a fresh deep copy for every page (the reader's 16M weights, about 60 MB,
    a page); now a copy is made once for each pipeline (at most as many as pages at once) and handed from page to page: a
    page takes an idle copy, or makes one when none is idle, and gives it back when it ends well. A copy a failed page held is
    dropped, not reused. The pool is a resident of its own (`_RESIDENT`), so it is freed with the model."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._idle: list[object] = []
        self._template: object | None = None
        self.copies_made = 0
        self.live = 0  # copies that exist: idle ones and those pages hold

    def checkout(self, template: object) -> object:
        import copy

        with self._lock:
            if self._template is not template:  # the model it was copied from is gone
                self._idle.clear()
                self.live = 0
                self._template = template
            if self._idle:
                return self._idle.pop()
            self.copies_made += 1
            self.live += 1
        return copy.deepcopy(template)

    def checkin(self, reader: object, template: object, keep: int | None = None) -> None:
        """A page ended well: its copy goes idle, unless more copies exist than `keep` (the pages at once now allowed): idle
        copies are trimmed to `keep` as pages end, and this one is dropped when none are left to trim."""
        with self._lock:
            if self._template is not template:
                return
            while keep is not None and self.live > keep and self._idle:
                self._idle.pop()
                self.live -= 1
            if keep is not None and self.live > keep:
                self.live -= 1
            else:
                self._idle.append(reader)

    def drop(self, template: object) -> None:
        """A page failed holding a copy: it is not reused."""
        with self._lock:
            if self._template is template:
                self.live -= 1


@contextlib.contextmanager
def _own_reader(model_path: str, load: Callable[[], object]):
    """This page's own reader for `model_path`: an idle copy, or a new one only when every copy is in use."""
    template = _resident("read", model_path, load)
    pool = _resident("read-copies", model_path, _ReaderPool)
    reader = pool.checkout(template)  # type: ignore[attr-defined]
    try:
        yield reader
    except BaseException:
        pool.drop(template)  # type: ignore[attr-defined]  # a failed page's copy is not reused
        raise
    pool.checkin(reader, template, _INFERENCE_LOCK.last_allowed)  # type: ignore[attr-defined]


def _recognize_raw(image_path: str | Path, model_path: str, direction: str | None = None) -> dict[str, object]:
    _shim_cross_for_2d()
    from PIL import Image
    from kraken import blla
    from kraken.configs import RecognitionInferenceConfig
    from kraken.tasks import RecognitionTaskModel

    _page_is(image_path)
    with Image.open(image_path) as image:
        image = upright(image)
        model = _segmenter()
        with _stage("segment"):
            segmentation = blla.segment(image, model=model, **text_direction(direction))
        # Kraken 7's recognition task: it loads both a .mlmodel and a .safetensors reader (the
        # format of Kraken 7 models such as PP-OCRv6), where the old load_any read only .mlmodel.
        # blla's neural baseline segmentation gives us the lines; the reader reads each one in the
        # SAME order -- so prediction i belongs to segmented line i, and every line keeps its own
        # baseline/polygon geometry.
        with _own_reader(model_path, lambda: RecognitionTaskModel.load_model(model_path)) as net:
            with _stage("recognise"):
                predictions = list(net.predict(image, segmentation, _reader_config(RecognitionInferenceConfig)))
        width, height = image.width, image.height
    lines = _raw_lines(segmentation)
    for index, line in enumerate(lines):
        record = predictions[index] if index < len(predictions) else None
        line["text"] = "" if record is None else str(getattr(record, "prediction", record) or "")
        line["confidence"] = None if record is None else _line_confidence(record)
        line["char_positions"] = None if record is None else char_positions(record)
    return {"width": width, "height": height, "lines": lines, "regions": _raw_regions(segmentation),
            "boxed_lines": boxed_lines(lines)}


def segment_lines(
    image_path: str | Path, *, run_call: Callable[[Callable[[], _T]], _T] | None = None, direction: str | None = None
) -> dict[str, object]:
    """Run the segmenter and return raw pixel geometry plus its frame."""
    if not str(image_path).strip():
        # #5019: refuse BEFORE loading the model; an empty path is not a file to open.
        raise KrakenSegmentationError("No image path was supplied for this page; the engine could not resolve its source file.")
    caller = run_call or _kraken_call
    token = _WANTED.set({"segment": "blla"})
    size_token = _PAGE_MEGAPIXELS.set(_page_megapixels(image_path))
    try:
        return caller(lambda: _page_op("segment", image_path, direction))
    except (KrakenRuntimeMissingError, KrakenMemoryUnavailableError, ModelWorkInGet):  # a GET's refusal keeps its own words
        # Both are already the plain-language, non-programmer-actionable
        # message #4987/#4959 want on screen — wrapping either as "Kraken
        # segmentation failed: ..." would bury that message inside a less
        # useful one, so both pass through the SAME way.
        raise
    except Exception as exc:
        raise KrakenSegmentationError(f"Kraken segmentation failed: {exc}") from exc
    finally:
        _WANTED.reset(token)
        _PAGE_MEGAPIXELS.reset(size_token)


def _page_megapixels(page: str | Path) -> float | None:
    """The page's network input in megapixels, from the file's header; None when it cannot be read (the flat figure then
    applies, and the segmentation itself reports the unreadable file)."""
    from PIL import Image

    try:
        with Image.open(page) as image:  # the header only: `upright_size` turns it by the EXIF orientation
            width, height = upright_size(image)
    except (OSError, ValueError):
        return None
    return network_megapixels(width, height) if width and height else None


def recognize_lines(
    image_path: str | Path,
    model_path: str,
    *,
    run_call: Callable[[Callable[[], _T]], _T] | None = None,
    direction: str | None = None,
) -> dict[str, object]:
    """Segment + RECOGNISE one image; raw per-line text plus pixel geometry."""
    caller = run_call or _kraken_call
    token = _WANTED.set({"segment": "blla", "read": model_path})
    try:
        return caller(lambda: _page_op("recognize", image_path, model_path, direction))
    except (KrakenRuntimeMissingError, KrakenMemoryUnavailableError, ModelWorkInGet):  # a GET's refusal keeps its own words
        raise
    except Exception as exc:
        raise KrakenSegmentationError(f"Kraken recognition failed: {exc}") from exc
    finally:
        _WANTED.reset(token)


def _usable(lines: list[dict[str, object]]) -> list[dict[str, object]]:
    return [ln for ln in lines if len(ln.get("baseline") or []) >= 2 and len(ln.get("polygon") or []) >= 3]


def _read_given_raw(image_path: str | Path, model_path: str, lines: list[dict[str, object]],
                    frame: str | None = None) -> list[str]:
    _shim_cross_for_2d()
    from kraken.configs import RecognitionInferenceConfig
    from kraken.containers import BaselineLine, Segmentation
    from kraken.tasks import RecognitionTaskModel

    usable = _usable(lines)
    _page_is(image_path)

    def pts(points: object) -> list[list[int]]:
        return [[int(x), int(y)] for x, y in points]  # type: ignore[union-attr]

    # The page in the frame the given lines were measured on (`media/upright.py`): raw unless marked upright.
    image = open_in_frame(image_path, frame, mode="RGB")
    segmentation = Segmentation(
        type="baselines", imagename=str(image_path), text_direction="horizontal-lr", script_detection=False,
        lines=[BaselineLine(id=str(ln["id"]), baseline=pts(ln["baseline"]), boundary=pts(ln["polygon"]))
               for ln in usable],
        regions={}, line_orders=[])
    with _own_reader(model_path, lambda: RecognitionTaskModel.load_model(model_path)) as net:
        with _stage("recognise"):
            predictions = list(net.predict(image, segmentation, _reader_config(RecognitionInferenceConfig)))
    read = {str(ln["id"]): ReadLine(str(getattr(r, "prediction", r) or ""), confidence=_line_confidence(r),
                                     char_confidences=[round(float(c), 4) for c in getattr(r, "confidences", None) or []]
                                     or None, char_positions=char_positions(r))
            for ln, r in zip(usable, predictions)}
    return [read.get(str(ln["id"]), ReadLine("")) for ln in lines]


def read_given_lines(
    image_path: str | Path,
    model_path: str,
    lines: list[dict[str, object]],
    *,
    run_call: Callable[[Callable[[], _T]], _T] | None = None,
    frame: str | None = None,
) -> list[ReadLine]:
    """Read lines already found (each `{"id", "baseline", "polygon"}` in page pixels) with a reader,
    on their own baselines and outlines, without finding lines again: Kraken's rough read of each line,
    in the order given ("" for a line with too little geometry to read), each with how sure Kraken was (#5707). The
    teacher-line check reads with it (`source.lines.reading-checked-against-the-page`, #5446)."""
    if not _usable(lines):
        return [ReadLine("") for _ in lines]
    caller = run_call or _kraken_call
    token = _WANTED.set({"read": model_path})
    try:
        return caller(lambda: _page_op("read_given", image_path, model_path, lines, frame))
    except (KrakenRuntimeMissingError, KrakenMemoryUnavailableError, ModelWorkInGet):  # a GET's refusal keeps its own words
        raise
    except Exception as exc:
        logger.warning("Kraken could not read the lines of %s: %s", image_path, exc, exc_info=True)  # the raw error: the log only
        raise KrakenSegmentationError("Kraken could not read this page's lines.") from exc
    finally:
        _WANTED.reset(token)


def record_files(doi: str) -> list[dict[str, object]]:
    """The files of a reader's record in Kraken's repository, each {url, size}: htrmopo's own lookup
    (its OAI record, a concept DOI resolved through Zenodo's API), without its download, which wrote
    in one pass and lost the file when the connection broke (#5660 item 12). Network."""
    import requests
    from htrmopo.repo import sickle
    from htrmopo.util import _doi_to_oai_id, _doi_to_zenodo_id, get_repo_url

    oai_id = _doi_to_oai_id(doi)
    if oai_id is None:
        raise ValueError(f"{doi} is not a valid DOI")
    try:
        record = sickle.GetRecord(identifier=oai_id, metadataPrefix="dcat")
    except requests.HTTPError:
        found = requests.get(f"{get_repo_url()}records/{_doi_to_zenodo_id(doi)}", timeout=60)
        found.raise_for_status()
        record = sickle.GetRecord(identifier=_doi_to_oai_id(found.json()["doi"]), metadataPrefix="dcat")
    return [{"url": f["url"], "size": f.get("size")} for f in record.metadata["distribution"]]


def recognition_display_name(model_id: str) -> str:
    """A reader as a person reads it (#5660 item 10): its card's name (the note's first clause, "PP-OCRv6
    (medium)"), else the catalogue's, never its id."""
    from fichero_server.recipes.cards import all_seed_cards, kraken_reader_for

    for card in all_seed_cards():
        pin = card.pin if isinstance(card.pin, dict) else {}
        if pin.get("zenodo") and kraken_reader_for(pin) == model_id and card.note:
            return card.note.strip().split(". ")[0].split(", ")[0].strip().rstrip(".")
    row = KRAKEN_RECOGNITION_MODELS.get(model_id) or {}
    if row.get("display_name"):
        return str(row["display_name"])
    card = trained_reader_card(model_id)
    if card and card.get("name"):
        return str(card["name"])
    match = _ZENODO_READER.match(model_id or "")
    hub = _HUB_READER.match(model_id or "")
    if hub:
        return hub.group(2)  # the repository's own name, as the Hub shows it
    from fichero_server.llm.trocr_runtime import repo_of

    if (trocr := repo_of(model_id)) is not None:
        return trocr.split("/", 1)[1]
    return f"the reader from Kraken's repository (record {match.group(1)})" if match else "the Kraken reader"


def is_kraken_recognition_record(record: object) -> bool:
    """Whether a repository record is a Kraken recognition model: the one test the listing (`discovery._row`) and the
    download share, so a reader the finder offers is one the download accepts (#6733)."""
    keywords = list(getattr(record, "keywords", None) or [])
    if getattr(record, "software_name", None) != "kraken" and "kraken_pytorch" not in keywords:
        return False
    return "recognition" in (getattr(record, "model_type", None) or [])


def download_recognition_model(
    model_id: str,
    home: Path | None = None,
    *,
    run_call: Callable[[Callable[[], object]], object] | None = None,
    should_stop: Callable[[], bool] = lambda: False,
    on_bytes: Callable[[int, int | None], None] | None = None,
) -> None:
    """Fetch a recognition model and record its path. Raises rather than
    half-succeeding: a fetch that quietly does nothing is the shape a user
    reads as success.

    In-process, via htrmopo's own library API (`get_model`) — NOT the
    `kraken get` CLI (there is no CLI process to shell out to; see the
    module docstring). `get_model(doi, path=...)` writes into the given
    directory itself (no XDG_DATA_HOME juggling needed) and returns that
    same directory; we then find the newest `.mlmodel` under it exactly as
    the old CLI-driven path did, since the exact filename is htrmopo's own
    choice, not documented as stable.
    """
    spec = recognition_spec(model_id)
    if spec is None:
        raise ValueError(f"Unknown Kraken recognition model: {model_id}")
    if "trocr" in spec:
        from fichero_server.llm.trocr_runtime import download

        download(str(spec["trocr"]), should_stop=should_stop, on_bytes=on_bytes)
        return
    if "trained" in spec:
        raise ValueError(f"{model_id} is a reader Fichero trained: it lands from its training job, "
                         "it is not downloaded")
    if model_id not in KRAKEN_RECOGNITION_MODELS and "hf" not in spec:
        # A repository reader: fetch it only if the repository says it IS a Kraken recognition model.
        from htrmopo import get_description

        record = get_description(str(spec["doi"]))
        if not is_kraken_recognition_record(record):
            raise ValueError(f"{spec['doi']} is not a Kraken recognition model in Kraken's repository")
    # Each reader in its own folder: in one shared folder their metadata.json and README.md overwrote
    # each other, and "the newest .mlmodel anywhere" picked ANOTHER reader when this one ships as
    # .safetensors (Kraken 7's format) -- PP-OCRv6 resolved to McCATMuS (2026-10-03).
    if run_call is None:
        require_installed()  # a reader is of no use without Kraken: said first, before any folder is made
    data_home = recognition_data_home(home) / model_id
    data_home.mkdir(parents=True, exist_ok=True)

    pinned: dict[str, str] = {}  # the commit a Hub reader was fetched at, for its record

    def _fetch() -> object:
        # Each file resumed after a broken connection and checked against the record's size (#5660 item 12).
        from urllib.parse import urlsplit

        from fichero_server.llm.model_downloads import fetch_file

        name = recognition_display_name(model_id)
        files = hub_files(str(spec["hf"])) if "hf" in spec else record_files(str(spec["doi"]))
        if "hf" in spec:
            pinned["revision"] = str(files[0].get("revision") or "")
        total = sum(int(f["size"] or 0) for f in files) or None
        done = 0
        for file in files:
            dest = (data_home / Path(urlsplit(str(file["url"])).path).name).resolve()
            if not dest.is_relative_to(data_home.resolve()):
                continue  # a name that would land outside the reader's folder (htrmopo skips these too)
            size = int(file["size"]) if file.get("size") else None
            before = done
            fetch_file(str(file["url"]), dest, name=name, size=size, should_stop=should_stop,
                       on_bytes=(lambda have, _t, b=before: on_bytes(b + have, total)) if on_bytes else None)
            done = before + (size or dest.stat().st_size)
        return data_home

    if run_call is not None:
        run_call(_fetch)
    else:
        # A download is not Kraken work: it never takes Kraken's lock or its memory check (it used to, through
        # `_kraken_call`, so a page being read held up the download and the other way round). A reader is
        # of no use without Kraken, so its absence is said first (above, before the folder is made).
        _fetch()

    found = [p for p in data_home.rglob("*") if p.suffix in (".mlmodel", ".safetensors")]
    if len(found) != 1:
        raise RuntimeError(
            f"model fetch for {model_id} ({'repository ' + str(spec['hf']) if 'hf' in spec else 'DOI ' + str(spec['doi'])}) "
            f"produced {len(found)} model files, "
            "expected exactly one (.mlmodel or .safetensors)"
        )
    model_path = str(found[0])
    marker_dir = recognition_model_dir(home)
    marker_dir.mkdir(parents=True, exist_ok=True)
    marker = _marker_path(model_id, home)
    with card_lock(marker):  # a re-download keeps the evaluations the old marker holds (#6138)
        try:
            old = json.loads(marker.read_text(encoding="utf-8")) if marker.is_file() else {}
        except (OSError, ValueError):
            old = {}
        new = {**({"hf": str(spec["hf"]), "revision": pinned.get("revision", "")} if "hf" in spec else {"doi": str(spec["doi"])}),
               "model_path": model_path, "bytes": found[0].stat().st_size}
        # Only the same weights keep their measurements: a changed revision or DOI is a different model, and a CER
        # measured on the old one must not read as the new one's.
        same = isinstance(old, dict) and all(old.get(k) == new[k] for k in ("hf", "revision", "doi") if k in new) \
            and not any(k in old and k not in new for k in ("hf", "doi"))
        kept = {k: old[k] for k in ("evaluations", "reasons_ab") if same and old.get(k)}
        write_json_atomic(marker, {**new, **kept}, indent=None)


def _region_boxes(
    payload: dict[str, object], width: float, height: float, *, model: str, source: str
) -> tuple[list[OCRGeometryBox], dict[str, int]]:
    """Kraken's regions as boxes, and each region id's box index (#5487): the lines that sit in a region
    name it as their parent (`parent_box_index`), so the page keeps region -> line, not a flat list."""
    boxes: list[OCRGeometryBox] = []
    index_of: dict[str, int] = {}
    for region in payload.get("regions") or []:  # type: ignore[union-attr]
        polygon = [(float(x), float(y)) for x, y in region.get("polygon") or []]
        if len(polygon) < 3:
            continue
        xs = [point[0] for point in polygon]
        ys = [point[1] for point in polygon]
        x0, x1 = max(0.0, min(xs)), min(width, max(xs))
        y0, y1 = max(0.0, min(ys)), min(height, max(ys))
        if x1 <= x0 or y1 <= y0:
            continue
        index_of[str(region.get("id"))] = len(boxes)
        boxes.append(
            OCRGeometryBox(
                text="",
                bbox=[x0 / width, y0 / height, (x1 - x0) / width, (y1 - y0) / height],
                level=OCRGeometryLevel.REGION,
                provider=_PROVIDER,
                model=model,
                source=source,
                metadata={
                    "kind_raw": region.get("type"),
                    "polygon_px": [[x, y] for x, y in polygon],
                    "pixel_frame": {"width": width, "height": height},
                },
            )
        )
    return boxes, index_of


def _parent(line: dict[str, object], index_of: dict[str, int]) -> dict[str, int]:
    region = line.get("region")
    return {"parent_box_index": index_of[str(region)]} if region is not None and str(region) in index_of else {}


def segment_to_geometry(
    image_path: str | Path,
    *,
    rendition_id: str | None = None,
    direction: str | None = None,
) -> OCRGeometryResult:
    """Segment one image into the shared OCR geometry vocabulary, its lines found in the page's `direction`.

    ``rendition_id`` names WHICH PICTURE these boxes were measured on. Kraken
    works in absolute pixels of the exact file it was handed, so a result whose
    frame is not named is a result nobody can place on a page that has more
    than one rendition (the bbox program's root cause). It is carried through
    unchanged, never inferred.

    A build without Kraken raises rather than returning an empty result:
    "no lines found" and "not bundled" are different facts, and only one
    of them is about the page.
    """
    # Only a direction known is passed: a stand-in segmenter that takes the path alone still stands in.
    payload = segment_lines(image_path, **({"direction": direction} if direction else {}))
    result = geometry_from_segmentation(
        payload, source_name=str(image_path), rendition_id=rendition_id, direction=direction
    )
    if not any(box.level is OCRGeometryLevel.LINE for box in result.boxes):
        return geometry_unavailable(
            status=OCRGeometryStatus.PRODUCED_NOTHING,
            provider=_PROVIDER,
            model=_MODEL,
            reason="Kraken segmented this image and found no text lines.",
            source="kraken-blla",
        )
    return result


def geometry_from_segmentation(
    payload: dict[str, object], *, source_name: str = "the page", rendition_id: str | None = None,
    direction: str | None = None,
) -> OCRGeometryResult:
    """One segmentation's regions and lines as the shared geometry, whatever it found (#5689: Find Regions keeps
    the lines Kraken found with its regions, so Read reads them instead of segmenting the page again)."""
    width = float(payload.get("width") or 0)
    height = float(payload.get("height") or 0)
    if width <= 0 or height <= 0:
        raise KrakenSegmentationError(
            f"Kraken reported an unusable pixel frame for {source_name}"
        )

    # Regions and lines in reading order from where they are (`source.order.from-position`): Kraken lists
    # regions by type, so the page's top block need not come first.
    from fichero_server.media.layout_order import order_payload

    payload = order_payload(payload, direction)
    boxes, region_index = _region_boxes(payload, width, height, model=_MODEL, source="kraken-blla")
    for index, line in enumerate(payload.get("lines") or []):
        polygon = [(float(x), float(y)) for x, y in line.get("polygon") or []]
        if len(polygon) < 3:
            continue
        xs = [point[0] for point in polygon]
        ys = [point[1] for point in polygon]
        x0, x1 = max(0.0, min(xs)), min(width, max(xs))
        y0, y1 = max(0.0, min(ys)), min(height, max(ys))
        if x1 <= x0 or y1 <= y0:
            continue
        boxes.append(
            OCRGeometryBox(
                # Kraken reads nothing, so there is no text to attach. An empty
                # string is the truthful value; inventing a placeholder would
                # put words on the page that nobody wrote.
                text="",
                bbox=[x0 / width, y0 / height, (x1 - x0) / width, (y1 - y0) / height],
                level=OCRGeometryLevel.LINE,
                provider=_PROVIDER,
                model=_MODEL,
                source="kraken-blla",
                metadata={
                    "line_index": index,
                    # The polygon and baseline are what Kraken uniquely offers —
                    # neither Apple arm produces a baseline at any setting — so
                    # they are kept in the page's own pixels alongside the
                    # normalized box the shared contract requires.
                    "polygon_px": [[x, y] for x, y in polygon],
                    "baseline_px": [
                        [float(x), float(y)] for x, y in line.get("baseline") or []
                    ],
                    "pixel_frame": {"width": width, "height": height},
                    **({"boxed_from_baseline": True} if line.get("boxed") else {}),
                    **_parent(line, region_index),
                },
            )
        )

    mark(boxes)
    boxed = int(payload.get("boxed_lines") or 0)
    if boxed:  # said on the page's own run, and kept on its geometry for the summary
        _say_boxed(boxed)
    return OCRGeometryResult(
        text="",
        provider=_PROVIDER,
        model=_MODEL,
        boxes=boxes,
        source="kraken-blla",
        rendition_id=rendition_id,
        metadata={"pixel_frame": {"width": width, "height": height}, "frame": FRAME_UPRIGHT,
                  **({"lines_without_outline": boxed} if boxed else {})},
    )


def recognize_to_geometry(
    image_path: str | Path,
    model_path: str,
    *,
    model_id: str | None = None,
    rendition_id: str | None = None,
    direction: str | None = None,
) -> OCRGeometryResult:
    """Segment + recognise one image into the shared OCR geometry vocabulary.

    The result is a full transcript (``result.text`` = the lines joined by
    newlines) whose every line is TIED to the baseline it was read from: each
    box carries the recognised ``text`` plus its ``polygon_px``/``baseline_px``
    in page pixels, and ``char_start``/``char_end`` index that line's slice of
    ``result.text`` — so the reader can anchor text to the page and the pairs
    are ground-truth for HTR training. Pure on-device Kraken, no LLM.

    ``model_id`` is the catalog id to stamp on the boxes (e.g. "kraken-mccatmus")
    when ``model_path`` is a resolved filesystem path; falls back to the path.
    """
    payload = recognize_lines(image_path, model_path, **({"direction": direction} if direction else {}))
    width = float(payload.get("width") or 0)
    height = float(payload.get("height") or 0)
    if width <= 0 or height <= 0:
        raise KrakenSegmentationError(
            f"Kraken reported an unusable pixel frame for {image_path}"
        )

    # Regions and lines in reading order from where they are, BEFORE the text is joined: the transcript, and so the
    # Reader text, follows it (`source.order.from-position`), the same order Find Regions saves.
    from fichero_server.media.layout_order import order_payload

    payload = order_payload(payload, direction)
    stamped_model = model_id or str(model_path)
    boxes, region_index = _region_boxes(payload, width, height, model=stamped_model, source="kraken-htr")
    texts: list[str] = []
    cursor = 0
    for index, line in enumerate(payload.get("lines") or []):
        polygon = [(float(x), float(y)) for x, y in line.get("polygon") or []]
        if len(polygon) < 3:
            continue
        xs = [point[0] for point in polygon]
        ys = [point[1] for point in polygon]
        x0, x1 = max(0.0, min(xs)), min(width, max(xs))
        y0, y1 = max(0.0, min(ys)), min(height, max(ys))
        if x1 <= x0 or y1 <= y0:
            continue
        said = str(line.get("text") or "")
        text = said.strip()
        # The positions of the characters the strip kept (`segment-editor.char-positions-kept`).
        lead = len(said) - len(said.lstrip())
        positions = line.get("char_positions")
        positions = positions[lead:lead + len(text)] if positions and len(positions) == len(said) and text else None
        # char_start/char_end index the line's slice of the joined transcript.
        # Assigned as we build (a running cursor + 1 per newline) so the mapping
        # is EXACT even when two lines read identically — a search would tie
        # both to the first occurrence. A line read as empty (a ruled line on the paper) keeps its shape and takes
        # no place in the text: a blank line there shifted every later slice by one line break (#5500).
        char_start = char_end = None
        if text:
            char_start = cursor
            char_end = cursor + len(text)
            cursor = char_end + 1  # + the "\n" that will join this line to the next
            texts.append(text)
        confidence = line.get("confidence")
        boxes.append(
            OCRGeometryBox(
                text=text,
                bbox=[x0 / width, y0 / height, (x1 - x0) / width, (y1 - y0) / height],
                level=OCRGeometryLevel.LINE,
                provider=_PROVIDER,
                model=stamped_model,
                source="kraken-htr",
                char_start=char_start,
                char_end=char_end,
                confidence=float(confidence) if isinstance(confidence, (int, float)) else None,
                metadata={
                    "line_index": index,
                    "polygon_px": [[x, y] for x, y in polygon],
                    "baseline_px": [
                        [float(x), float(y)] for x, y in line.get("baseline") or []
                    ],
                    "pixel_frame": {"width": width, "height": height},
                    **({"boxed_from_baseline": True} if line.get("boxed") else {}),
                    **({"char_positions": positions} if positions else {}),
                    **_parent(line, region_index),
                },
            )
        )

    lines_found = [b for b in boxes if b.level == OCRGeometryLevel.LINE]
    # Whether the page was read at all: a blank line among read ones is 'no writing'; every line blank is a read
    # that failed (review 64), so it is not marked and the page is read again.
    from fichero_server.llm.working_lines import reads_mostly_nothing

    empty = len(lines_found) - len(texts)
    if not texts:
        flag = "page_read_nothing"
    elif reads_mostly_nothing(empty, len(lines_found)):
        flag = "page_read_mostly_nothing"  # a hand the reader cannot read: not 'no writing' (rate rule)
        logger.warning("Kraken read %d of %d lines on %s as empty text; they stay unread", empty, len(lines_found),
                       image_path)
    else:
        flag = "page_has_readings"
    for b in lines_found:
        b.metadata[flag] = True
    if not texts and lines_found:
        # Lines found and every one read as empty text: the lines are kept (each saved marked 'looked, no
        # writing'), never thrown away with the page's reading (#5758: page 1 of the M4 run had 30 lines, a quick
        # all-empty read, and then no lines stored anywhere).
        logger.warning("Kraken found %d lines on %s and read every one as empty text; the lines are kept unread",
                       len(lines_found), image_path)
    elif not texts:
        return geometry_unavailable(
            status=OCRGeometryStatus.PRODUCED_NOTHING,
            provider=_PROVIDER,
            model=stamped_model,
            reason="Kraken recognised this image and found no text lines.",
            source="kraken-htr",
        )

    mark(boxes)
    boxed = int(payload.get("boxed_lines") or 0)
    if boxed:
        _say_boxed(boxed)
    return OCRGeometryResult(
        text="\n".join(texts),
        provider=_PROVIDER,
        model=stamped_model,
        boxes=boxes,
        source="kraken-htr",
        rendition_id=rendition_id,
        metadata={"pixel_frame": {"width": width, "height": height}, "frame": FRAME_UPRIGHT,
                  **({"lines_without_outline": boxed} if boxed else {})},
    )


def train_recognition(argv: list[str], out: Path, *, on_batch: Callable[[], None],
                      on_epoch_end: Callable[[int], None]) -> None:
    """Train a recognition model in this process: `ketos <argv>`, with two callbacks (after each
    batch, after each epoch: what the caller uses to hold or stop the run) and a `last.ckpt`
    written in `out` at every epoch's end, which `--resume` carries on from.

    Not under `_INFERENCE_LOCK`: training runs for hours and steps aside at a batch boundary for a
    page a person waits for, which needs that lock; it runs as a job on the local-model lane, so
    no other heavy model loads beside it."""
    _shim_cross_for_2d()
    import kraken.train as kraken_train
    from kraken.ketos import cli
    from kraken.ketos.recognition import train
    from lightning.pytorch.callbacks import Callback, ModelCheckpoint

    class _Callbacks(Callback):
        def on_train_batch_end(self, trainer, pl_module, outputs, batch, batch_idx):
            on_batch()

        def on_train_epoch_end(self, trainer, pl_module):
            on_epoch_end(int(trainer.current_epoch))

    plain = kraken_train.KrakenTrainer

    class _Trainer(plain):
        def __init__(self, *args, callbacks=None, **kwargs):
            # Unmonitored, top 1: the newest epoch, always `last.ckpt` (Kraken's own checkpoints keep
            # the ten best by score, so the newest epoch's file can be pruned).
            last = ModelCheckpoint(dirpath=out, filename="last", monitor=None, save_top_k=1,
                                   enable_version_counter=False)
            super().__init__(*args, callbacks=[*(callbacks or []), _Callbacks(), last], **kwargs)

    cli.add_command(train, name="train")  # the bundled app may carry no entry-point metadata
    kraken_train.KrakenTrainer = _Trainer
    try:
        cli.main(args=argv, prog_name="ketos", standalone_mode=False)
    finally:
        kraken_train.KrakenTrainer = plain



def polygonal_environment_available() -> bool:
    """Whether Kraken's outline-from-baseline geometry can be imported (the segment editor's Redraw Outline)."""
    try:
        from kraken.lib.segmentation import calculate_polygonal_environment  # noqa: F401
    except Exception:  # pragma: no cover - the bundle decides
        return False
    return True


def calculate_polygonal_environment(*args: Any, **kwargs: Any) -> Any:
    """Kraken's `calculate_polygonal_environment`, behind the seam (only this module imports kraken)."""
    _shim_cross_for_2d()
    from kraken.lib.segmentation import calculate_polygonal_environment as _calculate

    return _calculate(*args, **kwargs)


class _NumpyWith2dCross:
    """`numpy` as `kraken.lib.segmentation` sees it, with `cross` accepting 2-D vectors: numpy 2.5 refuses them, kraken 7.1.1
    crosses them for every baseline of more than two points and swallows the error into an empty reading (#6750)."""

    def __getattr__(self, name: str) -> Any:
        import numpy

        return getattr(numpy, name)

    @staticmethod
    def cross(a: Any, b: Any, *args: Any, **kwargs: Any) -> Any:
        import numpy

        a, b = numpy.asarray(a), numpy.asarray(b)
        if a.shape[-1] == 2 and b.shape[-1] == 2:  # the z of the 3-D cross
            return a[..., 0] * b[..., 1] - a[..., 1] * b[..., 0]
        return numpy.cross(a, b, *args, **kwargs)


def _shim_cross_for_2d() -> None:
    """Install the 2-D cross product in kraken's segmentation module, once."""
    from kraken.lib import segmentation
    if segmentation.np is sys.modules.get("numpy"):  # kraken's import loaded numpy
        segmentation.np = _NumpyWith2dCross()


__all__ = [
    "calculate_polygonal_environment",
    "polygonal_environment_available",
    "train_recognition",
    "release_resident_models",
    "KRAKEN_RECOGNITION_MODELS",
    "TRAINED_READER_PREFIX",
    "trained_reader_card",
    "trained_readers",
    "download_recognition_model",
    "is_installed",
    "is_recognition_model_installed",
    "recognition_download_problem",
    "recognition_partial_bytes",
    "recognition_data_home",
    "recognition_model_dir",
    "recognition_model_bytes",
    "recognition_model_problem",
    "recognition_model_path",
    "resolve_recognition_model",
    "remove_recognition_model",
    "require_installed",
    "KrakenRuntimeMissingError",
    "KrakenSegmentationError",
    "KrakenMemoryUnavailableError",
    "assert_memory_available_for_kraken",
    "recognize_lines",
    "recognize_to_geometry",
    "runtime_status",
    "segment_lines",
    "segment_to_geometry",
]

