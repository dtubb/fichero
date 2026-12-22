"""
Embedding helper methods for the Database class.

Mixed into Database via DatabaseEmbeddingMixin to keep db.py focused.
All methods access Database instance state (self._embedder, self.conn, etc.)
and are only valid when mixed into a Database subclass.
"""

from __future__ import annotations

import asyncio
import contextlib
import contextvars
import json
from dataclasses import dataclass
import logging
import math
import os
import re
import sys
import threading
import time
from pathlib import Path
from typing import Any, Callable, Literal

from fichero_server.errors import ErrorCategory, handle_error
# Imported from the submodule directly, not via `fichero_server.models`:
# anchors.py depends on nothing in the project, so this cannot reintroduce
# the #2566 circular-import ordering bug.
from fichero_server.models.anchors import SourceAnchor

logger = logging.getLogger(__name__)

# Passages per ONNX forward pass. 64 × 512-char windows keeps the peak in the
# tens of MB while staying batch-efficient; the 2026-08-22 import pushed
# thousands per call and the Air's jetsam killed the engine three times.
_EMBED_SLICE = 64

#: What a change of embedding model is estimated with (`embedding_change_plan`): a passage is about this many characters
#: (`split_text_passages`), and a model reads about this many passages a second on an Apple-silicon Mac (an estimate, said
#: as one). These are the rates measured on the 8 GB M1 at the engine's background priority (bge-m3: 0.6 to 1.6 a second);
#: once a bulk call has embedded on this machine, `embed_rate.json` in the package holds its rate and replaces these.
#: ponytail: e5-large was not measured; it takes bge-m3's figure until it is.
EMBED_PASSAGE_CHARS = 432
EMBED_PASSAGES_PER_SECOND = {"BAAI/bge-m3": 1.0, "intfloat/multilingual-e5-large": 1.0, "": 1.0}
#: A call with fewer passages than this is a query or a single page, not a measure of bulk speed.
EMBED_RATE_MIN_PASSAGES = 8
EMBED_RATE_FILE = "embed_rate.json"

# Default embedding model (FastEmbed - no scikit-learn dependency).
#
# NOTE: The default stays pinned to multilingual-e5-large until Fichero has an
# explicit re-embed workflow. BAAI/bge-m3 is available as an opt-in embedding
# space via FICHERO_EMBED_MODEL=BAAI/bge-m3; switching spaces deliberately
# changes the stamped model id and existing indexed tables will refuse mixed
# semantic search until re-embedded.
DEFAULT_MODEL = "intfloat/multilingual-e5-large"
BGE_M3_MODEL = "BAAI/bge-m3"
EMBED_MODEL_ENV = "FICHERO_EMBED_MODEL"
EMBEDDINGS_TABLE = "embeddings"
KG_ENTITY_EMBEDDINGS_TABLE = "kg_entity_embeddings"
KG_CLAIM_EMBEDDINGS_TABLE = "kg_claim_embeddings"
LEGACY_KG_ENTITY_EMBEDDINGS_TABLE = "kg_entities"
EMBEDDING_MODEL_ID_FIELD = "embedding_model_id"
EmbeddingRole = Literal["query", "passage"]
PINNED_FASTEMBED_MODEL_ALIAS = "fichero-pinned/multilingual-e5-large-mean-v1"
PINNED_EMBEDDING_POOLING = "mean"
PINNED_EMBEDDING_NORMALIZATION = "l2"
PINNED_EMBEDDING_MODEL_ID = (
    f"{DEFAULT_MODEL}|pooling={PINNED_EMBEDDING_POOLING}|"
    f"normalization={PINNED_EMBEDDING_NORMALIZATION}|format=e5-role-prefix-v1"
)
BGE_M3_FASTEMBED_MODEL = BGE_M3_MODEL
BGE_M3_EMBEDDING_MODEL_ID = (
    f"{BGE_M3_MODEL}|pooling=mean|normalization=l2|format=raw-v1"
)


@dataclass(frozen=True)
class EmbeddingSpaceSpec:
    """Pinned embedding space contract for stored/searchable vectors."""

    source_model_name: str
    fastembed_model_name: str
    pooling: str
    normalization: str
    model_id: str


PINNED_EMBEDDING_SPACE = EmbeddingSpaceSpec(
    source_model_name=DEFAULT_MODEL,
    fastembed_model_name=PINNED_FASTEMBED_MODEL_ALIAS,
    pooling=PINNED_EMBEDDING_POOLING,
    normalization=PINNED_EMBEDDING_NORMALIZATION,
    model_id=PINNED_EMBEDDING_MODEL_ID,
)

BGE_M3_EMBEDDING_SPACE = EmbeddingSpaceSpec(
    source_model_name=BGE_M3_MODEL,
    fastembed_model_name=BGE_M3_FASTEMBED_MODEL,
    pooling="mean",
    normalization="l2",
    model_id=BGE_M3_EMBEDDING_MODEL_ID,
)

SUPPORTED_EMBEDDING_SPACES = {
    PINNED_EMBEDDING_SPACE.source_model_name.lower(): PINNED_EMBEDDING_SPACE,
    PINNED_EMBEDDING_SPACE.fastembed_model_name.lower(): PINNED_EMBEDDING_SPACE,
    BGE_M3_EMBEDDING_SPACE.source_model_name.lower(): BGE_M3_EMBEDDING_SPACE,
}


#: What Set Up says about each search model a project may be made with (`search.embedding.choices-come-from-the-engine`,
#: #6144): its short name and one line. The model is recommended first; a space with no entry is not offered.
EMBEDDING_MODEL_BLURBS = {
    BGE_M3_MODEL: ("bge-m3", "Reads every script, including old and rare ones."),
    DEFAULT_MODEL: ("multilingual-e5-large", "Fast, for modern European languages."),
}
RECOMMENDED_EMBEDDING_MODEL = BGE_M3_MODEL


def embedding_model_choices() -> list[dict[str, Any]]:
    """The search models a project may choose, the recommended one first: each supported space with its blurb."""
    models = {space.source_model_name for space in SUPPORTED_EMBEDDING_SPACES.values()}
    ordered = sorted((m for m in models if m in EMBEDDING_MODEL_BLURBS),
                     key=lambda m: (m != RECOMMENDED_EMBEDDING_MODEL, m))
    return [{"model": m, "name": EMBEDDING_MODEL_BLURBS[m][0], "blurb": EMBEDDING_MODEL_BLURBS[m][1],
             "recommended": m == RECOMMENDED_EMBEDDING_MODEL} for m in ordered]


class EmbeddingSpaceMismatchError(RuntimeError):
    """Raised when a query would mix vectors from incompatible embedding spaces."""

    def __init__(
        self,
        *,
        table_name: str,
        active_model_id: str,
        stored_model_ids: set[str],
    ) -> None:
        self.table_name = table_name
        self.active_model_id = active_model_id
        self.stored_model_ids = frozenset(stored_model_ids)
        stored = ", ".join(sorted(self.stored_model_ids))
        super().__init__(
            "Embedding model mismatch for table "
            f"{table_name}: active pinned model-id {active_model_id!r} does not "
            f"match stored vector model-id(s) {stored}. Refusing mixed-space "
            "semantic search; re-embed deliberately before switching models."
        )


class EmbeddingMigrationConfirmationError(RuntimeError):
    """Raised when a destructive embedding-space migration lacks confirmation."""


@dataclass(frozen=True)
class EmbeddableUnit:
    """Generic embedding payload; image regions/annotations can reuse this.

    ``anchor`` is the SHARED ``SourceAnchor`` (2026-08-21). A local dataclass
    of the same name used to live here carrying exactly
    ``document_id``/``page_id``/``char_start``/``char_end`` — a strict subset
    of the shared type — which made two different classes called
    ``SourceAnchor`` in one codebase whose entire point was collapsing seven
    anchor representations into two. Absorbing rather than renaming removes
    the duplicate instead of decorating around it, and it delivers what this
    docstring already promised: an image region genuinely CAN reuse this now,
    because the shared anchor carries ``rect``/``rendition_id`` and the local
    one could not.
    """

    id: str
    text: str
    anchor: SourceAnchor
    kind: str = "passage"

# Process-global embedder cache, keyed by model name.
#
# The embedding model is a ~500 MB ONNX model that takes seconds to load. It is
# a *process-global* resource, but the host ``Database`` is instantiated per
# (package_path, thread_id) by ``db_manager`` — so storing the embedder as
# per-instance state (``self._embedder``) reloaded the model on EVERY worker
# thread / page during a run, flooding logs and dominating per-page time. Cache
# the loaded model here so all Database instances and threads share one copy.
# (FastEmbed's TextEmbedding wraps an ONNX Runtime session, which is safe for
# concurrent inference across threads.) Keyed by model name so switching the
# configured model still loads the new one once.
_EMBEDDER_CACHE: dict[str, Any] = {}
_EMBEDDER_CACHE_LOCK = threading.Lock()
_EMBED_WORKER_LOCK = threading.Lock()
#: Embeds deferred by `defer_embeddings`, and the batch waiting for `flush_deferred_embeddings`, per Database: the
#: deferring thread's (or task's) own, so another thread's save meanwhile is embedded as usual, not swallowed into a
#: batch a rollback drops (#6236 review).
_DEFERRED_EMBEDS: contextvars.ContextVar[dict[int, dict] | None] = contextvars.ContextVar("deferred_embeds", default=None)
_PENDING_EMBED_FLUSH: contextvars.ContextVar[dict[int, dict] | None] = contextvars.ContextVar(
    "pending_embed_flush", default=None)

# Tables for which the legacy-embedding warning has already been emitted this
# process. Keyed by table name; shared across all Database instances and threads
# so the log line fires at most once per table per process (#2480).
_LEGACY_TABLE_WARNED: set[str] = set()


#: Seconds without an embed or a semantic search before the model is released (#5283). bge-m3 is
#: about 1.5 GB; a reload costs seconds, which the ruling (2026-10-01) accepts over holding it.
EMBEDDER_IDLE_SECONDS = float(os.environ.get("FICHERO_EMBEDDER_IDLE_SECONDS", "600"))
# When each model was last let go, and how many embeds hold it now. Guarded by the cache lock.
_EMBEDDER_LAST_USE: dict[str, float] = {}
_EMBEDDER_IN_USE: dict[str, int] = {}
_RELEASER: threading.Thread | None = None
# One thread starts the search model's download when it is missing; the rest find that job (#8458).
_SEARCH_MODEL_START = threading.Lock()


class leased_embedder:  # noqa: N801 -- used as `with leased_embedder(...)`, like a function
    """The model for one embed, loaded if it is not (#5283). While leased it is never released, and
    ending the lease restarts the idle clock. Never keep the object past the `with`: a reference
    held anywhere else keeps 1.5 GB alive after its release.

    A class, not `contextlib.contextmanager`: the engine's import budget counts modules (#3950).
    """

    def __init__(self, model_name: str, cache_dir: str) -> None:
        self.model_name, self.cache_dir = model_name, cache_dir

    def __enter__(self) -> Any:
        with _EMBEDDER_CACHE_LOCK:
            _EMBEDDER_IN_USE[self.model_name] = _EMBEDDER_IN_USE.get(self.model_name, 0) + 1
        try:
            return _get_shared_embedder(self.model_name, self.cache_dir)
        except BaseException:
            self.__exit__()
            raise

    def __exit__(self, *_exc: Any) -> None:
        with _EMBEDDER_CACHE_LOCK:
            _EMBEDDER_IN_USE[self.model_name] -= 1
            _EMBEDDER_LAST_USE[self.model_name] = time.monotonic()
        _start_releaser()


def _tail_row_ids(rows: list[dict]) -> list[str]:
    """Ids of the tail rows the cutter wrote before #6780 for text ending in whitespace: after a page's last passage, one
    row per character of the overlap, each ending where that passage ends. The cutter's passage ends only grow, so of the
    rows of one page and scope that share an end, all but the one starting first are tails."""
    seen: set[tuple] = set()
    tails: list[str] = []
    for row in sorted((r for r in rows if r.get("char_end") is not None), key=lambda r: r["char_start"]):
        key = (row["document_id"], row["embedding_scope"], row["char_end"])
        if key in seen:
            tails.append(row["id"])
        else:
            seen.add(key)
    return tails


def embedder_loaded() -> bool:
    """Whether an embedding model is in memory now: false before the first embed and after an idle release."""
    with _EMBEDDER_CACHE_LOCK:
        return bool(_EMBEDDER_CACHE)


def release_idle_embedders(idle_seconds: float | None = None, reason: str = "idle") -> list[str]:
    """Release every model no embed holds and none has used for `idle_seconds`; the names released."""
    idle = EMBEDDER_IDLE_SECONDS if idle_seconds is None else idle_seconds
    now = time.monotonic()
    with _EMBEDDER_CACHE_LOCK:
        released = [
            name for name in list(_EMBEDDER_CACHE)
            if not _EMBEDDER_IN_USE.get(name) and now - _EMBEDDER_LAST_USE.get(name, 0.0) >= idle
        ]
        for name in released:
            gone = _EMBEDDER_CACHE.pop(name)
            if hasattr(gone, "close"):
                gone.close()  # ends the embedding process; its memory goes with it
            _EMBEDDER_LAST_USE.pop(name, None)
    if released:
        import gc  # here, not at import: the engine's import budget counts modules (#3950)

        gc.collect()  # the ONNX session goes with its last reference; collect now, not someday
        logger.info("model-lane: unload embedder %s (%s)", ", ".join(released), reason)
        from fichero_server.core.perf import model_unloaded

        for name in released:
            model_unloaded(f"embedder {name}")
    # The Transformers NER pipeline (~1 GB with torch) goes the same way, when that module was ever imported: nothing else frees it (## 1003)
    ner = sys.modules.get("fichero_server.workflows.ner.providers")
    if ner is not None:
        released += ner.release_idle_transformers(idle_seconds=idle, reason=reason)
    spacy_ner = sys.modules.get("fichero_server.knowledge.spacy_ner")
    if spacy_ner is not None:
        released += spacy_ner.release_idle_pipelines(idle_seconds=idle, reason=reason)
    return released


def _start_releaser() -> None:
    """One daemon thread while a model is loaded: checks for the idle spell, ends when none is."""
    global _RELEASER
    with _EMBEDDER_CACHE_LOCK:
        if _RELEASER is not None and _RELEASER.is_alive():
            return
        _RELEASER = threading.Thread(target=_release_when_idle, name="embedder-releaser", daemon=True)
        _RELEASER.start()


def _release_when_idle() -> None:
    while True:
        time.sleep(max(0.05, min(EMBEDDER_IDLE_SECONDS / 4, 60.0)))
        release_idle_embedders()
        with _EMBEDDER_CACHE_LOCK:
            spacy_ner = sys.modules.get("fichero_server.knowledge.spacy_ner")
            if not _EMBEDDER_CACHE and not (spacy_ner is not None and spacy_ner.loaded()):
                return


#: A model that failed to load is not tried again for this long: every page of a queue would otherwise start a child
#: and a network fetch with its own timeout (eight identical errors in one real run, P2). model -> (when, the words).
#: A model this build cannot load (`embed_process.is_a_load_defect`) is held far longer, until `forget_load_failures`
#: (a download finished) or `DEFECT_BACKOFF_SECONDS`: no retry mends it, and the Air retried one per page, 31k times
#: (2026-10-30); but a hold with no end needed an engine restart if the words were wrong.
_LOAD_FAILURES: dict[str, tuple[float, str]] = {}
LOAD_FAILURE_BACKOFF_SECONDS = 120.0
DEFECT_BACKOFF_SECONDS = 3600.0
#: Models whose load failure was already said in the log, so a queue of pages says it once, not once a page.
_LOAD_FAILURE_SAID: set[str] = set()


def forget_load_failures() -> None:
    """The model arrived (a download finished): try loading it afresh."""
    _LOAD_FAILURES.clear()
    _LOAD_FAILURE_SAID.clear()


def load_failure_in_force(model_name: str) -> str | None:
    """The words of a load failure still holding `model_name` back, or None when a load may be tried."""
    from fichero_server.db import embed_process

    failed = _LOAD_FAILURES.get(model_name)
    if failed is None:
        return None
    when, words = failed
    hold = DEFECT_BACKOFF_SECONDS if embed_process.is_a_load_defect(words) else LOAD_FAILURE_BACKOFF_SECONDS
    return words if time.monotonic() - when < hold else None


def _get_shared_embedder(model_name: str, cache_dir: str) -> Any:
    """Return the process-global TextEmbedding for ``model_name``, loading once.

    Double-checked locking so concurrent worker threads don't each load the
    model. Callers lease it (`leased_embedder`) rather than keep it, so it can be released.
    """
    embedder = _EMBEDDER_CACHE.get(model_name)
    if embedder is not None and getattr(embedder, "alive", lambda: True)():
        return embedder
    with _EMBEDDER_CACHE_LOCK:
        embedder = _EMBEDDER_CACHE.get(model_name)
        if embedder is not None and not getattr(embedder, "alive", lambda: True)():
            embedder.close()  # its child died: drop it so this embed starts a new one (#5847)
            embedder = None
        if embedder is None:
            from fichero_server.core.background_compute import embed_threads
            from fichero_server.db import embed_process

            held_back = load_failure_in_force(model_name)
            if held_back is not None:
                raise embed_process.EmbedderUnavailable(held_back)  # at once: the words, not another load
            kraken = sys.modules.get("fichero_server.llm.kraken_runtime")  # never loaded beside Kraken (owner rule 2026-11-19)
            if kraken is not None:
                kraken.release_for_the_embedder()
            # Cap ONNX intra-op parallelism so a bulk embed can't peg every core
            # and freeze the app ([[user-machine-always-useful]]). fastembed
            # otherwise defaults to all cores per call.
            threads = embed_threads()
            from fichero_server.core.perf import model_load

            with model_load(f"embedder {model_name}"):
                if embed_process.in_process():
                    embedder = embed_process.load_text_embedding(model_name, cache_dir, threads)
                else:  # the ONNX session lives in a child: its init holds the child's GIL, not the engine's (#5847)
                    try:
                        embedder = embed_process.RemoteEmbedder(model_name, cache_dir, threads)
                    except embed_process.EmbedderUnavailable as exc:
                        _LOAD_FAILURES[model_name] = (time.monotonic(), str(exc))
                        if not embed_process.is_a_load_defect(str(exc)):  # this moment's: at most once a back-off
                            logger.warning("search model %s: %s", model_name, exc)
                        elif model_name not in _LOAD_FAILURE_SAID:  # a defect: once per model, not a line per page
                            _LOAD_FAILURE_SAID.add(model_name)
                            logger.error("search model %s: %s", model_name, exc)
                        raise
            _EMBEDDER_CACHE[model_name] = embedder
            logger.info(
                "model-lane: load embedder %s (threads=%d)",
                model_name,
                threads,
            )
        return embedder


def _register_e5_fastembed_model() -> None:
    """Register the pinned E5 FastEmbed alias once so pooling stays explicit."""
    from fastembed import TextEmbedding
    from fastembed.common.model_description import PoolingType

    if not hasattr(TextEmbedding, "_list_supported_models"):
        return

    supported = TextEmbedding._list_supported_models()
    if any(
        model.model.lower() == PINNED_EMBEDDING_SPACE.fastembed_model_name.lower()
        for model in supported
    ):
        return

    source = next(
        model
        for model in supported
        if model.model.lower() == PINNED_EMBEDDING_SPACE.source_model_name.lower()
    )
    TextEmbedding.add_custom_model(
        model=PINNED_EMBEDDING_SPACE.fastembed_model_name,
        pooling=PoolingType.MEAN,
        normalization=True,
        sources=source.sources,
        dim=source.dim,
        model_file=source.model_file,
        description=source.description,
        license=source.license,
        size_in_gb=source.size_in_GB,
        additional_files=source.additional_files,
    )


def _register_pinned_fastembed_model() -> None:
    """Backward-compatible name for the default pinned E5 registration."""
    _register_e5_fastembed_model()


def _register_bge_m3_fastembed_model() -> None:
    """Register bge-m3 with FastEmbed until upstream ships it in the catalog."""
    from fastembed import TextEmbedding
    from fastembed.common.model_description import ModelSource, PoolingType

    if not hasattr(TextEmbedding, "_list_supported_models"):
        return

    supported = TextEmbedding._list_supported_models()
    if any(model.model.lower() == BGE_M3_MODEL.lower() for model in supported):
        return

    # Metadata mirrors qdrant/fastembed PR #602. Tests assert registration only;
    # first real use may download the ONNX files through FastEmbed's normal path.
    TextEmbedding.add_custom_model(
        model=BGE_M3_FASTEMBED_MODEL,
        pooling=PoolingType.MEAN,
        normalization=True,
        sources=ModelSource(hf=BGE_M3_MODEL),
        dim=1024,
        model_file="onnx/model.onnx",
        description=(
            "Text embeddings, Unimodal (text), Multilingual (100+ languages), "
            "8192 input tokens truncation, versatility in Multi-Functionality, "
            "Multi-Linguality, and Multi-Granularity."
        ),
        license="mit",
        size_in_gb=2.27,
        additional_files=["onnx/model.onnx_data", "onnx/sentencepiece.bpe.model"],
    )


def _register_fastembed_model_for_space(space: EmbeddingSpaceSpec) -> None:
    if space == BGE_M3_EMBEDDING_SPACE:
        _register_bge_m3_fastembed_model()
        return
    _register_e5_fastembed_model()


def _configured_embedding_space() -> EmbeddingSpaceSpec:
    configured = os.getenv(EMBED_MODEL_ENV, "").strip()
    if not configured:
        # DEFAULT = bge-m3 (Daniel's ruling 2026-08-19, #4604 Q3): one
        # embedding space that covers every script the archive throws at it
        # (Sanskrit, Ge'ez, early-modern Spanish) and discriminates better on
        # short OCR fragments than e5 did (the compressed 0.91-0.93 band the
        # 'gold' probe measured). Existing e5-stamped libraries refuse mixed
        # semantic search until migrated: the `search.reindex` ACTION (not
        # the plain POST /api/search/reindex route, which takes no such
        # parameter — #4962) with migrate_embedding_space=true and
        # confirm_embedding_migration=true rebuilds them; set
        # FICHERO_EMBED_MODEL=intfloat/multilingual-e5-large to stay on e5.
        return BGE_M3_EMBEDDING_SPACE

    space = SUPPORTED_EMBEDDING_SPACES.get(configured.lower())
    if space is None:
        supported = ", ".join(
            sorted({space.source_model_name for space in SUPPORTED_EMBEDDING_SPACES.values()})
        )
        raise ValueError(
            f"Unsupported {EMBED_MODEL_ENV}={configured!r}; supported embedding "
            f"models: {supported}"
        )
    return space


def chosen_embedding_space(package: Any) -> EmbeddingSpaceSpec | None:
    """The space a project chose at creation (`search.embedding.chosen-at-project-creation`, #6122), or None."""
    from fichero_server.db.embedding_choice import read_choice

    model = read_choice(package) if package else None
    return SUPPORTED_EMBEDDING_SPACES.get(model.lower()) if model else None


def library_embedding_space(package: Any = None) -> EmbeddingSpaceSpec:
    """The project's own space, else the engine's default (`FICHERO_EMBED_MODEL`, else bge-m3)."""
    return chosen_embedding_space(package) or _configured_embedding_space()


def search_embedder(package: Any = None) -> str:
    """The model this engine embeds a project's pages with for search: what a recipe's search step must name to run
    (#5574). `package`: the project's folder, whose own choice wins."""
    return library_embedding_space(package).source_model_name


def format_for_model(model_name: str, text: str, role: EmbeddingRole) -> str:
    """Apply model-specific input formatting.

    E5-family models require query/passage prefixes. bge-m3 and most other
    local FastEmbed models do not.
    """
    if role not in {"query", "passage"}:
        raise ValueError(f"Unknown embedding role: {role!r}")

    normalized = model_name.lower()
    if normalized == PINNED_EMBEDDING_SPACE.fastembed_model_name.lower():
        normalized = PINNED_EMBEDDING_SPACE.source_model_name.lower()
    if normalized.startswith("intfloat/multilingual-e5-"):
        return f"{role}: {text}"
    return text


def _sentence_or_paragraph_boundary(text: str, start: int, end: int) -> int | None:
    """Choose a natural boundary inside ``text[start:end]`` when one exists."""
    window = text[start:end]
    min_offset = max(1, int(len(window) * 0.55))
    boundary = None

    for match in re.finditer(r"\n\s*\n", window):
        if match.end() >= min_offset:
            boundary = start + match.start()

    for match in re.finditer(r"[.!?。！？।]+(?:[\"')\]]+)?(?=\s|$)", window):
        if match.end() >= min_offset:
            boundary = start + match.end()

    return boundary


def split_text_passages(
    text: str,
    *,
    document_id: str,
    page_id: str | None = None,
    max_chars: int = 512,
    overlap_chars: int = 80,
) -> list[EmbeddableUnit]:
    """Split text into anchored passage-sized embeddable units.

    The splitter uses character windows with sentence/paragraph boundary
    preference so offsets stay exact for any UTF-8 script and no tokenizer is
    required. Overlap is stored as real source offsets for downstream roll-up.
    """
    if max_chars < 64:
        raise ValueError("max_chars must be at least 64")
    overlap_chars = max(0, min(overlap_chars, max_chars // 2))

    source = text or ""
    # Trailing whitespace is never part of a passage; counting it in the length kept the loop going one
    # character at a time inside the overlap once the last passage was cut (#6780).
    length = len(source.rstrip())
    passages: list[EmbeddableUnit] = []
    start = 0

    while start < length:
        while start < length and source[start].isspace():
            start += 1
        if start >= length:
            break

        hard_end = min(length, start + max_chars)
        end = hard_end
        if hard_end < length:
            natural_end = _sentence_or_paragraph_boundary(source, start, hard_end)
            if natural_end and natural_end > start:
                end = natural_end

        while end > start and source[end - 1].isspace():
            end -= 1
        if end <= start:
            break

        passage_id = f"{document_id}:passage:{len(passages)}:{start}-{end}"
        passages.append(
            EmbeddableUnit(
                id=passage_id,
                text=source[start:end],
                anchor=SourceAnchor(
                    document_id=document_id,
                    page_id=page_id,
                    char_start=start,
                    char_end=end,
                ),
            )
        )

        if end >= length:
            break
        next_start = max(start + 1, end - overlap_chars)
        start = next_start

    return passages


def _l2_normalize(vec: list[float]) -> list[float]:
    """L2-normalise a vector to unit length.

    Why: LanceDB returns L2 distance from `table.search(query_vector)`. On
    *un-normalised* vectors L2 distance can be hundreds, so the score
    formula `1/(1+d)` collapses every result into the 0.002–0.005 band —
    indistinguishable noise. On *unit-length* vectors L2 distance lives
    in [0, 2] and relates to cosine similarity exactly:

        L2² = 2 - 2·cos_sim   ⇒   cos_sim = 1 - L2²/2

    So normalising once at index time and once at query time gives us
    real, interpretable [0, 1] cosine scores from the same `_distance`
    column without changing the LanceDB API.
    """
    norm = math.sqrt(sum(x * x for x in vec))
    if norm == 0.0:
        return vec
    return [x / norm for x in vec]


def _vector_to_list(vec: Any) -> list[float]:
    """Convert FastEmbed/NumPy vectors or test doubles to a float list."""
    if hasattr(vec, "tolist"):
        vec = vec.tolist()
    return [float(x) for x in vec]


def _quantize_int8(vec: list[float]) -> tuple[list[int], float]:
    """Symmetric int8 quantisation with per-vector scale."""
    if not vec:
        return [], 1.0
    max_abs = max(abs(x) for x in vec)
    if max_abs == 0.0:
        return [0 for _ in vec], 1.0
    scale = max_abs / 127.0
    quantized = [max(-127, min(127, int(round(x / scale)))) for x in vec]
    return quantized, scale


def _dequantize_int8(qvec: list[int], scale: float) -> list[float]:
    """Dequantise int8 values back to float vector."""
    if not qvec:
        return []
    if scale <= 0:
        scale = 1.0
    return [float(x) * scale for x in qvec]


def _join_text_parts(parts: list[str | None]) -> str:
    """Join non-empty text fragments into one embedding payload."""
    values = [part.strip() for part in parts if part and part.strip()]
    return " ".join(values)


class _DocumentLocks:
    """One lock per document being embedded, made when first wanted and dropped when no one holds or waits for it, taken in id
    order so two batches that share pages cannot wait on each other (`runtime.embed.once-per-text-version`, #5954)."""

    def __init__(self) -> None:
        self._guard = threading.Lock()
        self._locks: dict[str, list[Any]] = {}  # id -> [lock, holders and waiters]

    @contextlib.contextmanager
    def hold(self, doc_ids: list[str]):
        ids = sorted(set(doc_ids))
        with self._guard:
            entries = []
            for doc_id in ids:
                entry = self._locks.setdefault(doc_id, [threading.Lock(), 0])
                entry[1] += 1
                entries.append((doc_id, entry))
        taken: list[Any] = []
        try:
            for _doc_id, entry in entries:
                entry[0].acquire()
                taken.append(entry[0])
            yield
        finally:
            for lock in reversed(taken):
                lock.release()
            with self._guard:
                for doc_id, entry in entries:
                    entry[1] -= 1
                    if entry[1] == 0:
                        self._locks.pop(doc_id, None)


_DOCUMENT_EMBED_LOCKS = _DocumentLocks()


class DatabaseEmbeddingMixin:
    """Embedding helper methods mixed into Database.

    Provides model loading, text embedding, reindexing, and stats.
    Requires that the host class has: self._embedder, self._lance_path,
    self.all(), self.embed(), self.save_embedding(), self._lance_tables(),
    self.lance.
    """

    def reindex_all(
        self,
        on_progress: Callable[[int, int], None] | None = None,
        *,
        mode: Literal["passage", "page"] = "passage",
        batch_size: int = 32,
    ) -> int:
        """Reindex all documents with page_content.

        Args:
            on_progress: Optional callback(indexed: int, total: int)

        Returns:
            Number of documents indexed
        """
        from fichero_server.models import Document

        docs = self.all(Document)
        total = len(docs)
        indexed = 0
        batch_size = max(1, batch_size)

        for start in range(0, total, batch_size):
            batch = docs[start : start + batch_size]
            embedded_ids = self._embed_document_batch(batch, mode=mode)
            for doc in batch:
                if doc.id in embedded_ids:
                    indexed += 1

                if on_progress:
                    on_progress(indexed, total)

        logger.info("Reindexed %s/%s documents", indexed, total)
        return indexed

    def embed_many(
        self,
        docs: list[Any],
        *,
        mode: Literal["passage", "page"] = "passage",
    ) -> int:
        """Embed a batch of documents with one forward pass and one append.

        Additive bulk path for the 100k-image problem (#2542): pair it with
        ``Database.save_many`` so a batch of imported docs persists in one
        DuckDB transaction and embeds/appends to LanceDB once, instead of N
        per-doc ``embed`` calls (each its own forward pass + micro-append).

        Reuses the already-tested ``_embed_document_batch`` machinery (single
        ``_embed_texts`` forward pass + one ``save_vectors`` append), so the
        per-page single-doc ``embed`` contract is untouched. A batch-level
        failure falls back to per-doc embedding inside ``_embed_document_batch``
        (logged, never silently dropped). Returns the number of docs embedded.
        """
        docs = [doc for doc in docs if doc is not None]
        if not docs:
            return 0
        return len(self._embed_document_batch(docs, mode=mode))

    def _embed_document_batch(
        self,
        docs: list[Any],
        *,
        mode: Literal["passage", "page"] = "passage",
    ) -> set[str]:
        """Embed a batch of documents with one forward pass per batch."""
        docs_with_text = [
            (doc, text)
            for doc in docs
            if (text := self._embedding_text_for_document(doc))
        ]
        if not docs_with_text:
            return set()

        try:
            if mode == "page":
                texts = [text for _doc, text in docs_with_text]
                vectors = self._embed_texts(texts, role="passage")
                embedded_ids: set[str] = set()
                for (doc, text), vector in zip(docs_with_text, vectors, strict=True):
                    self.save_embedding(doc, vector, text[:500])
                    embedded_ids.add(doc.id)
                return embedded_ids

            units_by_doc_id: dict[str, list[EmbeddableUnit]] = {}
            units: list[EmbeddableUnit] = []
            docs_by_id = {}
            for doc, text in docs_with_text:
                doc_units = self.passage_units_for_document(doc, text=text)
                if not doc_units:
                    continue
                docs_by_id[doc.id] = doc
                units_by_doc_id[doc.id] = doc_units
                units.extend(doc_units)

            if not units:
                return set()

            vectors = self._embed_texts([unit.text for unit in units], role="passage")
            records = []
            for unit, vector in zip(units, vectors, strict=True):
                doc = docs_by_id[unit.anchor.document_id]
                stored_vector = vector
                quantized_vector: list[int] | None = None
                quantized_scale: float | None = None
                if self._use_int8_embeddings():
                    quantized_vector, quantized_scale = _quantize_int8(vector)
                    stored_vector = _dequantize_int8(quantized_vector, quantized_scale)

                records.append(
                    {
                        "id": unit.id,
                        "document_id": unit.anchor.document_id,
                        "text": unit.text,
                        "vector": stored_vector,
                        "embedding_scope": unit.kind,
                        "passage_id": unit.id,
                        "page_id": unit.anchor.page_id,
                        "char_start": unit.anchor.char_start,
                        "char_end": unit.anchor.char_end,
                        "name": getattr(doc, "name", None),
                        "doc_type": getattr(doc, "doc_type", None).value
                        if hasattr(doc, "doc_type") and doc.doc_type
                        else None,
                        "file_type": getattr(doc, "file_type", None).value
                        if hasattr(doc, "file_type") and doc.file_type
                        else None,
                        "vector_int8": quantized_vector,
                        "vector_scale": quantized_scale,
                        **self._vector_model_metadata(),
                    }
                )

            self._delete_embedding_rows_for_documents(list(units_by_doc_id))
            self.save_vectors(EMBEDDINGS_TABLE, records)
            return set(units_by_doc_id)
        except (RuntimeError, ValueError, OSError, MemoryError) as exc:
            from fichero_server.db.embed_process import EmbedderUnavailable
            from fichero_server.execution.throttle import MemoryShortError

            if isinstance(exc, (EmbedderUnavailable, MemoryShortError)):  # page by page meets the same: the caller waits (#6218, #6808)
                raise
            logger.warning("Failed to batch-embed %d document(s): %s", len(docs), exc)
            embedded_ids: set[str] = set()
            for doc, _text in docs_with_text:
                if self.embed(doc, mode=mode):
                    embedded_ids.add(doc.id)
            return embedded_ids

    def _current_ids(self, docs: list[Any]) -> set[str]:
        """The ids among ``docs`` whose stored vectors are the ones their text and the current model would give: the same
        passages (each unit's id and text), stamped with this model, and no others. One query for all of them."""
        wanted: dict[str, list[Any]] = {}
        for doc in docs:
            text = self._embedding_text_for_document(doc)
            units = self.passage_units_for_document(doc, text=text) if text else []
            if units:
                wanted[doc.id] = units
        if not wanted:
            return set()
        try:
            if EMBEDDINGS_TABLE not in self._lance_tables():
                return set()
            quoted = ", ".join("'" + str(doc_id).replace("'", "''") + "'" for doc_id in wanted)
            rows = (self.lance.open_table(EMBEDDINGS_TABLE).search().where(f"document_id IN ({quoted})")
                    .limit(sum(len(u) + 128 for u in wanted.values())).to_list())
        except Exception:  # noqa: BLE001 -- cannot tell: not current, so it is embedded (never skipped on a guess)
            return set()
        by_doc: dict[str, dict[Any, tuple]] = {}
        for row in rows:
            by_doc.setdefault(row.get("document_id"), {})[row.get("id")] = (row.get("text"), row.get(EMBEDDING_MODEL_ID_FIELD))
        tail_ids = set(_tail_row_ids(rows))  # rows from the cutter before #6780 are not a reason to embed the page again
        for doc_rows in by_doc.values():
            for tail_id in tail_ids & doc_rows.keys():
                del doc_rows[tail_id]
        model = self._get_embedding_model_id()
        return {doc_id for doc_id, units in wanted.items()
                if len(by_doc.get(doc_id, {})) == len(units)
                and all(by_doc[doc_id].get(unit.id) == (unit.text, model) for unit in units)}

    def embedding_is_current(self, doc: Any) -> bool:
        """Whether the vectors stored for ``doc`` are the ones its text and the current model would give. Read from the
        vectors themselves, so there is no second record to go stale, and a page embedded before this existed is judged on
        what is stored (`runtime.embed.once-per-text-version`, #5954). False for a page with no embeddable text, no vectors,
        another passage, or another model."""
        return doc.id in self._current_ids([doc])

    def embed_unless_current(self, doc: Any):
        """``embed``, except that a page whose stored vectors are already the current ones is left alone: a page read, then
        searched, is embedded once per text version, not once per door that asks (#5954). The page is held while it is
        checked and embedded, so two doors asking at once (a correction and a recipe's batch) embed it once. Returns the
        outcome; for a page left alone it is ``embedded=True, reason="unchanged"``."""
        from fichero_server.db import EmbedOutcome

        with _DOCUMENT_EMBED_LOCKS.hold([doc.id]):
            if self.embedding_is_current(doc):
                self.last_embed_outcome = EmbedOutcome(embedded=True, document_id=doc.id, reason="unchanged")
                return self.last_embed_outcome
            return self.embed(doc)

    def embed_many_unless_current(self, docs: list[Any]) -> tuple[int, int, int]:
        """(pages left alone as current, pages embedded, pages that have text to embed) for a batch: the stale ones go
        through ``embed_many``, one forward pass per batch, not one per page (#5954). A page with no embeddable text is
        not counted, so the caller can tell a page that failed from one with nothing to embed. The pages are held while
        checked and embedded (one currency query for the batch)."""
        docs = [doc for doc in docs if doc is not None]
        wanted = [doc for doc in docs if self._embedding_text_for_document(doc)]
        with _DOCUMENT_EMBED_LOCKS.hold([doc.id for doc in wanted]):
            current = self._current_ids(wanted)
            stale = [doc for doc in wanted if doc.id not in current]
            return len(wanted) - len(stale), self.embed_many(stale) if stale else 0, len(wanted)

    def _tail_passage_ids(self) -> tuple[list[str], list[str]]:
        """(pages, row ids) of the tail rows the cutter wrote before #6780 for text ending in whitespace: after a page's
        last passage, one row per character of the overlap, each ending where that passage ends. The cutter's passage ends
        only grow, so of the rows of one page and scope that share an end, all but the one starting first are tails."""
        if EMBEDDINGS_TABLE not in self._lance_tables():
            return [], []
        columns = ["id", "document_id", "embedding_scope", "char_start", "char_end"]
        table = self.lance.open_table(EMBEDDINGS_TABLE)
        rows = table.search().select(columns).limit(max(1, table.count_rows())).to_list()
        tails = _tail_row_ids(rows)
        by_id = {r["id"]: r["document_id"] for r in rows}
        pages = {by_id[i] for i in tails}
        return sorted(pages), tails

    def tail_passage_scan(self) -> dict[str, Any]:
        """The pages that carry tail rows from the cutter before #6780 and how many such rows there are. Reads only."""
        pages, tails = self._tail_passage_ids()
        return {"pages": pages, "tail_rows": len(tails)}

    def remove_tail_passages(self, *, confirm: bool = False) -> dict[str, Any]:
        """Delete the rows `tail_passage_scan` counts. The rows left are the ones the cutter makes now (the same ids, text
        and offsets: the tails came after the last real passage), so no page is embedded again."""
        if not confirm:
            raise EmbeddingMigrationConfirmationError(
                "Removing tail passage rows deletes vector rows; run tail_passage_scan first, then pass confirm=True."
            )
        with self._lance_lock:
            pages, tails = self._tail_passage_ids()
            table = self.lance.open_table(EMBEDDINGS_TABLE) if tails else None
            for start in range(0, len(tails), 500):
                quoted = ", ".join("'" + i.replace("'", "''") + "'" for i in tails[start : start + 500])
                table.delete(f"id IN ({quoted})")
        if tails:
            self._invalidate_embedded_doc_ids_cache()
            logger.warning("remove_tail_passages: deleted %d tail rows from %d pages (#6780)", len(tails), len(pages))
        return {"pages": pages, "tail_rows": len(tails), "rows_removed": len(tails)}

    def embedding_stats(self) -> dict:
        """Get statistics about embeddings.

        Returns:
            Dict with indexed_count, table_exists
        """
        doc_stats = self._vector_table_stats(EMBEDDINGS_TABLE)
        self.ensure_canonical_entity_embedding_table()
        entity_stats = self._vector_table_stats(KG_ENTITY_EMBEDDINGS_TABLE)
        claim_stats = self._vector_table_stats(KG_CLAIM_EMBEDDINGS_TABLE)
        # COVERAGE, not just a count (2026-08-18): 799 indexed rows against
        # 5,319 documents went unnoticed for weeks because nothing reported
        # "of how many". distinct document_id is the honest numerator —
        # passage embedding writes several rows per document.
        embedded_docs = 0
        if doc_stats["table_exists"]:
            try:
                table = self.lance.open_table(EMBEDDINGS_TABLE)
                # search().select() rather than to_arrow(columns=...): the
                # pinned lancedb version has no columns kwarg, and the
                # best-effort except turned that TypeError into a silent 0 —
                # the exact invisible-zero this counter exists to prevent.
                rows = (
                    table.search()
                    .select(["document_id"])
                    .limit(10_000_000)
                    .to_arrow()
                )
                embedded_docs = len(set(rows["document_id"].to_pylist()))
            except Exception:  # pragma: no cover - stats stay best-effort
                embedded_docs = 0
        from fichero_server.models import Document, KnowledgeClaim, KnowledgeEntity

        try:
            document_count = self.count(Document)
        except Exception:  # pragma: no cover
            document_count = 0
        # Denominators for the KG legs too (2026-08-19): indexed_count alone
        # cannot distinguish "no claims exist" from "no claims embedded" —
        # the exact ambiguity that hid the 85%-unembedded documents.
        try:
            entity_count = self.count(KnowledgeEntity)
        except Exception:  # pragma: no cover
            entity_count = 0
        try:
            claim_count = self.count(KnowledgeClaim)
        except Exception:  # pragma: no cover
            claim_count = 0
        return {
            "indexed_count": doc_stats["indexed_count"],
            "table_exists": doc_stats["table_exists"],
            "embedded_document_count": embedded_docs,
            "document_count": document_count,
            "entity_indexed_count": entity_stats["indexed_count"],
            "entity_table_exists": entity_stats["table_exists"],
            "claim_indexed_count": claim_stats["indexed_count"],
            "claim_table_exists": claim_stats["table_exists"],
            "entity_count": entity_count,
            "claim_count": claim_count,
        }

    def ensure_canonical_entity_embedding_table(self) -> str | None:
        """Migrate the legacy entity vector table onto the canonical name."""
        tables = set(self._lance_tables())
        if KG_ENTITY_EMBEDDINGS_TABLE in tables:
            return KG_ENTITY_EMBEDDINGS_TABLE
        if LEGACY_KG_ENTITY_EMBEDDINGS_TABLE not in tables:
            return None

        legacy_rows = (
            self.lance.open_table(LEGACY_KG_ENTITY_EMBEDDINGS_TABLE)
            .search()
            .limit(1_000_000)
            .to_list()
        )
        if legacy_rows:
            self.save_vectors(KG_ENTITY_EMBEDDINGS_TABLE, legacy_rows, replace=True)
        return KG_ENTITY_EMBEDDINGS_TABLE

    def _vector_table_stats(self, table_name: str) -> dict[str, int | bool]:
        """Count rows in one LanceDB vector table if present."""
        try:
            if table_name not in self._lance_tables():
                return {"indexed_count": 0, "table_exists": False}

            table = self.lance.open_table(table_name)
            return {"indexed_count": table.count_rows(), "table_exists": True}
        except Exception:
            return {"indexed_count": 0, "table_exists": False}

    def embedding_table_model_ids(
        self,
        *,
        table_names: tuple[str, ...] = (
            EMBEDDINGS_TABLE,
            KG_ENTITY_EMBEDDINGS_TABLE,
            KG_CLAIM_EMBEDDINGS_TABLE,
        ),
        sample_limit: int = 10_000,
    ) -> dict[str, list[str]]:
        """Return known model ids present in embedding tables.

        Legacy rows without ``embedding_model_id`` are reported as
        ``"<legacy-unstamped>"`` so migration previews can distinguish them
        from empty tables.
        """
        ids_by_table: dict[str, list[str]] = {}
        for table_name in table_names:
            if table_name not in self._lance_tables():
                ids_by_table[table_name] = []
                continue

            table = self.lance.open_table(table_name)
            rows = table.search().limit(sample_limit).to_list()
            ids = {
                str(row.get(EMBEDDING_MODEL_ID_FIELD) or "<legacy-unstamped>")
                for row in rows
            }
            ids_by_table[table_name] = sorted(ids)
        return ids_by_table

    def migrate_embedding_space(
        self,
        *,
        confirm: bool = False,
        include_documents: bool = True,
        include_entities: bool = True,
        include_claims: bool = True,
        mode: Literal["passage", "page"] = "passage",
        to_model: str | None = None,
        on_progress: Callable[[int, int], None] | None = None,
    ) -> dict[str, Any]:
        """Explicitly rebuild embedding tables for the active embedding space.

        With `to_model` naming ANOTHER space, this is the project's model change (`search.embedding.change-is-a-re-embed-run`,
        #6122): the new vectors are built in a shadow folder while search keeps reading the old ones, then swapped in whole,
        and only then is the project's choice written. The same model (or none) is the destructive in-place rebuild below.

        This is intentionally destructive and opt-in: selected LanceDB vector
        tables are dropped before being rebuilt from DuckDB source records. It
        is the safe path for switching from pinned E5 to bge-m3 because stale
        rows for deleted documents/entities cannot survive the migration.
        """
        if not confirm:
            raise EmbeddingMigrationConfirmationError(
                "Embedding-space migration drops and rebuilds vector tables; "
                "pass confirm=True to run it deliberately."
            )

        from fichero_server.models.knowledge import KnowledgeClaim, KnowledgeEntity

        if to_model is not None:
            target = SUPPORTED_EMBEDDING_SPACES.get(to_model.lower())
            if target is None:
                raise ValueError(f"{to_model!r} is not an embedding model Fichero supports")
            if target != self._get_embedding_space():
                return self._migrate_to_other_space(target, mode=mode, on_progress=on_progress)

        before = self.embedding_table_model_ids()
        table_names: list[str] = []
        if include_documents:
            table_names.append(EMBEDDINGS_TABLE)
        if include_entities:
            table_names.append(KG_ENTITY_EMBEDDINGS_TABLE)
        if include_claims:
            table_names.append(KG_CLAIM_EMBEDDINGS_TABLE)

        with self._lock:
            for table_name in table_names:
                if table_name in self._lance_tables():
                    self.lance.drop_table(table_name)

        documents_indexed = self.reindex_all(mode=mode) if include_documents else 0
        entities = self.all(KnowledgeEntity) if include_entities else []
        claims = self.all(KnowledgeClaim) if include_claims else []
        entities_indexed = self.embed_entities(entities) if entities else 0
        claims_indexed = self.embed_claims(claims) if claims else 0

        # FINAL SWEEP (2026-08-19, found live on the first bge-m3 migration):
        # a concurrent embed writer — the cached worker connection flushing a
        # queued batch — can append OLD-space rows between the drop and the
        # rebuild, leaving a mixed table that the compatibility guard then
        # refuses forever. The migration owns the space switch, so it finishes
        # the job: rows stamped with any other model id are debris of the old
        # space and are deleted, loudly.
        active_id = self._get_embedding_model_id()
        swept = 0
        for table_name in table_names:
            if table_name not in self._lance_tables():
                continue
            try:
                table = self.lance.open_table(table_name)
                safe_id = active_id.replace("'", "''")
                stale = table.count_rows(f"{EMBEDDING_MODEL_ID_FIELD} != '{safe_id}'")
                if stale:
                    table.delete(f"{EMBEDDING_MODEL_ID_FIELD} != '{safe_id}'")
                    swept += stale
                    logger.warning(
                        "migrate_embedding_space: swept %d stale-space rows "
                        "from %s (a concurrent writer raced the rebuild)",
                        stale, table_name,
                    )
            except Exception as exc:  # noqa: BLE001 — sweep must not undo the migration
                logger.error(
                    "migrate_embedding_space: stale-row sweep failed for %s: %s",
                    table_name, exc,
                )

        after = self.embedding_table_model_ids()

        return {
            "embedding_model_id": self._get_embedding_model_id(),
            "documents_indexed": documents_indexed,
            "entities_indexed": entities_indexed,
            "claims_indexed": claims_indexed,
            "stale_rows_swept": swept,
            "before": before,
            "after": after,
        }

    def _embed_pages_unless_current(self, on_progress: Callable[[int, int], None] | None, batch_size: int = 32) -> int:
        """Every page that has no current vector in this object's space, in batches; a page whose vector already carries this
        space's model id and text is left (a run stopped part-way, or the pages arrived during one). The number embedded."""
        from fichero_server.models import Document

        docs = self.all(Document)
        total, embedded = len(docs), 0
        for start in range(0, total, batch_size):
            _current, done, _wanted = self.embed_many_unless_current(docs[start : start + batch_size])
            embedded += done
            if on_progress:
                on_progress(min(start + batch_size, total), total)
        return embedded

    def _kept_embed_rate(self, model_name: str) -> float | None:
        """The passages a second this machine measured for `model_name` at its last bulk run, or None."""
        try:
            rate = json.loads((Path(str(self.path)).parent / EMBED_RATE_FILE).read_text(encoding="utf-8")).get(model_name)
        except (OSError, ValueError, AttributeError):
            return None
        return float(rate) if isinstance(rate, (int, float)) and rate > 0 else None

    def _record_embed_rate(self, model_name: str, passages: int, seconds: float) -> None:
        """Keep the rate of a bulk call (`EMBED_RATE_MIN_PASSAGES` or more passages) for the next estimate."""
        if passages < EMBED_RATE_MIN_PASSAGES or seconds <= 0:
            return
        from fichero_server.core.atomic_json import write_json_atomic

        path = Path(str(self.path)).parent / EMBED_RATE_FILE
        try:
            kept = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            kept = {}
        kept = kept if isinstance(kept, dict) else {}
        kept[model_name] = round(passages / seconds, 3)
        try:
            write_json_atomic(path, kept)
        except OSError:  # a read-only package or a full disk must not fail an embedding that already succeeded
            logger.debug("could not keep the embedding rate in %s", path, exc_info=True)

    def embedding_change_plan(self, to_model: str) -> dict[str, Any]:
        """What changing the project's embedding model would do, said before anything runs (#6122): the pages, entities and
        claims to embed again, a time estimate, and the cost (none: the model runs on this Mac)."""
        from fichero_server.models import Document
        from fichero_server.models.knowledge import KnowledgeClaim, KnowledgeEntity

        target = SUPPORTED_EMBEDDING_SPACES.get(to_model.lower())
        if target is None:
            raise ValueError(f"{to_model!r} is not an embedding model Fichero supports")
        texts = [self._embedding_text_for_document(doc) or "" for doc in self.all(Document)]
        pages = sum(1 for text in texts if text)
        passages = sum(max(1, len(text) // EMBED_PASSAGE_CHARS) for text in texts if text)
        entities, claims = len(self.all(KnowledgeEntity)), len(self.all(KnowledgeClaim))
        rate = self._kept_embed_rate(target.source_model_name) or EMBED_PASSAGES_PER_SECOND.get(
            target.source_model_name, EMBED_PASSAGES_PER_SECOND[""]
        )
        return {
            "from_model": self._get_embedding_space().source_model_name, "to_model": target.source_model_name,
            "same": target == self._get_embedding_space(),
            "pages": pages, "passages": passages, "entities": entities, "claims": claims,
            "seconds_estimate": int((passages + entities + claims) / rate) + 1,
            "cost_usd": 0.0, "runs_on": "this-mac", "keeps_old_vectors_until_done": True,
        }

    def _migrate_to_other_space(
        self, target: EmbeddingSpaceSpec, *, mode: Literal["passage", "page"],
        on_progress: Callable[[int, int], None] | None,
    ) -> dict[str, Any]:
        """Build every vector in `target`'s space beside the live ones, then swap them in whole (`db.vector_swap`: it rolls
        back on a failure and `recover` finishes or undoes it after a crash). Search reads the old vectors until the swap. A
        run stopped part-way leaves its shadow to be carried on, and a page, entity or claim whose new vector is already
        written is not embedded again. Pages added while it ran are caught up after the swap.

        Other open connections on this library: a connection holds only the folder's path and opens each table when it is
        used, so after the swap it reads the new folder; `Database.lance` also reconnects when `embedding.json` changes."""
        import copy
        import shutil

        from fichero_server.db import vector_swap
        from fichero_server.models.knowledge import KnowledgeClaim, KnowledgeEntity

        tables = (EMBEDDINGS_TABLE, KG_ENTITY_EMBEDDINGS_TABLE, KG_CLAIM_EMBEDDINGS_TABLE)
        package = Path(str(self.path)).parent
        with self._lance_lock:
            vector_swap.recover(package, self._lance_path)  # a swap an earlier crash cut short is finished or undone first
        before = self.embedding_table_model_ids()
        shadow = copy.copy(self)  # same records, its own vector folder and its own (new) space
        shadow._lance_path = vector_swap.folders(self._lance_path)[0]
        shadow._lance_db = None
        shadow._lance_lock = threading.RLock()
        shadow._embedding_space_override = target
        shadow._embedder = None
        if shadow._lance_path.exists() and any(
            i != target.model_id for ids in shadow.embedding_table_model_ids().values() for i in ids
        ):
            shutil.rmtree(shadow._lance_path)  # a shadow of another model, or half-stamped: not carried on
            shadow._lance_db = None
        documents_indexed = shadow._embed_pages_unless_current(on_progress)
        entities = self.all(KnowledgeEntity)
        claims = self.all(KnowledgeClaim)
        entities_indexed = shadow.embed_entities(entities) if entities else 0
        claims_indexed = shadow.embed_claims(claims) if claims else 0

        with self._lance_lock:
            shadow._lance_db = None
            shadow._lance_path.mkdir(parents=True, exist_ok=True)
            for other in self._lance_path.glob("*.lance"):  # a table that is not an embedding table is carried over as it was
                if other.name[: -len(".lance")] not in tables and not (shadow._lance_path / other.name).exists():
                    shutil.copytree(other, shadow._lance_path / other.name)
            self._lance_db = None  # closed before its folder is renamed
            vector_swap.swap(package, self._lance_path, target.source_model_name)
            self._lance_db = None
            self._embedding_space_cache = None
            self._embedder = None

        # Catch up what arrived while it ran, in the new space: each is looked at, and only a page, entity or claim with no
        # current new vector is embedded (the same check the shadow used), so none is embedded twice.
        caught_up = self._embed_pages_unless_current(None)
        if entities:
            self.embed_entities(self.all(KnowledgeEntity))
        if claims:
            self.embed_claims(self.all(KnowledgeClaim))
        return {
            "embedding_model_id": self._get_embedding_model_id(),
            "documents_indexed": documents_indexed,
            "entities_indexed": entities_indexed,
            "claims_indexed": claims_indexed,
            "caught_up_documents": caught_up,
            "stale_rows_swept": 0,
            "before": before,
            "after": self.embedding_table_model_ids(),
        }

    def _get_embedding_model_name(self) -> str:
        """Return the configured source model name for the local embedding space."""
        return self._get_embedding_space().source_model_name

    def _get_embedding_space(self) -> EmbeddingSpaceSpec:
        """Return the explicit embedding-space contract: the project's own choice (#6122), else the engine's default."""
        override = getattr(self, "_embedding_space_override", None)
        if override is not None:  # the shadow a re-embed run builds in: the new model, while search stays on the old
            return override
        path = getattr(self, "path", None)
        package = Path(str(path)).parent if path else None
        try:
            stamp = (package / "embedding.json").stat().st_mtime_ns if package else None
        except OSError:
            stamp = None  # no choice file: the default
        key = (stamp, os.getenv(EMBED_MODEL_ENV))  # the environment is the default's input: a change is seen at once
        cached = getattr(self, "_embedding_space_cache", None)
        if cached is None or cached[0] != key:  # keyed on embedding.json, so every open connection sees a change
            cached = self._embedding_space_cache = (key, library_embedding_space(package))
        return cached[1]

    def _get_embedding_model_id(self) -> str:
        """Return the stamped model-id for newly written vectors."""
        return self._get_embedding_space().model_id

    def _use_int8_embeddings(self) -> bool:
        """Feature flag for int8 embedding storage."""
        raw = os.getenv("FICHERO_EMBEDDINGS_INT8", "").strip().lower()
        return raw in {"1", "true", "yes", "on"}

    def _ensure_embedder(self) -> None:
        """Load the embedding model if it is not loaded, and remember which one this library uses.

        Uses FastEmbed (ONNX-based, no scikit-learn dependency).
        The model + pooling are pinned in code to avoid silent vector drift.

        The model itself is NOT kept on the instance (#5283): it lives in the process-global cache
        and every embed leases it (`leased_embedder`), so it can be released once nothing has used
        it for a while. `self._embedder` holds only which model and where.
        """
        if self._embedder is None:
            try:
                from fichero_server.llm.local_models import MODELS_BASE

                space = self._get_embedding_space()
                self._embedding_model_name = space.source_model_name
                self._embedding_model_id = space.model_id
                cache_dir = MODELS_BASE / "embeddings"
                cache_dir.mkdir(parents=True, exist_ok=True)
                _register_fastembed_model_for_space(space)
                self._embedder = (space.fastembed_model_name, str(cache_dir))
            except ImportError as exc:
                # Chain the real cause (#2507): a non-fastembed ImportError
                # (e.g. a bad submodule import) used to be masked as the
                # generic "fastembed not installed", hiding the actual failure.
                raise ImportError(
                    "fastembed is missing from this build: it ships with the app, so this is a packaging problem"
                ) from exc
        # Process-global: loaded once and shared across every Database instance / worker thread
        # (see _get_shared_embedder), and released when idle.
        with self._leased_search_model():
            pass

    def _embed_text(self, text: str, *, role: EmbeddingRole = "query") -> list[float]:
        """Generate embedding vector for text.

        Uses FastEmbed for local ONNX-based embedding.
        Lazy-loads the model on first use.

        Args:
            text: Text to embed

        Returns:
            List of floats (embedding vector)
        """
        from fichero_server.core.no_model_in_get import embed_query_in_get, forbid_in_get, in_get

        if role == "query" and in_get():  # a GET embeds its own query, within a bound
            import sys

            from fichero_server.core.no_model_in_get import QueryEmbeddingBusy

            kraken = sys.modules.get("fichero_server.llm.kraken_runtime")
            if kraken is not None and kraken._RESIDENT and not _EMBEDDER_CACHE:
                # loading the embedder would unload Kraken (never beside it), and a GET unloads nothing
                raise QueryEmbeddingBusy("The search model is busy: a transcription model is loaded. Try the search again in a moment.")
            return embed_query_in_get(lambda: self._embed_text_now(text, role))
        forbid_in_get("an embedding")
        return self._embed_text_now(text, role)

    @contextlib.contextmanager
    def _leased_search_model(self):
        """`leased_embedder` for the search model. When the model is not downloaded, its download starts here, once,
        and the refusal says what that download is doing now (#8458)."""
        from fichero_server.db import embed_process

        try:
            with leased_embedder(*self._embedder) as embedder:
                yield embedder
        except embed_process.EmbedderUnavailable as exc:
            if not str(exc).startswith(embed_process.NOT_DOWNLOADED):
                raise
            raise self._search_model_refusal() from exc

    def _search_model_refusal(self):
        """The refusal for a missing search model, after its download is queued (a live one is reused). "Being
        fetched" is said only while that job runs (#8458)."""
        from fichero_server.db import embed_process
        from fichero_server.execution import jobs
        from fichero_server.importers.derivatives import _fetch_the_search_model

        with _SEARCH_MODEL_START:
            blocker = _fetch_the_search_model(self)
        state = (jobs.read_job(self, blocker) or {}).get("state")
        if state == "running":
            what = "it is being fetched"
        elif state is not None:
            what = "its download is queued in Activity"
        else:
            what = "no download could be queued"
        return embed_process.EmbedderUnavailable(f"{embed_process.NOT_DOWNLOADED}: {what}, and embedding for search waits for it.")

    def _embed_text_now(self, text: str, role: EmbeddingRole) -> list[float]:
        self._ensure_embedder()
        model_name = getattr(self, "_embedding_model_name", None) or self._get_embedding_model_name()
        formatted = format_for_model(model_name, text, role)
        with self._leased_search_model() as embedder:
            embeddings = list(embedder.embed([formatted]))
        return _l2_normalize(_vector_to_list(embeddings[0]))

    def _embed_texts(
        self, texts: list[str], *, role: EmbeddingRole = "passage"
    ) -> list[list[float]]:
        """Batch embed multiple texts.

        More efficient than calling _embed_text() in a loop.

        Args:
            texts: List of texts to embed

        Returns:
            List of embedding vectors
        """
        from fichero_server.core.no_model_in_get import forbid_in_get

        forbid_in_get("an embedding")
        if not texts:
            return []

        self._ensure_embedder()
        model_name = getattr(self, "_embedding_model_name", None) or self._get_embedding_model_name()
        formatted = [format_for_model(model_name, text, role) for text in texts]
        # BOUNDED slices, never one giant forward pass (the 2026-08-22 Air
        # OOM: a multi-MB page_content splits into thousands of passages, and
        # pushing them through e5-large in one embed() call spikes the
        # tokenizer + activation peak — which onnxruntime's arena then keeps
        # forever. Two derivative workers doubled it. Same vectors out, same
        # order; only the peak is capped.)
        embeddings: list = []
        started = time.monotonic()
        with self._leased_search_model() as embedder:
            for start in range(0, len(formatted), _EMBED_SLICE):
                embeddings.extend(embedder.embed(formatted[start : start + _EMBED_SLICE]))
        if role == "passage":
            self._record_embed_rate(model_name, len(formatted), time.monotonic() - started)
        return [_l2_normalize(_vector_to_list(e)) for e in embeddings]

    async def _embed_text_async(
        self, text: str, *, role: EmbeddingRole = "query"
    ) -> list[float]:
        """Async wrapper: offloads synchronous ONNX embed to a thread (#2231).

        Use this in async route handlers to avoid blocking the event loop.
        """
        return await asyncio.to_thread(self._embed_text, text, role=role)

    async def _embed_texts_async(
        self, texts: list[str], *, role: EmbeddingRole = "passage"
    ) -> list[list[float]]:
        """Async wrapper: offloads synchronous batch ONNX embed to a thread (#2231)."""
        return await asyncio.to_thread(self._embed_texts, texts, role=role)

    def _vector_model_metadata(self) -> dict[str, str]:
        """Metadata stamped onto every newly written vector row."""
        return {EMBEDDING_MODEL_ID_FIELD: self._get_embedding_model_id()}

    def _warn_legacy_vector_table(self, table_name: str) -> None:
        if table_name in _LEGACY_TABLE_WARNED:
            return
        _LEGACY_TABLE_WARNED.add(table_name)
        logger.warning(
            "Vector table %s contains legacy/unstamped embeddings; allowing search "
            "for now, but future writes stamp %s.",
            table_name,
            self._get_embedding_model_id(),
        )

    def assert_vector_table_model_compatible(self, table_name: str) -> None:
        """Refuse semantic search when stored vectors use a different known model-id.

        Scans the full embedding_model_id column (no vector data loaded) so a
        partial migration — first N rows stamped with one model, tail rows with
        another — is always detected (#2232).
        """
        if table_name not in self._lance_tables():
            return

        table = self.lance.open_table(table_name)

        # Legacy tables don't have the column at all; detect via schema, not data.
        schema_fields = {field.name for field in table.schema}
        if EMBEDDING_MODEL_ID_FIELD not in schema_fields:
            self._warn_legacy_vector_table(table_name)
            return

        # Scan ALL rows but project only the model-id column (no vector data loaded).
        # count_rows() + select([col]).limit(n) avoids the pylance Rust extension.
        total = table.count_rows()
        if total == 0:
            return
        rows = table.search().select([EMBEDDING_MODEL_ID_FIELD]).limit(total).to_list()
        values = [row.get(EMBEDDING_MODEL_ID_FIELD) for row in rows]
        if not values:
            return

        known_ids = {v for v in values if v is not None}
        if not known_ids:
            self._warn_legacy_vector_table(table_name)
            return

        active_model_id = self._get_embedding_model_id()
        if any(model_id != active_model_id for model_id in known_ids):
            raise EmbeddingSpaceMismatchError(
                table_name=table_name,
                active_model_id=active_model_id,
                stored_model_ids=known_ids,
            )

    def passage_units_for_document(
        self,
        doc,
        *,
        text: str | None = None,
        max_chars: int = 512,
        overlap_chars: int = 80,
    ) -> list[EmbeddableUnit]:
        """Build passage units for a document's page_content."""
        text = text if text is not None else (getattr(doc, "page_content", None) or "")
        page_id = getattr(doc, "id", None)
        return split_text_passages(
            text,
            document_id=getattr(doc, "id"),
            page_id=page_id,
            max_chars=max_chars,
            overlap_chars=overlap_chars,
        )

    def passage_embedding_records(
        self,
        doc,
        *,
        text: str | None = None,
        max_chars: int = 512,
        overlap_chars: int = 80,
    ) -> list[dict[str, Any]]:
        """Embed a document's passages and return LanceDB-ready records."""
        units = self.passage_units_for_document(
            doc, text=text, max_chars=max_chars, overlap_chars=overlap_chars
        )
        if not units:
            return []

        if len(units) == 1:
            vectors = [self._embed_text(units[0].text, role="passage")]
        else:
            vectors = self._embed_texts([unit.text for unit in units], role="passage")
        records = []
        for unit, vector in zip(units, vectors):
            stored_vector = vector
            quantized_vector: list[int] | None = None
            quantized_scale: float | None = None
            if self._use_int8_embeddings():
                quantized_vector, quantized_scale = _quantize_int8(vector)
                stored_vector = _dequantize_int8(quantized_vector, quantized_scale)

            records.append(
                {
                    "id": unit.id,
                    "document_id": unit.anchor.document_id,
                    "text": unit.text,
                    "vector": stored_vector,
                    "embedding_scope": unit.kind,
                    "passage_id": unit.id,
                    "page_id": unit.anchor.page_id,
                    "char_start": unit.anchor.char_start,
                    "char_end": unit.anchor.char_end,
                    "name": getattr(doc, "name", None),
                    "doc_type": getattr(doc, "doc_type", None).value
                    if hasattr(doc, "doc_type") and doc.doc_type
                    else None,
                    "file_type": getattr(doc, "file_type", None).value
                    if hasattr(doc, "file_type") and doc.file_type
                    else None,
                    "vector_int8": quantized_vector,
                    "vector_scale": quantized_scale,
                    **self._vector_model_metadata(),
                }
            )
        return records

    def embed_artifact_content(
        self,
        doc,
        text: str,
        *,
        artifact_id: str,
        embedding_scope: str = "translation",
        max_chars: int = 512,
        overlap_chars: int = 80,
    ) -> int:
        """Embed an artifact's content with a scoped label.

        Translations and other derived representations are stored in the same
        LanceDB embeddings table but with ``embedding_scope`` set to the
        artifact type (e.g. ``"translation"``).  This makes them searchable
        alongside the original document while keeping the passage-scope
        vectors untouched.  Previous artifact-scope vectors for the same
        *artifact_id* are removed before inserting new ones (re-translation
        idempotency).

        Args:
            doc: The source Document the artifact belongs to.
            text: The artifact content to embed (e.g. translated text).
            artifact_id: The Artifact.id — used to scope deletion so
                re-translations replace, not accumulate.
            embedding_scope: Scope label for the vectors (default
                ``"translation"``).
            max_chars: Passage chunk size.
            overlap_chars: Overlap between chunks.

        Returns:
            Number of passage records inserted.
        """
        if not text or len(text.strip()) < 10:
            return 0

        document_id = getattr(doc, "id", None)
        if not document_id:
            return 0

        # Build passage units from the artifact text, keyed to the source
        # document so search finds the document when querying by translation.
        units = split_text_passages(
            text,
            document_id=document_id,
            page_id=document_id,
            max_chars=max_chars,
            overlap_chars=overlap_chars,
        )
        # Override the default "passage" kind with the artifact scope.
        units = [
            EmbeddableUnit(
                id=f"{u.id}:{embedding_scope}",
                text=u.text,
                anchor=u.anchor,
                kind=embedding_scope,
            )
            for u in units
        ]
        if not units:
            return 0

        # Embed all passages in one forward pass.
        if len(units) == 1:
            vectors = [self._embed_text(units[0].text, role="passage")]
        else:
            vectors = self._embed_texts([u.text for u in units], role="passage")

        records = []
        for unit, vector in zip(units, vectors):
            stored_vector = vector
            quantized_vector: list[int] | None = None
            quantized_scale: float | None = None
            if self._use_int8_embeddings():
                quantized_vector, quantized_scale = _quantize_int8(vector)
                stored_vector = _dequantize_int8(quantized_vector, quantized_scale)

            records.append(
                {
                    "id": unit.id,
                    "document_id": document_id,
                    "text": unit.text,
                    "vector": stored_vector,
                    "embedding_scope": embedding_scope,
                    "passage_id": unit.id,
                    "page_id": document_id,
                    "char_start": unit.anchor.char_start,
                    "char_end": unit.anchor.char_end,
                    "artifact_id": artifact_id,
                    "name": getattr(doc, "name", None),
                    "doc_type": (
                        getattr(doc, "doc_type", None).value
                        if hasattr(doc, "doc_type") and doc.doc_type
                        else None
                    ),
                    "file_type": (
                        getattr(doc, "file_type", None).value
                        if hasattr(doc, "file_type") and doc.file_type
                        else None
                    ),
                    "vector_int8": quantized_vector,
                    "vector_scale": quantized_scale,
                    **self._vector_model_metadata(),
                }
            )

        # Delete previous vectors for this artifact (re-translation replaces).
        with self._lock:
            self._delete_artifact_embedding_rows(artifact_id, embedding_scope)
            self.save_vectors(EMBEDDINGS_TABLE, records)
        return len(records)

    def _delete_artifact_embedding_rows(
        self, artifact_id: str, embedding_scope: str
    ) -> None:
        """Delete embedding rows scoped to one artifact (re-translation replaces).

        Uses a compound filter on ``embedding_scope`` + ``artifact_id`` so the
        document's own passage vectors are never touched.
        """
        if EMBEDDINGS_TABLE not in self._lance_tables():
            return
        safe_id = artifact_id.replace("'", "''")
        safe_scope = embedding_scope.replace("'", "''")
        table = self.lance.open_table(EMBEDDINGS_TABLE)
        table.delete(f"artifact_id = '{safe_id}' AND embedding_scope = '{safe_scope}'")

    def delete_artifact_embeddings(
        self, artifact_id: str, embedding_scope: str = "translation"
    ) -> bool:
        """Public API: remove all embedding vectors for a given artifact.

        Called when a translation artifact is deleted (undo / cleanup) so
        stale vectors don't linger in search results.  Returns True if the
        table existed (even if no rows matched).
        """
        try:
            if EMBEDDINGS_TABLE not in self._lance_tables():
                return False
            with self._lock:
                self._delete_artifact_embedding_rows(artifact_id, embedding_scope)
            return True
        except Exception as e:
            error = handle_error(
                e,
                default_message=f"Failed to delete artifact embeddings for {artifact_id}",
                category=ErrorCategory.DATABASE,
                context={"artifact_id": artifact_id},
            )
            logger.warning("Artifact embedding deletion failed: %s", error.message)
            return False

    def entity_embedding_text(self, entity) -> str:
        """Compose the canonical text stored/searched for one entity."""
        entity_type = (
            entity.entity_type.value
            if getattr(entity, "entity_type", None) is not None
            else None
        )
        aliases = ", ".join(entity.aliases or [])
        return _join_text_parts(
            [
                entity.canonical_name,
                aliases,
                entity.description,
                entity_type,
            ]
        )

    def claim_embedding_text(self, claim) -> str:
        """Compose the canonical text stored/searched for one claim."""
        subject = claim.subject_canonical or claim.svo_subject
        predicate = (
            claim.predicate_verb or claim.svo_verb or claim.predicate_canonical
        )
        obj = claim.object_phrase or claim.svo_object
        source_text = claim.source_excerpt or claim.text
        return _join_text_parts(
            [
                subject,
                predicate,
                obj,
                source_text,
            ]
        )

    def _stored_text_and_model(self, table_name: str, ids: list[str]) -> dict[str, tuple[str, str]]:
        """Stored (text, model id) per id, for the ids that already have a vector.

        Any failure answers {}: with nothing known, everything is embedded again.
        """
        try:
            if table_name not in self._lance_tables():
                return {}
            quoted = ", ".join("'" + str(i).replace("'", "''") + "'" for i in ids)
            rows = (
                self.lance.open_table(table_name)
                .search().where(f"id IN ({quoted})").limit(len(ids)).to_list()
            )
            return {
                str(r["id"]): (r.get("text") or "", r.get(EMBEDDING_MODEL_ID_FIELD) or "")
                for r in rows
            }
        except Exception:
            return {}

    def stale_reasons(self, table_name: str, batch: list, texts: list[str]) -> dict[str, str]:
        """Why each item's stored vector is out of date (#5360); up-to-date items are absent."""
        stored = self._stored_text_and_model(table_name, [item.id for item in batch])
        model_id = self._vector_model_metadata().get(EMBEDDING_MODEL_ID_FIELD, "")
        reasons = {}
        for item, text in zip(batch, texts):
            if item.id not in stored:
                reasons[item.id] = "not-embedded"
            elif stored[item.id][0] != text:
                reasons[item.id] = "text-changed"
            elif stored[item.id][1] != model_id:
                reasons[item.id] = "model-changed"
        return reasons

    def _drop_unchanged(self, table_name: str, batch: list, texts: list[str]) -> tuple[list, list[str]]:
        """Keep only items whose text or model differs from the stored vector row (#4617)."""
        stale = self.stale_reasons(table_name, batch, texts)
        keep = [n for n, item in enumerate(batch) if item.id in stale]
        return [batch[n] for n in keep], [texts[n] for n in keep]

    def embed_entities(self, entities, *, batch_size: int = 256) -> int:
        """Write entity embeddings into the canonical LanceDB table.

        Processes entities in batches of ``batch_size`` (#2233) to bound
        peak RAM usage when indexing large corpora.
        """
        entities = [entity for entity in entities if entity is not None]
        if not entities:
            return 0

        total = 0
        for batch_start in range(0, len(entities), batch_size):
            batch = entities[batch_start : batch_start + batch_size]
            texts = [self.entity_embedding_text(entity) for entity in batch]
            batch, texts = self._drop_unchanged(KG_ENTITY_EMBEDDINGS_TABLE, batch, texts)
            if not batch:
                continue
            vectors = self._embed_texts(texts)
            records = [
                {
                    "id": entity.id,
                    "text": text,
                    "canonical_name": entity.canonical_name,
                    "aliases_text": ", ".join(entity.aliases or []),
                    "description": entity.description or "",
                    "entity_type": entity.entity_type.value if entity.entity_type else None,
                    "vector": vector,
                    **self._vector_model_metadata(),
                }
                for entity, text, vector in zip(batch, texts, vectors)
            ]
            self.save_vectors(KG_ENTITY_EMBEDDINGS_TABLE, records, replace=True)
            total += len(records)
        return total

    def embed_claims(self, claims, *, batch_size: int = 256) -> int:
        """Write claim embeddings into the canonical LanceDB table.

        Processes claims in batches of ``batch_size`` (#2233) to bound
        peak RAM usage when indexing large corpora.
        """
        claims = [claim for claim in claims if claim is not None]
        if not claims:
            return 0

        total = 0
        for batch_start in range(0, len(claims), batch_size):
            batch = claims[batch_start : batch_start + batch_size]
            texts = [self.claim_embedding_text(claim) for claim in batch]
            batch, texts = self._drop_unchanged(KG_CLAIM_EMBEDDINGS_TABLE, batch, texts)
            if not batch:
                continue
            vectors = self._embed_texts(texts)
            records = [
                {
                    "id": claim.id,
                    "text": text,
                    "source_text": claim.source_excerpt or claim.text,
                    "claim_text": claim.text,
                    "subject": claim.subject_canonical or claim.svo_subject or "",
                    "predicate": (
                        claim.predicate_verb
                        or claim.svo_verb
                        or claim.predicate_canonical
                        or ""
                    ),
                    "object": claim.object_phrase or claim.svo_object or "",
                    "claim_type": claim.claim_type.value if claim.claim_type else "",
                    "curation_state": (
                        claim.curation_state.value if claim.curation_state else ""
                    ),
                    "vector": vector,
                    **self._vector_model_metadata(),
                }
                for claim, text, vector in zip(batch, texts, vectors)
            ]
            self.save_vectors(KG_CLAIM_EMBEDDINGS_TABLE, records, replace=True)
            total += len(records)
        return total

    def rank_claim_ids_by_query(
        self, query: str, claim_ids: set[str], limit: int
    ) -> list[str]:
        """Rank ``claim_ids`` by semantic similarity to ``query`` using the
        STORED kg_claim_embeddings — the first consumer these vectors have
        ever had (2026-08-11 semantic-index audit: graph-RAG injected claims
        ordered BY UUID while claim embeddings sat unread).

        Returns at most ``limit`` ids, best-first, containing only ids that
        have a stored vector. [] on any degraded condition (no table, query
        can't embed, model-space mismatch) — the caller keeps its
        deterministic order, which is the documented degraded mode, and the
        condition is logged rather than silently absorbed.
        """
        if not query.strip() or not claim_ids or limit <= 0:
            return []
        if KG_CLAIM_EMBEDDINGS_TABLE not in self._lance_tables():
            return []
        try:
            self.assert_vector_table_model_compatible(KG_CLAIM_EMBEDDINGS_TABLE)
            vector = self._embed_text(query)
        except Exception as exc:
            logger.warning(
                "claim ranking degraded to deterministic order: %s", exc
            )
            return []
        if not vector:
            return []
        safe_ids = ", ".join("'" + cid.replace("'", "''") + "'" for cid in claim_ids)
        table = self.lance.open_table(KG_CLAIM_EMBEDDINGS_TABLE)
        hits = (
            table.search(list(vector))
            .where(f"id IN ({safe_ids})")
            .limit(min(limit, len(claim_ids)))
            .to_list()
        )
        ranked: list[str] = []
        for hit in hits:
            cid = hit.get("id")
            if cid and cid not in ranked:
                ranked.append(cid)
        return ranked

    def schedule_entity_embedding(self, entity) -> None:
        """Best-effort background embed for a just-written entity."""
        self._schedule_embedding_task([entity], label="entity")

    def schedule_claim_embedding(self, claim) -> None:
        """Best-effort background embed for a just-written claim."""
        self.schedule_claim_embeddings([claim])

    def schedule_claim_embeddings(self, claims) -> None:
        """Best-effort background embed for a batch of written claims."""
        self._schedule_embedding_task(list(claims), label="claim")

    def _embed_worker(self):
        """The long-lived embedding worker Database for this library.

        Embeds must NOT run on the shared request instance: a large batch
        holding the one shared RLock while Lance holds its own lock
        deadlocked the whole API (2026-08-18 live, health included). The
        OLD per-job throwaway Database avoided that but paid a full open +
        migration suite (~2.2s) per job. One cached worker connection per
        instance keeps both properties.
        """
        worker = getattr(self, "_embed_worker_db", None)
        if worker is None:
            # Two embed threads at once made two workers (#6220): one leaked a connection.
            # ponytail: one process-wide lock; worker creation is once per library.
            with _EMBED_WORKER_LOCK:
                worker = getattr(self, "_embed_worker_db", None)
                if worker is None:
                    from fichero_server.db import Database

                    worker = Database(self.path)
                    self._embed_worker_db = worker
        return worker

    def defer_embeddings(self):
        """Collect entity/claim embeds instead of running them (import-first).

        Daniel's ruling (2026-08-18): a corpus import must not pay embedding
        per write — rows appear in the app first, vectors follow. Use as a
        context manager around bulk writes, then ``flush_deferred_embeddings``
        runs ONE batch per kind on a background thread.
        """
        import contextlib

        @contextlib.contextmanager
        def _ctx():
            pending = {"entity": [], "claim": []}
            token = _DEFERRED_EMBEDS.set({**(_DEFERRED_EMBEDS.get() or {}), id(self): pending})
            try:
                yield self
            finally:
                _DEFERRED_EMBEDS.reset(token)
                _PENDING_EMBED_FLUSH.set({**(_PENDING_EMBED_FLUSH.get() or {}), id(self): pending})

        return _ctx()

    def flush_deferred_embeddings(self) -> None:
        """Embed everything collected under ``defer_embeddings`` off-thread."""
        import threading

        waiting = dict(_PENDING_EMBED_FLUSH.get() or {})
        pending = waiting.pop(id(self), None)
        _PENDING_EMBED_FLUSH.set(waiting)
        if not pending:
            return

        def _flush() -> None:
            try:
                worker = self._embed_worker()
                # A record saved three times while deferred is embedded once, as last saved.
                if pending["entity"]:
                    worker.embed_entities(list({e.id: e for e in pending["entity"]}.values()))
                if pending["claim"]:
                    worker.embed_claims(list({c.id: c for c in pending["claim"]}.values()))
            except Exception as exc:  # embeds are best-effort; reindex recovers
                logger.warning("Deferred embed flush failed: %s", exc)

        threading.Thread(target=_flush, name="fichero-embed-flush", daemon=True).start()

    def _schedule_embedding_task(self, records, *, label: str) -> None:
        """Run embedding work off-loop when possible; degrade to sync otherwise."""
        deferred = (_DEFERRED_EMBEDS.get() or {}).get(id(self))
        if deferred is not None:
            deferred[label if label in deferred else "claim"].extend(records)
            return
        def _run() -> None:
            # The cached worker connection: off the shared request lock (a
            # batch holding it deadlocked the API, 2026-08-18), without the
            # old throwaway-Database-per-job boot cost.
            worker = self._embed_worker()
            if label == "entity":
                worker.embed_entities(records)
            else:
                worker.embed_claims(records)

        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            from fichero_server.core.no_model_in_get import in_get

            if in_get():  # a GET's thread may not embed: a lane job does it, so the vectors are not lost
                from fichero_server.importers.derivatives import queue_knowledge_backfill

                queue_knowledge_backfill(self, "entities" if label == "entity" else "claims")
                return
            try:
                _run()
            except Exception as exc:
                logger.warning("Failed to auto-embed %s synchronously: %s", label, exc)
            return

        # Lazily initialise a task-tracking set (prevents GC of in-flight tasks)
        # and semaphores to bound concurrent background DB connections per loop.
        if not hasattr(self, "_bg_embedding_tasks"):
            self._bg_embedding_tasks: set = set()
        if not hasattr(self, "_bg_embedding_semaphores"):
            self._bg_embedding_semaphores: dict[asyncio.AbstractEventLoop, asyncio.Semaphore] = {}

        bg_tasks: set = self._bg_embedding_tasks
        sem = self._bg_embedding_semaphores.get(loop)
        if sem is None:
            sem = asyncio.Semaphore(2)
            self._bg_embedding_semaphores[loop] = sem

        async def _runner() -> None:
            async with sem:
                try:
                    await asyncio.to_thread(_run)
                except Exception as exc:
                    logger.warning("Failed to auto-embed %s in background: %s", label, exc)

        from fichero_server.core.no_model_in_get import spawn_free

        task = spawn_free(loop.create_task, _runner())  # the GET that saved is not this embed
        bg_tasks.add(task)
        task.add_done_callback(bg_tasks.discard)
