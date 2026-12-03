"""
Unified Local Model Management

Manages locally-downloaded AI models for Whisper, FastEmbed, and spaCy.
Models are stored in ~/Library/Application Support/Fichero/models/
to avoid macOS auto-cleanup of ~/.cache/ directories.

Storage layout:
    models/
    ├── whisper/        # OpenAI Whisper model weights (.pt files)
    ├── embeddings/     # FastEmbed ONNX models (subdirectories)
    └── spacy/          # Future spaCy models

Models are app-wide (shared across all .fichero libraries).
"""

import contextlib
import json
import logging
import shutil
import threading
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path

from fichero_server.db.embeddings import (
    BGE_M3_MODEL,
    DEFAULT_MODEL as DEFAULT_EMBEDDING_MODEL,
    SUPPORTED_EMBEDDING_SPACES,
)
from fichero_server.db.paths import model_store_root
from fichero_server.llm.whisper_runtime import (
    WHISPER_MLX_MODELS,
    audio_runtime_status,
    delete_whisper_model as _delete_whisper_snapshot,
    download_state,
    download_whisper_model as _download_whisper_snapshot,
    installed_bytes as _whisper_installed_bytes,
    snapshot_path as _whisper_snapshot_path,
    total_disk_usage_bytes as _whisper_total_bytes,
)

logger = logging.getLogger(__name__)


class ModelType(str, Enum):
    WHISPER = "whisper"
    EMBEDDINGS = "embeddings"
    SPACY = "spacy"


# Stable storage location (not ~/.cache which gets auto-cleaned by macOS)
MODELS_BASE = model_store_root() / "models"


# =============================================================================
# Model Catalogs
# =============================================================================

#: Derived from the ONE Whisper catalog (``whisper_runtime``), which owns the
#: repos, revisions, measured sizes and the one-line "why" for each model. This
#: mapping stays only because callers and tests read it by name; it is no
#: longer a second, drifting source of truth.
WHISPER_MODELS: dict[str, dict] = {
    model_id: {
        "params": model_spec.params,
        "disk_mb": round(model_spec.download_size_bytes / 1_000_000),
        "speed": model_spec.speed,
        "repo_id": model_spec.repo_id,
        "note": model_spec.note,
        "runtime": "mlx-whisper",
    }
    for model_id, model_spec in WHISPER_MLX_MODELS.items()
}


# =============================================================================
# spaCy models (#4671)
# =============================================================================
#
# The SVO grammar gate reads a page's part-of-speech and morphology to convict
# rows the model got wrong — a "verb" that is a proper noun, a first-person
# verb stamped with a bystander's name. Measured on a real Caciques page it
# refused 16 of 17 bad rows, and Apple's on-device NLTagger cannot replace it
# (no morphology for Spanish at all).
#
# `ModelType.SPACY` and a reserved directory have been here since this module
# was written, marked "future". This is that future: the models are real rows
# now, with honest installed-state, so Settings can show what is present and
# what a page's language would need.
#
# UNLIKE Whisper and FastEmbed, spaCy models are pip PACKAGES, not files we
# place in `MODELS_BASE`. So installed-state is asked of the runtime rather
# than measured off disk, and there is no directory of ours to delete.

# The catalog the "Add Models" picker reads. Each row is a real spaCy pipeline
# package the grammar gate can load once installed, with its measured wheel
# size and the one-line "why". The two SMALL models ship in the bundle (see
# pyproject `es_core_news_sm`/`en_core_web_sm`), so they report installed on
# first launch; everything else is an addable download. `sm`/`md`/`lg` are the
# same pipeline at three sizes: `md`/`lg` add word vectors the SVO gate itself
# does not read, so they are offered for the user to TEST, not asserted better.
SPACY_MODELS: dict[str, dict] = {
    "es_core_news_sm": {
        "language": "es",
        "disk_mb": 16,
        "note": "Spanish — the SVO grammar gate. Small is enough: the gate "
                "reads part-of-speech and person, not word vectors. Ships in "
                "the app.",
    },
    "es_core_news_md": {
        "language": "es",
        "disk_mb": 45,
        "note": "Spanish, medium. Same tagger as small plus word vectors; when "
                "installed the gate prefers it over small. Whether it reads your "
                "material better than small is UNMEASURED — add it to test.",
    },
    "es_core_news_lg": {
        "language": "es",
        "disk_mb": 568,
        "note": "Spanish, large. Carries word vectors this gate does not use, "
                "and whether they help on your material is UNMEASURED — "
                "install it to test that, not on the assumption it is better.",
    },
    "en_core_web_sm": {
        "language": "en",
        "disk_mb": 15,
        "note": "English — the same gate, for English-language material. Ships "
                "in the app.",
    },
    "en_core_web_md": {
        "language": "en",
        "disk_mb": 44,
        "note": "English, medium. Same tagger as small plus word vectors; when "
                "installed the gate prefers it over small.",
    },
    "en_core_web_lg": {
        "language": "en",
        "disk_mb": 400,
        "note": "English, large. Word vectors the gate does not read — add it "
                "only to measure whether they help your material.",
    },
    "fr_core_news_sm": {
        "language": "fr",
        "disk_mb": 16,
        "note": "French — part-of-speech and named entities for "
                "French-language material.",
    },
    "de_core_news_sm": {
        "language": "de",
        "disk_mb": 15,
        "note": "German — part-of-speech and named entities for "
                "German-language material.",
    },
    "pt_core_news_sm": {
        "language": "pt",
        "disk_mb": 16,
        "note": "Portuguese — part-of-speech and named entities for "
                "Portuguese-language material.",
    },
}


#: The version of every pipeline Fichero downloads: the one built for the spaCy this engine bundles (3.8).
SPACY_PIPELINE_VERSION = "3.8.0"


def SPACY_RELEASE_URL(name: str, version: str) -> str:  # noqa: N802 -- a constant in spirit; a test points it at a file
    """Where a spaCy pipeline's release archive lives (spaCy's own model releases)."""
    return (f"https://github.com/explosion/spacy-models/releases/download/{name}-{version}/"
            f"{name}-{version}-py3-none-any.whl")


#: What never belongs in a pipeline's data folder (`runtime.spacy.pipelines-download-as-data`).
_CODE_SUFFIXES = (".py", ".pyc", ".pyo", ".pyd", ".so", ".dylib", ".dll", ".pth", ".sh", ".exe")


def store_stamp() -> tuple[tuple[str, int], ...]:
    """When each runtime's folder in the model store last gained or lost a model: a cache of anything that says what is
    on this Mac (the Start plan, #6446) keys on it, so a finished download is seen at once."""
    # ponytail: folder mtimes, one level down; a model replaced in place inside its own folder is not seen.
    try:
        return tuple(sorted((p.name, p.stat().st_mtime_ns) for p in MODELS_BASE.iterdir() if p.is_dir()))
    except OSError:
        return ()


def spacy_pipeline_path(name: str) -> Path | None:
    """The pipeline's data folder in the model store, when it has been downloaded."""
    folder = MODELS_BASE / "spacy" / f"{name}-{SPACY_PIPELINE_VERSION}"
    return folder if (folder / "config.cfg").is_file() else None


_SPACY_PIPELINES: dict[str, object] = {}


def load_spacy_pipeline(name: str):
    """The ONE loaded pipeline per spaCy model in this process, shared by NER and SVO
    (`runtime.spacy.one-pipeline-per-language`, #5370): from the model store by path when downloaded there,
    else the bundled one by name, with its lemmatizer."""
    if name not in _SPACY_PIPELINES:
        import spacy

        from fichero_server.core.perf import model_load

        stored = spacy_pipeline_path(name)
        with model_load(f"spacy {name}"):
            _SPACY_PIPELINES[name] = spacy.load(stored) if stored is not None else spacy.load(name)
    return _SPACY_PIPELINES[name]


def clear_spacy_pipelines() -> None:
    """Forget the loaded pipelines (a model replaced in the store, or a test)."""
    _SPACY_PIPELINES.clear()


def bytes_once(folder: Path) -> int:
    """The size of a folder on disk, each file counted once: a link and the blob it leads to are one file (#6591)."""
    seen: set[tuple[int, int]] = set()
    total = 0
    for f in folder.rglob("*"):
        try:
            st = f.stat()
            if f.is_file() and (st.st_dev, st.st_ino) not in seen:
                seen.add((st.st_dev, st.st_ino))
                total += st.st_size
        except OSError:  # a link whose blob has not arrived, or a file gone mid-walk
            continue
    return total


def _dir_bytes(folder: Path) -> int:
    return sum(f.stat().st_size for f in folder.rglob("*") if f.is_file())  # one model folder


def download_spacy_pipeline(name: str) -> Path:
    """Fetch the pipeline's release archive and write ONLY its data folder (config, meta, weights) into the store.
    Never installs the package or runs any of its code. Refuses, writing nothing, an archive whose data folder
    holds code or a link, or a member that would land outside it."""
    import shutil
    import stat
    import tempfile
    import urllib.request
    import zipfile

    from fichero_server.core.tls import https_context

    if name not in SPACY_MODELS:
        raise ValueError(f"Unknown spaCy model: {name}")
    version = SPACY_PIPELINE_VERSION
    target = MODELS_BASE / "spacy" / f"{name}-{version}"
    target.parent.mkdir(parents=True, exist_ok=True)
    prefix = f"{name}/{name}-{version}/"
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        archive = Path(tmp) / "release.whl"
        with urllib.request.urlopen(SPACY_RELEASE_URL(name, version), timeout=60, context=https_context()) as response, \
                open(archive, "wb") as out:
            shutil.copyfileobj(response, out)
        with zipfile.ZipFile(archive) as z:
            members = [m for m in z.infolist() if m.filename.startswith(prefix) and m.filename != prefix]
            if not members:
                raise RuntimeError(f"refused: the archive for {name} has no data folder {prefix!r}")
            staged = Path(tmp) / "data"
            for m in members:
                rel = m.filename[len(prefix):]
                parts = Path(rel).parts
                if rel.startswith("/") or ".." in parts:
                    raise RuntimeError(f"refused: {m.filename!r} would land outside the data folder")
                if stat.S_ISLNK(m.external_attr >> 16) or rel.lower().endswith(_CODE_SUFFIXES):
                    raise RuntimeError(f"refused: the data folder holds code or a link ({m.filename!r})")
            for m in members:
                if not m.is_dir():
                    dest = staged / m.filename[len(prefix):]
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    dest.write_bytes(z.read(m))
        meta = json.loads((staged / "meta.json").read_text()) if (staged / "meta.json").is_file() else {}
        if not (staged / "config.cfg").is_file() or f"{meta.get('lang')}_{meta.get('name')}" != name:
            raise RuntimeError(f"refused: the data folder is not the pipeline {name} (no config, or meta names "
                               f"{meta.get('lang')}_{meta.get('name')})")
        if target.exists():
            shutil.rmtree(target)
        staged.rename(target)
    return target


class BundledModel(RuntimeError):
    """A model that ships inside the app: there is nothing a delete could remove."""


def embedding_model_installed(model_id: str) -> bool | None:
    """Whether a search embedder is in this Mac's FastEmbed store, as `list_embeddings_models` reads it; None for a
    model that is not an embedder Fichero lists (#5681: the finder said "Downloads when first used" for one here)."""
    key = next((k for k in EMBEDDINGS_MODELS if k.lower() == model_id.lower()), None)
    if key is None:
        return None
    manager = LocalModelManager()
    return manager._embedding_state(key, manager._embeddings_model_dir(key))[0]


def spacy_pipeline_available(name: str) -> bool:
    """In the model store, or bundled with the app."""
    return spacy_pipeline_path(name) is not None or name in _spacy_installed_models()


def _spacy_installed_models() -> set[str]:
    """Which spaCy models this interpreter can actually load."""
    try:
        import spacy.util

        return set(spacy.util.get_installed_models())
    except Exception:  # noqa: BLE001 — spaCy is an optional extra
        return set()


def _spacy_runtime_available() -> bool:
    import importlib.util

    return importlib.util.find_spec("spacy") is not None


def _embedding_metadata(
    *,
    dimensions: int,
    disk_mb: int,
    ram_mb: int,
    languages: str,
    description: str,
    quality: str,
    speed: str,
    activation_note: str,
) -> dict:
    """Build catalog metadata without implying every model is a search space."""
    return {
        "dimensions": dimensions,
        "disk_mb": disk_mb,
        "ram_mb": ram_mb,
        "languages": languages,
        "description": description,
        "quality": quality,
        "speed": speed,
        "is_current_default": False,
        "is_supported_embedding_space": False,
        "requires_explicit_migration": True,
        "activation_note": activation_note,
        "embedding_space_status": "download_only",
    }


EMBEDDINGS_MODELS: dict[str, dict] = {
    BGE_M3_MODEL: _embedding_metadata(
        dimensions=1024,
        disk_mb=2300,
        ram_mb=2300,
        languages="100+ languages",
        description="Large multilingual retrieval model",
        quality="High multilingual retrieval quality; comparable footprint to the current default.",
        speed="Slower startup and inference than small English models.",
        activation_note="Supported only as an explicit embedding-space opt-in; existing vectors must be deliberately re-embedded before mixed-space search is allowed.",
    ),
    DEFAULT_EMBEDDING_MODEL: _embedding_metadata(
        dimensions=1024,
        disk_mb=2200,
        ram_mb=2200,
        languages="100+ languages",
        description="Current pinned multilingual E5 retrieval model",
        quality="Highest-quality current Fichero default for multilingual corpora.",
        speed="Highest RAM use and slowest startup among listed embedding choices.",
        activation_note="Active default embedding space. Keeping this preserves compatibility with existing indexed vectors.",
    ),
    "intfloat/multilingual-e5-base": {
        "dimensions": 768,
        "disk_mb": 1100,
        "ram_mb": 1100,
        "languages": "100+ languages",
        "description": "Mid-size multilingual E5 retrieval model",
        "quality": "Good multilingual quality with lower memory use than e5-large.",
        "speed": "Faster than e5-large; still heavier than English-only small models.",
        "is_current_default": False,
        "is_supported_embedding_space": False,
        "requires_explicit_migration": True,
        "activation_note": "Downloadable local model choice only; not currently wired as an active Fichero search embedding space.",
        "embedding_space_status": "download_only",
    },
    "intfloat/multilingual-e5-small": _embedding_metadata(
        dimensions=384,
        disk_mb=470,
        ram_mb=470,
        languages="100+ languages",
        description="Small multilingual E5 retrieval model",
        quality="Lower multilingual quality than e5-large, but much lighter for memory-constrained use.",
        speed="Fast startup and inference compared with e5-large.",
        activation_note="Downloadable local model choice only; not currently wired as an active Fichero search embedding space.",
    ),
    "BAAI/bge-small-en-v1.5": _embedding_metadata(
        dimensions=384,
        disk_mb=130,
        ram_mb=130,
        languages="English",
        description="Small English retrieval model",
        quality="Strong English retrieval for the footprint; not suitable for multilingual collections.",
        speed="Very fast startup and inference; good low-RAM option for English-primary corpora.",
        activation_note="Downloadable local model choice only; not currently wired as an active Fichero search embedding space.",
    ),
    "all-MiniLM-L6-v2": _embedding_metadata(
        dimensions=384,
        disk_mb=90,
        ram_mb=90,
        languages="English",
        description="Tiny English sentence-transformer model",
        quality="Lowest quality listed; useful only when minimizing disk and RAM matters more than recall.",
        speed="Fastest and smallest listed embedding model.",
        activation_note="Downloadable local model choice only; not currently wired as an active Fichero search embedding space.",
    ),
}

for _model_id, _metadata in EMBEDDINGS_MODELS.items():
    if _model_id == DEFAULT_EMBEDDING_MODEL:
        _metadata["is_current_default"] = True
        _metadata["embedding_space_status"] = "current_default"
        _metadata["requires_explicit_migration"] = False
    if _model_id.lower() in SUPPORTED_EMBEDDING_SPACES:
        _metadata["is_supported_embedding_space"] = True
        if _model_id != DEFAULT_EMBEDDING_MODEL:
            _metadata["embedding_space_status"] = "supported_opt_in"


# =============================================================================
# Data Classes
# =============================================================================


@dataclass
class LocalModelInfo:
    """Information about a local model."""

    model_id: str
    model_type: str  # ModelType value
    display_name: str
    size_bytes: int
    is_downloaded: bool
    expected_size_mb: int
    path: str | None
    metadata: dict = field(default_factory=dict)
    #: What this model is FOR, in one line -- shown under the row.
    note: str | None = None
    #: False when the row cannot act: no transcriber runtime, unsupported Mac.
    available: bool = True
    unavailable_reason: str | None = None
    #: idle | downloading | failed | installed. A background download that
    #: failed used to disappear silently; now the row says so.
    download_state: str = "idle"
    download_error: str | None = None

    def to_dict(self) -> dict:
        """Convert to serializable dict."""
        return {
            "model_id": self.model_id,
            "model_type": self.model_type,
            "display_name": self.display_name,
            "size_bytes": self.size_bytes,
            "is_downloaded": self.is_downloaded,
            "expected_size_mb": self.expected_size_mb,
            "path": self.path,
            "metadata": self.metadata,
            "note": self.note,
            "available": self.available,
            "unavailable_reason": self.unavailable_reason,
            "download_state": self.download_state,
            "download_error": self.download_error,
        }


# =============================================================================
# Local Model Manager
# =============================================================================


def _fastembed_source_repo(model_id: str) -> str | None:
    """The Hugging Face repo FastEmbed really downloads `model_id` from, or None when it doesn't list it."""
    try:
        from fastembed import TextEmbedding

        for entry in TextEmbedding.list_supported_models():
            if entry.get("model") == model_id:
                return (entry.get("sources") or {}).get("hf")
    except ImportError:
        pass
    return None


def _fastembed_hub_repo(fastembed_name: str) -> str | None:
    """The Hub repo fastembed fetches a model from (its registered source), or None when it lists none."""
    try:
        from fastembed import TextEmbedding

        for entry in TextEmbedding._list_supported_models():
            if entry.model.lower() == fastembed_name.lower():
                return entry.sources.hf
    except (ImportError, AttributeError):
        pass
    return None


def _fetch_into_folder(repo: str, files: list[str], embeddings_path: Path, model_id: str) -> None:
    """The Hub repo's named files as real files in the model's one folder under the shared folder's `embeddings_path`
    (no cache, no links)."""
    from huggingface_hub import snapshot_download

    from fichero_server.db import embed_process

    snapshot_download(repo_id=repo, local_dir=str(embed_process.one_folder_path(embeddings_path, model_id)), allow_patterns=files)


class LocalModelManager:
    """Manages locally-downloaded AI models.

    Handles listing, downloading, and deleting models for:
    - Whisper (audio transcription)
    - FastEmbed (text embeddings)
    - spaCy (future NLP models)
    """

    def __init__(self):
        self.base_path = MODELS_BASE
        self.whisper_path = self.base_path / "whisper"
        self.embeddings_path = self.base_path / "embeddings"
        self.spacy_path = self.base_path / "spacy"

        # Ensure directories exist
        self.whisper_path.mkdir(parents=True, exist_ok=True)
        self.embeddings_path.mkdir(parents=True, exist_ok=True)

    # =========================================================================
    # Whisper Models
    # =========================================================================

    def list_whisper_models(self) -> list[LocalModelInfo]:
        """List all Whisper models, and say honestly which ones can act.

        Every row used to offer a Download button that could not work: the
        download called ``whisper.load_model`` in an env with no
        openai-whisper. The models now come from the MLX runtime, so a runtime
        without a transcriber makes each row say why it is inert instead of
        failing silently in a background task.
        """
        runtime = audio_runtime_status()
        runtime_ready = bool(runtime["ready"])
        runtime_reason = runtime["reason"]
        results = []
        for name, model_spec in WHISPER_MLX_MODELS.items():
            snapshot = _whisper_snapshot_path(model_spec)
            is_downloaded = snapshot.exists()
            state, error = download_state(name)
            results.append(
                LocalModelInfo(
                    model_id=name,
                    model_type=ModelType.WHISPER.value,
                    display_name=f"{model_spec.display_name} ({model_spec.params} params)",
                    size_bytes=_whisper_installed_bytes(name) if is_downloaded else 0,
                    is_downloaded=is_downloaded,
                    expected_size_mb=round(model_spec.download_size_bytes / 1_000_000),
                    path=str(snapshot) if is_downloaded else None,
                    metadata=WHISPER_MODELS[name],
                    note=f"{model_spec.note} ({model_spec.speed})",
                    # A downloaded model stays actionable (it can be deleted)
                    # even when the runtime is missing its transcriber.
                    available=runtime_ready or is_downloaded,
                    unavailable_reason=None if runtime_ready else str(runtime_reason),
                    download_state="installed" if is_downloaded else state,
                    download_error=error,
                )
            )
        return results

    def download_whisper_model(self, model_size: str) -> None:
        """Download a Whisper model into the shared store via the MLX runtime.

        Args:
            model_size: One of: tiny, base, small, medium, large-v3, turbo
        """
        _download_whisper_snapshot(model_size)

    def delete_whisper_model(self, model_size: str) -> int:
        """Delete a downloaded Whisper model.

        Args:
            model_size: Model to delete

        Returns:
            Number of bytes freed
        """
        return _delete_whisper_snapshot(model_size)

    # =========================================================================
    # Embeddings Models (FastEmbed)
    # =========================================================================

    def list_embeddings_models(self) -> list[LocalModelInfo]:
        """List all embeddings models (available and downloaded)."""
        results = []
        for model_id, info in EMBEDDINGS_MODELS.items():
            # FastEmbed stores models in subdirectories
            # The directory name replaces / with -- in the model ID
            model_dir = self._embeddings_model_dir(model_id)
            is_downloaded, state, error = self._embedding_state(model_id, model_dir)
            size = bytes_once(model_dir) if is_downloaded else 0

            results.append(
                LocalModelInfo(
                    model_id=model_id,
                    model_type=ModelType.EMBEDDINGS.value,
                    display_name=model_id.split("/")[-1]
                    if "/" in model_id
                    else model_id,
                    size_bytes=size,
                    is_downloaded=is_downloaded,
                    expected_size_mb=info["disk_mb"],
                    path=str(model_dir) if is_downloaded else None,
                    metadata=info,
                    download_state=state,
                    download_error=error,
                )
            )
        return results

    def _embedding_state(self, model_id: str, model_dir: Path) -> tuple[bool, str, str | None]:
        """(is_downloaded, download_state, error). A model in its one folder (#6591) is installed only when every
        file is there and its last load did not fail ("broken": the files exist but it does not load); an older
        cache layout is installed when it has files, as before."""
        from fichero_server.db import embed_process

        folder = Path(embed_process.one_folder_path(self.embeddings_path, model_id))
        if folder.is_dir() and model_dir == folder:
            marker = folder / embed_process.BROKEN_MARKER
            if marker.exists():
                return False, "broken", marker.read_text().strip() or "The model's files are here but it does not load."
            return embed_process.one_folder_ready(self.embeddings_path, model_id), "installed", None
        present = model_dir.exists() and any(model_dir.rglob("*"))
        return present, "installed" if present else "idle", None

    def download_embeddings_model(self, model_id: str) -> None:
        """Download an embeddings model via FastEmbed.

        Args:
            model_id: HuggingFace model ID (e.g., "intfloat/multilingual-e5-large")
        """
        if model_id not in EMBEDDINGS_MODELS:
            raise ValueError(
                f"Unknown embeddings model: {model_id}. "
                f"Available: {', '.join(EMBEDDINGS_MODELS.keys())}"
            )

        try:
            from fastembed import TextEmbedding
        except ImportError:
            raise ImportError(
                "fastembed is missing from this build: it ships with the app, so this is a packaging problem"
            )

        cache_dir = str(self.embeddings_path)
        logger.info(f"Downloading embeddings model '{model_id}' to {cache_dir}")
        # The search models are custom fastembed registrations (bge-m3, the pinned e5): register first, and fetch
        # under the name search loads them by, so the files land where it looks.
        from fichero_server.db import embeddings as search_embeddings

        space = search_embeddings.SUPPORTED_EMBEDDING_SPACES.get(model_id.lower())
        if space is not None:
            search_embeddings._register_fastembed_model_for_space(space)
        fastembed_name = space.fastembed_model_name if space else model_id
        repo = _fastembed_hub_repo(fastembed_name)
        if repo is None:  # fastembed does not list it with a Hub source: its own fetch, as before
            TextEmbedding(model_name=fastembed_name, cache_dir=cache_dir)
        else:
            self._fetch_embeddings_into_one_folder(model_id, fastembed_name, repo)
        search_embeddings.forget_load_failures()  # the model is here: search tries it afresh, not after its back-off
        logger.info(f"Embeddings model '{model_id}' downloaded successfully")

    def _fetch_embeddings_into_one_folder(self, model_id: str, fastembed_name: str, repo: str) -> None:
        """The model's files as plain files in ONE real folder, then loaded once: "installed" means it loads (#6591).
        The Hub cache's sharded blob store keeps `model.onnx` and `model.onnx_data` in different real folders, which
        onnxruntime refuses ("External data path escapes model directory")."""
        from fichero_server.db import embed_process

        folder = Path(embed_process.one_folder_path(self.embeddings_path, model_id))
        folder.mkdir(parents=True, exist_ok=True)
        (folder / embed_process.BROKEN_MARKER).unlink(missing_ok=True)
        _fetch_into_folder(repo, embed_process.one_folder_files(model_id), self.embeddings_path, model_id)
        try:
            embed_process.load_text_embedding(fastembed_name, str(self.embeddings_path), 1)
        except Exception as exc:  # noqa: BLE001 -- whatever the load raised is why this model is broken
            (folder / embed_process.BROKEN_MARKER).write_text(f"{type(exc).__name__}: {exc}"[:500])
            raise RuntimeError(f"The search model {model_id.split('/')[-1]} downloaded but does not load.") from exc  # why: the marker, Copy Details

    def delete_embeddings_model(self, model_id: str) -> int:
        """Delete a downloaded embeddings model.

        Args:
            model_id: Model to delete

        Returns:
            Number of bytes freed
        """
        model_dir = self._embeddings_model_dir(model_id)
        if model_dir.exists():
            size = bytes_once(model_dir)
            shutil.rmtree(model_dir)
            logger.info(f"Deleted embeddings model '{model_id}' ({size} bytes)")
            return size
        return 0

    def _embeddings_model_dir(self, model_id: str) -> Path:
        """Get the directory path for a FastEmbed model."""
        # FastEmbed uses various naming conventions - check common patterns
        dir_name = model_id.replace("/", "--")
        direct = self.embeddings_path / dir_name
        if direct.exists():
            return direct

        # Also check for models/ subdirectory pattern
        models_sub = self.embeddings_path / "models" / dir_name
        if models_sub.exists():
            return models_sub

        # Check for the model name without org prefix
        short_name = model_id.split("/")[-1] if "/" in model_id else model_id
        short_dir = self.embeddings_path / short_name
        if short_dir.exists():
            return short_dir

        # FastEmbed's own cache: Hugging Face's `models--org--name`, named after the repo it really
        # downloads from (e5-large comes from qdrant/multilingual-e5-large-onnx), else the id itself.
        for repo in (_fastembed_source_repo(model_id), model_id):
            if repo and (hub := self.embeddings_path / f"models--{repo.replace('/', '--')}").exists():
                return hub

        # Default to the direct path
        return direct

    # =========================================================================
    # Unified Operations
    # =========================================================================

    def list_spacy_models(self) -> list[LocalModelInfo]:
        """List the spaCy models the grammar gate can use.

        Installed-state comes from the RUNTIME, not from disk: these are pip
        packages, so a directory under `MODELS_BASE` would be a fiction. When
        spaCy itself is absent — the shipped engine's normal state, since it is
        an optional `[kg]` extra — every row reports why it cannot act rather
        than silently listing models nothing can load.
        """
        runtime = _spacy_runtime_available()
        installed = _spacy_installed_models() if runtime else set()
        results = []
        for model_id, info in SPACY_MODELS.items():
            stored = spacy_pipeline_path(model_id)
            bundled = model_id in installed
            is_downloaded = stored is not None or bundled
            results.append(
                LocalModelInfo(
                    model_id=model_id,
                    model_type=ModelType.SPACY.value,
                    display_name=model_id,
                    # A downloaded pipeline is files in our store and is measured; a bundled one ships in the app,
                    # where the catalog's figure is the honest one.
                    size_bytes=(_dir_bytes(stored) if stored else info["disk_mb"] * 1_000_000 if bundled else 0),
                    is_downloaded=is_downloaded,
                    expected_size_mb=info["disk_mb"],
                    path=str(stored) if stored else None,
                    metadata=info,
                    note=info["note"],
                    available=runtime,
                    unavailable_reason=(
                        None
                        if runtime
                        else "spaCy is missing from this build: it ships with the app, so this is a packaging problem"
                    ),
                    download_state="installed" if is_downloaded else "idle",
                )
            )
        return results

    def download_spacy_model(self, model_id: str) -> None:
        """Download a spaCy pipeline's data folder into the store (`download_spacy_pipeline`); never pip."""
        if not _spacy_runtime_available():
            raise RuntimeError("spaCy is not in this engine, so a pipeline has nothing to run it")
        download_spacy_pipeline(model_id)

    def delete_spacy_model(self, model_id: str) -> int:
        """Delete a downloaded pipeline's folder; a bundled one ships in the app and is not ours to delete."""
        import shutil

        stored = spacy_pipeline_path(model_id)
        if stored is None:
            raise BundledModel(f"{model_id} is bundled with the app (or not downloaded): nothing to delete")
        freed = _dir_bytes(stored)
        shutil.rmtree(stored)
        return freed

    def list_all(self) -> list[LocalModelInfo]:
        """List all models across all types."""
        return (
            self.list_whisper_models()
            + self.list_embeddings_models()
            + self.list_spacy_models()
        )

    def total_disk_usage(self) -> dict[str, int]:
        """Get total disk usage by model type.

        Returns:
            Dict with whisper, embeddings, and total byte counts.
        """
        whisper_bytes = _whisper_total_bytes()
        embeddings_bytes = sum(m.size_bytes for m in self.list_embeddings_models())
        # Downloaded spaCy pipelines are files in our store and count; the bundled ones ship in the app and do not
        # (this number answers "how much disk can this app free").
        spacy_bytes = sum(m.size_bytes for m in self.list_spacy_models() if m.path)
        return {
            "whisper": whisper_bytes,
            "embeddings": embeddings_bytes,
            "spacy": spacy_bytes,
            "total": whisper_bytes + embeddings_bytes + spacy_bytes,
        }

    def download_model(self, model_type: str, model_id: str) -> None:
        """Download a model by type and ID.

        Args:
            model_type: "whisper" or "embeddings"
            model_id: Model identifier
        """
        if model_type == ModelType.WHISPER.value:
            self.download_whisper_model(model_id)
        elif model_type == ModelType.EMBEDDINGS.value:
            self.download_embeddings_model(model_id)
        elif model_type == ModelType.SPACY.value:
            self.download_spacy_model(model_id)
        else:
            raise ValueError(f"Unknown model type: {model_type}")

    def delete_model(self, model_type: str, model_id: str) -> int:
        """Delete a model by type and ID.

        Args:
            model_type: "whisper" or "embeddings"
            model_id: Model identifier

        Returns:
            Bytes freed
        """
        if model_type == ModelType.WHISPER.value:
            return self.delete_whisper_model(model_id)
        elif model_type == ModelType.EMBEDDINGS.value:
            return self.delete_embeddings_model(model_id)
        elif model_type == ModelType.SPACY.value:
            return self.delete_spacy_model(model_id)
        else:
            raise ValueError(f"Unknown model type: {model_type}")


# --- The download-model job (`runtime.spacy.pipelines-download-as-data`) ------------------------------------------
DOWNLOAD_KIND = "download-model"
#: Setting up this Mac's local model runtime (MLX) is fetched like a model: one `download-model` job,
#: `mlx-runtime:mlx` (#5664: Start fetches what its steps need).
MLX_RUNTIME = "mlx-runtime"
MLX_RUNTIME_NAME = "the local model runtime"
#: What a `download-model` job fetches, by runtime: each catalogue (#5359: Whisper and embeddings
#: models too, which used to download where Activity could not see them).
_DOWNLOADABLE = {"spacy": SPACY_MODELS, "whisper": WHISPER_MODELS, "embeddings": EMBEDDINGS_MODELS}


def register_job_kinds() -> None:
    from fichero_server.execution import jobs

    if DOWNLOAD_KIND not in jobs.KINDS or jobs.KINDS[DOWNLOAD_KIND].run is None:
        # The network lane runs four at a time: models download TOGETHER, up to four, one job per model
        # (`enqueue_download` never queues a second for a model already waiting). Stop on a running one is
        # heard at its next chunk (`request_stop`); Retry continues it from what it had (#5660 item 11).
        jobs.register_kind(DOWNLOAD_KIND, lambda db, subject: _run_download(subject, db), model=None,
                           lane="network", name="Download a model", cancel=request_stop)


#: How often a running download's row is told how far it has got (its reason, which Activity and the row that
#: asked for it show).
PROGRESS_EVERY_SECONDS = 2.0
#: A download whose connection broke on every try (`model_downloads.BACKOFF_SECONDS`) comes back by itself this
#: many times, waiting this long each time, before it is failed (#5660 item 12).
COME_BACK_ROUNDS = 5
COME_BACK_AFTER_SECONDS = 300.0


def model_display_name(runtime: str, model: str) -> str:
    """A model as a person sees it in Settings and Set Up (#5660 item 10): its card's or catalogue's name,
    never an id like kraken-zenodo-21788410; and never "Kraken", which ships inside the app."""
    try:
        if runtime == MLX_RUNTIME:
            return MLX_RUNTIME_NAME
        if runtime == "kraken":
            from fichero_server.llm.kraken_runtime import recognition_display_name

            return recognition_display_name(model)
        if runtime == "mlx":
            from fichero_server.llm.mlx_model_store import get_mlx_model_store

            store = get_mlx_model_store()
            model_id = store.canonical_id(model)
            if model_id is not None:
                return store.spec(model_id).display_name
        if runtime == "yolo":
            from fichero_server.llm.yolo_runtime import YOLO_MODELS

            if model in YOLO_MODELS:
                return f"the layout model {YOLO_MODELS[model][2].split(',')[0]}"
        if runtime == "whisper" and model in WHISPER_MLX_MODELS:
            return f"the transcriber {WHISPER_MLX_MODELS[model].display_name}"
        if runtime == "embeddings":
            return f"the search model {model.split('/')[-1]}"
        if runtime == "spacy":
            return f"the language pipeline {model}"
    except Exception as exc:  # noqa: BLE001 -- a name is never worth failing a download for
        logger.warning("no display name for %s:%s: %s", runtime, model, exc)
    return "the model"


def _job_detail(db, job_id: str | None = None) -> tuple[str | None, dict]:
    from fichero_server.execution import jobs

    job_id = job_id or jobs.current_job_id()
    if db is None or job_id is None:
        return job_id, {}
    row = jobs.read_job(db, job_id)
    try:
        return job_id, json.loads((row or {}).get("detail") or "{}")
    except ValueError:
        return job_id, {}


def _say_progress(db, words: str, *, job_id: str | None = None, bytes_done: int | None = None,
                  bytes_total: int | None = None) -> None:
    """The running job's reason, in words ("Downloading Qwen2.5-VL 7B: 1.2 GB of 5.6 GB"); nothing outside a job.
    Kept beside the rest of the row's detail: a stop asked of it is in there, and so are a download's typed bytes
    (`bytes_done`, `bytes_total`). `job_id` is for a thread that is not the job's own (the folder watcher)."""
    from fichero_server.execution import jobs

    job_id, detail = _job_detail(db, job_id)
    if job_id is not None:
        detail["progress"] = words
        if bytes_done is not None:
            detail["bytes_done"] = bytes_done
        if bytes_total:
            detail["bytes_total"] = bytes_total
        jobs.save_detail(db, job_id, json.dumps(detail), reason=words)


def _stop_asked(db) -> bool:
    return bool(_job_detail(db)[1].get("cancel"))


def request_stop(db, job_id: str) -> str:
    """Stop on a download's row: a waiting one ends now; a running one at its next chunk, keeping what it had."""
    from fichero_server.execution import jobs

    row = jobs.read_job(db, job_id)
    state = (row or {}).get("state")
    if state in ("waiting", "paused"):
        jobs.cancel_waiting(db, job_id)
        return "cancelled"
    if state == "running":
        detail = json.loads((row or {}).get("detail") or "{}")
        detail["cancel"] = True
        jobs.save_detail(db, job_id, json.dumps(detail))
        jobs.say_stopping(db, job_id)
    return state or "done"


def _run_download(subject: str, db=None) -> None:
    """One `download-model` job: the model of its runtime fetched, then `model.installed` said. Its reason says how
    far it has got, naming the model as a person sees it. A broken connection is tried again with pauses and the
    file continued (`model_downloads`); after the last try the row says so in one sentence and comes back later by
    itself; any other failure raises with why, which the row keeps (`source.find.one-download-path`, #5620)."""
    import time

    from fichero_server.execution import jobs
    from fichero_server.llm.model_downloads import (
        DownloadInterrupted,
        DownloadStopped,
        looks_offline,
        progress_words,
        with_retries,
    )

    runtime, _, name = subject.partition(":")
    person = model_display_name(runtime, name)
    def should_stop() -> bool:
        return _stop_asked(db)

    said = {"at": 0.0}
    began = time.monotonic()
    job_id = jobs.current_job_id()

    def report(have: int, total: int | None) -> None:
        _say_progress(db, progress_words(person, have, total, time.monotonic() - began),
                      job_id=job_id, bytes_done=have, bytes_total=total)

    def on_bytes(have: int, total: int | None) -> None:
        now = time.monotonic()
        if now - said["at"] >= PROGRESS_EVERY_SECONDS or not have:
            said["at"] = now
            report(have, total)

    try:
        if runtime == "mlx":
            _run_mlx_download(name, db, should_stop)
        elif runtime == MLX_RUNTIME:
            _set_up_mlx_runtime(db)
        elif runtime == "kraken":
            from fichero_server.llm.kraken_runtime import download_recognition_model

            _say_progress(db, f"Downloading {person}")
            download_recognition_model(name, should_stop=should_stop, on_bytes=on_bytes)
        elif runtime == "yolo":
            from fichero_server.llm.yolo_runtime import download

            _say_progress(db, f"Downloading {person}")
            with _watching_growth(*_download_folder(runtime, name), report):
                with_retries(lambda: download(name), name=person, should_stop=should_stop)
        elif runtime in _DOWNLOADABLE:
            _say_progress(db, f"Downloading {person}")
            with _watching_growth(*_download_folder(runtime, name), report):
                with_retries(lambda: LocalModelManager().download_model(runtime, name), name=person,
                             should_stop=should_stop)
        else:
            raise ValueError(f"no download for {subject!r}")
    except DownloadStopped as stopped:
        raise jobs.JobCancelled(str(stopped)) from stopped
    except DownloadInterrupted as broken:
        if looks_offline(broken):
            broken = DownloadInterrupted(person, broken.cause, offline=True)
        job_id, detail = _job_detail(db)
        if job_id is None:
            raise
        rounds = int(detail.get("interrupted", 0)) + 1
        detail["interrupted"] = rounds
        if rounds > COME_BACK_ROUNDS:
            jobs.save_detail(db, job_id, json.dumps(detail))
            from fichero_server.llm.failure import KindedFailure

            raise KindedFailure(f"The download of {person} could not finish; try it again when the connection is back.",
                                "network") from broken
        jobs.save_detail(db, job_id, json.dumps(detail), reason=str(broken))
        jobs.come_back_after(db, job_id, COME_BACK_AFTER_SECONDS)
        raise jobs.JobDeferred(str(broken)) from broken
    say_installed(runtime, name)


def _download_folder(runtime: str, name: str) -> tuple[Path, int | None]:
    """The folder a model's fetch grows and the catalogue's expected bytes for it (None when the catalogue has
    no figure): what the progress watcher measures."""
    if runtime == "yolo":
        from fichero_server.llm import yolo_runtime

        spec = yolo_runtime.YOLO_MODELS.get(name)
        return yolo_runtime._models_path(), (spec[3] if spec else None)
    if runtime == "whisper":
        from fichero_server.llm.whisper_runtime import whisper_store_dir

        folder = whisper_store_dir()
    elif runtime == "spacy":
        folder = MODELS_BASE / "spacy"
    else:
        folder = MODELS_BASE / "embeddings"
    catalogue = _DOWNLOADABLE.get(runtime, {})
    key = next((k for k in catalogue if k.lower() == name.lower()), None)
    return folder, (catalogue[key]["disk_mb"] * 1_000_000 if key else None)


@contextlib.contextmanager
def _watching_growth(folder: Path, expected: int | None, report):
    """While a fetch runs, a thread measures how much `folder` has grown since the fetch began (each file once) and
    says it every PROGRESS_EVERY_SECONDS, against the catalogue's expected size; it stops when the fetch ends,
    however it ends (#6592). The model's own fetch says nothing, so the folder is the only honest meter."""
    stop = threading.Event()
    baseline = bytes_once(folder) if folder.exists() else 0

    def watch() -> None:
        last = 0
        while not stop.wait(PROGRESS_EVERY_SECONDS):
            try:
                have = max(0, bytes_once(folder) - baseline) if folder.exists() else 0
                if have > last:
                    last = have
                    report(have, max(expected, have) if expected else None)
            except Exception as exc:  # noqa: BLE001 -- a meter that fails must never fail the download
                logger.warning("download progress not read: %s", exc)

    watcher = threading.Thread(target=watch, name="download-progress", daemon=True)
    watcher.start()
    try:
        yield
    finally:
        stop.set()
        watcher.join(5)


def _set_up_mlx_runtime(db) -> None:
    """Set up this Mac's local model runtime (MLX) as a `download-model` job, so Start fetches it with its models
    (#5664) and Activity shows it; a model download waiting on it finds it done. Nothing in the app (bundled)."""
    from fichero_server.llm.mlx_runtime import get_mlx_runtime

    runtime = get_mlx_runtime()
    _say_progress(db, f"Setting up {MLX_RUNTIME_NAME}")

    def said(_message: str) -> None:
        job = runtime._job
        if job is not None:
            _say_progress(db, f"Setting up {MLX_RUNTIME_NAME}: {job.current} of {job.total}")

    runtime.provision_now(said)


def _run_mlx_download(name: str, db, should_stop=lambda: False) -> None:
    """An MLX model fetched by this Mac's model store, the job waiting on it and saying its progress."""
    import asyncio
    import time

    from fichero_server.llm.mlx_model_store import get_mlx_model_store

    said = {"at": 0.0, "words": ""}

    def progress(job) -> None:
        now = time.monotonic()
        if job.message and job.message != said["words"] and now - said["at"] >= PROGRESS_EVERY_SECONDS:
            said.update(at=now, words=job.message)
            _say_progress(db, job.message)

    asyncio.run(get_mlx_model_store().download_and_wait(name, progress, should_stop))


def _check_mlx(name: str) -> str:
    """The store's id for an MLX model (its catalogue id, Hub repository or a trained model's id); refused, in
    words, when the store does not know it or this Mac cannot run it: said, never queued."""
    from fichero_server.llm.mlx_model_store import get_mlx_model_store

    store = get_mlx_model_store()
    model_id = store.canonical_id(name)
    if model_id is None:
        raise ValueError(f"no download for mlx:{name}")
    try:
        store.require_supported(store.spec(model_id))
    except RuntimeError as exc:  # LocalModelHardwareError: this Mac cannot run it
        raise ValueError(str(exc)) from exc
    return model_id


def say_installed(runtime: str, model: str) -> None:
    """A model finished downloading: every window hears `model.installed` (with its runtime and model), so a Start
    plan that waited for it reads itself again and drops the download (`source.onboard.auto.installed-model-first`,
    #5583). The plan itself is worked out afresh on each read; this is only the cue. Best-effort: never raises."""
    from fichero_server.api.change_stream import emit_change_all_libraries

    emit_change_all_libraries(type="model.installed", metadata={"runtime": runtime, "model": model})


def enqueue_download(db, runtime: str, name: str, *, started_by: str = "owner") -> str:
    """Queue a `download-model` job on the network lane; one waiting job per model. An MLX model is checked first
    (one the store knows, that this Mac can run), so a refusal is said at once."""
    from fichero_server.execution import jobs

    if runtime == "mlx":
        name = _check_mlx(name)
    elif runtime == MLX_RUNTIME:
        if name != "mlx":
            raise ValueError(f"no download for {runtime}:{name}")
    elif runtime == "kraken":
        from fichero_server.llm.kraken_runtime import recognition_spec

        if recognition_spec(name) is None:
            raise ValueError(f"no download for kraken:{name}: not a Kraken reader this Mac can fetch")
    elif runtime == "yolo":
        from fichero_server.llm.yolo_runtime import YOLO_MODELS

        if name not in YOLO_MODELS:
            raise ValueError(f"no download for yolo:{name}: not a layout model this Mac can fetch")
    elif runtime not in _DOWNLOADABLE or name not in _DOWNLOADABLE[runtime]:
        raise ValueError(f"no download for {runtime}:{name}")
    register_job_kinds()
    return jobs.enqueue(db, DOWNLOAD_KIND, f"{runtime}:{name}", started_by=started_by, watched=True)
