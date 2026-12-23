"""
Fichero Database Layer

Simple Pythonic wrapper for DuckDB + LanceDB.
- DuckDB: Documents, artifacts, workflows, runs
- LanceDB: Vector search (embeddings)

One process owns a library read-write. DuckDB's file lock is the enforcement
boundary; opening the same library read-write from another Fichero engine
process must fail clearly instead of surfacing a raw DuckDB lock stack.

Usage:
    from fichero_server.db import db
    from fichero_server.models import Document, Artifact, Workflow, Run

    # Save
    doc = Document(name="image.jpg", path="/path/image.jpg")
    db.save(doc)

    # Get by ID
    doc = db.get(Document, "abc123")

    # Query
    pages = db.query(Document, parent_id=doc.id, doc_type="page")

    # Semantic search
    results = db.search("handwritten letters from 1920s")

    # Create embedding for a document
    db.embed(doc)

    # Artifacts
    artifact = Artifact(document_id=doc.id, artifact_type="transcription", content="...")
    db.save(artifact)

    # Delete
    db.delete(doc)
"""

from __future__ import annotations

from contextlib import contextmanager, nullcontext
from contextvars import ContextVar
from pathlib import Path
from types import UnionType
from typing import TYPE_CHECKING, ClassVar, TypeVar, Type, get_origin, get_args, Union, Any, Sequence, cast, Callable, Literal

if TYPE_CHECKING:
    # F821: `unconverted_geometry_scope`'s quoted return annotation names this,
    # and a forward reference to a type nothing imports resolves for no reader —
    # a checker, an IDE or a generator all get nothing (#5059 follow-up).
    from fichero_server.models.conversion import UnconvertedScope
    from fichero_server.models import Artifact, Segment, Workflow
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from fichero_server.core.timeutil import ensure_utc, utc_now
from types import SimpleNamespace
import difflib
import math
import json
import logging
import os
import re
import threading
import time
import unicodedata
import duckdb
from fichero_server.core.duckdb_session import (
    connect_utc,
    rebuild_secondary_indexes,
    rebuilt_after_replay,
    wal_left_behind,
)
from pydantic import BaseModel
from pydantic_core import PydanticUndefinedType
from fichero_server.db.embeddings import (
    EMBEDDINGS_TABLE,
    DatabaseEmbeddingMixin,
    EmbeddingSpaceMismatchError,
    _dequantize_int8,
    _quantize_int8,
)
from fichero_server.db.manager import DatabaseManager, db_manager  # noqa: F401
from fichero_server.db.busy_evidence import watch_statement
from fichero_server.db import volume_dropped
from fichero_server.errors import ErrorCategory, handle_error
from fichero_server.security.path_security import resolve_under_allowed_roots
from fichero_server.core.duckdb_session import CLOSE_GATE_WAIT_SECONDS, alter_table, fetch_one, gate_then_lock

logger = logging.getLogger(__name__)

#: Past this many rows a vector table gets an approximate index (`_ensure_vector_index`); it is built again when more than
#: this fraction of the rows are not in it.
VECTOR_INDEX_MIN_ROWS = 500_000
VECTOR_INDEX_REBUILD_FRACTION = 0.1

T = TypeVar("T", bound=BaseModel)

# Minimum content length to create embedding
MIN_CONTENT_LENGTH = 10

# Default embedding model (FastEmbed). Keep in sync with
# db_embeddings.DEFAULT_MODEL, the source of truth for the real embedder.
# (multilingual-e5-large until fastembed ships bge-m3 — see db_embeddings note + #2117.)
DEFAULT_MODEL = "intfloat/multilingual-e5-large"

# Valid identifier pattern for SQL column/table names
_VALID_IDENTIFIER = re.compile(r"^[a-zA-Z_][a-zA-Z0-9_]*$")

_OPEN_MIGRATIONS_LOCKS: dict[str, threading.RLock] = {}
_OPEN_MIGRATIONS_LOCKS_GUARD = threading.Lock()


def _open_migrations_lock(path: Path) -> threading.RLock:
    """The one lock a library file's open-time migrations run under, in this process (#6220); re-entrant, so an open
    inside an open of the same library on one thread does not wait on itself."""
    key = os.path.realpath(str(path))
    with _OPEN_MIGRATIONS_LOCKS_GUARD:
        return _OPEN_MIGRATIONS_LOCKS.setdefault(key, threading.RLock())


_DUCKDB_WRITE_CONFLICT_RETRIES = 3
_DUCKDB_WRITE_CONFLICT_BACKOFF_SECONDS = 0.01

# Process-wide cache of the embedded-document-id set search()'s
# coverage-scoped content-scan fallback needs (#4236 perf follow-up,
# 2026-09-19), keyed by library path (str(Database.path)) so every
# `Database` instance for the same library — this app opens one per
# thread — shares one cache rather than each paying its own cost.
#
# Explicit invalidation at the write sites (`save_vectors` when writing to
# EMBEDDINGS_TABLE, `_delete_embedding_rows`, `delete_embedding`), NOT a
# Lance-table-version check: measured this session on a 200k-row synthetic
# embeddings table, `self.lance.open_table(EMBEDDINGS_TABLE).version` is
# only reachable by actually calling `open_table()` first, and THAT call
# alone cost ~0.17s at this size — nearly as much as the ~0.27s full
# `.select(["document_id"]).to_arrow()` scan it would be gating. There is
# no cheap version marker in the installed LanceDB (0.38.0) reachable
# without paying that cost, so a version check would not make a cache-hit
# meaningfully cheaper than a cache-miss. A cached TABLE HANDLE was also
# tried and rejected: a handle opened before another handle's write does
# NOT see that write on its own `.version` (measured directly), so reusing
# one handle across calls is not just slow to invalidate — it is silently
# wrong.
_EMBEDDED_DOC_IDS_CACHE: dict[str, set[str]] = {}
_EMBEDDED_DOC_IDS_CACHE_LOCK = threading.Lock()

# Models get() folds onto Document rows with special-case handling; the
# gate-free read path (get_committed) routes these to plain get() rather
# than reimplementing the fold.
_FOLDED_GET_MODEL_NAMES = frozenset(
    {
        "SavedSearch",
        "SpatialRoom",
        "ResearchProject",
        "ResearchPlan",
        "ResearchTask",
        "ResearchStep",
    }
)


def transient_field_names(model_cls: type) -> set[str]:
    """Fields a model declares for the WIRE but never for the database (#3355).

    A model here is both the API response shape and the persisted row, so a
    field that must be computed per request — a child count, a derived total —
    has nowhere to live: adding it normally creates a real column and stores a
    value that goes stale the moment anything else changes.

    Declaring it in ``TRANSIENT_FIELDS`` keeps it out of the CREATE TABLE column
    list, out of the ALTER TABLE reconciliation, and out of every written row,
    while leaving it in ``model_dump()`` so it still serialises to clients.

    Deliberately NOT a Pydantic ``@computed_field``: those are already excluded
    from persistence, but they can only derive from the instance, and a child
    count needs a query. This is the same exclusion for a value the ROUTE
    supplies.

    A ``ClassVar`` is invisible to Pydantic's field machinery, so declaring one
    cannot itself become a column.
    """
    return set(getattr(model_cls, "TRANSIENT_FIELDS", ()) or ())


# ponytail: a fixed grace; a reader holding an older version past it loses its files (each call opens the latest).
_VECTOR_PRUNE_GRACE = timedelta(minutes=5)  # optimize() alone kept every old version for 7 days (#6236)


def _vector_compaction_interval() -> int:
    """How many LanceDB appends to a table before an automatic compaction.

    At 100k images the save path does one tiny LanceDB append per document,
    leaving 100k micro-fragments that rot read performance and pile up
    compaction debt (#2542). We bound that by running ``table.optimize()``
    (compaction + prune) every N appends, NOT on every write — compacting on
    every append would be strictly worse than the problem it solves.

    0 (or a negative value) disables the automatic trigger; callers can still
    invoke ``Database.compact_vectors()`` explicitly.
    """
    raw = os.getenv("FICHERO_VECTOR_COMPACTION_INTERVAL", "200").strip()
    try:
        return int(raw)
    except ValueError:
        return 200


def _subtree_cte(name: str, param: str, docs: str = "documents") -> str:
    """``WITH RECURSIVE <name>(id)``: the document bound at ``param`` and every document filed under it.

    ``UNION`` (not ``UNION ALL``) drops rows already seen, so a ``parent_id`` loop still ends. ``name``,
    ``param`` and ``docs`` are constants or a table name from ``Database._sql_table_name``, never caller values.
    """
    return (
        f"WITH RECURSIVE {name}(id) AS (SELECT id FROM {docs} WHERE id = {param} "
        f"UNION SELECT d.id FROM {docs} d JOIN {name} s ON d.parent_id = s.id)"
    )


def _collect_folder_descendants_helper(conn: duckdb.DuckDBPyConnection, folder_id: str) -> set[str]:
    """BFS over parent_id to gather every doc under the given folder.

    Pulled out as a free function so Database.search can call it without
    growing the class API. Includes the folder itself in the returned
    set, so a search scoped to a folder also returns that folder's own
    document row when applicable.
    """
    seen: set[str] = {folder_id}
    frontier: list[str] = [folder_id]
    while frontier:
        batch = frontier
        frontier = []
        # IN-clause batch lookup; cap batches so we don't blow past
        # DuckDB's parameter limits on enormous trees.
        for chunk_start in range(0, len(batch), 500):
            chunk = batch[chunk_start: chunk_start + 500]
            placeholders = ",".join(f"$p{i}" for i in range(len(chunk)))
            params = {f"p{i}": parent_id for i, parent_id in enumerate(chunk)}
            try:
                rows = conn.execute(
                    f"SELECT id FROM documents WHERE parent_id IN ({placeholders})",
                    params,
                ).fetchall()
            except Exception:
                rows = []
            for (child_id,) in rows:
                if child_id not in seen:
                    seen.add(child_id)
                    frontier.append(child_id)
    return seen


def _validated_identifier(identifier: str, *, kind: str) -> str:
    if not _VALID_IDENTIFIER.fullmatch(identifier):
        raise ValueError(f"Invalid {kind}: {identifier!r}")
    return identifier


# Markers transcribe writes when a page is blank or unreadable. When
# page_content is just a marker, embedding it makes every marker-only
# doc share an identical vector and cluster at the top of every
# semantic query (#481 follow-up). _is_content_marker_only catches
# this so db.embed() can fall back to the doc's name.
_MARKER_PATTERNS = (
    "[sin texto]",
    "[ilegible]",
    "[illegible]",
    "[uncertain]",
    "[no text]",
    "[blank]",
    "[empty]",
    "[unreadable]",
)

_SAVED_SEARCH_NODE_KIND = "saved_search"
_SAVED_SEARCH_PROTOTYPE_KEY = "saved_search"
_SAVED_SEARCH_QUERY_ITEM_ID = "saved-search-query"
_RESEARCH_WORKSPACE_NODE_KIND = "workspace"
_RESEARCH_WORKSPACE_PROTOTYPE_KEY = "research_workspace"
_RESEARCH_PLAN_NODE_KIND = "plan"
_RESEARCH_PLAN_PROTOTYPE_KEY = "research_plan"
_RESEARCH_TASK_NODE_KIND = "task"
_RESEARCH_TASK_PROTOTYPE_KEY = "research_task"
_RESEARCH_STEP_NODE_KIND = "step"
_RESEARCH_STEP_PROTOTYPE_KEY = "research_step"
_NOTE_NODE_KIND = "note"
_NOTE_PROTOTYPE_KEY = "note"
_MILESTONE_NODE_KIND = "milestone"
_MILESTONE_PROTOTYPE_KEY = "milestone"
_ENTITY_NODE_KIND = "entity"
_ROOM_NODE_KIND = "room"
_FOLDER_PROTOTYPE_KEY = "folder"
_ROOM_PROTOTYPE_KEY = "room"
_WORKFLOW_NODE_KIND = "workflow"
_WORKFLOW_PROTOTYPE_KEY = "workflow"
# Distinct from _WORKFLOW_NODE_KIND so `query(Document, node_kind=...)` can
# tell the one locked container apart from the workflow mirrors it holds.
_WORKFLOW_CONTAINER_NODE_KIND = "workflow_container"
# Deterministic id (not a `_new_id()` uuid) so every library reopen finds the
# same locked container row instead of minting duplicates (#11 Phase 1).
_DEFAULT_WORKFLOWS_CONTAINER_ID = "system-default-workflows"
#: The always-there project's "Workflows" folder (maintainer, 2026-10-11): the person's own workflows, with the locked
#: "Default Workflows" folder inside it, so the top of the sidebar reads Sources / Workflows / Trash.
_WORKFLOWS_CONTAINER_ID = "system-workflows"

_BUILTIN_DOCUMENT_PROTOTYPE_SEEDS: tuple[dict[str, Any], ...] = (
    {
        "key": "book",
        "label": "Book",
        "color": "#0A84FF",
        "attributes": {},
    },
    {
        "key": _FOLDER_PROTOTYPE_KEY,
        "label": "Folder",
        "color": "#8E8E93",
        "attributes": {
            "container_kind": "folder",
            "supports_children": True,
        },
    },
    {
        # A photographed two-page OPENING that was split into pages
        # (2026-08-20 bbox review). The parent of a split, and the node that
        # holds the archival original — the pages hold their enhanced crops.
        #
        # `stack_children` is the Aperture-style hint: a library view should
        # show the PAGES and offer the opening as a collapsed group, rather
        # than littering the grid with both. Expressed as a prototype
        # attribute so the rule is data a user can change, not a hard-coded
        # branch in a view.
        "key": "opening",
        "label": "Opening",
        "color": "#AF52DE",
        "attributes": {
            "container_kind": "opening",
            "supports_children": True,
            "stack_children": True,
            "prefer_children_in_library": True,
        },
    },
    {
        # A single page. Usually a child of an `opening`, but equally a
        # standalone scan that was never split — which is why it carries no
        # containment assumption of its own.
        "key": "page",
        "label": "Page",
        "color": "#64D2FF",
        "attributes": {},
    },
    {
        "key": "letter",
        "label": "Letter",
        "color": "#30D158",
        "attributes": {},
    },
    {
        "key": "interview",
        "label": "Interview",
        "color": "#FF9500",
        "attributes": {},
    },
    {
        "key": "primary_source",
        "label": "Primary Source",
        "color": "#5856D6",
        "attributes": {},
    },
    {
        "key": _RESEARCH_WORKSPACE_PROTOTYPE_KEY,
        "label": "Research Folder",
        "color": "#0A84FF",
        "parent_key": _FOLDER_PROTOTYPE_KEY,
        "attributes": {
            "status": "active",
            "created_by": "human",
            "chat_scope": "container",
            "carries_tasks": True,
            "workspace_kind": "research",
        },
    },
    {
        "key": _ROOM_PROTOTYPE_KEY,
        "label": "Room",
        "color": "#BF5AF2",
        "parent_key": _FOLDER_PROTOTYPE_KEY,
        "attributes": {
            "spatial_layout": True,
            "workspace_kind": "room",
        },
    },
    {
        "key": "secondary_source",
        "label": "Secondary Source",
        "color": "#AF52DE",
        "attributes": {},
    },
    {
        "key": "map",
        "label": "Map",
        "color": "#64D2FF",
        "attributes": {},
    },
    {
        "key": _MILESTONE_PROTOTYPE_KEY,
        "label": "Milestone",
        "color": "#FF375F",
        "attributes": {},
    },
    {
        "key": _NOTE_PROTOTYPE_KEY,
        "label": "Note",
        "color": "#FF9500",
        "attributes": {},
    },
    {
        "key": _WORKFLOW_PROTOTYPE_KEY,
        "label": "Workflow",
        "color": "#32ADE6",
        "attributes": {},
    },
    {
        "key": "translation",
        "label": "Translation",
        "color": "#FFD60A",
        "attributes": {},
    },
)

_BUILTIN_NODE_CLASS_SEEDS: tuple[dict[str, str], ...] = (
    {"key": "chapter", "label": "Chapter", "color": "#0A84FF"},
    {"key": "container", "label": "Container", "color": "#5856D6"},
    {"key": "note", "label": "Note", "color": "#FF9500"},
)


def _is_content_marker_only(text: str) -> bool:
    """True when `text` is a transcribe marker (or a few of them) and
    nothing else of substance. Case-insensitive, accent-tolerant.
    """
    folded = _fold_for_search(text)
    if not folded:
        return True
    # Strip all known markers and see if anything is left.
    residual = folded
    for marker in _MARKER_PATTERNS:
        residual = residual.replace(_fold_for_search(marker), "")
    # Whitespace + punctuation only = marker-only.
    residual = "".join(c for c in residual if c.isalnum())
    return len(residual) < 3  # 'a' / 'el' / single-token noise allowed through.


def _fold_for_search(text: str) -> str:
    """Normalise text for accent/diacritic-insensitive substring MATCHING.

    The fold, stated explicitly (#4363): ``casefold`` → ``NFKD`` → drop
    combining marks (category Mn). Applied symmetrically to the query and to
    the content AT MATCH TIME ONLY — the stored text keeps every mark
    exactly as transcribed (folding storage would destroy evidence of what
    the document says; see the diplomatic/normalized split, #3312).

    Why each step:
    * ``casefold`` not ``lower`` — Greek final sigma (ς) folds to σ, German
      ß to ss; ``lower`` does neither, so 'ΧΟΧΌΣ'-style queries missed.
    * ``NFKD`` not ``NFD`` — compatibility decomposition also folds CJK
      full-width forms (ａ→a), ligatures (ﬁ→fi) and Arabic presentation
      forms toward their base letters; NFD left all of those unmatchable
      from an ordinary keyboard. NFC-vs-NFD input differences vanish under
      either, so normalization-form insensitivity is preserved.
    * Mn-strip — 'Quibdó' → 'quibdo', 'CAFÉ' → 'cafe', typed-ASCII queries
      match full-diacritic transcription, which is the corpus's daily case.

    Declared limitation, decided rather than pretended away: Turkish dotless
    ı folds to itself. Equating i/ı needs locale knowledge a corpus-wide
    fold does not have, and folding them together would corrupt matching for
    every other language. (İ does fold to i: casefold yields i+combining
    dot, and the Mn-strip removes the dot.)

    Stable + fast (no compilation, no regex). Pure-string in/out so it
    composes with pandas `str.contains` and any other str path.
    """
    if not text:
        return ""
    # SCRIPT-AWARE mark handling (Daniel's ruling, #4604 Q9): combining marks
    # are ACCENTS in Latin/Greek/Cyrillic (and optional pointing in
    # Arabic/Hebrew) — strip them so keyboard-ASCII queries match. In the
    # abugidas (Devanagari, the other Indic scripts, Thai/Lao, Tibetan,
    # Myanmar, Khmer) a combining mark IS a vowel — stripping it collapses
    # distinct words (कि→क) and mangles Sanskrit search. So a mark survives
    # exactly when its BASE character belongs to a mark-significant script.
    out: list[str] = []
    base_preserves_marks = False
    for c in unicodedata.normalize("NFKD", text.casefold()):
        if unicodedata.category(c) == "Mn":
            if base_preserves_marks:
                out.append(c)
            continue
        base_preserves_marks = _script_preserves_marks(ord(c))
        out.append(c)
    return "".join(out)


def _script_preserves_marks(codepoint: int) -> bool:
    """True for scripts whose combining marks carry lexical meaning (vowel
    signs, not accents) and must survive `_fold_for_search`."""
    return any(lo <= codepoint <= hi for lo, hi in _MARK_SIGNIFICANT_RANGES)


# The abugida blocks: Indic (Devanagari…Sinhala), Thai/Lao, Tibetan,
# Myanmar, Khmer, and the Devanagari Extended/Vedic blocks Sanskrit uses.
_MARK_SIGNIFICANT_RANGES: tuple[tuple[int, int], ...] = (
    (0x0900, 0x0DFF),  # Devanagari … Sinhala
    (0x0E00, 0x0EFF),  # Thai, Lao
    (0x0F00, 0x0FFF),  # Tibetan
    (0x1000, 0x109F),  # Myanmar
    (0x1780, 0x17FF),  # Khmer
    (0x1CD0, 0x1CFF),  # Vedic Extensions
    (0xA8E0, 0xA8FF),  # Devanagari Extended
)


class SearchExecutionError(RuntimeError):
    """A search query failed to execute (index error, bad filter, backend fault).

    Raised instead of returning an empty result set (#4109): a FAILED search
    must never be indistinguishable from a search with no hits. Routes map
    this to HTTP 500 with the message as detail.
    """


@dataclass
class SearchAnchor:
    """Stable character-position anchor within the indexed transcript text."""

    document_id: str
    char_start: int
    char_end: int


@dataclass
class SearchExcerpt:
    """Transcript excerpt generated from the search layer's indexed text."""

    text: str
    char_start: int
    char_end: int
    match_start: int | None
    match_end: int | None
    anchor: SearchAnchor


@dataclass
class SearchResult:
    """Search result with score and document reference."""

    document_id: str
    score: float
    content_preview: str
    metadata: dict[str, Any]
    highlights: list[str] | None = None  # Highlighted text snippets
    transcript_excerpts: list[SearchExcerpt] = field(default_factory=list)
    kg_claim_ids: list[str] = field(default_factory=list)
    kg_entity_ids: list[str] = field(default_factory=list)
    #: The segments (lines, words) whose live reading holds the match, in the order they were read; empty when
    #: the page has no readings or none holds a match term (#7203).
    segment_ids: list[str] = field(default_factory=list)

    def __repr__(self) -> str:
        preview = (
            self.content_preview[:50] + "..."
            if len(self.content_preview) > 50
            else self.content_preview
        )
        return f"SearchResult(id={self.document_id}, score={self.score:.3f}, preview='{preview}')"


def _fold_with_index(text: str) -> tuple[str, list[int]]:
    """Fold text for accent-insensitive matching while keeping original offsets.

    THE SAME fold as ``_fold_for_search`` (casefold → NFKD → Mn-strip), built
    per original character so every folded char maps back to the index it
    came from — a fold that shifted offsets would point highlights at the
    wrong characters (#4363). One-to-many expansions (ß→ss, ﬁ→fi) map every
    produced char to the one original index.
    """
    folded_chars: list[str] = []
    index_map: list[int] = []
    for original_index, char in enumerate(text):
        for folded_char in unicodedata.normalize("NFKD", char.casefold()):
            if unicodedata.category(folded_char) == "Mn":
                continue
            folded_chars.append(folded_char)
            index_map.append(original_index)
    return "".join(folded_chars), index_map


# Function words carry no retrieval signal, and the lexical leg unions its
# terms (``_contains_any_term``) — so ONE stopword in a natural-language
# question matched the entire corpus. "Where was the dam built" tokenised to
# {where, was, the, dam, built}; every page containing "the" became a
# full-text candidate, and full-text candidates are EXEMPT from ``min_score``
# (#4236), so the noise could not be floored out either. Daniel, 2026-09-01:
# a diary page about river velocities and cattle came back as a top hit.
#
# EN + ES, because the corpus is bilingual (Marshall diaries + colonial
# Spanish). Kept small and closed-class on purpose: only words that are
# never the point of a query. Numerals and content words are untouched.
_SEARCH_STOPWORDS: frozenset[str] = frozenset(
    {
        # English
        "a", "an", "and", "are", "as", "at", "be", "been", "but", "by",
        "can", "did", "do", "does", "for", "from", "had", "has", "have", "he",
        "her", "him", "his", "how", "i", "if", "in", "into", "is", "it", "its",
        "me", "my", "no", "not", "of", "on", "or", "our", "out", "she", "so",
        "than", "that", "the", "their", "them", "then", "there", "these",
        "they", "this", "to", "up", "us", "was", "we", "were", "what", "when",
        "where", "which", "who", "whom", "why", "will", "with", "would", "you",
        "your",
        # Question fillers (#5029): "what is Quibdó like?" matched every page containing "like".
        # ponytail: closed list of words that are never the subject of a question; add more when a
        # real question shows one. "about"/"tell"/"please" only strip inside a longer query (see
        # `_search_match_terms`), so a literal one-word search still works.
        "about", "like", "please", "tell",
        # Spanish
        "al", "como", "con", "cual", "cuando", "de", "del", "donde", "el",
        "ella", "ellos", "en", "era", "es", "esa", "ese", "esta", "este",
        "esto", "fue", "ha", "han", "la", "las", "le", "les", "lo", "los",
        "mas", "me", "mi", "muy", "nos", "o", "para", "pero", "por", "que",
        "se", "ser", "si", "sin", "sobre", "son", "su", "sus", "te", "un",
        "una", "uno", "y", "ya",
    }
)


def _search_match_terms(query: str) -> list[str]:
    """Return ordered excerpt terms, preferring the full phrase over tokens.

    The first element is always the WHOLE folded query — a verbatim phrase
    hit is the strongest lexical evidence there is. After it come the
    individual tokens, with stopwords removed (``_SEARCH_STOPWORDS``) so a
    question's function words cannot match the whole library.

    The strip is conditional: a query made ENTIRELY of stopwords ("the
    hague" folds fine, but a literal "who" search must still work) keeps its
    tokens, because dropping them all would turn a real search into silence.
    """
    folded = _fold_for_search(query.strip())
    if not folded:
        return []
    tokens = [t for t in re.findall(r"\w+", folded) if len(t) > 1]
    content_tokens = [t for t in tokens if t not in _SEARCH_STOPWORDS]
    terms = [folded, *(content_tokens or tokens)]
    seen: set[str] = set()
    return [t for t in terms if not (t in seen or seen.add(t))]


# A full-text hit is EXEMPT from ``min_score`` because a keyword match is
# evidence, not a fuzzy neighbour (#4236). But the lexical leg unions its
# terms, so "matched something" ranged from "contains the whole phrase" down
# to "contains one word out of five" — and the weak end rode the exemption
# straight past the floor. Strength quantifies the difference; only hits at
# or above ``_LEXICAL_EVIDENCE_FLOOR`` keep the exemption, the rest must
# clear the floor like any other candidate.
_LEXICAL_EVIDENCE_FLOOR = 0.5

# Semantic cosine scores are corpus-relative, not query-relative (#4630,
# Daniel: "plantain" surfaced "CASH ACCOUNT JANUARY…"). A stylistically
# uniform corpus (handwritten diary prose) hands nearly every passage a
# cosine similarity around 0.72-0.75 against ANY query, whether or not it
# contains a single query term — reproduced live against Marshall Diaries:
# semantic-only "plantain" returned 15/15 hits scored 0.7181-0.7458, zero
# of which contained the word. Hybrid still ranks the true lexical hit
# #1 (RRF + the exact-match exemption above), but pads ranks 2-10 with
# these same semantic-only neighbours as filler.
#
# Below this floor the semantic leg carries no real discriminating
# signal for this query/corpus pair, so a hit with ONLY semantic support
# (no fulltext, no KG evidence) is noise, not a result — see the hybrid
# combiner below, which drops semantic-only rows once the leg's best raw
# cosine fails to clear it. Set just above the observed noise ceiling
# (0.746) so a corpus that genuinely discriminates (a real topical match
# scoring 0.8+) is unaffected.
_SEMANTIC_DISCRIMINATION_FLOOR = 0.76

# A meaning-only page must beat the sampled noise ceiling by this much (#6787).
_NOISE_CEILING_MARGIN = 0.02


def _drop_semantic_only_below_discrimination_floor(
    combined_results: list[dict],
    semantic_results: list[dict],
) -> list[dict]:
    """Drop hybrid rows whose ONLY support is the semantic leg when that
    leg's best raw cosine for this query doesn't clear
    ``_SEMANTIC_DISCRIMINATION_FLOOR`` (#4630).

    A row that also carries fulltext or KG support is real evidence and
    always survives, regardless of how weak the corpus's semantic
    discrimination is for this query. ``semantic_results`` is expected
    sorted descending by score (already true where the caller builds it:
    one row per document, best passage first) — ``semantic_results[0]``
    is the leg's best raw cosine.
    """
    if not semantic_results:
        return combined_results
    best_semantic_raw = semantic_results[0]["score"]
    if best_semantic_raw >= _SEMANTIC_DISCRIMINATION_FLOOR:
        return combined_results
    return [
        row for row in combined_results
        if row.get("match_sources", []) != ["semantic"]
    ]


def _lexical_evidence_strength(
    folded_content: str,
    base_terms: list[str],
    alias_terms: frozenset[str] | set[str] = frozenset(),
) -> float:
    """How much of the query this text actually contains, in [0, 1].

    ``base_terms[0]`` is the whole folded query: a verbatim phrase hit is
    total evidence (1.0), and so is a hit on an entity alias the query
    resolved to — a curated surface form IS the term the user meant.
    Otherwise it is the fraction of the query's content tokens present.
    """
    if not folded_content or not base_terms:
        return 0.0
    phrase, tokens = base_terms[0], [t for t in base_terms[1:] if t]
    if phrase and phrase in folded_content:
        return 1.0
    if any(alias and alias in folded_content for alias in alias_terms):
        return 1.0
    if not tokens:
        return 0.0
    return sum(1 for t in tokens if t in folded_content) / len(tokens)


def _contains_any_term(text_series, terms: list[str]):
    """Return a boolean mask matching any folded term as a substring."""
    if not terms:
        return text_series.str.contains("", regex=False, na=False) & False
    mask = text_series.str.contains(terms[0], case=False, regex=False, na=False)
    for term in terms[1:]:
        mask |= text_series.str.contains(term, case=False, regex=False, na=False)
    return mask


def _fuzzy_contains_any_term(text_series, terms: list[str], cutoff: float = 0.6):
    """Fuzzy-match each query term against words in the corpus.

    For each term, split every document's text into words and check whether
    any word is a close match using difflib's SequenceMatcher ratio. This
    catches typos like 'Aspriya' → 'Asprilla', 'Quibdo' → 'Quibdó', etc.
    The ratio threshold (``cutoff``) controls how permissive the match is:
    0.6 is a good default — strict enough to avoid false positives, loose
    enough to catch 1-2 character transpositions or deletions.

    Returns a boolean mask (same length as text_series).
    """
    if not terms:
        return text_series.str.contains("", regex=False, na=False) & False

    # Build a word→index map from the entire corpus so each term scans once.
    # Each cell is True if ANY of its words matches ANY term above cutoff.

    def _row_matches(text: str) -> bool:
        if not isinstance(text, str) or not text:
            return False
        words = text.split()
        for term in terms:
            for word in words:
                if difflib.SequenceMatcher(None, word, term).ratio() >= cutoff:
                    return True
        # Also check exact substring as a fallback (handles multi-word terms)
        for term in terms:
            if term in text:
                return True
        return False

    return text_series.apply(_row_matches)


def _bm25_scores(corpus: list[str], query_terms: list[str]) -> list[float]:
    """Compute BM25 scores for a folded corpus against folded query terms."""
    if not corpus or not query_terms:
        return [0.0 for _ in corpus]

    tokenized = [re.findall(r"\w+", doc) for doc in corpus]
    lengths = [len(tokens) for tokens in tokenized]
    avgdl = sum(lengths) / max(len(lengths), 1)
    if avgdl <= 0:
        return [0.0 for _ in corpus]

    query_tokens = [t for t in query_terms if len(t) > 1]
    if not query_tokens:
        return [0.0 for _ in corpus]

    doc_freq: dict[str, int] = {}
    for term in query_tokens:
        doc_freq[term] = sum(1 for tokens in tokenized if term in tokens)

    k1 = 1.5
    b = 0.75
    n_docs = len(tokenized)
    scores: list[float] = []
    for tokens, dl in zip(tokenized, lengths):
        tf: dict[str, int] = {}
        for tok in tokens:
            tf[tok] = tf.get(tok, 0) + 1
        score = 0.0
        for term in query_tokens:
            f = tf.get(term, 0)
            if f == 0:
                continue
            df = doc_freq.get(term, 0)
            idf = math.log(1 + (n_docs - df + 0.5) / (df + 0.5))
            denom = f + k1 * (1 - b + b * (dl / avgdl))
            score += idf * ((f * (k1 + 1)) / max(denom, 1e-9))
        scores.append(score)
    return scores


def _kg_leg_passage(
    page_content: str,
    surfaces: list[str],
    claim_passages: list[tuple[str, int | None]],
    *,
    context_chars: int = 160,
) -> tuple[str, int]:
    """The part of the page a KG hit is ABOUT, and where it sits (#4669).

    Daniel: "for library search, we should really be showing the RELEVANT
    PARTS of the page, not just the keyword." A KG-leg row used to carry
    ``page_content[:500]`` — the top of the page, which is where the match
    is not — so an entity hit rendered the document's opening line, or the
    entity's own name, and the reader had to open the page to find out why it
    was returned at all. The claim leg has always shown a sentence; this
    brings the entity leg to parity.

    Evidence, best first:

    1. A CLAIM'S VERBATIM QUOTE. Since the grounding contract (#4666) a
       claim's ``source_text`` is a span of the page, recorded with the
       character offset where it was found — so it is both the right sentence
       and already anchored. Nothing to search for.
    2. THE MENTION ITSELF. Failing that, locate the entity's surface form in
       the transcript and take the text around it. Whole-word, accent-folded
       (the same fold search matches with), so "Bazán" finds "bazan" and
       "cat" does not find "cattle".
    3. The page's opening, unchanged — the old behaviour, and honestly the
       best available when neither the KG nor the transcript can say where
       the match is.

    Returns ``(passage, char_start)``. ``char_start`` is the passage's offset
    in the document, which the row's excerpt anchor rides so click-through
    lands on the passage rather than the top of the page.
    """
    for passage, char_start in claim_passages:
        text = (passage or "").strip()
        if not text:
            continue
        if isinstance(char_start, int) and char_start >= 0:
            return text, char_start
        # A quote with no recorded offset can still be located, and an
        # anchored passage is worth the one scan.
        found = page_content.find(text)
        return text, max(0, found)

    if page_content:
        folded_page, index_map = _fold_with_index(page_content)
        padded = f" {folded_page} "
        for surface in surfaces:
            folded_surface = _fold_for_search(surface or "")
            if len(folded_surface) < 3:
                continue
            at = padded.find(f" {folded_surface} ")
            if at < 0:
                continue
            # `padded` is one character ahead of `folded_page`; the +1 that
            # skips the leading space is the same one that lands on the word.
            folded_index = at
            if folded_index >= len(index_map):
                continue
            start = index_map[folded_index]
            end_folded = min(len(index_map) - 1, folded_index + len(folded_surface))
            end = index_map[end_folded]
            window_start = max(0, start - context_chars)
            window_end = min(len(page_content), end + context_chars)
            return page_content[window_start:window_end], window_start

    return page_content[:500], 0


# Every match on a page rides `transcript_excerpts` — the Reader lights each
# one (#5466), so a cap of 3 left the 4th+ occurrence dark (#5473). The row's
# snippet is still the FIRST excerpt (`_search_result_preview`) and ranking
# never reads this list.
# ponytail: 500 is a ceiling for pathological pages (a 10,000-hit page would
# otherwise ship 10,000 excerpts per row), not a ranking; raise it if a real
# page needs more lit.
PAGE_HIT_CEILING = 500


def _build_transcript_excerpts(
    document_id: str,
    content: str,
    query: str,
    *,
    context_chars: int = 80,
    max_excerpts: int = PAGE_HIT_CEILING,
    content_offset: int = 0,
) -> list[SearchExcerpt]:
    """Build anchored snippets from the already-indexed search text.

    One excerpt per match on the page, up to ``PAGE_HIT_CEILING`` (#5473):
    the list is the page's highlight set, not a ranking.

    This deliberately consumes the content returned by the search layer
    (LanceDB rows / merged result content), not a fresh document lookup.

    ``content_offset`` (2026-09-02): for a SEMANTIC hit, ``content`` is the
    matched PASSAGE, whose row carries its char_start in the document. The
    anchors used to claim document chars 0–N for a passage that sits
    mid-document — so the reader scrolled to the top of the page and the
    excerpt read as an arbitrary opening line rather than the match.
    """
    if not content:
        return []

    folded_content, index_map = _fold_with_index(content)
    spans: list[tuple[int, int]] = []
    for term in _search_match_terms(query):
        start_at = 0
        while len(spans) < max_excerpts:
            folded_start = folded_content.find(term, start_at)
            if folded_start < 0:
                break
            folded_end = folded_start + len(term)
            match_start = index_map[folded_start]
            match_end = index_map[folded_end - 1] + 1
            if not any(match_start < end and match_end > start for start, end in spans):
                spans.append((match_start, match_end))
            start_at = folded_end
        if len(spans) >= max_excerpts:
            break

    if not spans:
        preview_end = min(len(content), context_chars * 2)
        return [
            SearchExcerpt(
                text=content[:preview_end],
                char_start=content_offset,
                char_end=content_offset + preview_end,
                match_start=None,
                match_end=None,
                anchor=SearchAnchor(
                    document_id=document_id,
                    char_start=content_offset,
                    char_end=content_offset + preview_end,
                ),
            )
        ]

    excerpts: list[SearchExcerpt] = []
    for match_start, match_end in spans[:max_excerpts]:
        excerpt_start = max(0, match_start - context_chars)
        excerpt_end = min(len(content), match_end + context_chars)
        excerpts.append(
            SearchExcerpt(
                text=content[excerpt_start:excerpt_end],
                char_start=content_offset + excerpt_start,
                char_end=content_offset + excerpt_end,
                match_start=content_offset + match_start,
                match_end=content_offset + match_end,
                anchor=SearchAnchor(
                    document_id=document_id,
                    char_start=content_offset + match_start,
                    char_end=content_offset + match_end,
                ),
            )
        )
    return excerpts


def _search_result_preview(
    content: str,
    excerpts: list[SearchExcerpt],
    *,
    max_chars: int = 200,
) -> str:
    """Prefer the first actual match excerpt over the raw leading content preview."""
    for excerpt in excerpts:
        if excerpt.match_start is not None and excerpt.match_end is not None:
            return excerpt.text
    return content[:max_chars] + "..." if len(content) > max_chars else content


@dataclass(frozen=True)
class EmbedOutcome:
    """Why an embedding attempt succeeded or did not (#4395).

    ``Database.embed`` returned a bare ``bool`` and every caller discarded it,
    so three very different situations were indistinguishable:

    * the document has no embeddable text — a legitimate skip;
    * passage splitting produced nothing — a data problem;
    * the embedding model could not be loaded — a BROKEN LIBRARY, where every
      subsequent document will fail the same way and search silently degrades
      to nothing.

    All three logged one warning per document and returned ``False``. On a
    large import that is thousands of lines nobody reads, which is how a
    library reached 669 documents with text and 12 embeddings without anything
    saying so.

    Carrying the reason is what lets a caller count causes and report them —
    "620 embedded, 49 skipped (no text)" is a fact a user can act on;
    "620 embedded, 49 failed: model unavailable" is a different fact needing a
    different action.
    """

    embedded: bool
    document_id: str | None = None
    reason: str | None = None
    error: str | None = None

    #: Reasons that mean the LIBRARY is broken rather than this document being
    #: unsuitable. A run seeing these should stop and say so, not continue
    #: producing an unembedded corpus.
    INFRASTRUCTURE_REASONS = ("embedding_failed", "embedder_unavailable", "memory_short")

    @property
    def is_infrastructure_failure(self) -> bool:
        return self.reason in self.INFRASTRUCTURE_REASONS

    def __bool__(self) -> bool:
        # `if db.embed(doc):` keeps reading "was it embedded?"; the reason rides along.
        return self.embedded



def _opening_caller() -> str:
    """The first frame outside the database layer: who asked for this transaction."""
    import traceback

    for frame in reversed(traceback.extract_stack(limit=16)[:-2]):
        path = frame.filename.replace("\\", "/")
        if "/fichero_server/db/" not in path and "/contextlib.py" not in path:
            return f"{path.rsplit('/fichero_server/', 1)[-1]}:{frame.lineno} {frame.name}"
    return "unknown"


_REPAIR_LOCKS: dict[str, threading.Lock] = {}
_REPAIRED_THIS_RUN: set[str] = set()
_REPAIR_LOCKS_GUARD = threading.Lock()


def _repair_lock(path: str) -> threading.Lock:
    """The one lock a library's index repair runs under (`Database._repair_indexes_once`)."""
    with _REPAIR_LOCKS_GUARD:
        return _REPAIR_LOCKS.setdefault(path, threading.Lock())

#: Set by `Database.reading_committed`: a ContextVar, so the worker threads a poll hands its reads to
#: (`asyncio.to_thread` copies the context) read committed too.
_COMMITTED_READS: ContextVar[bool] = ContextVar("committed_reads", default=False)


def committed(db: Any) -> Any:
    """The library's committed reads (`Database.reading_committed`): a poll that answers under a held writer with what
    was committed (#6178). A stand-in library without them reads as it does."""
    reading = getattr(db, "reading_committed", None)
    return reading() if reading else nullcontext()


def read_committed(db: Any, fn: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
    """`fn(*args)` under `committed(db)`."""
    with committed(db):
        return fn(*args, **kwargs)


def get_read(db: Any, model: Any, id: str) -> Any:
    """`db.get(model, id)`, a read: under a caller's `committed(db)`, of what was committed (#6178)."""
    reads = getattr(db, "_reads_committed_now", None)
    return db.get_committed(model, id) if reads is not None and reads() else db.get(model, id)


def query_read(db: Any, model: Any, **filters: Any) -> list[Any]:
    """`db.query(model, **filters)`, a read: under a caller's `committed(db)`, of what was committed (#6178)."""
    reads = getattr(db, "_reads_committed_now", None)
    return db.query_committed(model, **filters) if reads is not None and reads() else db.query(model, **filters)


class Database(DatabaseEmbeddingMixin):
    """Simple Pythonic wrapper for DuckDB + LanceDB."""

    def __init__(self, path: str | Path | None = None):
        """
        Initialize database connection.

        Args:
            path: Path to database file. Defaults to ~/Library/Application Support/com.fichero.fichero/library.duckdb
        """
        if path is None:
            from fichero_server.db.storage import settings

            path = settings.db_path
        else:
            path = Path(path)

        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        # A WAL left by a session that died is replayed, and its indexes rebuilt, inside
        # `connect_utc` (#5644).
        self.conn = self._connect()
        self.duck = self.conn  # Alias used by ActionStore and other direct SQL callers
        self._lance_path = path.parent / "vectors"
        self._lance_db = None  # Lazy init
        self._embedder = None  # Lazy init
        self._embedding_model_name = None
        self._tables_created: set[str] = set()
        #: (table, column) for each column this instance added to a table that already existed.
        self._columns_added: set[tuple[str, str]] = set()
        self._lock = threading.RLock()
        self._transaction_gate = threading.RLock()
        self._tx_state = threading.local()
        #: The transaction open on this connection now, if any: (monotonic start, thread name, the
        #: caller that opened it). Transactions are serialised by the gate, so there is at most one.
        #: Read by whatever has to wait for it (a snapshot, #5185) to say WHO it is waiting for.
        self._open_transaction: tuple[float, str, str] | None = None
        # Dedicated READ connection for latency-critical GET paths (#4523).
        # conn.cursor() is a second DuckDB connection over the same database
        # instance: it reads last-COMMITTED state under MVCC and never queues
        # on _transaction_gate, so a thumbnail lookup answers in milliseconds
        # while an ingest writer holds the gate for a long transaction.
        # Lazily created (and recreated after invalidation) in get_committed.
        self._read_conn = None
        self._read_lock = threading.RLock()
        # LanceDB writes get their own lock (perf audit 2026-08-19): holding
        # the DuckDB connection lock across table.add()/optimize() made every
        # embedding append — and the periodic compaction — block unrelated
        # DuckDB reads for seconds during imports.
        self._lance_lock = threading.RLock()
        # Per-table count of LanceDB appends since the last compaction. Drives
        # the bounded auto-compaction trigger in save_vectors (#2542).
        self._vector_append_counts: dict[str, int] = {}
        # #4983 phase 1: schema-migration failures recorded here (atomic
        # rollback + ERROR log happen in `_run_atomic_migration`; the
        # library still opens). ONE list shared by every migration this
        # `__init__` runs AND by `DatabaseManager.get_database`'s own batch
        # (it appends to this SAME instance's list) — a failure looks the
        # same from either caller. Surfaced at `GET /api/health`.
        self.migration_failures: list = []
        # One open's migrations at a time per library file (#6220): two opens at once (two embed
        # threads each making the worker Database) both made idx_documents_parent_id in the same
        # moment, and one rolled back on a catalog write-write conflict. The second open waits,
        # then finds every step done.
        with _open_migrations_lock(path):
            self._run_open_migrations()

    def _run_open_migrations(self) -> None:
        """The open-time repair, migrations and steps; under `_open_migrations_lock` (#6220)."""
        # Before any migration writes: a migration's UPDATE on a row a stale index cannot find is
        # the FATAL that invalidates the whole database (#5644).
        self._repair_indexes_once()

        # Migrate tables if needed
        from fichero_server.db.migrations.schema import (
            migrate_canvas_layout_table,
            migrate_document_language_fields,
            migrate_document_table,
            migrate_workflow_table,
            migrate_saved_search_table,
            migrate_provider_refs_table,
            migrate_known_libraries_table,
            migrate_owner_opened_packages_table,
            migrate_owner_granted_folders_table,
            migrate_library_entity_types_table,
            migrate_library_identity_table,
            migrate_spatial_node_layout_fields,
            migrate_references_table,
            migrate_reference_provenance_table,
            migrate_kept_exports_table,
        )
        migrate_document_table(self.conn, self.migration_failures)
        migrate_document_language_fields(self.conn, self.migration_failures)
        migrate_workflow_table(self.conn, self.migration_failures)
        migrate_saved_search_table(self.conn, self.migration_failures)
        migrate_provider_refs_table(self.conn, self.migration_failures)
        migrate_known_libraries_table(self.conn, self.migration_failures)
        migrate_owner_opened_packages_table(self.conn, self.migration_failures)
        migrate_owner_granted_folders_table(self.conn, self.migration_failures)
        migrate_library_entity_types_table(self.conn, self.migration_failures)
        migrate_library_identity_table(self.conn, self.migration_failures)
        migrate_canvas_layout_table(self.conn, self.migration_failures)
        migrate_spatial_node_layout_fields(self.conn, self.migration_failures)
        migrate_references_table(self.conn, self.migration_failures)
        migrate_reference_provenance_table(self.conn, self.migration_failures)
        migrate_kept_exports_table(self.conn, self.migration_failures)
        # Every open-time step TIMED (#5228, maintainer: "if it ever takes more than [a moment], figure
        # out why"). A step that walks every row of a big table at every open made opening a large
        # library take 6 s, found only by profiling. Now a slow step names itself in the log.
        # NOTE: no unconditional `_seed_default_workflows_container()` here -- the container is
        # created lazily, the first time an `is_system=True` Workflow is saved
        # (`_save_workflow_document`), so a library with no default workflows has no empty node.
        self._timed_open_steps((
            self._materialize_schema,
            self._backfill_claim_object_ids,
            self._seed_builtin_document_prototypes,
            self._seed_builtin_node_classes,
            self._seed_builtin_reading_kinds,
            self._seed_builtin_link_types,
            self._migrate_authority_links_to_typed_links,
            self._backfill_claim_links_to_library_links,
            self._backfill_filed_entity_documents,
            self._backfill_note_documents,
            self._backfill_milestone_documents,
            self._backfill_saved_search_documents,
            self._backfill_spatial_room_documents,
            self._backfill_research_workspace_documents,
            self._backfill_research_plan_task_step_documents,
            self._backfill_workflow_documents,
            self._fold_batch_tables,
            self._fold_watcher_tables,
            self._fold_scheduler_tables,
            self._fold_activity_tables,
            self._apply_added_jobs_columns,
        ))
        self._checkpoint_after_migrations()

    def _checkpoint_after_migrations(self) -> None:
        """One CHECKPOINT after the open-time migrations (and a reconnect's re-run), before the library is handed out: an
        ALTER left in the WAL cannot be replayed on a table with a non-constant default, so a process killed later
        would leave a library that never opens again (#8041). A write in flight on another connection delays it about
        2 s, then the open succeeds with a warning. DuckDB 1.5.6 forgets a checkpointing session's `nextval` values
        unless a catalog write follows (test_segment_migration). Inside a transaction it waits for the outermost commit."""
        self.add_after_commit_hook(self._checkpoint_now)

    def _checkpoint_now(self) -> None:
        from fichero_server.core.duckdb_session import checkpoint_tolerating_writers

        if checkpoint_tolerating_writers(self.conn, f"library {self.path}"):
            self.conn.execute("CREATE VIEW _wal_marker AS SELECT 1")
            self.conn.execute("DROP VIEW _wal_marker")

    #: An open-time step slower than this is logged as a warning, named (#5228).
    SLOW_OPEN_STEP_SECONDS = 0.5

    def _timed_open_steps(self, steps) -> None:
        """Run the open-time steps in order, timing each; a slow one is named in a warning."""
        import time as _time

        total_start = _time.monotonic()
        for step in steps:
            start = _time.monotonic()
            step()
            took = _time.monotonic() - start
            if took > self.SLOW_OPEN_STEP_SECONDS:
                logger.warning(
                    "slow library open step %s took %.2fs on %s -- it should not grow with the library (#5228)",
                    step.__name__, took, self.path,
                )
        total = _time.monotonic() - total_start
        logger.info("library open steps took %.2fs on %s", total, self.path)

    def _connect(self) -> duckdb.DuckDBPyConnection:
        """Open a DuckDB connection for this library path."""
        try:
            return connect_utc(str(self.path))
        except duckdb.Error as exc:
            if self._is_lock_error(exc):
                raise RuntimeError(
                    "Library already open by another Fichero engine process. "
                    "Only one engine may hold a library read-write. "
                    f"Close the other process before opening {self.path}."
                ) from exc
            raise

    #: Records that the old batch tables' rows were copied into the batch models' tables and checked (#5645).
    BATCH_TABLES_FOLDED_SETTING = "batch_tables_folded_5645"
    #: The same for the file watcher's `file_triggers` and `trigger_executions` (#5645).
    WATCHER_TABLES_FOLDED_SETTING = "watcher_tables_folded_5645"
    #: The same for the scheduler's `schedules` and `schedule_runs` (#5645).
    SCHEDULER_TABLES_FOLDED_SETTING = "scheduler_tables_folded_5645"
    #: The same for the activity store's `activities` and `workflow_runs` (#5645).
    ACTIVITY_TABLES_FOLDED_SETTING = "activity_tables_folded_5645"
    #: Rows copied to a transaction when the activity store folds: a run carries its code and log, and a library can
    #: hold tens of thousands (#5645: a fold holds one chunk's rows, never the whole history).
    ACTIVITY_FOLD_CHUNK = 500

    def _fold_old_store(self, name: str, setting: str, copies: list[tuple[str, Any, str, str]], *,
                        chunk: int | None = None) -> None:
        """Copy one store's rows from the tables it made by hand into its models' tables, once (#5645,
        `source.store.one-managed-database`). `copies`: for each old table, the INSERT that copies the rows the new
        table lacks (by the old key, so a copy cut short finishes at the next open without doubling) and the count
        of old keys still missing after it (the INSERT may be a function that makes it, called only when the old
        table is there to fold). Only when none is missing is the fold recorded (`setting`), so a row the
        store deletes later is never copied back. The old tables are kept, untouched. A failed copy or check rolls
        back, is a migration failure (`/api/health`), and is tried again at the next open. Runs on the managed
        connection, after `connect_utc` rebuilt any index a crashed session's WAL replay left stale (#5644).

        Each copy's fourth part counts the old table's rows made after a time (the fold's record): an older engine,
        opened on the library after the fold, writes the old tables. Downgrading is not supported, and those rows are
        NOT copied: the store deletes from its new tables only, so a key the new tables lack may be a row deleted
        since the fold, and an older engine also changes rows the new tables already hold (a status, an end), so a
        partial re-copy would splice two histories. They are said instead: a warning in the log and on `/api/health`
        (`migration_failures`), naming how many, for a person to decide (review of ceafc0a9a)."""
        conn = self.conn
        wanted = [table for table, _copy, _missing, _newer in copies]
        marks = ", ".join("?" for _ in wanted)
        old = {row[0] for row in conn.execute(
            f"SELECT table_name FROM duckdb_tables() WHERE table_name IN ({marks})", wanted).fetchall()}
        if not old:
            return  # a library made after the fold, or one that never used the store: nothing to copy
        folded = fetch_one(conn.execute("SELECT updated_at FROM librarysettings WHERE id = ?", [setting]))
        if folded:
            self._say_older_engine_rows(name, folded[0], [(t, newer_sql) for t, _c, _m, newer_sql in copies if t in old])
            return
        from fichero_server.db.migrations.schema import _run_atomic_migration

        copies = [(t, c() if callable(c) and t in old else c, m, n) for t, c, m, n in copies]
        if chunk:
            # A big store (a library's run history) is copied `chunk` rows to a transaction, so a fold never holds
            # every row at once; each chunk is the anti-join's next rows, so a fold cut short resumes where it was.
            # The check and the record below are then one transaction, as for every store (#5645).
            for table, copy_sql, _missing, _newer in copies:
                if table not in old:
                    continue
                copied = [chunk]
                while copied[0]:
                    copied[0] = 0
                    failures = len(self.migration_failures)

                    def _chunk(table=table, copy_sql=copy_sql) -> None:
                        row = fetch_one(conn.execute(f"{copy_sql} LIMIT {chunk}"))
                        copied[0] = row[0] if row else 0

                    _run_atomic_migration(conn, f"fold_{name}_tables_5645", _chunk, self.migration_failures)
                    if len(self.migration_failures) > failures:
                        return  # said on /api/health; the next open goes on from here

        # After the chunks every row is already copied, so these INSERTs copy nothing; they are what makes an unchunked
        # fold, and here they keep the check and the record in one transaction with a last look at the old tables.
        def _copy() -> None:
            for table, copy_sql, _missing, _newer in copies:
                if table in old:
                    conn.execute(copy_sql)
            missing = sum(fetch_one(conn.execute(missing_sql))[0]
                          for table, _c, missing_sql, _n in copies if table in old)
            if missing:
                raise RuntimeError(f"{missing} rows of the old {name} tables were not found after the copy")
            conn.execute("INSERT INTO librarysettings (id, value, updated_at) VALUES (?, '1', now())", [setting])

        _run_atomic_migration(conn, f"fold_{name}_tables_5645", _copy, self.migration_failures)

    def _say_older_engine_rows(self, name: str, folded_at: Any, checks: list[tuple[str, str]]) -> None:
        """Say how many rows an older Fichero wrote to a store's old tables after the fold (each check reads its own
        table only). A report, never a reason to refuse opening the library: a check that fails is itself said, on
        `/api/health`, and the open goes on (review of 0027c586c)."""
        from fichero_server.db.migrations.schema import MigrationFailure

        newer = 0
        for table, newer_sql in checks:
            try:
                newer += fetch_one(self.conn.execute(newer_sql, [folded_at]))[0]
            except duckdb.Error as exc:
                said = f"could not check the old {table} table for rows an older Fichero wrote: {exc}"
                logger.warning("%s: %s", self.path, said)
                self.migration_failures.append(MigrationFailure(
                    migration=f"fold_{name}_tables_5645", error_type="OlderEngineCheckFailed", message=said,
                    occurred_at=utc_now()))
        if newer:
            said = (f"{newer} rows were written to the old {name} tables by an older Fichero after this library "
                    "was converted; they are kept there and not shown (downgrading is not supported)")
            logger.warning("%s: %s", self.path, said)
            self.migration_failures.append(MigrationFailure(
                migration=f"fold_{name}_tables_5645", error_type="WrittenByAnOlderEngine", message=said,
                occurred_at=utc_now()))

    def _fold_batch_tables(self) -> None:
        """The batch store's `batches` and `batch_items` into `BatchRecord` and `BatchItemRecord` (#5645).

        `batch_progress_snapshots` is deliberately not folded: the old store made it and never wrote a row (progress is
        worked out from the items), so there is nothing to keep. An item whose batch row is gone (an orphan an older
        build left) is copied as it is, not dropped: deciding it is garbage is not a migration's to make."""
        self._fold_old_store("batch", self.BATCH_TABLES_FOLDED_SETTING, [
            ("batches",
             "INSERT INTO batchrecords (id, workflow_id, status, max_concurrent, created_at, started_at, completed_at, "
             "error_message) SELECT b.batch_id, b.workflow_id, b.status, COALESCE(b.max_concurrent, 5), b.created_at, "
             "b.started_at, b.completed_at, b.error_message FROM batches b "
             "WHERE b.batch_id NOT IN (SELECT id FROM batchrecords)",
             "SELECT count(*) FROM batches WHERE batch_id NOT IN (SELECT id FROM batchrecords)",
             "SELECT count(*) FROM batches WHERE created_at > ?"),
            ("batch_items",
             "INSERT INTO batchitemrecords (id, batch_id, thread_id, item_index, inputs, status, error, started_at, "
             "completed_at) SELECT i.batch_id || ':' || i.thread_id, i.batch_id, i.thread_id, i.item_index, i.inputs, "
             "i.status, i.error, i.started_at, i.completed_at FROM batch_items i "
             "WHERE i.batch_id || ':' || i.thread_id NOT IN (SELECT id FROM batchitemrecords)",
             "SELECT count(*) FROM batch_items WHERE batch_id || ':' || thread_id NOT IN "
             "(SELECT id FROM batchitemrecords)",
             # Its own table only (review): a JOIN to `batches` raised when that table was gone after the fold.
             "SELECT count(*) FROM batch_items WHERE COALESCE(completed_at, started_at) > ?"),
        ])

    def _fold_watcher_tables(self) -> None:
        """The file watcher's `file_triggers` and `trigger_executions` into `FileTriggerRecord` and
        `TriggerExecutionRecord` (#5645). The old table's defaults fill a column an older row left empty."""
        self._fold_old_store("watcher", self.WATCHER_TABLES_FOLDED_SETTING, [
            ("file_triggers",
             "INSERT INTO filetriggerrecords (id, name, workflow_id, watch_path, recursive, events, filter_mode, "
             "filter_pattern, filter_extensions, exclude_patterns, debounce_seconds, batch_delay_seconds, "
             "inputs_template, status, use_batch, max_concurrent, created_at, updated_at, last_triggered_at, "
             "trigger_count, error_message) SELECT t.trigger_id, t.name, t.workflow_id, t.watch_path, "
             "COALESCE(t.recursive, TRUE), COALESCE(t.events, '[\"created\"]'), COALESCE(t.filter_mode, 'glob'), "
             "t.filter_pattern, COALESCE(t.filter_extensions, '[]'), COALESCE(t.exclude_patterns, '[]'), "
             "COALESCE(t.debounce_seconds, 1.0), COALESCE(t.batch_delay_seconds, 5.0), "
             "COALESCE(t.inputs_template, '{}'), t.status, COALESCE(t.use_batch, TRUE), "
             "COALESCE(t.max_concurrent, 5), t.created_at, t.updated_at, t.last_triggered_at, "
             "COALESCE(t.trigger_count, 0), t.error_message FROM file_triggers t "
             "WHERE t.trigger_id NOT IN (SELECT id FROM filetriggerrecords)",
             "SELECT count(*) FROM file_triggers WHERE trigger_id NOT IN (SELECT id FROM filetriggerrecords)",
             "SELECT count(*) FROM file_triggers WHERE created_at > ?"),
            ("trigger_executions",
             "INSERT INTO triggerexecutionrecords (id, trigger_id, triggered_at, file_paths, batch_id, status, error, "
             "completed_at) SELECT e.execution_id, e.trigger_id, e.triggered_at, e.file_paths, e.batch_id, e.status, "
             "e.error, e.completed_at FROM trigger_executions e "
             "WHERE e.execution_id NOT IN (SELECT id FROM triggerexecutionrecords)",
             "SELECT count(*) FROM trigger_executions WHERE execution_id NOT IN "
             "(SELECT id FROM triggerexecutionrecords)",
             "SELECT count(*) FROM trigger_executions WHERE triggered_at > ?"),
        ])

    def _fold_scheduler_tables(self) -> None:
        """The scheduler's `schedules` and `schedule_runs` into `ScheduleRecord` and `ScheduleRunRecord` (#5645). The old
        table's defaults fill a column an older row left empty; a run whose schedule is gone is copied as it is."""
        self._fold_old_store("scheduler", self.SCHEDULER_TABLES_FOLDED_SETTING, [
            ("schedules",
             "INSERT INTO schedulerecords (id, name, workflow_id, schedule_type, cron_expression, interval_seconds, "
             "run_at, timezone, start_date, end_date, max_runs, inputs, status, use_batch, batch_items, "
             "max_concurrent, created_at, updated_at, last_run_at, next_run_at, run_count, error_message) "
             "SELECT s.schedule_id, s.name, s.workflow_id, s.schedule_type, s.cron_expression, s.interval_seconds, "
             "s.run_at, COALESCE(s.timezone, 'UTC'), s.start_date, s.end_date, s.max_runs, COALESCE(s.inputs, '{}'), "
             "s.status, COALESCE(s.use_batch, FALSE), COALESCE(s.batch_items, '[]'), COALESCE(s.max_concurrent, 5), "
             "s.created_at, s.updated_at, s.last_run_at, s.next_run_at, COALESCE(s.run_count, 0), s.error_message "
             "FROM schedules s WHERE s.schedule_id NOT IN (SELECT id FROM schedulerecords)",
             "SELECT count(*) FROM schedules WHERE schedule_id NOT IN (SELECT id FROM schedulerecords)",
             "SELECT count(*) FROM schedules WHERE created_at > ?"),
            ("schedule_runs",
             "INSERT INTO schedulerunrecords (id, schedule_id, started_at, completed_at, status, batch_id, error) "
             "SELECT r.run_id, r.schedule_id, r.started_at, r.completed_at, r.status, r.batch_id, r.error "
             "FROM schedule_runs r WHERE r.run_id NOT IN (SELECT id FROM schedulerunrecords)",
             "SELECT count(*) FROM schedule_runs WHERE run_id NOT IN (SELECT id FROM schedulerunrecords)",
             "SELECT count(*) FROM schedule_runs WHERE started_at > ?"),
        ])

    def _apply_added_jobs_columns(self) -> None:
        """A library made by an older release gets the columns later releases added to `jobs`, here, on the write
        connection at open (#5814), as the other idempotent migrations do; the jobs code also checks per connection."""
        if fetch_one(self.conn.execute(
            "SELECT 1 FROM information_schema.tables WHERE table_name = 'jobs'"
        )) is None:
            return  # no jobs table yet: `jobs._ensure` makes it with the columns
        from fichero_server.execution import jobs

        count = "SELECT count(*) FROM information_schema.columns WHERE table_name = 'jobs'"
        before = fetch_one(self.conn.execute(count))[0]
        jobs.apply_added_columns(self.conn.execute, str(self.path))
        if fetch_one(self.conn.execute(count))[0] > before:
            # An ALTER ... ADD COLUMN must not sit in the WAL: DuckDB cannot replay it, and a library that dies
            # before the next checkpoint then poisons every restart (the house rule, db/app.py, 2026-06-12).
            try:
                self.conn.execute("CHECKPOINT")
            except duckdb.Error as exc:
                logger.warning("%s: could not checkpoint after adding jobs columns: %s", self.path, exc)

    def _fold_activity_tables(self) -> None:
        """The activity store's `activities` and `workflow_runs` into `ActivityEventRecord` and `WorkflowRunRecord`
        (#5645), `ACTIVITY_FOLD_CHUNK` rows to a transaction. A column an older table never had (a run from before
        `run_usage`, say) is copied as NULL; an event whose run is gone is copied as it is."""
        conn = self.conn

        def columns(table: str) -> set[str]:
            return {r[0] for r in conn.execute(
                "SELECT column_name FROM information_schema.columns WHERE table_name = ?", [table]).fetchall()}

        run_fields = ("workflow_id", "workflow_name", "python_code", "execution_log", "status", "started_at",
                      "completed_at", "duration_ms", "error", "workflow_snapshot", "node_name_map",
                      "progress_timeline", "diagram_mermaid", "resolved_scope", "run_usage", "estimated_cost")

        def run_copy() -> str:
            # Called only when the old table is there and not yet folded: a new or folded library reads no columns.
            run_cols = columns("workflow_runs")
            run_select = ", ".join(("COALESCE(r.status, 'running')" if f == "status" else f"r.{f}")
                                   if f in run_cols else "NULL" for f in run_fields)
            return (f"INSERT INTO workflowrunrecords (id, {', '.join(run_fields)}) SELECT r.thread_id, {run_select} "
                    "FROM workflow_runs r WHERE r.thread_id NOT IN (SELECT id FROM workflowrunrecords)")

        self._fold_old_store("activity", self.ACTIVITY_TABLES_FOLDED_SETTING, [
            ("activities",
             "INSERT INTO activityeventrecords (id, type, level, timestamp, message, workflow_id, batch_id, thread_id, "
             "node_id, metadata, duration_ms, error) SELECT a.id, a.type, a.level, a.timestamp, a.message, "
             "a.workflow_id, a.batch_id, a.thread_id, a.node_id, a.metadata, a.duration_ms, a.error "
             "FROM activities a WHERE a.id NOT IN (SELECT id FROM activityeventrecords)",
             "SELECT count(*) FROM activities WHERE id NOT IN (SELECT id FROM activityeventrecords)",
             "SELECT count(*) FROM activities WHERE timestamp > ?"),
            ("workflow_runs",
             run_copy,
             "SELECT count(*) FROM workflow_runs WHERE thread_id NOT IN (SELECT id FROM workflowrunrecords)",
             "SELECT count(*) FROM workflow_runs WHERE started_at > ?"),
        ], chunk=self.ACTIVITY_FOLD_CHUNK)

    #: Records that this library's indexes were rebuilt once, repairing any written by a replay
    #: before the fix (#5644). A library with no settings table yet is new: nothing to repair.
    INDEXES_REPAIRED_SETTING = "indexes_rebuilt_after_wal_replay_5644"

    def _repair_indexes_once(self) -> None:
        """Rebuild the secondary indexes once for every library, repairing any a replay wrote stale
        before the fix (#5644; why, measured: `core/duckdb_session.py`'s note). After a crash the
        rebuild already happened in `connect_utc`; this is the library's own record that it is sound.

        One thread at a time per library: two embedding workers opening the same project at once
        each dropped and re-created its indexes together, and DuckDB crashed the process
        (segmentation fault in `rebuild_secondary_indexes`, M4 suite 2026-10-11).
        """
        path = str(self.path)
        if path in _REPAIRED_THIS_RUN:
            return
        with _repair_lock(path):
            if path in _REPAIRED_THIS_RUN:
                return
            self._repair_indexes_once_locked()
            # ponytail: once per process per library; the settings row keeps it across runs.
            _REPAIRED_THIS_RUN.add(path)

    def _repair_indexes_once_locked(self) -> None:
        conn = self.conn
        has_settings = bool(fetch_one(conn.execute(
            "SELECT 1 FROM duckdb_tables() WHERE table_name = 'librarysettings'"
        )))
        repaired = has_settings and bool(fetch_one(conn.execute(
            "SELECT 1 FROM librarysettings WHERE id = ?", [self.INDEXES_REPAIRED_SETTING]
        )))
        if repaired or not has_settings:
            # Repaired before, or a new library with nothing written before the fix to repair. Rebuilding
            # a new library's indexes on every open, while other threads write to it, crashed the engine.
            return
        if rebuilt_after_replay(self.path):
            failed = 0  # rebuilt moments ago in `connect_utc`; nothing stale is left to repair
        else:
            rebuilt, failed = rebuild_secondary_indexes(conn)
            if rebuilt:
                logger.warning("rebuilt %d secondary indexes on %s (one-time repair, #5644)", rebuilt, self.path)
        if failed:
            return  # a failed index is tried again next open
        try:
            conn.execute(
                "INSERT INTO librarysettings (id, value, updated_at) VALUES (?, '1', now())",
                [self.INDEXES_REPAIRED_SETTING],
            )
        except duckdb.Error as exc:
            # The record is a saving, not the repair: without it the next open repairs again.
            logger.error("could not record the index repair on %s (#5644): %s", self.path, exc)

    @staticmethod
    def _is_invalidated_error(exc: Exception) -> bool:
        message = str(exc).lower()
        return (
            "database has been invalidated" in message
            or "connection already closed" in message
        )

    @staticmethod
    def _is_write_conflict_error(exc: Exception) -> bool:
        message = str(exc).lower()
        return (
            "transactioncontext error: conflict" in message
            or "conflict on update" in message
            or "transaction conflict" in message
            or "could not serialize" in message
        )

    @staticmethod
    def _is_lock_error(exc: Exception) -> bool:
        message = str(exc).lower()
        return (
            "could not set lock on file" in message
            or "database is locked" in message
            or ("lock" in message and "duckdb" in message)
        )

    def _reconnect_after_invalidated(self) -> None:
        """Replace a DuckDB connection poisoned by a prior FatalException. Never one this Database closed: DuckDB's
        "closed" reads as invalidated, and reopening it brought a closed library back behind its holder (#6238)."""
        if self.__dict__.get("_closed_for_good"):
            logger.warning("DuckDB connection for %s was closed for good: refusing to reopen it (#6238)", self.path)
            raise duckdb.ConnectionException(f"Connection already closed: the library {self.path} was closed")
        logger.warning("DuckDB connection for %s: reopening it", self.path)
        try:
            self.conn.close()
        except Exception:
            pass
        # An invalidated database never checkpoints, so this connection replays the WAL (#5644).
        replaying = wal_left_behind(self.path)
        self.conn = self._connect()
        if replaying:
            try:
                rebuild_secondary_indexes(self.conn)
            except duckdb.Error as exc:
                # Another connection still pins the invalidated database; the schema step below
                # meets the same error and says so. The rebuild runs again at the next open.
                logger.error("indexes not rebuilt on reconnect to %s (#5644): %s", self.path, exc)
        self.duck = self.conn
        # The dedicated READ cursor was minted from the CLOSED connection. A
        # stale cursor does not always raise — it can silently keep serving
        # the old connection's snapshot, so committed reads (listings, the
        # delete cascade's descendant walk) answered from a dead world while
        # gated reads saw the live one (manifest-drop repro, 2026-08-20).
        # Drop it; the next committed read mints one from the fresh conn.
        with self._read_lock:
            self._read_conn = None
        # Table/index setup may not have run on the fresh connection in this
        # process. Force the next _ensure_table call to reconcile schema and
        # drop unsafe indexes again.
        self._tables_created.clear()
        try:
            from fichero_server.db.migrations.schema import migrate_knowledge_indices

            migrate_knowledge_indices(self.conn)
        except Exception as exc:
            logger.warning(
                "Knowledge index reconciliation after reconnect failed: %s",
                exc,
            )
        self._materialize_schema()
        self._checkpoint_after_migrations()

    def library_uuid(self) -> str | None:
        """The library's stable sync UUID, or ``None`` if not yet minted.

        Typed wrapper over `read_library_uuid` (#1876 architecture rule:
        raw `.conn` access belongs only inside the persistence layer,
        behind a typed method) -- used by the citable-reference route
        (source-model slice 4, #4922) so it never touches `db.conn`
        directly.

        Under the connection's lock, like every other read (#2508): a training
        job reads it from its own thread while requests use the same
        connection, and an unlocked read there broke the connection (#5483).
        """
        from fichero_server.db.migrations.schema import read_library_uuid

        with self._transaction_gate, self._lock:
            return read_library_uuid(self.conn)

    def next_forwarding_sequence(self) -> int:
        """The next value of `segment_forwarding_seq`, a native DuckDB
        sequence (#4922 third look): monotonic and persists across
        restarts, so `SegmentForwarding.sequence` orders notes about one
        id correctly even when two are written in the same microsecond --
        `created_at` alone cannot. Under the shared lock like any other
        statement (`_execute`), so two concurrent writers never get the
        same value.
        """
        row = self._execute(
            "SELECT nextval('segment_forwarding_seq')", fetch="one",
        )
        return int(row[0])

    def _all_schema_models(self) -> tuple[type[BaseModel], ...]:
        from fichero_server.models.batches import BatchItemRecord, BatchRecord
        from fichero_server.models.file_triggers import FileTriggerRecord, TriggerExecutionRecord
        from fichero_server.models.schedules import ScheduleRecord, ScheduleRunRecord
        from fichero_server.models.activity_records import (
            ActivityEventRecord,
            WorkflowRunLogLine,
            WorkflowRunRecord,
        )
        from fichero_server.models.hermeneutics import (
            HermeneuticCircleState,
            Interpretation,
            InterpretiveFramework,
            PatternInstance,
        )
        from fichero_server.db.migrations.runner import MigrationRunRecord
        from fichero_server.models.knowledge import (
            AuthoritySnapshot,
            EntityMergeAudit,
            KnowledgeGraphInclusion,
            KnowledgePredictionReview,
            LibrarySetting,
            NoteLink,
            Annotation,
            BookStructureNode,
            ClaimMergeAudit,
            ClaimSuppressionRule,
            ClassificationValue,
            DocumentCitation,
            EntityMatchCandidate,
            EntityResolutionRule,
            KnowledgeClaim,
            KnowledgeClaimLink,
            KnowledgeEntity,
            KnowledgePredictionRun,
            LibraryEntityType,
            LibraryItemLink,
            Milestone,
            MutationLog,
            Note as KnowledgeNote,
            Project,
            ProjectInclusion,
            Reference,
            ReferenceProvenance,
        )
        from fichero_server.models.conversion import ConversionRun
        from fichero_server.models.typed_links import LibraryLinkType, TypedLink
        from fichero_server.models.reading_orders import ReadingOrder, ReadingOrderEntry
        from fichero_server.models.source_declarations import LibraryScript
        from fichero_server.models.editorial import EditorialFact
        from fichero_server.models.kg_comments import KgComment
        from fichero_server.models.hands import Hand, HandAttribution
        from fichero_server.models.letterforms import Allograph, LetterformDescription
        from fichero_server.models.checking import CheckVerdict
        from fichero_server.models.campaigns import Campaign, CampaignMembership, ReadingCampaigns
        from fichero_server.models.rights import RightsRecord
        from fichero_server.models.signs import DeclaredSign
        from fichero_server.models.readings import LibraryReadingLevel
        from fichero_server.models.transfer import TransferRecord
        from fichero_server.models import (
            ActionAudit,
            AgentNote,
            Artifact,
            ContentRepresentation,
            ContentRepresentationRevision,
            Conversation,
            ConvertedBoxOrigin,
            Document,
            LibraryReadingKind,
            ReadingChoice,
            DocumentNote,
            ImageEditChain,
            KnownLibrary,
            ProviderRef,
            Run,
            SavedSearch,
            Segment,
            SegmentCarry,
            SegmentForwarding,
            SegmentMatch,
            SegmentPass,
            SegmentPassChoice,
            PageLineMap,
            Rendition,
            SegmentVersion,
            Trace,
            Workflow,
        )
        from fichero_server.models.research import (
            ResearchChecklist,
            ResearchNote,
            ResearchPlan,
            ResearchProject,
            ResearchStep,
            ResearchTask,
            SearchSource,
        )
        from fichero_server.models.canvas import (
            CanvasLayout,
            CanvasItem,
            SpatialConnection,
            SpatialNode,
            SpatialRoom,
            SpatialViewport,
        )

        return (
            ActionAudit,
            AgentNote,
            Annotation,
            Artifact,
            BookStructureNode,
            CanvasLayout,
            CanvasItem,
            ClaimMergeAudit,
            ClaimSuppressionRule,
            ClassificationValue,
            # Source-model slice 8 (#4934): registered here, BEFORE `Segment`
            # below, for two reasons. The tuple's order is the order
            # `_materialize_schema` reconciles in, and `migrate_segment_indices`
            # fires once `segments` exists -- so the reading table's new
            # `segment_id` column must already be there, or its index silently
            # fails to build and every derived page text is a table scan per
            # line. And a reading's new columns are meant to ARRIVE ON OPEN, as
            # the build notes say, not on whatever write happens to come first.
            ContentRepresentation,
            ContentRepresentationRevision,
            # Source-model slice 8b (#4924): the conversion report. Registered
            # so its table is there at open like every other one -- and so
            # Guard 1 (#5056) covers it, which is the point of having found the
            # three that were missing. Nothing at open needs it, so its
            # position here is not load-bearing the way the two above are; it
            # sits with them because a reader looking for the source-model
            # tables should find them together.
            ConversionRun,
            Conversation,
            Document,
            # Source-model slice 8 (#4934), and ordered for the same reason as
            # the two above: slice 6 writes these rows at a page's first edit,
            # and slice 8 is the first thing to READ them per page
            # (`resolve_working_pass`). It sits BEFORE `Segment` because
            # `migrate_segment_indices` fires the moment `segments` and
            # `segment_passes` both exist -- MID-ITERATION -- so a table
            # registered after `SegmentPass` gets its index only on the SECOND
            # open of the library. Alphabetical order would put it beside
            # `SegmentPass` and quietly cost every first open its index.
            SegmentPassChoice,
            DocumentCitation,
            DocumentNote,
            EntityMatchCandidate,
            EntityResolutionRule,
            HermeneuticCircleState,
            ImageEditChain,
            Interpretation,
            InterpretiveFramework,
            KnownLibrary,
            KnowledgeClaim,
            KnowledgeClaimLink,
            KnowledgeEntity,
            KnowledgeNote,
            KnowledgePredictionRun,
            LibraryEntityType,
            LibraryItemLink,
            # Source-model slice 9 (#4938): a project's declared scripts.
            # Position here is NOT load-bearing, unlike the slice-8 entries
            # above: nothing at open reads this table and it carries no index
            # on another table's column. It sits with the other Library*
            # vocabulary tables so a reader finds them together.
            LibraryScript,
            # Slice 14 (#4935, #4953) and slice 9's signs (#4939): source-model records that were
            # created on first save and so missed the open-time schema (found sweeping after the
            # lead's review of PageLineMap). Declared, so a library gains them when it opens.
            DeclaredSign,
            EditorialFact,
            KgComment,
            Hand,
            HandAttribution,
            Allograph,
            LetterformDescription,
            # `source.check.*` (#5404): a checker's verdicts, beside the proposals they check.
            CheckVerdict,
            Campaign,
            CampaignMembership,
            ReadingCampaigns,
            RightsRecord,
            # Source-model slice 10 (#4930): named reading orders. Registered so
            # the tables arrive at open like every other one; nothing at open
            # reads them, so the position here is not load-bearing.
            ReadingOrder,
            ReadingOrderEntry,
            # Source-model slice 10 (#4931): the one typed link and its
            # vocabulary. The vocabulary table must exist before
            # `_seed_builtin_link_types` runs at open, which is what registering
            # it here guarantees -- `_ensure_table` creates it in this order.
            LibraryLinkType,
            TypedLink,
            LibraryReadingKind,
            LibraryReadingLevel,
            Milestone,
            MutationLog,
            PatternInstance,
            ReadingChoice,
            Project,
            ProjectInclusion,
            ProviderRef,
            Reference,
            ReferenceProvenance,
            ResearchChecklist,
            ResearchNote,
            ResearchPlan,
            ResearchProject,
            ResearchStep,
            ResearchTask,
            Run,
            SavedSearch,
            SearchSource,
            # Source-model slice 3 (#4921), slice 4 (#4922) and slice 5
            # (#4923): registered here so the empty tables and their
            # indexes arrive at OPEN (`_materialize_schema`) with every
            # other table -- schema on open, data on first edit, never a
            # side effect of a GET.
            Segment,
            SegmentCarry,
            SegmentForwarding,
            SegmentMatch,
            SegmentVersion,
            SegmentPass,
            # The Reader's line map, stored beside `Document.page_content` by the page-text cache
            # (3c part c). Declared so an existing library gains the table when it opens, not on
            # the first refresh that happens to write one.
            PageLineMap,
            SpatialConnection,
            SpatialNode,
            SpatialRoom,
            SpatialViewport,
            Trace,
            Workflow,
            # #5178: tables that were created on FIRST SAVE instead of declared, found by
            # archive's sweep and pinned by `test_every_used_model_is_declared.py`: an undeclared
            # table bypasses the schema, migration, snapshot and export walkers. Declared, an
            # existing library gains each on open. (`SourceSupport`, also listed, is not a row:
            # it is embedded in an entity's `source_supports` and has no table to declare.)
            AuthoritySnapshot,
            EntityMergeAudit,
            KnowledgeGraphInclusion,
            KnowledgePredictionReview,
            LibrarySetting,
            MigrationRunRecord,
            NoteLink,
            Rendition,
            # #5066: where each converted box was, its own record (not the result's block).
            ConvertedBoxOrigin,
            # #5657: a transfer between projects, its record in each project (the journal undo reads).
            TransferRecord,
            # #5645: the batch store, folded onto this one managed Database (was `batches`, `batch_items`).
            BatchRecord,
            BatchItemRecord,
            # #5645: the file watcher's store (was `file_triggers`, `trigger_executions`).
            FileTriggerRecord,
            TriggerExecutionRecord,
            # #5645: the scheduler's store (was `schedules`, `schedule_runs`).
            ScheduleRecord,
            ScheduleRunRecord,
            # #5645: the activity store (was `activities`, `workflow_runs`).
            ActivityEventRecord,
            WorkflowRunRecord,
            # #5711: a run's log, one row per line.
            WorkflowRunLogLine,
        )

    def _materialize_schema(self) -> None:
        """Create and reconcile all persisted tables/columns eagerly."""
        # One read of the tables there are: a table this pass creates has every column at its type already, so it
        # skips the column read and the widening (a fresh library paid three statements a table: #6221).
        try:
            preexisting = {str(row[0]).lower() for row in self.conn.execute("SELECT table_name FROM duckdb_tables()").fetchall()}
        except duckdb.Error:
            preexisting = None
        for model in self._all_schema_models():
            self._tables_created.discard(self._table_name(model))
            self._ensure_table(model, preexisting=preexisting)

    def _execute(self, sql: str, params: Any | None = None, fetch: str | None = None, *, committed: bool = False):
        """Execute SQL, retrying bounded DuckDB transient write conflicts.

        When ``fetch`` is ``"all"`` or ``"one"`` the fetch happens INSIDE the
        lock, so a SELECT's rows are materialized before another thread can use
        the one shared connection (#2508). ``fetch=None`` returns the raw cursor
        (legacy in-method callers that fetch immediately under their own lock).
        """
        if fetch is not None and committed and self._reads_committed_now():
            rows, _columns = self._read_fetch_with_columns(sql, params)
            return rows if fetch == "all" else (rows[0] if rows else None)
        self._ensure_transaction_started()
        with self._transaction_gate:
            with self._lock:
                for attempt in range(_DUCKDB_WRITE_CONFLICT_RETRIES + 1):
                    try:
                        with watch_statement(sql):
                            cur = (
                                self.conn.execute(sql)
                                if params is None
                                else self.conn.execute(sql, params)
                            )
                            if fetch == "all":
                                result = cur.fetchall()
                            elif fetch == "one":
                                result = fetch_one(cur)
                            else:
                                result = cur
                        if volume_dropped.is_down(self.path):
                            volume_dropped.recovered(self.path)
                        return result
                    except duckdb.Error as exc:
                        if (down := volume_dropped.classify(self.path, exc)) is not None:
                            raise down from exc
                        if self._is_invalidated_error(exc):
                            # The cause, always (#5644): "invalidated" also means "closed", and a
                            # FATAL behind it went unseen for weeks without its own words here.
                            logger.warning(
                                "DuckDB connection for %s was invalidated; see the next line for what was done: %s",
                                self.path, str(exc).splitlines()[0][:300],
                            )
                            self._reconnect_after_invalidated()
                            continue
                        if not self._is_write_conflict_error(exc):
                            raise
                        if attempt >= _DUCKDB_WRITE_CONFLICT_RETRIES:
                            raise RuntimeError(
                                "DuckDB write conflict did not resolve after "
                                f"{_DUCKDB_WRITE_CONFLICT_RETRIES} retries for {self.path}. "
                                "The library is receiving concurrent writes; retry the operation."
                            ) from exc
                        delay = _DUCKDB_WRITE_CONFLICT_BACKOFF_SECONDS * (attempt + 1)
                        logger.warning(
                            "DuckDB write conflict for %s; retrying in %.3fs (%s/%s)",
                            self.path,
                            delay,
                            attempt + 1,
                            _DUCKDB_WRITE_CONFLICT_RETRIES,
                        )
                        time.sleep(delay)
                raise RuntimeError("DuckDB execution retry loop exited unexpectedly")

    # =========================================================================
    # Direct-SQL seam for the store modules (#2508)
    # -------------------------------------------------------------------------
    # The action/cache/checkpoint/activity/scheduler/task stores run raw SQL.
    # Under the single shared connection (#2508) every such statement MUST be
    # serialized on this Database's lock. These helpers are the only sanctioned
    # way for those stores to touch SQL — they replace ``db.duck.execute(...)``
    # (which ran outside the lock). The fetch happens INSIDE the lock so a
    # SELECT's rows are materialized before another thread can use the
    # connection. No new SQL — same statements, now serialized.
    # =========================================================================

    def execute(self, sql: str, params: Any | None = None):
        """Run a statement for its side effect (DDL/DML), serialized on the
        shared lock. Returns the cursor; do NOT fetch off it lazily — use
        ``execute_fetchall`` / ``execute_fetchone`` when you need rows."""
        return self._execute(sql, params)

    def execute_fetchall(self, sql: str, params: Any | None = None, *, committed: bool = False) -> list:
        """Execute + ``fetchall`` atomically under the lock (#2508). ``committed``: this is a read, and under a
        caller's `reading_committed` it reads what was committed (#6178)."""
        return self._execute(sql, params, fetch="all", committed=committed)

    def page_paths(self) -> list[tuple[str, str]]:
        """(id, recorded path) of every live page that records a path, folders left out: the two columns the
        missing-originals check needs, without reading whole documents (#6828)."""
        return self.execute_fetchall(
            "SELECT id, path FROM documents WHERE deleted_at IS NULL AND doc_type <> 'folder' AND path IS NOT NULL"
        )

    def execute_fetchone(self, sql: str, params: Any | None = None, *, committed: bool = False):
        """Execute + ``fetchone`` atomically under the lock (#2508); ``committed`` as `execute_fetchall`."""
        return self._execute(sql, params, fetch="one", committed=committed)

    # Restricts a dedup query to the destination subtree (``_subtree_cte``, 2026-08-11): the
    # skip-set used to be library-GLOBAL, so importing a folder that already
    # existed elsewhere — or re-importing after an interrupted import — skipped
    # every file that existed ANYWHERE, leaving the new tree Swiss-cheese.
    # Scoped to the import root, a same-destination re-import stays idempotent
    # (and REPAIRS a partial import), while a new destination gets a full copy.
    def ingest_dedup_source_sizes(self, root_id: str | None = None) -> dict[str, int]:
        """source_path → stored file_size for every non-failed document.

        Companion to ``ingest_dedup_keys`` for the DATALESS fast-skip
        (2026-08-10): computing a checksum on an evicted iCloud file
        DOWNLOADS the whole file, so a re-import of an already-imported
        cloud folder downloaded everything just to prove it was already
        there. A path+size match lets the skip happen without touching the
        bytes; any mismatch falls through to the exact checksum path.
        ``root_id`` restricts the map to that document's subtree.
        """
        body = """
            SELECT COALESCE(
                       json_extract_string(metadata, '$.source_path'), path),
                   TRY_CAST(json_extract_string(metadata, '$.file_size') AS BIGINT)
            FROM documents
            WHERE status != 'failed'
              AND json_extract_string(metadata, '$.file_size') IS NOT NULL
            """
        if root_id is None:
            rows = self.execute_fetchall(body)
        else:
            rows = self.execute_fetchall(
                _subtree_cte("subtree", "?") + body + " AND id IN (SELECT id FROM subtree)",
                [root_id],
            )
        return {row[0]: int(row[1]) for row in rows if row[0] and row[1] is not None}

    def ingest_dedup_source_stamps(self, root_id: str | None = None) -> set[tuple[str, int, str]]:
        """(source_path, file_size, source_mtime) for every non-failed document that recorded all three: a file
        whose path, size and date match one of these was imported already and is skipped without reading it.
        ``root_id`` restricts the set to that document's subtree."""
        body = """
            SELECT COALESCE(
                       json_extract_string(metadata, '$.source_path'), path),
                   TRY_CAST(json_extract_string(metadata, '$.file_size') AS BIGINT),
                   json_extract_string(metadata, '$.source_mtime')
            FROM documents
            WHERE status != 'failed'
              AND json_extract_string(metadata, '$.file_size') IS NOT NULL
              AND json_extract_string(metadata, '$.source_mtime') IS NOT NULL
            """
        if root_id is None:
            rows = self.execute_fetchall(body)
        else:
            rows = self.execute_fetchall(
                _subtree_cte("subtree", "?") + body + " AND id IN (SELECT id FROM subtree)",
                [root_id],
            )
        return {(row[0], int(row[1]), row[2]) for row in rows if row[0] and row[1] is not None and row[2]}

    def ingest_dedup_keys(self, root_id: str | None = None) -> set[tuple[str, str]]:
        """(source_path, checksum) pairs for every non-failed document.

        The folder-ingest skip-set. Previously built by ``all(Document)``,
        which hydrates EVERY row into Pydantic objects before the first file
        of an import is touched — on a large library that was a silent
        multi-minute freeze. One targeted SELECT of two strings instead.
        Semantics match the old loop exactly: failed docs excluded (so a
        failed import retries), soft-deleted rows still included, source
        path falls back to ``path`` when metadata lacks ``source_path``.
        ``root_id`` restricts the set to that document's subtree.
        """
        body = """
            SELECT COALESCE(
                       json_extract_string(metadata, '$.source_path'), path),
                   json_extract_string(metadata, '$.checksum')
            FROM documents
            WHERE status != 'failed'
              AND json_extract_string(metadata, '$.checksum') IS NOT NULL
            """
        if root_id is None:
            rows = self.execute_fetchall(body)
        else:
            rows = self.execute_fetchall(
                _subtree_cte("subtree", "?") + body + " AND id IN (SELECT id FROM subtree)",
                [root_id],
            )
        return {
            (source, checksum)
            for source, checksum in rows
            if isinstance(source, str) and isinstance(checksum, str)
        }

    def unchanged_import(
        self, source_path: str, checksum: str, parent_id: str | None, *, uploaded: bool = False
    ) -> str | None:
        """The live document already imported from ``source_path`` with these bytes under ``parent_id``, if any: a
        single file imported again unchanged is that page, not a second one read again (#6225). The folder import's
        skip-set (``ingest_dedup_keys``) does the same for a folder. ``uploaded``: the bytes arrived as an upload,
        which records the name they had and no path, so ``source_path`` is that name (#7685)."""
        source = (
            "json_extract_string(metadata, '$.source_filename')"
            if uploaded
            else "COALESCE(json_extract_string(metadata, '$.source_path'), path)"
        )
        rows = self.execute_fetchall(
            f"""
            SELECT id FROM documents
            WHERE status != 'failed' AND deleted_at IS NULL
              AND {source} = ?
              AND json_extract_string(metadata, '$.checksum') = ?
              AND parent_id IS NOT DISTINCT FROM ?
            LIMIT 1
            """,
            [source_path, checksum, parent_id],
        )
        return rows[0][0] if rows else None

    def child_counts(self, parent_ids: list[str]) -> dict[str, int]:
        """Live (non-deleted) child count per parent id, one query.

        Typed home for the #3355 sidebar disclosure-triangle count — inline
        SQL in the listing route violated #1876 (raw SQL lives only in the
        persistence layer). Parents with zero children are simply absent.
        """
        if not parent_ids:
            return {}
        placeholders = ", ".join("?" for _ in parent_ids)
        rows = self.execute_fetchall(
            f"SELECT parent_id, COUNT(*) FROM documents "
            f"WHERE deleted_at IS NULL AND parent_id IN ({placeholders}) "
            f"GROUP BY parent_id",
            parent_ids,
        )
        return {row[0]: int(row[1]) for row in rows}

    def _execute_fetch_with_columns(
        self,
        sql: str,
        params: Any | None = None,
        *,
        fetch: Literal["one", "all"] = "all",
    ) -> tuple[Any, list[str]]:
        """Fetch rows and column names atomically under the shared connection lock."""
        self._ensure_transaction_started()
        with self._transaction_gate:
            with self._lock:
                for attempt in range(_DUCKDB_WRITE_CONFLICT_RETRIES + 1):
                    try:
                        with watch_statement(sql):
                            cur = (
                                self.conn.execute(sql)
                                if params is None
                                else self.conn.execute(sql, params)
                            )
                            columns = [desc[0] for desc in cur.description]
                            rows = fetch_one(cur) if fetch == "one" else cur.fetchall()
                        if volume_dropped.is_down(self.path):
                            volume_dropped.recovered(self.path)
                        return rows, columns
                    except duckdb.Error as exc:
                        if (down := volume_dropped.classify(self.path, exc)) is not None:
                            raise down from exc
                        if self._is_invalidated_error(exc):
                            # The cause, always (#5644): "invalidated" also means "closed", and a
                            # FATAL behind it went unseen for weeks without its own words here.
                            logger.warning(
                                "DuckDB connection for %s was invalidated; see the next line for what was done: %s",
                                self.path, str(exc).splitlines()[0][:300],
                            )
                            self._reconnect_after_invalidated()
                            continue
                        if not self._is_write_conflict_error(exc):
                            raise
                        if attempt >= _DUCKDB_WRITE_CONFLICT_RETRIES:
                            raise RuntimeError(
                                "DuckDB write conflict did not resolve after "
                                f"{_DUCKDB_WRITE_CONFLICT_RETRIES} retries for {self.path}. "
                                "The library is receiving concurrent writes; retry the operation."
                            ) from exc
                        delay = _DUCKDB_WRITE_CONFLICT_BACKOFF_SECONDS * (attempt + 1)
                        logger.warning(
                            "DuckDB write conflict for %s; retrying in %.3fs (%s/%s)",
                            self.path,
                            delay,
                            attempt + 1,
                            _DUCKDB_WRITE_CONFLICT_RETRIES,
                        )
                        time.sleep(delay)
                raise RuntimeError("DuckDB execution retry loop exited unexpectedly")

    def open_transaction(self) -> str | None:
        """The transaction open on this connection, in words, or None: which thread, what opened it,
        for how long. What a snapshot refused as busy names (#5185)."""
        held = self._open_transaction
        if held is None:
            return None
        started, thread, caller = held
        return f"a transaction opened by {caller} on thread {thread!r}, open {time.monotonic() - started:.1f}s"

    @property
    def in_transaction(self) -> bool:
        return getattr(self._tx_state, "depth", 0) > 0

    def add_after_commit_hook(self, hook: Callable[[], None]) -> None:
        if self.in_transaction:
            hooks = getattr(self._tx_state, "after_commit_hooks", None)
            if hooks is None:
                hooks = []
                self._tx_state.after_commit_hooks = hooks
            hooks.append(hook)
            return
        hook()

    def add_after_rollback_hook(self, hook: Callable[[], None]) -> None:
        """Run ``hook`` only if the current outer transaction rolls back."""
        if not self.in_transaction:
            raise RuntimeError("after-rollback hooks require an active transaction")
        hooks = getattr(self._tx_state, "after_rollback_hooks", None)
        if hooks is None:
            hooks = []
            self._tx_state.after_rollback_hooks = hooks
        hooks.append(hook)

    @contextmanager
    def _volume_guard(self):
        """A statement outside the retry loops (commit, CHECKPOINT, BEGIN, COMMIT): a DuckDB error from a disk that is not
        answering is the typed outage, not a raw 500 (#6311)."""
        try:
            yield
        except duckdb.Error as exc:
            down = volume_dropped.classify(self.path, exc)
            if down is None:
                raise
            raise down from exc

    def _ensure_transaction_started(self) -> None:
        if not self.in_transaction or getattr(self._tx_state, "started", False):
            return
        self._transaction_gate.acquire()
        try:
            try:
                with self._lock, self._volume_guard():
                    self.conn.execute("BEGIN TRANSACTION")
            except duckdb.Error as exc:
                if not self._is_invalidated_error(exc):
                    raise
                # Every other DuckDB entry point reopens an invalidated
                # connection and retries; BEGIN was the one that did not, so
                # any write routed through a transaction (which is every
                # audited action) died where an untransacted write recovered.
                # A connection that is closed or invalidated holds no
                # in-flight transaction, so re-issuing BEGIN on a fresh one
                # cannot discard uncommitted work.
                logger.warning(
                    "DuckDB connection for %s was invalidated at transaction "
                    "start; see the next line for what was done",
                    self.path,
                )
                self._reconnect_after_invalidated()
                with self._lock:
                    self.conn.execute("BEGIN TRANSACTION")
            self._tx_state.started = True
            self._open_transaction = (time.monotonic(), threading.current_thread().name, _opening_caller())
        except Exception:
            self._transaction_gate.release()
            raise

    def _reads_committed_now(self) -> bool:
        """Under `reading_committed` and outside a transaction of this thread. Only a query that says it is a read
        (`committed=True`) asks: a statement's text is never guessed at, so a write that returns rows keeps the gate."""
        return _COMMITTED_READS.get() and not self.in_transaction

    @contextmanager
    def reading_committed(self):
        """Within this (this thread, and the worker threads it hands work to), a read that says so (`execute_fetchall`/
        `execute_fetchone` with ``committed=True``) reads last-COMMITTED
        state on the READ cursor (#4523) instead of queuing on the transaction gate: a poll under a held writer answers
        with what was committed rather than waiting for the writer (`recipes-run.engine.answers-while-a-run-goes`,
        #6178). Inside a transaction of this thread the gated path stands, so its own writes are read."""
        token = _COMMITTED_READS.set(True)
        try:
            yield
        finally:
            _COMMITTED_READS.reset(token)

    @contextmanager
    def transaction(self):
        """Run a unit of work inside one serialized DuckDB transaction.

        Rollback-only (source-model slice 3, #4921): when a NESTED level
        fails, it re-raises without rolling back (only the outermost level
        owns COMMIT/ROLLBACK) -- but a caller that CATCHES that error inside
        its own ambient `with db.transaction():` and carries on must not be
        able to commit a partial batch. A nested failure marks the whole
        transaction `rollback_only`; the outermost level checks the flag on
        its own successful exit and rolls back (and raises) regardless of
        what any inner caller caught.
        """
        outermost = not self.in_transaction
        depth = getattr(self._tx_state, "depth", 0) + 1
        self._tx_state.depth = depth
        if outermost:
            self._tx_state.started = False
            self._tx_state.after_commit_hooks = []
            self._tx_state.after_rollback_hooks = []
            self._tx_state.rollback_only = False

        hooks: list[Callable[[], None]] = []
        started = False
        raise_rollback_only = False
        try:
            yield
            started = bool(getattr(self._tx_state, "started", False))
            if outermost and started:
                if getattr(self._tx_state, "rollback_only", False):
                    with self._lock, self._volume_guard():
                        self.conn.execute("ROLLBACK")
                    hooks = list(getattr(self._tx_state, "after_rollback_hooks", []))
                    raise_rollback_only = True
                else:
                    with self._lock, self._volume_guard():
                        self.conn.execute("COMMIT")
                    hooks = list(getattr(self._tx_state, "after_commit_hooks", []))
        except Exception:
            started = bool(getattr(self._tx_state, "started", False))
            if not outermost:
                self._tx_state.rollback_only = True
            if outermost and started:
                with self._lock, self._volume_guard():
                    self.conn.execute("ROLLBACK")
            if outermost:
                hooks = list(getattr(self._tx_state, "after_rollback_hooks", []))
            raise
        finally:
            depth = getattr(self._tx_state, "depth", 1) - 1
            self._tx_state.depth = max(0, depth)
            if outermost:
                self._tx_state.after_commit_hooks = []
                self._tx_state.after_rollback_hooks = []
                self._tx_state.started = False
                self._tx_state.rollback_only = False
                if started:
                    self._open_transaction = None
                    self._transaction_gate.release()
                for hook in hooks:
                    hook()
        if raise_rollback_only:
            # Raised OUTSIDE the try/except above so this function's own
            # `except Exception:` never sees (and re-marks/re-rolls-back) it.
            raise RuntimeError(
                "transaction rolled back: a nested step failed and was "
                "caught by an intermediate caller, but the whole "
                "transaction was marked rollback-only"
            )

    # =========================================================================
    # Core CRUD Operations
    # =========================================================================

    @staticmethod
    def _dump_row(obj: BaseModel) -> dict[str, Any]:
        """Serialise a Pydantic instance into a DuckDB-ready column dict.

        Excludes computed and TRANSIENT fields and JSON-encodes nested
        structures, exactly as the single-row ``save`` path does. Shared with
        ``save_many`` so the batched path produces byte-identical column values
        (#2542).
        """
        model_cls = type(obj)
        computed_keys = (
            set(model_cls.model_computed_fields.keys())
            if hasattr(model_cls, "model_computed_fields")
            else set()
        )
        data = obj.model_dump(exclude=computed_keys | transient_field_names(model_cls))

        # Convert dict/list/tuple/Path fields for DuckDB (recursively handle
        # nested Pydantic models with datetimes).
        def _json_safe(value):
            if isinstance(value, BaseModel):
                return _json_safe(value.model_dump())
            elif isinstance(value, dict):
                return {k: _json_safe(v) for k, v in value.items()}
            elif isinstance(value, (list, tuple)):
                return [_json_safe(item) for item in value]
            elif isinstance(value, datetime):
                return value.isoformat()
            return value

        for key, value in data.items():
            if isinstance(value, (dict, list, tuple)):
                data[key] = json.dumps(_json_safe(value))
            elif isinstance(value, Path):
                data[key] = str(value)
            elif isinstance(value, datetime):
                data[key] = value.isoformat()
        return data

    @staticmethod
    def _upsert_sql(sql_table: str, cols: list[str], placeholders: str) -> str:
        """Build the DuckDB ON CONFLICT upsert statement for ``cols``.

        ``placeholders`` is the pre-rendered VALUES clause body (named ``$col``
        for single-row execute, positional ``?`` for executemany batches).
        """
        col_names = ", ".join(cols)
        values = placeholders if placeholders.startswith("(") else f"({placeholders})"
        update_cols = [c for c in cols if c != "id"]
        if update_cols:
            set_clause = ", ".join(f"{c} = EXCLUDED.{c}" for c in update_cols)
            return (
                f"INSERT INTO {sql_table} ({col_names}) VALUES {values} "
                f"ON CONFLICT (id) DO UPDATE SET {set_clause}"
            )
        # Edge case: a table whose only column is `id` — ON CONFLICT has
        # nothing to update, so DO NOTHING is the right semantics.
        return (
            f"INSERT INTO {sql_table} ({col_names}) VALUES {values} "
            f"ON CONFLICT (id) DO NOTHING"
        )

    def save(self, obj: BaseModel, auto_embed: bool = False) -> None:
        """Save a Pydantic object (insert or update by ID).

        Args:
            obj: Pydantic model instance to save
            auto_embed: If True, create embedding when obj has page_content
        """
        if type(obj).__name__ == "KnowledgeEntity":
            self._validate_entity_parent(obj)
        # The `hasattr(obj, "body")` that used to guard this is gone with the
        # duplicate type (2026-08-23): there was a second class named `Note`
        # sharing this table, and duck-typing on `body` was how the save path
        # told them apart. One `Note` now, so the name identifies it.
        if type(obj).__name__ == "Note":
            self._validate_note_parent(obj)
        if type(obj).__name__ == "Milestone":
            self._validate_milestone_parent(obj)

        sql_table = self._sql_table_name(obj)
        self._ensure_table(type(obj))

        if type(obj).__name__ == "ResearchProject":
            # The research folder is the one record (#6962): no row in the old table.
            self._save_research_workspace_document(obj)
            return

        data = self._dump_row(obj)

        # Build a native DuckDB UPSERT (#1120).
        #
        # Earlier versions of this method used `INSERT OR REPLACE INTO`,
        # which DuckDB documents but implements as a column-store append
        # path that is NOT a reliable PK upsert. Under sustained load
        # against tables that gained columns mid-flight, the append path raises:
        #
        #   Constraint Error: PRIMARY KEY or UNIQUE constraint violation:
        #     duplicate key "<id>"
        #
        # which then escalates to:
        #
        #   INTERNAL Error: Failed to append to PRIMARY_<table>_0
        #
        # — a `FatalException` that tears down the whole connection and,
        # with FastAPI in front, the whole uvicorn process. (#1120
        # crash signature.)
        #
        # `INSERT ... ON CONFLICT (id) DO UPDATE SET ... = EXCLUDED.*`
        # is DuckDB's first-class UPSERT and goes through the proper
        # update path on conflict — no append-side PK collision. The
        # typed save contract ("give me a Pydantic instance and I'll
        # persist it; idempotent on id") is unchanged; callers see no
        # SQL state.
        # ON CONFLICT requires that the target table actually has `id` as
        # the conflict key, which is true for every model in this layer
        # (PRIMARY KEY (id) is set in `_ensure_table`). The
        # SET <c> = EXCLUDED.<c> clause covers every non-key column;
        # without it, ON CONFLICT degenerates to DO NOTHING and we'd
        # silently drop updates.
        cols = list(data.keys())
        placeholders = ", ".join(f"${c}" for c in cols)

        # A NEW row takes a plain INSERT. DuckDB 1.5 holds ~32 KB per column for every row an
        # ON CONFLICT statement inserts inside an open transaction, until commit: 1.35 MB per
        # Document, so an atomic action saving ~1,000 new rows (duplicating a 1,000-page folder)
        # hit the memory cap. Updating an existing row through ON CONFLICT costs nothing extra.
        # Upstream: duckdb/duckdb#26830. Gate then lock, as save_many takes them, so the lookup
        # and the write are one step.
        is_claim = type(obj).__name__ == "KnowledgeClaim"
        text_changed: list[str] = []
        with self.transaction() if is_claim else nullcontext():
            self._ensure_transaction_started()
            with self._transaction_gate, self._lock:
                exists = self._execute(f"SELECT 1 FROM {sql_table} WHERE id = $id", {"id": data["id"]}, fetch="one")
                text_changed = self._page_text_changed_ids([obj])
                sql = (
                    self._upsert_sql(sql_table, cols, placeholders)
                    if exists
                    else f"INSERT INTO {sql_table} ({', '.join(cols)}) VALUES ({placeholders})"
                )
                self._execute(sql, data)
                if is_claim:
                    self._write_kg_mentions([obj])
        self._drop_passages_of_changed_pages(text_changed)

        if type(obj).__name__ == "SavedSearch":
            self._save_saved_search_document(obj)
        if type(obj).__name__ == "KnowledgeEntity":
            self._save_filed_entity_document(obj)
        if type(obj).__name__ == "SpatialRoom":
            self._save_spatial_room_document(obj)
        if type(obj).__name__ == "ResearchPlan":
            self._save_research_plan_document(obj)
        if type(obj).__name__ == "ResearchTask":
            self._save_research_task_document(obj)
        if type(obj).__name__ == "ResearchStep":
            self._save_research_step_document(obj)
        if type(obj).__name__ == "Note":
            self._save_note_document(obj)
        if type(obj).__name__ == "Milestone":
            self._save_milestone_document(obj)
        if type(obj).__name__ == "Workflow":
            self._save_workflow_document(obj)
        if type(obj).__name__ == "ImageEditChain":
            from fichero_server.db.storage import edited_picture_replaced

            edited_picture_replaced(self, obj.document_id)
        if type(obj).__name__ == "KnowledgeEntity":
            self.schedule_entity_embedding(obj)
        if type(obj).__name__ == "KnowledgeClaim":
            # ponytail: one shared post-save hook covers route + workflow claim writes.
            self.schedule_claim_embedding(obj)

        # Auto-embed if requested and has content
        # ponytail: bulk callers (importers / reindex loops) that save many
        # rows + embed should adopt save_many()/embed_many() instead of a
        # per-row save(auto_embed=True) loop — one transaction + one Lance
        # append amortises the single-connection lock at 100k images (#2542).
        if auto_embed and hasattr(obj, "page_content") and obj.page_content:
            self.embed(obj)

    def save_many(self, objs: Sequence[BaseModel], *, new: bool = False) -> int:
        """Batch-upsert many same-typed Pydantic objects in ONE transaction.

        ``new=True`` is for rows the caller has just made (fresh ids): a plain multi-row INSERT, because DuckDB 1.5
        holds ~32 KB per column for every row an ON CONFLICT statement inserts until commit (duckdb#26830, ~1.35 MB
        a Document), and an id that already exists fails the whole batch rather than overwriting it.

        Additive bulk path for the 100k-image save problem (#2542): instead of
        N separate ``save`` calls (N lock acquisitions + N autocommitted
        statements), this performs a single ``executemany`` inside one
        DuckDB transaction under the shared lock.

        Semantics:
        - All objects must be the same model type (one table, one column set).
        - All-or-nothing: a bad row aborts the whole batch (ROLLBACK) and the
          error is raised — never a silent partial write. Via the re-entrant
          `self.transaction()`, this also means: called inside an ambient
          audited-action transaction (`atomic=True`), the batch commits or
          rolls back TOGETHER with that action's audit row.
        - Empty input is a no-op returning 0.
        - Does NOT auto-embed; callers that also need vectors should pair this
          with ``embed_many`` so the embedding append batches too.

        Returns the number of rows written.
        """
        objs = list(objs)
        if not objs:
            return 0

        first_type = type(objs[0])
        for obj in objs:
            if type(obj) is not first_type:
                raise TypeError(
                    "save_many requires all objects to be the same model type; "
                    f"got {first_type.__name__} and {type(obj).__name__}"
                )

        sql_table = self._sql_table_name(objs[0])
        self._ensure_table(first_type)

        rows = [self._dump_row(obj) for obj in objs]
        text_changed: list[str] = []
        cols = list(rows[0].keys())
        # Positional params in stable column order for every row. Missing keys
        # would silently shift columns, so demand a uniform shape up front.
        param_rows: list[list[Any]] = []
        for row in rows:
            if row.keys() != rows[0].keys():
                raise ValueError(
                    "save_many rows have inconsistent columns; refusing to "
                    "write a misaligned batch"
                )
            param_rows.append([row[c] for c in cols])

        for attempt in range(_DUCKDB_WRITE_CONFLICT_RETRIES + 1):
            try:
                # `self.transaction()` is re-entrant (source-model slice 3,
                # #4921): called standalone (the importer's batch ingest),
                # this IS the outermost transaction and behaves exactly as
                # the raw BEGIN/COMMIT/ROLLBACK it replaces did. Called
                # from INSIDE an ambient `with db.transaction():` (an
                # audited action registered `atomic=True`, e.g.
                # `segment.create_many`), it joins that transaction
                # instead of issuing its own nested BEGIN — so the bulk
                # rows and the action's audit row commit or roll back
                # together, never rows-with-no-audit-record.
                #
                # House lock order (#4921 review, the deadlock fix): enter
                # the transaction and start it BEFORE taking the gate/lock,
                # exactly as `_execute` does -- gate, then lock. The OLD
                # (buggy) shape took `self._lock` first and only then
                # entered the transaction (which acquires the gate via
                # `_ensure_transaction_started`): lock-then-gate, the
                # reverse of every other write path. A transaction holds
                # the gate for its whole life, so a standalone `save_many`
                # taking the lock first, while another thread's ambient
                # transaction holds the gate between statements, deadlocks
                # each waiting on what the other holds.
                with self.transaction():
                    self._ensure_transaction_started()
                    with self._transaction_gate:
                        with self._lock:
                            if not new:
                                text_changed = self._page_text_changed_ids(objs)
                            # DuckDB's Python executemany still dispatches one
                            # UPSERT per row. Native multi-row VALUES is ~20x
                            # faster here. ponytail: 500 bounds SQL/parameter
                            # size; tune only from a measured larger-model or
                            # driver limit.
                            for start in range(0, len(param_rows), 500):
                                batch = param_rows[start : start + 500]
                                row_placeholders = f"({', '.join('?' for _ in cols)})"
                                placeholders = ", ".join(row_placeholders for _ in batch)
                                sql = (
                                    f"INSERT INTO {sql_table} ({', '.join(cols)}) VALUES {placeholders}"
                                    if new
                                    else self._upsert_sql(sql_table, cols, placeholders)
                                )
                                with watch_statement(sql):
                                    self.conn.execute(sql, [value for row in batch for value in row])
                            if first_type.__name__ == "KnowledgeClaim":
                                self._write_kg_mentions(objs)
                self._drop_passages_of_changed_pages(text_changed)
                return len(param_rows)
            except duckdb.Error as exc:
                if self._is_invalidated_error(exc):
                    logger.warning(
                        "DuckDB connection for %s was invalidated during "
                        "save_many; see the next line for what was done",
                        self.path,
                    )
                    self._reconnect_after_invalidated()
                    continue
                if not self._is_write_conflict_error(exc):
                    raise
                if attempt >= _DUCKDB_WRITE_CONFLICT_RETRIES:
                    raise RuntimeError(
                        "DuckDB write conflict did not resolve after "
                        f"{_DUCKDB_WRITE_CONFLICT_RETRIES} retries for "
                        f"{self.path} (save_many)."
                    ) from exc
                delay = _DUCKDB_WRITE_CONFLICT_BACKOFF_SECONDS * (attempt + 1)
                time.sleep(delay)
            raise RuntimeError("save_many retry loop exited unexpectedly")

    # --- kg_mentions: one derived row per name on a statement; no index, no PK ---

    def _ensure_kg_mentions(self) -> None:
        with self._lock:
            if "kg_mentions" in self._tables_created:
                return
            existed = self.conn.execute(
                "SELECT count(*) FROM information_schema.tables WHERE table_name = 'kg_mentions'"
            ).fetchone()[0]
            self.conn.execute(
                "CREATE TABLE IF NOT EXISTS kg_mentions ("
                "entity_id VARCHAR, claim_id VARCHAR, page VARCHAR, role VARCHAR)"
            )
            self._tables_created.add("kg_mentions")
            has_claims = self.conn.execute(
                "SELECT count(*) FROM information_schema.tables WHERE table_name = 'knowledgeclaims'"
            ).fetchone()[0]
            if not existed and has_claims:
                # a library whose statements were saved before the table existed
                self.rebuild_kg_mentions()

    @staticmethod
    def _kg_mention_rows(claim: Any) -> list[tuple[str, str, str | None, str]]:
        """The rows one statement owes: its subject id as `subject`, its object id as `object`, every other id in `entity_ids` as `named`."""
        subject = getattr(claim, "subject_entity_id", None)
        obj = getattr(claim, "object_entity_id", None)
        ids = dict.fromkeys(str(e) for e in (claim.entity_ids or []))
        for end in (subject, obj):
            if end:
                ids.setdefault(str(end))
        page = getattr(claim, "source_page_label", None)
        return [
            (e, claim.id, page, "subject" if e == subject else "object" if e == obj else "named") for e in ids
        ]

    def _write_kg_mentions(self, claims: Sequence[Any]) -> None:
        """Replace the rows of these statements; the caller holds the statements' transaction."""
        self._ensure_kg_mentions()
        self._delete_kg_mentions([c.id for c in claims])
        rows = [r for c in claims for r in self._kg_mention_rows(c)]
        for start in range(0, len(rows), 500):
            batch = rows[start : start + 500]
            placeholders = ", ".join("(?, ?, ?, ?)" for _ in batch)
            self.conn.execute(
                f"INSERT INTO kg_mentions VALUES {placeholders}",
                [v for row in batch for v in row],
            )

    def _delete_kg_mentions(self, claim_ids: Sequence[str]) -> None:
        self._ensure_kg_mentions()
        for start in range(0, len(claim_ids), 500):
            batch = list(claim_ids[start : start + 500])
            self.conn.execute(
                f"DELETE FROM kg_mentions WHERE claim_id IN ({', '.join('?' for _ in batch)})", batch
            )

    def entity_claim_counts(self, *, limit: int | None = None, entity_type: str | None = None) -> list[tuple[str, int]]:
        """Statements per name from `kg_mentions`, most first (ties by id); with `limit` or `entity_type`, only names that have an entity row."""
        self._ensure_kg_mentions()
        sql = "SELECT m.entity_id, COUNT(DISTINCT m.claim_id) AS n FROM kg_mentions m"
        params: list[Any] = []
        if limit is not None or entity_type is not None:
            sql += " JOIN knowledgeentitys e ON e.id = m.entity_id"
            if entity_type is not None:
                sql += " WHERE e.entity_type = ?"
                params.append(entity_type)
        sql += " GROUP BY m.entity_id ORDER BY n DESC, m.entity_id"
        if limit is not None:
            sql += " LIMIT ?"
            params.append(limit)
        with self._lock:
            return [(str(r[0]), int(r[1])) for r in self.conn.execute(sql, params).fetchall()]

    def claim_ids_mentioning(self, entity_ids: Sequence[str], limit: int) -> list[str]:
        """Ids of the statements that mention any of these names, in table order, at most `limit`."""
        self._ensure_kg_mentions()
        ids = list(entity_ids)
        if not ids or limit <= 0:
            return []
        marks = ", ".join("?" for _ in ids)
        with self._lock:
            rows = self.conn.execute(
                "SELECT c.id FROM knowledgeclaims c WHERE c.id IN "
                f"(SELECT claim_id FROM kg_mentions WHERE entity_id IN ({marks})) ORDER BY c.rowid LIMIT ?",
                [*ids, limit],
            ).fetchall()
        return [r[0] for r in rows]

    def entity_ids_by_lowered_name(self, names: Sequence[str]) -> dict[str, str]:
        """Lower-cased text -> entity id, for the texts that are a canonical name or an alias; a canonical name wins over an alias."""
        wanted = sorted({n for n in names if n})
        if not wanted:
            return {}
        out: dict[str, str] = {}
        with self._lock:
            for start in range(0, len(wanted), 500):
                chunk = wanted[start : start + 500]
                marks = ", ".join("?" for _ in chunk)
                aliases = self.conn.execute(
                    "SELECT lower(a), id FROM (SELECT id, rowid AS r, unnest(CAST(json(aliases) AS VARCHAR[])) AS a "
                    f"FROM knowledgeentitys WHERE aliases IS NOT NULL) WHERE lower(a) IN ({marks}) ORDER BY r",
                    chunk,
                ).fetchall()
                for name, entity_id in aliases:
                    out.setdefault(name, entity_id)
                canonical = self.conn.execute(
                    f"SELECT lower(canonical_name), id FROM knowledgeentitys WHERE lower(canonical_name) IN ({marks}) ORDER BY rowid",
                    chunk,
                ).fetchall()
                for name, entity_id in canonical:
                    out[name] = entity_id
        return out

    def entity_ids_by_canonical_name(self, names: Sequence[str]) -> dict[str, list[str]]:
        """Canonical name -> every entity id holding exactly that name, in row order; a name no entity holds is absent."""
        wanted = sorted({n for n in names if n})
        out: dict[str, list[str]] = {}
        with self._lock:
            for start in range(0, len(wanted), 500):
                chunk = wanted[start : start + 500]
                marks = ", ".join("?" for _ in chunk)
                for name, entity_id in self.conn.execute(
                    f"SELECT canonical_name, id FROM knowledgeentitys WHERE canonical_name IN ({marks}) ORDER BY rowid",
                    chunk,
                ).fetchall():
                    out.setdefault(name, []).append(entity_id)
        return out

    def entity_mention_counts(self, entity_ids: Sequence[str], *, outside_documents: Sequence[str] = ()) -> dict[str, int]:
        """Statements per name from `kg_mentions` for these names, leaving out statements whose source page is in `outside_documents`."""
        self._ensure_kg_mentions()
        ids = list(entity_ids)
        if not ids:
            return {}
        marks = ", ".join("?" for _ in ids)
        sql = f"SELECT entity_id, COUNT(DISTINCT claim_id) FROM kg_mentions WHERE entity_id IN ({marks})"
        params: list[Any] = list(ids)
        hidden = list(outside_documents)
        if hidden:
            sql += (
                " AND claim_id NOT IN (SELECT id FROM knowledgeclaims WHERE source_document_id IN "
                f"({', '.join('?' for _ in hidden)}))"
            )
            params.extend(hidden)
        with self._lock:
            return {r[0]: int(r[1]) for r in self.conn.execute(sql + " GROUP BY entity_id", params).fetchall()}

    def rebuild_kg_mentions(self) -> int:
        """Throw the link table away and remake it from the statements table in one statement; returns its row count."""
        from fichero_server.models.knowledge import KnowledgeClaim

        self._ensure_table(KnowledgeClaim)
        self._ensure_kg_mentions()
        with self.transaction():
            self._ensure_transaction_started()
            with self._transaction_gate, self._lock:
                self.conn.execute("DELETE FROM kg_mentions")
                self.conn.execute(
                    """
                    INSERT INTO kg_mentions
                    SELECT e.entity_id, c.id, c.source_page_label,
                           CASE WHEN e.entity_id = c.subject_entity_id THEN 'subject'
                                WHEN e.entity_id = c.object_entity_id THEN 'object' ELSE 'named' END
                    FROM (
                        SELECT id, subject_entity_id,
                               unnest(list_distinct(list_concat(
                                   COALESCE(CAST(json(entity_ids) AS VARCHAR[]), []),
                                   CASE WHEN subject_entity_id IS NULL THEN [] ELSE [subject_entity_id] END,
                                   CASE WHEN object_entity_id IS NULL THEN [] ELSE [object_entity_id] END
                               ))) AS entity_id
                        FROM knowledgeclaims
                    ) e
                    JOIN knowledgeclaims c ON c.id = e.id
                    """
                )
                return self.conn.execute("SELECT count(*) FROM kg_mentions").fetchone()[0]

    def _backfill_claim_object_ids(self) -> None:
        """On the open that adds `object_entity_id` to an existing statements table (#6756), set it on each
        statement whose object text `entity_ids_by_lowered_name` resolves (the lookup `save_claim` does at
        write), then remake the link table. Any other open returns at the first line."""
        # ponytail: the trigger is the column being added on this open; an open that stops between the
        # ALTER and this step leaves the ids unset. A `LibrarySetting` marker is the upgrade path.
        if ("knowledgeclaims", "object_entity_id") not in self._columns_added:
            return
        text = (
            "COALESCE(NULLIF(svo_object, ''), NULLIF(object_phrase, ''), "
            "NULLIF(json_extract_string(metadata, '$.object'), ''))"
        )
        with self._lock:
            texts = [
                row[0]
                for row in self.conn.execute(
                    f"SELECT DISTINCT {text} FROM knowledgeclaims WHERE {text} IS NOT NULL"
                ).fetchall()
            ]
        ids = self.entity_ids_by_lowered_name([t.strip().lower() for t in texts])
        pairs = [(t, ids[t.strip().lower()]) for t in texts if t.strip().lower() in ids]
        if not pairs:
            return
        with self.transaction():
            self._ensure_transaction_started()
            with self._transaction_gate, self._lock:
                for start in range(0, len(pairs), 500):
                    batch = pairs[start : start + 500]
                    values = ", ".join("(?, ?)" for _ in batch)
                    self.conn.execute(
                        f"UPDATE knowledgeclaims SET object_entity_id = m.entity_id "
                        f"FROM (VALUES {values}) AS m(object_text, entity_id) WHERE {text} = m.object_text",
                        [v for pair in batch for v in pair],
                    )
        self.rebuild_kg_mentions()

    def _legacy_all_saved_search_rows(self) -> list[BaseModel]:
        """Read SavedSearch rows from the legacy table without node folding."""
        from fichero_server.models import SavedSearch

        sql_table = self._sql_table_name(SavedSearch)
        self._ensure_table(SavedSearch)
        with self._lock:
            rows = self._execute(f"SELECT * FROM {sql_table}", fetch="all")
            columns = [desc[0] for desc in self.conn.description]
        return [
            hydrated
            for row in rows
            if (hydrated := self._hydrate_row(SavedSearch, columns, row)) is not None
        ]

    def _legacy_all_research_project_rows(self) -> list[BaseModel]:
        """Read legacy ResearchProject rows without node folding."""
        from fichero_server.models.research import ResearchProject

        sql_table = self._sql_table_name(ResearchProject)
        self._ensure_table(ResearchProject)
        with self._lock:
            rows = self._execute(f"SELECT * FROM {sql_table}", fetch="all")
            columns = [desc[0] for desc in self.conn.description]
        return [
            hydrated
            for row in rows
            if (hydrated := self._hydrate_row(ResearchProject, columns, row)) is not None
        ]

    def _legacy_all_research_rows(self, model_cls: type[BaseModel]) -> list[BaseModel]:
        """Read legacy research rows without node folding."""
        sql_table = self._sql_table_name(model_cls)
        self._ensure_table(model_cls)
        with self._lock:
            rows = self._execute(f"SELECT * FROM {sql_table}", fetch="all")
            columns = [desc[0] for desc in self.conn.description]
        return [
            hydrated
            for row in rows
            if (hydrated := self._hydrate_row(model_cls, columns, row)) is not None
        ]

    def _legacy_all_spatial_room_rows(self) -> list[BaseModel]:
        """Read legacy SpatialRoom rows without node folding."""
        from fichero_server.models.canvas import SpatialRoom

        sql_table = self._sql_table_name(SpatialRoom)
        self._ensure_table(SpatialRoom)
        with self._lock:
            rows = self._execute(f"SELECT * FROM {sql_table}", fetch="all")
            columns = [desc[0] for desc in self.conn.description]
        return [
            hydrated
            for row in rows
            if (hydrated := self._hydrate_row(SpatialRoom, columns, row)) is not None
        ]

    def _legacy_all_knowledge_entity_rows(self, where: str | None = None) -> list[BaseModel]:
        """Read KnowledgeEntity rows without any node-tree bridge logic (optionally a fixed WHERE)."""
        from fichero_server.models.knowledge import KnowledgeEntity

        sql_table = self._sql_table_name(KnowledgeEntity)
        self._ensure_table(KnowledgeEntity)
        with self._lock:
            clause = f" WHERE {where}" if where else ""
            rows = self._execute(f"SELECT * FROM {sql_table}{clause}", fetch="all")
            columns = [desc[0] for desc in self.conn.description]
        return [
            hydrated
            for row in rows
            if (hydrated := self._hydrate_row(KnowledgeEntity, columns, row)) is not None
        ]

    def _legacy_all_note_rows(self, where: str | None = None) -> list[BaseModel]:
        """Read Note rows without any node-tree bridge logic (optionally a fixed WHERE on ``n``)."""
        from fichero_server.models.knowledge import Note

        sql_table = self._sql_table_name(Note)
        self._ensure_table(Note)
        with self._lock:
            clause = f" WHERE {where}" if where else ""
            rows = self._execute(f"SELECT n.* FROM {sql_table} AS n{clause}", fetch="all")
            columns = [desc[0] for desc in self.conn.description]
        return [
            hydrated
            for row in rows
            if (hydrated := self._hydrate_row(Note, columns, row)) is not None
        ]

    def _legacy_all_milestone_rows(self) -> list[BaseModel]:
        """Read Milestone rows without any node-tree bridge logic."""
        from fichero_server.models.knowledge import Milestone

        sql_table = self._sql_table_name(Milestone)
        self._ensure_table(Milestone)
        with self._lock:
            rows = self._execute(f"SELECT * FROM {sql_table}", fetch="all")
            columns = [desc[0] for desc in self.conn.description]
        return [
            hydrated
            for row in rows
            if (hydrated := self._hydrate_row(Milestone, columns, row)) is not None
        ]

    def _legacy_all_workflow_rows(self, where: str | None = None) -> list[BaseModel]:
        """Read Workflow rows without any node-tree bridge logic (optionally a fixed WHERE on ``w``)."""
        from fichero_server.models import Workflow

        sql_table = self._sql_table_name(Workflow)
        self._ensure_table(Workflow)
        with self._lock:
            clause = f" WHERE {where}" if where else ""
            rows = self._execute(f"SELECT w.* FROM {sql_table} AS w{clause}", fetch="all")
            columns = [desc[0] for desc in self.conn.description]
        return [
            hydrated
            for row in rows
            if (hydrated := self._hydrate_row(Workflow, columns, row)) is not None
        ]

    @staticmethod
    def _saved_search_from_document(doc: Any) -> BaseModel:
        """Hydrate a SavedSearch view-model from its folded document node."""
        from fichero_server.models import SavedSearch

        if doc.node_kind != _SAVED_SEARCH_NODE_KIND:
            raise ValueError(f"Document {doc.id} is not a saved-search node")

        attrs = doc.attributes if isinstance(doc.attributes, dict) else {}
        query = attrs.get("query")
        if not isinstance(query, str) or not query.strip():
            for item in doc.curated_items or []:
                if (
                    isinstance(item, dict)
                    and item.get("id") == _SAVED_SEARCH_QUERY_ITEM_ID
                    and isinstance(item.get("query"), str)
                    and item["query"].strip()
                ):
                    query = item["query"]
                    break
        if not isinstance(query, str) or not query.strip():
            raise ValueError(f"Saved-search node {doc.id} is missing its query payload")

        return SavedSearch(
            id=doc.id,
            query=query,
            name=attrs.get("name"),
            is_smart_search=bool(attrs.get("is_smart_search", True)),
            filters=attrs.get("filters"),
            search_type=str(attrs.get("search_type", "hybrid")),
            sort_by=str(attrs.get("sort_by", "relevance")),
            sort_direction=str(attrs.get("sort_direction", "desc")),
            created_by=str(attrs.get("created_by", "system")),
            folder_path=str(attrs.get("folder_path", "/")),
            sort_order=doc.sort_order,
            created_at=doc.created_at,
            updated_at=doc.updated_at,
        )

    def _all_folded_saved_searches(self) -> list[BaseModel]:
        """Return all saved searches from their folded document nodes."""
        from fichero_server.models import Document

        docs = self.query(Document, node_kind=_SAVED_SEARCH_NODE_KIND)
        return [self._saved_search_from_document(doc) for doc in docs]

    @staticmethod
    def _spatial_room_from_document(db: "Database", doc: Any) -> BaseModel:
        """Hydrate a SpatialRoom view-model from its folded room document."""
        from fichero_server.models.canvas import RoomType, SpatialRoom

        if doc.prototype_key != _ROOM_PROTOTYPE_KEY:
            raise ValueError(f"Document {doc.id} is not a room node")

        attrs = db._effective_prototype_attributes(doc)
        description = attrs.get("description", "")
        if not isinstance(description, str):
            raise ValueError(f"Room {doc.id} has invalid description payload")
        room_type_value = attrs.get("room_type", RoomType.research.value)
        try:
            room_type = RoomType(room_type_value)
        except Exception as exc:
            raise ValueError(
                f"Room {doc.id} has invalid room_type payload: {room_type_value!r}"
            ) from exc
        owner_id = attrs.get("owner_id", "user")
        if not isinstance(owner_id, str):
            raise ValueError(f"Room {doc.id} has invalid owner_id payload")
        metadata = attrs.get("metadata", {})
        if not isinstance(metadata, dict):
            raise ValueError(f"Room {doc.id} has invalid metadata payload")

        return SpatialRoom(
            id=doc.id,
            name=doc.name,
            description=description,
            room_type=room_type,
            owner_id=owner_id,
            metadata=metadata,
            created_at=doc.created_at,
            updated_at=doc.updated_at,
        )

    def _all_folded_spatial_rooms(self) -> list[BaseModel]:
        """Return all mind-palace rooms from their folded document nodes."""
        from fichero_server.models import Document

        docs = self.query(Document, node_kind=_ROOM_NODE_KIND)
        return [self._spatial_room_from_document(self, doc) for doc in docs]

    def _validate_entity_parent(self, entity: BaseModel) -> None:
        """Filed entities must point at a live folder node."""
        parent_id = getattr(entity, "parent_id", None)
        if parent_id is None:
            return

        from fichero_server.models import DocType, Document

        parent = self.get(Document, parent_id)
        if parent is None or getattr(parent, "deleted_at", None) is not None:
            raise ValueError(f"Parent not found: {parent_id}")
        if parent.doc_type != DocType.folder:
            raise ValueError(f"Parent is not a folder: {parent_id}")

    def _validate_document_parent(
        self,
        parent_id: str,
        *,
        allowed_doc_types: set[Any] | None = None,
        expected_kind: str,
    ) -> Any:
        """Resolve and validate a live document parent."""
        from fichero_server.models import Document

        parent = self.get(Document, parent_id)
        if parent is None or getattr(parent, "deleted_at", None) is not None:
            raise ValueError(f"{expected_kind} parent not found: {parent_id}")
        if allowed_doc_types is not None and parent.doc_type not in allowed_doc_types:
            raise ValueError(f"{expected_kind} parent has invalid doc_type: {parent_id}")
        return parent

    def _note_parent_id(self, note: BaseModel) -> str | None:
        """Resolve a note's containment parent without changing the route schema."""
        folder_id = getattr(note, "folder_id", None)
        page_id = getattr(note, "page_id", None)
        if folder_id and page_id and folder_id != page_id:
            raise ValueError(
                f"Note {note.id} cannot target both folder_id={folder_id} and page_id={page_id}"
            )
        return folder_id or page_id

    def _validate_note_parent(self, note: BaseModel) -> None:
        """Folded notes may target a folder or page, and must resolve cleanly."""
        from fichero_server.models import DocType

        parent_id = self._note_parent_id(note)
        if parent_id is None:
            return
        parent = self._validate_document_parent(
            parent_id,
            allowed_doc_types={DocType.folder, DocType.page},
            expected_kind="Note",
        )
        if getattr(note, "folder_id", None) is not None and parent.doc_type != DocType.folder:
            raise ValueError(f"Note folder parent is not a folder: {parent_id}")
        if getattr(note, "page_id", None) is not None and parent.doc_type != DocType.page:
            raise ValueError(f"Note page parent is not a page: {parent_id}")

    def _validate_milestone_parent(self, milestone: BaseModel) -> None:
        """Milestones are folder-contained content nodes."""
        from fichero_server.models import DocType

        self._validate_document_parent(
            milestone.parent_id,
            allowed_doc_types={DocType.folder},
            expected_kind="Milestone",
        )

    def _seed_builtin_document_prototypes(self) -> None:
        """Ensure the fold's built-in folder/container prototypes exist."""
        if not hasattr(self.conn, "execute"):
            return

        from fichero_server.models.knowledge import (
            ClassificationDimension,
            ClassificationValue,
        )

        existing = {
            value.key: value
            for value in self.query(
                ClassificationValue,
                dimension=ClassificationDimension.document_prototype,
            )
        }
        missing = []
        for seed in _BUILTIN_DOCUMENT_PROTOTYPE_SEEDS:
            value = existing.get(seed["key"])
            if value is None:
                missing.append(
                    ClassificationValue(
                        dimension=ClassificationDimension.document_prototype,
                        key=seed["key"],
                        label=seed["label"],
                        parent_key=seed.get("parent_key"),
                        attributes=dict(seed.get("attributes", {})),
                        color=seed.get("color"),
                        is_builtin=True,
                    )
                )
                continue

            changed = False
            if value.parent_key != seed.get("parent_key"):
                value.parent_key = seed.get("parent_key")
                changed = True
            merged_attributes = dict(value.attributes or {})
            for attr_key, attr_value in seed.get("attributes", {}).items():
                if attr_key not in merged_attributes:
                    merged_attributes[attr_key] = attr_value
                    changed = True
            if value.attributes != merged_attributes:
                value.attributes = merged_attributes
                changed = True
            if value.label != seed["label"]:
                value.label = seed["label"]
                changed = True
            if value.color is None and seed.get("color") is not None:
                value.color = seed["color"]
                changed = True
            if not value.is_builtin:
                value.is_builtin = True
                changed = True
            if changed:
                value.updated_at = utc_now()
                self.save(value)
        self.save_many(missing, new=True)  # the new ones in one statement, not two a row (#6221)
        self._seed_shipped_document_prototypes(existing)

    def _seed_shipped_document_prototypes(self, existing: dict[str, Any]) -> None:
        """Load `resources/prototypes/*.json` as read-only built-ins; a changed shipped file migrates forward by key.

        A project's own (non-built-in) prototype that happens to share a key is never overwritten.
        """
        from fichero_server.models.knowledge import ClassificationDimension, ClassificationValue
        from fichero_server.models.shipped_prototypes import shipped_prototypes

        new, changed = [], []
        for proto in shipped_prototypes():
            value = existing.get(proto["key"])
            if value is None:
                new.append(ClassificationValue(
                    dimension=ClassificationDimension.document_prototype, key=proto["key"], label=proto["label"],
                    parent_key=proto.get("parent_key"), attributes=dict(proto["attributes"]), is_builtin=True))
            elif value.is_builtin and (value.label, value.parent_key, value.attributes) != (
                    proto["label"], proto.get("parent_key"), proto["attributes"]):
                value.label, value.parent_key = proto["label"], proto.get("parent_key")
                value.attributes = dict(proto["attributes"])
                value.updated_at = utc_now()
                changed.append(value)
        for value in changed:
            self.save(value)
        self.save_many(new, new=True)

    def _seed_builtin_node_classes(self) -> None:
        """Ensure the built-in node_class values exist in fresh DB fixtures."""
        if not hasattr(self.conn, "execute"):
            return

        from fichero_server.models.knowledge import (
            ClassificationDimension,
            ClassificationValue,
        )

        existing = {
            value.key: value
            for value in self.query(
                ClassificationValue,
                dimension=ClassificationDimension.node_class,
            )
        }
        self.save_many([ClassificationValue(dimension=ClassificationDimension.node_class, key=seed["key"],
                                            label=seed["label"], color=seed["color"], is_builtin=True)
                        for seed in _BUILTIN_NODE_CLASS_SEEDS if seed["key"] not in existing], new=True)  # #6221

    def _seed_builtin_reading_kinds(self) -> None:
        """Seed the shipped reading kinds (source-model slice 8, #4934).

        Idempotent, and additive only: a key already present is left exactly
        as it is, so a project that relabelled "Transcription" keeps its
        label, and a kind a project ADDED is never touched. Nothing is ever
        deleted from this table -- a row stored under a kind that is later
        withdrawn must still read back.
        """
        if not hasattr(self.conn, "execute"):
            return

        from fichero_server.models.readings import (
            BUILTIN_READING_KINDS,
            LibraryReadingKind,
        )

        existing = {row.key for row in self.query(LibraryReadingKind)}
        self.save_many([LibraryReadingKind(key=key, label=label, builtin=True)
                        for key, label in BUILTIN_READING_KINDS if key not in existing], new=True)  # #6221

        # The reading LEVELS (`source.reading.levels`, ruled 2026-10-10), seeded the same way: additive,
        # a key already present (a project's relabelling, a level it added) left exactly as it is.
        from fichero_server.models.readings import BUILTIN_READING_LEVELS, LibraryReadingLevel

        existing_levels = {row.key for row in self.query(LibraryReadingLevel)}
        self.save_many([LibraryReadingLevel(key=key, label=label, builtin=True)
                        for key, label in BUILTIN_READING_LEVELS if key not in existing_levels], new=True)  # #6221

    def _seed_builtin_link_types(self) -> None:
        """Seed the shipped link types (source-model slice 10, #4931).

        Same posture as the reading kinds: idempotent, additive only, nothing ever
        deleted -- a link stored under a type later withdrawn must still read back,
        and a project that relabelled one keeps its label.

        The list comes from `builtin_link_types()`, which assembles ONE vocabulary
        from the KG's own `ClaimRelationType` plus the manuscript-facing words it
        has no equivalent for, with the overlap collapsed. Seeding a second list
        beside the KG's would be the fifth vocabulary this record exists to remove.
        """
        if not hasattr(self.conn, "execute"):
            return

        from fichero_server.models.typed_links import LibraryLinkType, builtin_link_types

        existing = {row.key for row in self.query(LibraryLinkType)}
        self.save_many([LibraryLinkType(key=key, label=label, inverse_label=inverse_label, builtin=True)
                        for key, label, inverse_label in builtin_link_types() if key not in existing],
                       new=True)  # one statement, not two a row (#6221)

    def _effective_prototype_attributes(self, doc: Any) -> dict[str, Any]:
        """Resolve inherited prototype attributes and overlay the node payload."""
        from fichero_server.models.node_prototypes import resolve_prototype_attributes

        attrs = dict(doc.attributes) if isinstance(doc.attributes, dict) else {}
        if not doc.prototype_key:
            return attrs
        effective = resolve_prototype_attributes(self, doc.prototype_key)
        effective.update(attrs)
        return effective

    @staticmethod
    def _research_project_from_document(db: "Database", doc: Any) -> BaseModel:
        """Hydrate a ResearchProject view-model from its workspace document."""
        from fichero_server.models.research import ProjectStatus, ResearchProject

        if doc.prototype_key != _RESEARCH_WORKSPACE_PROTOTYPE_KEY:
            raise ValueError(f"Document {doc.id} is not a research workspace node")

        attrs = db._effective_prototype_attributes(doc)
        description = attrs.get("description", "")
        if not isinstance(description, str):
            raise ValueError(
                f"Research workspace {doc.id} has invalid description payload"
            )
        created_by = attrs.get("created_by", "human")
        if not isinstance(created_by, str):
            raise ValueError(
                f"Research workspace {doc.id} has invalid created_by payload"
            )
        status_value = attrs.get("status", ProjectStatus.active.value)
        try:
            status = ProjectStatus(status_value)
        except Exception as exc:
            raise ValueError(
                f"Research workspace {doc.id} has invalid status payload: {status_value!r}"
            ) from exc
        metadata = attrs.get("metadata", {})
        if not isinstance(metadata, dict):
            raise ValueError(f"Research workspace {doc.id} has invalid metadata payload")
        destination = attrs.get("library_destination_folder_id")
        if destination is not None and not isinstance(destination, str):
            raise ValueError(
                f"Research workspace {doc.id} has invalid destination payload"
            )

        return ResearchProject(
            id=doc.id,
            name=doc.name,
            description=description,
            status=status,
            created_by=created_by,
            library_destination_folder_id=destination,
            metadata=metadata,
            created_at=doc.created_at,
            updated_at=doc.updated_at,
        )

    def _all_folded_research_projects(self) -> list[BaseModel]:
        """Return all research workspaces from document nodes."""
        from fichero_server.models import Document

        docs = self.query(Document, prototype_key=_RESEARCH_WORKSPACE_PROTOTYPE_KEY)
        return [
            self._research_project_from_document(self, doc) for doc in docs if doc.deleted_at is None
        ]

    @staticmethod
    def _research_plan_from_document(doc: Any) -> BaseModel:
        """Hydrate a ResearchPlan view-model from its document node."""
        from fichero_server.models.research import PlanStatus, ResearchPlan

        if doc.prototype_key != _RESEARCH_PLAN_PROTOTYPE_KEY:
            raise ValueError(f"Document {doc.id} is not a research plan node")
        if not doc.parent_id:
            raise ValueError(f"Research plan {doc.id} is missing project parent_id")

        attrs = doc.attributes if isinstance(doc.attributes, dict) else {}
        description = attrs.get("description", "")
        if not isinstance(description, str):
            raise ValueError(f"Research plan {doc.id} has invalid description payload")
        status_value = attrs.get("status", PlanStatus.draft.value)
        try:
            status = PlanStatus(status_value)
        except Exception as exc:
            raise ValueError(
                f"Research plan {doc.id} has invalid status payload: {status_value!r}"
            ) from exc
        order_index = attrs.get("order_index", 0)
        if not isinstance(order_index, int):
            raise ValueError(f"Research plan {doc.id} has invalid order_index payload")
        metadata = attrs.get("metadata", {})
        if not isinstance(metadata, dict):
            raise ValueError(f"Research plan {doc.id} has invalid metadata payload")

        return ResearchPlan(
            id=doc.id,
            project_id=doc.parent_id,
            name=doc.name,
            description=description,
            status=status,
            order_index=order_index,
            metadata=metadata,
            created_at=doc.created_at,
            updated_at=doc.updated_at,
        )

    @staticmethod
    def _research_task_from_document(doc: Any) -> BaseModel:
        """Hydrate a ResearchTask view-model from its document node."""
        from fichero_server.models.research import ResearchTask, TaskStatus

        if doc.prototype_key != _RESEARCH_TASK_PROTOTYPE_KEY:
            raise ValueError(f"Document {doc.id} is not a research task node")
        if not doc.parent_id:
            raise ValueError(f"Research task {doc.id} is missing plan parent_id")

        attrs = doc.attributes if isinstance(doc.attributes, dict) else {}
        description = attrs.get("description", "")
        if not isinstance(description, str):
            raise ValueError(f"Research task {doc.id} has invalid description payload")
        status_value = attrs.get("status", TaskStatus.pending.value)
        try:
            status = TaskStatus(status_value)
        except Exception as exc:
            raise ValueError(
                f"Research task {doc.id} has invalid status payload: {status_value!r}"
            ) from exc
        priority = attrs.get("priority", 0)
        if not isinstance(priority, int):
            raise ValueError(f"Research task {doc.id} has invalid priority payload")
        assigned_to = attrs.get("assigned_to")
        if assigned_to is not None and not isinstance(assigned_to, str):
            raise ValueError(f"Research task {doc.id} has invalid assigned_to payload")
        metadata = attrs.get("metadata", {})
        if not isinstance(metadata, dict):
            raise ValueError(f"Research task {doc.id} has invalid metadata payload")
        completed_at = attrs.get("completed_at")
        if isinstance(completed_at, str):
            try:
                completed_at = datetime.fromisoformat(completed_at)
            except ValueError as exc:
                raise ValueError(
                    f"Research task {doc.id} has invalid completed_at payload"
                ) from exc
        elif completed_at is not None and not hasattr(completed_at, "isoformat"):
            raise ValueError(f"Research task {doc.id} has invalid completed_at payload")

        return ResearchTask(
            id=doc.id,
            plan_id=doc.parent_id,
            name=doc.name,
            description=description,
            status=status,
            priority=priority,
            assigned_to=assigned_to,
            **{k: attrs[k] for k in ("milestone", "outcome") if k in attrs},
            metadata=metadata,
            created_at=doc.created_at,
            updated_at=doc.updated_at,
            completed_at=completed_at,
        )

    @staticmethod
    def _research_step_from_document(doc: Any) -> BaseModel:
        """Hydrate a ResearchStep view-model from its document node."""
        from fichero_server.models.research import ResearchStep, StepStatus, StepTool

        if doc.prototype_key != _RESEARCH_STEP_PROTOTYPE_KEY:
            raise ValueError(f"Document {doc.id} is not a research step node")
        if not doc.parent_id:
            raise ValueError(f"Research step {doc.id} is missing task parent_id")

        attrs = doc.attributes if isinstance(doc.attributes, dict) else {}
        tool_value = attrs.get("tool")
        try:
            tool = StepTool(tool_value)
        except Exception as exc:
            raise ValueError(
                f"Research step {doc.id} has invalid tool payload: {tool_value!r}"
            ) from exc
        description = attrs.get("description", "")
        if not isinstance(description, str):
            raise ValueError(f"Research step {doc.id} has invalid description payload")
        config = attrs.get("config", {})
        if not isinstance(config, dict):
            raise ValueError(f"Research step {doc.id} has invalid config payload")
        status_value = attrs.get("status", StepStatus.pending.value)
        try:
            status = StepStatus(status_value)
        except Exception as exc:
            raise ValueError(
                f"Research step {doc.id} has invalid status payload: {status_value!r}"
            ) from exc
        result = attrs.get("result", {})
        if not isinstance(result, dict):
            raise ValueError(f"Research step {doc.id} has invalid result payload")
        error = attrs.get("error")
        if error is not None and not isinstance(error, str):
            raise ValueError(f"Research step {doc.id} has invalid error payload")
        order_index = attrs.get("order_index", 0)
        if not isinstance(order_index, int):
            raise ValueError(f"Research step {doc.id} has invalid order_index payload")
        completed_at = attrs.get("completed_at")
        if isinstance(completed_at, str):
            try:
                completed_at = datetime.fromisoformat(completed_at)
            except ValueError as exc:
                raise ValueError(
                    f"Research step {doc.id} has invalid completed_at payload"
                ) from exc
        elif completed_at is not None and not hasattr(completed_at, "isoformat"):
            raise ValueError(f"Research step {doc.id} has invalid completed_at payload")

        return ResearchStep(
            id=doc.id,
            task_id=doc.parent_id,
            tool=tool,
            label=doc.name,
            description=description,
            config=config,
            status=status,
            result=result,
            error=error,
            order_index=order_index,
            created_at=doc.created_at,
            updated_at=doc.updated_at,
            completed_at=completed_at,
        )

    def _all_folded_research_plans(self) -> list[BaseModel]:
        from fichero_server.models import Document

        docs = self.query(Document, prototype_key=_RESEARCH_PLAN_PROTOTYPE_KEY)
        return [self._research_plan_from_document(doc) for doc in docs]

    def _all_folded_research_tasks(self) -> list[BaseModel]:
        from fichero_server.models import Document

        docs = self.query(Document, prototype_key=_RESEARCH_TASK_PROTOTYPE_KEY)
        return [self._research_task_from_document(doc) for doc in docs]

    def _all_folded_research_steps(self) -> list[BaseModel]:
        from fichero_server.models import Document

        docs = self.query(Document, prototype_key=_RESEARCH_STEP_PROTOTYPE_KEY)
        return [self._research_step_from_document(doc) for doc in docs]

    def get(self, model: Type[T], id: str) -> T | None:
        """Get a single object by ID."""
        if model.__name__ == "SavedSearch":
            from fichero_server.models import Document

            doc = self.get(Document, id)
            if doc is None or doc.node_kind != _SAVED_SEARCH_NODE_KIND:
                return None
            return cast(T, self._saved_search_from_document(doc))
        if model.__name__ == "SpatialRoom":
            from fichero_server.models import Document

            doc = self.get(Document, id)
            if doc is None:
                return None
            if doc.node_kind == _ROOM_NODE_KIND and doc.prototype_key != _ROOM_PROTOTYPE_KEY:
                raise ValueError(
                    f"Document {doc.id} is a room node but has prototype {doc.prototype_key!r}"
                )
            if doc.prototype_key != _ROOM_PROTOTYPE_KEY:
                return None
            return cast(T, self._spatial_room_from_document(self, doc))
        if model.__name__ == "ResearchProject":
            from fichero_server.models import Document

            doc = self.get(Document, id)
            if (
                doc is None
                or doc.deleted_at is not None
                or doc.prototype_key != _RESEARCH_WORKSPACE_PROTOTYPE_KEY
            ):
                return None
            return cast(T, self._research_project_from_document(self, doc))
        if model.__name__ == "ResearchPlan":
            from fichero_server.models import Document

            doc = self.get(Document, id)
            if doc is None or doc.prototype_key != _RESEARCH_PLAN_PROTOTYPE_KEY:
                return None
            return cast(T, self._research_plan_from_document(doc))
        if model.__name__ == "ResearchTask":
            from fichero_server.models import Document

            doc = self.get(Document, id)
            if doc is None or doc.prototype_key != _RESEARCH_TASK_PROTOTYPE_KEY:
                return None
            return cast(T, self._research_task_from_document(doc))
        if model.__name__ == "ResearchStep":
            from fichero_server.models import Document

            doc = self.get(Document, id)
            if doc is None or doc.prototype_key != _RESEARCH_STEP_PROTOTYPE_KEY:
                return None
            return cast(T, self._research_step_from_document(doc))

        sql_table = self._sql_table_name(model)
        self._ensure_table(model)

        result, columns = self._execute_fetch_with_columns(
            f"SELECT * FROM {sql_table} WHERE id = $id",
            {"id": id},
            fetch="one",
        )

        if result is None:
            return None

        return self._hydrate_row(model, columns, result)

    def get_committed(self, model: Type[T], id: str) -> T | None:
        """Get a single object by ID through the dedicated READ connection.

        Unlike ``get``, this never queues on the transaction gate: it reads
        last-COMMITTED state under DuckDB MVCC from a second connection over
        the same database instance (#4523). Built for latency-critical GET
        paths (thumbnails, display images) that must answer while an ingest
        writer holds the gate for seconds at a time. Rows written inside a
        still-open transaction are invisible — exactly right for a cache
        lookup, wrong for read-your-own-write flows, which should use ``get``.

        Models folded onto Document with special-case handling in ``get``
        (SavedSearch, SpatialRoom, Research*) are routed to ``get`` — same
        result, gated latency — rather than half-reimplementing the fold.
        """
        if model.__name__ in _FOLDED_GET_MODEL_NAMES:
            return self.get(model, id)
        sql_table = self._sql_table_name(model)
        # No _ensure_table here: every schema table is created in __init__'s
        # migrate loop, and DDL would need the write gate this path exists
        # to avoid.
        with self._read_lock:
            for attempt in (0, 1):
                try:
                    if self._read_conn is None:
                        self._read_conn = self.conn.cursor()
                    sql = f"SELECT * FROM {sql_table} WHERE id = $id"
                    with watch_statement(sql):
                        cur = self._read_conn.execute(sql, {"id": id})
                        row = fetch_one(cur)
                    columns = [d[0] for d in cur.description]
                    break
                except duckdb.Error as exc:
                    # Stale cursor (parent connection was reopened after
                    # invalidation) — drop it and retry once on a fresh one.
                    # When the PARENT connection itself is the invalidated
                    # one, reopen it the way every gated entry point does,
                    # or the retry mints its cursor from the same dead
                    # connection and this path fails where `get` survives.
                    self._read_conn = None
                    if (down := volume_dropped.classify(self.path, exc)) is not None:
                        raise down from exc
                    if self._is_invalidated_error(exc):
                        self._reconnect_after_invalidated()
                    if attempt == 1:
                        raise
        if row is None:
            return None
        return self._hydrate_row(model, columns, row)

    def _read_fetch_with_columns(self, sql: str, params: dict | None = None):
        """Run a SELECT on the dedicated READ cursor (#4523) — never queues on
        the transaction gate. Same stale-cursor retry discipline as
        ``get_committed``."""
        with self._read_lock:
            for attempt in (0, 1):
                try:
                    if self._read_conn is None:
                        self._read_conn = self.conn.cursor()
                    with watch_statement(sql):
                        cur = self._read_conn.execute(sql, params or {})
                        rows = cur.fetchall()
                    columns = [d[0] for d in cur.description]
                    if volume_dropped.is_down(self.path):
                        volume_dropped.recovered(self.path)
                    return rows, columns
                except duckdb.Error as exc:
                    self._read_conn = None
                    if (down := volume_dropped.classify(self.path, exc)) is not None:
                        raise down from exc
                    if self._is_invalidated_error(exc):
                        self._reconnect_after_invalidated()
                    if attempt == 1:
                        raise

    def count_committed(self, model: Type[T], **filters) -> int:
        """``count``, through the dedicated READ connection (#4523): never queues on the transaction gate, so the
        health answer counts beside a long write (#6178). Last-COMMITTED rows only; folded models are not counted here."""
        sql_table = self._sql_table_name(model)
        for k in filters:
            if not _VALID_IDENTIFIER.match(k):
                raise ValueError(f"Invalid column name: {k}")
        where = " AND ".join(f"{k} IS NULL" if v is None else f"{k} = ${k}" for k, v in filters.items())
        sql = f"SELECT COUNT(*) FROM {sql_table}" + (f" WHERE {where}" if where else "")
        rows, _ = self._read_fetch_with_columns(sql, {k: v for k, v in filters.items() if v is not None})
        return int(rows[0][0])

    def query_committed(self, model: Type[T], **filters) -> list[T]:
        """``query``, but through the dedicated READ connection (#4523).

        Built for the LISTING hot paths (list_documents, get_children): the
        gated ``query`` waits on the transaction gate, so a folder listing
        stalled up to 12s behind an import's embed transactions (measured
        2026-08-19). Reads last-COMMITTED state — rows written inside a
        still-open transaction are invisible, which is exactly right for a
        browse and wrong for read-your-own-write flows (those use ``query``).

        Folded models keep using the gated path — same result, gated latency
        — rather than half-reimplementing the fold.
        """
        if model.__name__ in _FOLDED_GET_MODEL_NAMES:
            return self.query(model, **filters)

        sql_table = self._sql_table_name(model)
        for k in filters.keys():
            if not _VALID_IDENTIFIER.match(k):
                raise ValueError(f"Invalid column name: {k}")

        query_filters: dict = {}
        where_clauses: list[str] = []
        for k, v in filters.items():
            if v is None:
                where_clauses.append(f"{k} IS NULL")
            elif hasattr(v, "value"):
                query_filters[k] = v.value
                where_clauses.append(f"{k} = ${k}")
            else:
                query_filters[k] = v
                where_clauses.append(f"{k} = ${k}")

        sql = f"SELECT * FROM {sql_table}"
        if where_clauses:
            sql += " WHERE " + " AND ".join(where_clauses)
        rows, columns = self._read_fetch_with_columns(sql, query_filters)
        return [
            hydrated
            for row in rows
            if (hydrated := self._hydrate_row(model, columns, row)) is not None
        ]

    def all(self, model: Type[T]) -> list[T]:
        """Get all objects of a type."""
        if model.__name__ == "SavedSearch":
            return cast(list[T], self._all_folded_saved_searches())
        if model.__name__ == "SpatialRoom":
            return cast(list[T], self._all_folded_spatial_rooms())
        if model.__name__ == "ResearchProject":
            return cast(list[T], self._all_folded_research_projects())
        if model.__name__ == "ResearchPlan":
            return cast(list[T], self._all_folded_research_plans())
        if model.__name__ == "ResearchTask":
            return cast(list[T], self._all_folded_research_tasks())
        if model.__name__ == "ResearchStep":
            return cast(list[T], self._all_folded_research_steps())

        sql_table = self._sql_table_name(model)
        self._ensure_table(model)

        rows, columns = self._execute_fetch_with_columns(f"SELECT * FROM {sql_table}")

        if not rows:
            return []

        return [
            hydrated
            for row in rows
            if (hydrated := self._hydrate_row(model, columns, row)) is not None
        ]

    def last(self, model: Type[T], order_column: str) -> T | None:
        """The single row with the greatest ``order_column`` value, or None.

        Exists so hot paths can read a chain/sequence HEAD without hydrating
        the whole table (2026-08-18: the audit chain loaded and hydrated all
        11k+ audit rows on EVERY audited action — O(history) per write).
        """
        if not order_column.replace("_", "").isalnum():
            raise ValueError(f"Invalid column name: {order_column}")
        sql_table = self._sql_table_name(model)
        self._ensure_table(model)
        rows, columns = self._execute_fetch_with_columns(
            f"SELECT * FROM {sql_table} "
            f"ORDER BY {order_column} DESC NULLS LAST LIMIT 1"
        )
        if not rows:
            return None
        return self._hydrate_row(model, columns, rows[0])

    def query(self, model: Type[T], **filters) -> list[T]:
        """Query with simple equality filters."""
        if model.__name__ == "SavedSearch":
            rows = self._all_folded_saved_searches()
            if not filters:
                return cast(list[T], rows)
            out: list[BaseModel] = []
            for row in rows:
                matches = True
                for key, value in filters.items():
                    if not hasattr(row, key):
                        raise ValueError(f"Invalid column name: {key}")
                    if getattr(row, key) != value:
                        matches = False
                        break
                if matches:
                    out.append(row)
            return cast(list[T], out)
        if model.__name__ == "SpatialRoom":
            rows = self._all_folded_spatial_rooms()
            if not filters:
                return cast(list[T], rows)
            out: list[BaseModel] = []
            for row in rows:
                matches = True
                for key, value in filters.items():
                    if not hasattr(row, key):
                        raise ValueError(f"Invalid column name: {key}")
                    if getattr(row, key) != value:
                        matches = False
                        break
                if matches:
                    out.append(row)
            return cast(list[T], out)
        if model.__name__ == "ResearchProject":
            rows = self._all_folded_research_projects()
            if not filters:
                return cast(list[T], rows)
            out: list[BaseModel] = []
            for row in rows:
                matches = True
                for key, value in filters.items():
                    if not hasattr(row, key):
                        raise ValueError(f"Invalid column name: {key}")
                    if getattr(row, key) != value:
                        matches = False
                        break
                if matches:
                    out.append(row)
            return cast(list[T], out)
        if model.__name__ in {"ResearchPlan", "ResearchTask", "ResearchStep"}:
            folded_lookup = {
                "ResearchPlan": self._all_folded_research_plans,
                "ResearchTask": self._all_folded_research_tasks,
                "ResearchStep": self._all_folded_research_steps,
            }
            rows = folded_lookup[model.__name__]()
            if not filters:
                return cast(list[T], rows)
            out: list[BaseModel] = []
            for row in rows:
                matches = True
                for key, value in filters.items():
                    if not hasattr(row, key):
                        raise ValueError(f"Invalid column name: {key}")
                    if getattr(row, key) != value:
                        matches = False
                        break
                if matches:
                    out.append(row)
            return cast(list[T], out)

        sql_table = self._sql_table_name(model)
        self._ensure_table(model)

        if not filters:
            return self.all(model)

        # Validate column names to prevent SQL injection
        for k in filters.keys():
            if not _VALID_IDENTIFIER.match(k):
                raise ValueError(f"Invalid column name: {k}")

        # Convert enum values to their string representation for queries
        # Separate None values (need IS NULL) from regular values (need = $param)
        query_filters = {}
        where_clauses = []

        for k, v in filters.items():
            if v is None:
                # Use IS NULL for None values
                where_clauses.append(f"{k} IS NULL")
            elif hasattr(v, "value"):  # It's an enum
                query_filters[k] = v.value
                where_clauses.append(f"{k} = ${k}")
            else:
                query_filters[k] = v
                where_clauses.append(f"{k} = ${k}")

        where = " AND ".join(where_clauses)
        rows, columns = self._execute_fetch_with_columns(
            f"SELECT * FROM {sql_table} WHERE {where}",
            query_filters,
        )

        if not rows:
            return []

        return [
            hydrated
            for row in rows
            if (hydrated := self._hydrate_row(model, columns, row)) is not None
        ]

    def query_fields(self, model: Type[BaseModel], fields: Sequence[str], *, not_null: Sequence[str] = (), **filters) -> list[SimpleNamespace]:
        """Only `fields` of the rows `query(model, **filters)` returns (and, of those, the rows with every `not_null`
        column set), JSON read but not hydrated: for a scan that compares a few fields of every row. A names page read
        and validated every stored entity whole, its mentions and all, to compare their names (#6236). Read-only
        records: `get` the one row to change."""
        for name in (*fields, *filters, *not_null):
            if not _VALID_IDENTIFIER.match(name):
                raise ValueError(f"Invalid column name: {name}")
        self._ensure_table(model)
        where = " AND ".join([*(f"{k} IS NULL" if v is None else f"{k} = ${k}" for k, v in filters.items()),
                              *(f"{k} IS NOT NULL" for k in not_null)]) or "TRUE"
        rows, columns = self._fields_fetch(
            f"SELECT {', '.join(fields)} FROM {self._sql_table_name(model)} WHERE {where}",
            {k: getattr(v, "value", v) for k, v in filters.items() if v is not None},
        )
        return self._field_records(model, fields, rows, columns)

    def pending_document_stubs(self) -> list[SimpleNamespace]:
        """What the open's re-queue reads of every pending document: its id, file type, metadata, and in `page_content`
        the first character of its text (empty or None when it has none), never the text whole."""
        from fichero_server.models import Document

        fields = ("id", "file_type", "metadata", "page_content")
        rows, columns = self._fields_fetch(
            "SELECT id, file_type, metadata, substr(page_content, 1, 1) AS page_content FROM documents WHERE status = $status",
            {"status": "pending"},
        )
        return self._field_records(Document, fields, rows, columns)

    def query_fields_in(self, model: Type[BaseModel], fields: Sequence[str], column: str, values) -> list[SimpleNamespace]:
        """`query_fields` for the rows whose `column` is one of `values`, chunked as `query_in` is."""
        for name in (*fields, column):
            if not _VALID_IDENTIFIER.match(name):
                raise ValueError(f"Invalid column name: {name}")
        self._ensure_table(model)
        values, out = list(dict.fromkeys(values)), []
        if len(values) > 500:  # one scan with the list as one value, not a scan of the column for each 500 (70 for a box)
            rows, columns = self._fields_fetch(
                f"SELECT {', '.join(fields)} FROM {self._sql_table_name(model)} WHERE {column} IN (SELECT unnest($values))",
                {"values": values},
            )
            return self._field_records(model, fields, rows, columns)
        for start in range(0, len(values), 500):
            chunk = values[start : start + 500]
            rows, columns = self._fields_fetch(
                f"SELECT {', '.join(fields)} FROM {self._sql_table_name(model)} "
                f"WHERE {column} IN ({','.join(f'$v{i}' for i in range(len(chunk)))})",
                {f"v{i}": value for i, value in enumerate(chunk)},
            )
            out.extend(self._field_records(model, fields, rows, columns))
        return out

    def _fields_fetch(self, sql: str, params: dict):
        """A `query_fields` read: of what was committed, off the transaction gate, under a caller's `reading_committed` (#6178)."""
        return (self._read_fetch_with_columns if self._reads_committed_now() else self._execute_fetch_with_columns)(sql, params)

    def _field_records(self, model: Type[BaseModel], fields: Sequence[str], rows, columns) -> list[SimpleNamespace]:
        out = []
        for row in rows:
            parsed = self._parse_json_fields(model, dict(zip(columns, row)))
            if "id" in columns and parsed["id"] is None:
                continue  # a null-PK ghost, skipped as `_hydrate_row` skips it
            out.append(SimpleNamespace(**{name: parsed[name] for name in fields}))
        return out

    def query_in_committed(self, model: Type[T], column: str, values) -> list[T]:
        """``query_in`` through the READ connection (#4523's rule for listing
        hot paths). Added 2026-08-24 for the children-tier batch: resolving a
        152-child folder at the content tier issued ~75 sequential
        per-container queries (2.4s measured live); one committed IN query
        replaces them without re-joining the transaction gate an import may
        be holding.
        """
        if not _VALID_IDENTIFIER.match(column):
            raise ValueError(f"Invalid column name: {column}")
        sql_table = self._sql_table_name(model)
        normalized: list[Any] = []
        seen: set[Any] = set()
        for v in values:
            nv = v.value if hasattr(v, "value") else v
            if nv in seen:
                continue
            seen.add(nv)
            normalized.append(nv)
        if not normalized:
            return []
        out: list[T] = []
        for start in range(0, len(normalized), 500):
            chunk = normalized[start : start + 500]
            placeholders = ",".join(f"$v{i}" for i in range(len(chunk)))
            params = {f"v{i}": val for i, val in enumerate(chunk)}
            rows, columns = self._read_fetch_with_columns(
                f"SELECT * FROM {sql_table} WHERE {column} IN ({placeholders})",
                params,
            )
            out.extend(
                hydrated
                for row in rows
                if (hydrated := self._hydrate_row(model, columns, row)) is not None
            )
        return out

    def _query_where(self, model: Type[T], extra_sql: str, params: dict, **filters) -> list[T]:
        """INTERNAL, beside its sibling `query_in`. `query`'s equality
        filters, plus one raw parameterized WHERE fragment ANDed on
        (#4921's area-by-rectangle read needs `pass_id = ? AND
        (list_contains($tiles, tile) OR bbox_w > ? OR bbox_h > ?)`, not a
        single-column equality or IN-list, so neither `query()` nor
        `query_in()` fits).

        `extra_sql` must be a **constant** -- a module-level string with no
        interpolation of caller values, never an f-string built per call
        (that was this method's first shape; a general "raw WHERE fragment"
        door on `Database` with values spliced in is exactly the SQL-
        injection shape its sibling methods guard against). Bind every
        value, including a whole list, through `params` (DuckDB `$name`
        placeholders; a list binds as one parameter for `list_contains`/
        `IN`) -- never string-formatted into `extra_sql` itself.
        `tests/unit/db/test_query_where_extra_sql_is_constant.py` walks
        this method's callers and fails on an f-string or other computed
        `extra_sql`.
        """
        sql_table = self._sql_table_name(model)
        self._ensure_table(model)

        for k in filters.keys():
            if not _VALID_IDENTIFIER.match(k):
                raise ValueError(f"Invalid column name: {k}")

        query_params: dict[str, Any] = dict(params)
        where_clauses = [extra_sql] if extra_sql else []
        for k, v in filters.items():
            nv = v.value if hasattr(v, "value") else v
            query_params[k] = nv
            where_clauses.append(f"{k} = ${k}")

        where = " AND ".join(where_clauses) if where_clauses else "TRUE"
        rows, columns = self._execute_fetch_with_columns(
            f"SELECT * FROM {sql_table} WHERE {where}",
            query_params,
        )
        if not rows:
            return []
        return [
            hydrated
            for row in rows
            if (hydrated := self._hydrate_row(model, columns, row)) is not None
        ]

    def scope_link_rows(self, folder_id: str, *, limit: int, offset: int, ids_cap: int) -> tuple[list[tuple], int]:
        """A folder scope's links rolled up and paged in ONE statement: ``(rows, total)``.

        The scope is the folder and everything filed under it; a link counts when either end is a scope
        document, a canvas item filed in the scope, or a live segment of a scope page. A segment end is
        reported against its page. A row is ``(from_kind, from_id, to_kind, to_id, link_type, count,
        rolled_up, link_ids)``, ``link_ids`` the first ``ids_cap`` by id. Only the page of rows is read.
        """
        from fichero_server.models import Document, Segment
        from fichero_server.models.canvas import CanvasItem
        from fichero_server.models.typed_links import TypedLink

        docs, segs, items, links = (
            self._sql_table_name(m) for m in (Document, Segment, CanvasItem, TypedLink))
        for model in (Document, Segment, CanvasItem, TypedLink):
            self._ensure_table(model)

        def end(side: str) -> str:
            return (
                f"CASE WHEN l.{side}_kind = 'segment' AND {side[0]}s.document_id IS NOT NULL THEN 'document' "
                f"ELSE l.{side}_kind END AS {side[0]}k, "
                f"CASE WHEN l.{side}_kind = 'segment' AND {side[0]}s.document_id IS NOT NULL "
                f"THEN {side[0]}s.document_id ELSE l.{side}_id END AS {side[0]}id, "
                f"(l.{side}_kind = 'segment' AND {side[0]}s.document_id IS NOT NULL) AS {side[0]}r"
            )

        sql = f"""
        {_subtree_cte("scope", "$folder", docs)},
        ends(id) AS (
            SELECT id FROM scope
            UNION SELECT id FROM {items} WHERE folder_id IN (SELECT id FROM scope)
            UNION SELECT id FROM {segs} WHERE document_id IN (SELECT id FROM scope) AND deleted_at IS NULL
        ),
        rl AS (
            SELECT l.id, l.link_type, {end("from")}, {end("to")}
            FROM {links} l
            LEFT JOIN {segs} fs ON l.from_kind = 'segment' AND fs.id = l.from_id
            LEFT JOIN {segs} ts ON l.to_kind = 'segment' AND ts.id = l.to_id
            WHERE l.deleted_at IS NULL
              AND (l.from_id IN (SELECT id FROM ends) OR l.to_id IN (SELECT id FROM ends))
        ),
        g AS (
            SELECT fk, fid, tk, tid, link_type, count(*) AS n, bool_or(fr OR tr) AS rolled,
                   list(id ORDER BY id)[1:$cap] AS ids
            FROM rl GROUP BY fk, fid, tk, tid, link_type
        )
        SELECT t.total, p.* FROM (SELECT count(*) AS total FROM g) t
        LEFT JOIN (SELECT * FROM g ORDER BY link_type, fid, tid, fk, tk LIMIT $limit OFFSET $offset) p ON TRUE
        ORDER BY p.link_type, p.fid, p.tid, p.fk, p.tk
        """
        got = self.execute_fetchall(
            sql, {"folder": folder_id, "cap": ids_cap, "limit": limit, "offset": offset})
        total = got[0][0]
        return [
            (fk, fid, tk, tid, link_type, n, rolled, list(ids))
            for _, fk, fid, tk, tid, link_type, n, rolled, ids in got if fk is not None
        ], total

    def scope_set_rows(
        self, folder_id: str, *, limit: int, offset: int, ids_cap: int,
    ) -> tuple[list[tuple[SimpleNamespace, int, list[str]]], int]:
        """A folder scope's sets, paged by id in ONE statement: ``(rows, total)``.

        A row is ``(item, member_count, member_ids)``: ``item`` has ``id``, ``text``, ``payload`` and
        ``folder_id``; ``member_ids`` is the first ``ids_cap`` live ``member_of`` sources by id.
        """
        from fichero_server.models import Document
        from fichero_server.models.canvas import CanvasItem, CanvasItemKind
        from fichero_server.models.typed_links import TypedLink

        docs, items, links = (self._sql_table_name(m) for m in (Document, CanvasItem, TypedLink))
        for model in (Document, CanvasItem, TypedLink):
            self._ensure_table(model)
        sql = f"""
        {_subtree_cte("scope", "$folder", docs)},
        s AS (SELECT id, text, payload, folder_id FROM {items}
              WHERE kind = $kind AND folder_id IN (SELECT id FROM scope)),
        m AS (SELECT to_id, count(*) AS n, list(from_id ORDER BY from_id)[1:$cap] AS ids FROM {links}
              WHERE link_type = 'member_of' AND deleted_at IS NULL AND to_id IN (SELECT id FROM s)
              GROUP BY to_id)
        SELECT t.total, p.id, p.text, p.payload, p.folder_id, coalesce(m.n, 0) AS n, m.ids
        FROM (SELECT count(*) AS total FROM s) t
        LEFT JOIN (SELECT * FROM s ORDER BY id LIMIT $limit OFFSET $offset) p ON TRUE
        LEFT JOIN m ON m.to_id = p.id
        ORDER BY p.id
        """
        got = self.execute_fetchall(sql, {
            "folder": folder_id, "kind": CanvasItemKind.set.value, "cap": ids_cap,
            "limit": limit, "offset": offset})
        fields = ("id", "text", "payload", "folder_id")
        rows = []
        for row in got:
            if row[1] is None:
                continue  # the total's row when the page is empty
            (item,) = self._field_records(CanvasItem, fields, [row[1:5]], fields)
            rows.append((item, row[5], list(row[6] or [])))
        return rows, got[0][0]

    def scope_order_rows(self, folder_id: str, *, limit: int, offset: int) -> tuple[list[tuple], int]:
        """A folder scope's live item orders, paged by id in ONE statement: ``(rows, total)``.

        A row is ``(id, name, kind, owner_kind, owner_id, entry_count)``.
        """
        from fichero_server.models import Document
        from fichero_server.models.reading_orders import ReadingOrder, ReadingOrderEntry

        docs, orders, entries = (
            self._sql_table_name(m) for m in (Document, ReadingOrder, ReadingOrderEntry))
        for model in (Document, ReadingOrder, ReadingOrderEntry):
            self._ensure_table(model)
        sql = f"""
        {_subtree_cte("scope", "$folder", docs)},
        o AS (SELECT id, name, kind, owner_kind, owner_id FROM {orders}
              WHERE owner_kind IS NOT NULL AND deleted_at IS NULL AND document_id IN (SELECT id FROM scope)),
        c AS (SELECT order_id, count(*) AS n FROM {entries} WHERE order_id IN (SELECT id FROM o) GROUP BY order_id)
        SELECT t.total, p.id, p.name, p.kind, p.owner_kind, p.owner_id, coalesce(c.n, 0)
        FROM (SELECT count(*) AS total FROM o) t
        LEFT JOIN (SELECT * FROM o ORDER BY id LIMIT $limit OFFSET $offset) p ON TRUE
        LEFT JOIN c ON c.order_id = p.id
        ORDER BY p.id
        """
        got = self.execute_fetchall(sql, {"folder": folder_id, "limit": limit, "offset": offset})
        return [tuple(row[1:]) for row in got if row[1] is not None], got[0][0]

    def query_in(self, model: Type[T], column: str, values) -> list[T]:
        """Query rows where `column` matches any of `values` (SQL ``IN``).

        ``query`` only supports single-equality filters; this pushes a
        set-membership filter down to SQL with a parameterized ``IN (...)``
        so callers stop pulling a whole table into Python just to filter it
        (the ``list_entities`` document-scope hot path, #1815).

        ``values`` is de-duplicated and chunked (DuckDB caps bound
        parameters), and enum members are unwrapped to their ``.value`` to
        match how they are stored. Returns ``[]`` for an empty ``values``.
        """
        sql_table = self._sql_table_name(model)
        self._ensure_table(model)

        # Validate column name to prevent SQL injection (same guard as query()).
        if not _VALID_IDENTIFIER.match(column):
            raise ValueError(f"Invalid column name: {column}")

        # Normalize enums and de-dup while preserving determinism.
        normalized: list[Any] = []
        seen: set[Any] = set()
        for v in values:
            nv = v.value if hasattr(v, "value") else v
            if nv in seen:
                continue
            seen.add(nv)
            normalized.append(nv)

        if not normalized:
            return []

        out: list[T] = []
        # Chunk to stay well under DuckDB's bound-parameter ceiling on huge
        # folder scopes (mirrors _collect_folder_descendants_helper).
        for start in range(0, len(normalized), 500):
            chunk = normalized[start : start + 500]
            placeholders = ",".join(f"$v{i}" for i in range(len(chunk)))
            params = {f"v{i}": val for i, val in enumerate(chunk)}
            rows, columns = self._execute_fetch_with_columns(
                f"SELECT * FROM {sql_table} WHERE {column} IN ({placeholders})",
                params,
            )
            if not rows:
                continue
            out.extend(
                hydrated
                for row in rows
                if (hydrated := self._hydrate_row(model, columns, row)) is not None
            )
        return out

    def query_json_list_intersects(self, model: Type[T], column: str, values) -> list[T]:
        """Query JSON-list rows whose ``column`` contains any supplied id."""
        if not _VALID_IDENTIFIER.match(column):
            raise ValueError(f"Invalid column name: {column}")
        values = list(dict.fromkeys(value for value in values if value))
        if not values:
            return []
        sql_table = self._sql_table_name(model)
        self._ensure_table(model)
        out: list[T] = []
        for start in range(0, len(values), 200):
            chunk = values[start : start + 200]
            clauses = " OR ".join(f"{column} LIKE $v{i}" for i in range(len(chunk)))
            params = {f"v{i}": f'%"{value}"%' for i, value in enumerate(chunk)}
            rows, columns = self._execute_fetch_with_columns(
                f"SELECT * FROM {sql_table} WHERE {clauses}", params
            )
            out.extend(
                hydrated
                for row in rows
                if (hydrated := self._hydrate_row(model, columns, row)) is not None
            )
        return out

    def workflow_rows_for_list(self, folder_path: str | None = None) -> list["Workflow"]:
        """Load valid workflows, skipping legacy rows that no longer validate."""
        from fichero_server.models import Workflow

        sql_table = self._sql_table_name(Workflow)
        self._ensure_table(Workflow)
        if folder_path is None:
            rows, columns = self._execute_fetch_with_columns(f"SELECT * FROM {sql_table}")
        else:
            rows, columns = self._execute_fetch_with_columns(
                f"SELECT * FROM {sql_table} WHERE folder_path = ?",
                (folder_path,),
            )

        workflows: list[Workflow] = []
        for row in rows:
            raw = dict(zip(columns, row))
            if raw.get("id") is None:
                logger.warning("Skipping invalid workflow row with NULL id during list")
                continue
            try:
                workflows.append(Workflow(**self._parse_json_fields(Workflow, raw)))
            except Exception as exc:
                logger.warning(
                    "Skipping invalid workflow %s during list: %s",
                    raw.get("id", "<unknown>"),
                    exc,
                )
        return workflows

    def query_page(self, model: Type[T], *, limit: int, offset: int = 0, order_by: str = "id") -> list[T]:
        """Return a stable, bounded page without hydrating the whole table. `order_by` is one column (`rowid` is table
        order, the order `all()` returns)."""
        if limit < 1 or offset < 0:
            raise ValueError("limit must be positive and offset must not be negative")
        if not _VALID_IDENTIFIER.match(order_by):
            raise ValueError(f"Invalid column name: {order_by}")

        sql_table = self._sql_table_name(model)
        self._ensure_table(model)
        rows, columns = self._execute_fetch_with_columns(
            f"SELECT * FROM {sql_table} ORDER BY {order_by} LIMIT $limit OFFSET $offset",
            {"limit": limit, "offset": offset},
        )
        return [
            hydrated
            for row in rows
            if (hydrated := self._hydrate_row(model, columns, row)) is not None
        ]

    def artifacts_page(
        self,
        *,
        artifact_type: str | None = None,
        run_id: str | None = None,
        step_name: str | None = None,
        ids: list[str] | None = None,
        hide_trashed: bool = False,
        limit: int,
        offset: int = 0,
    ) -> tuple[list["Artifact"], int]:
        """One DB-side page of artifacts plus the total match count (#4319).

        ``hide_trashed`` leaves out the artifacts of a document in the Trash, in the same WHERE as the count and the page, so
        paging and ``total`` stay true (`safety.trash.dependants-go-with-their-source`).

        Replaces the listing route's full-scan + Python-sort + slice: the
        WHERE, ORDER BY, LIMIT and OFFSET all run in DuckDB, so a large
        library never hydrates every artifact row per request.

        Ordering: newest first (``created_at DESC``) for the library-wide
        browse; a run-scoped listing (``run_id`` set) instead orders by
        pipeline ``sequence`` ascending with NULLs last (legacy artifacts
        persisted before #4313), then ``created_at``, so a run's passes read
        in execution order.
        """
        from fichero_server.models import Artifact

        if limit < 1 or offset < 0:
            raise ValueError("limit must be positive and offset must not be negative")

        self._ensure_table(Artifact)
        sql_table = self._sql_table_name(Artifact)

        clauses: list[str] = []
        params: dict[str, Any] = {}
        for column, value in (
            ("artifact_type", artifact_type),
            ("run_id", run_id),
            ("step_name", step_name),
        ):
            if value is not None:
                clauses.append(f"{column} = ${column}")
                params[column] = value
        if ids is not None:
            # ``ids=[]`` matches nothing: a change event that names no row fetches no row.
            if not ids:
                return [], 0
            marks = ", ".join(f"$artifact_id{index}" for index in range(len(ids)))
            clauses.append(f"id IN ({marks})")
            params.update({f"artifact_id{index}": value for index, value in enumerate(ids)})
        if hide_trashed:
            clauses.append(
                "(document_id IS NULL OR document_id NOT IN (SELECT id FROM documents WHERE deleted_at IS NOT NULL))"
            )
        where = f" WHERE {' AND '.join(clauses)}" if clauses else ""

        total_row = self._execute(
            f"SELECT COUNT(*) FROM {sql_table}{where}",
            dict(params) if params else None,
            fetch="one",
        )
        total = int(total_row[0]) if total_row else 0

        order = (
            "sequence ASC NULLS LAST, created_at ASC, id ASC"
            if run_id is not None
            else "created_at DESC, id DESC"
        )
        rows, columns = self._execute_fetch_with_columns(
            f"SELECT * FROM {sql_table}{where} "
            f"ORDER BY {order} LIMIT $page_limit OFFSET $page_offset",
            {**params, "page_limit": limit, "page_offset": offset},
        )
        items = [
            hydrated
            for row in rows
            if (hydrated := self._hydrate_row(Artifact, columns, row)) is not None
        ]
        return items, total

    def segments_page(
        self,
        *,
        document_ids: list[str],
        kind: str | None = None,
        pass_id: str | None = None,
        include_furniture: bool = True,
        limit: int,
        offset: int = 0,
    ) -> tuple[list["Segment"], int]:
        """One DB-side page of segments across MANY documents, plus the total.

        For `source.editor.library-lists-segments` (#4941): a Library that lists
        segments cannot ask per document. Every segments read before this one was
        scoped to a single document or a single segment, so a project-wide list would
        have been one request per page of the book — the N+1 the one-store seam exists
        to avoid, moved from the app into the engine.

        `document_ids` is the scope, resolved by the CALLER (a folder's descendants, a
        selection, a search's hits). Kept out of here on purpose: walking the document
        tree is a different question from paging segment rows, and mixing them would
        make this method's cost depend on a tree it cannot see.

        Deleted rows are never returned — a list of a project's segments is a list of
        what is there.

        Ordering is `document_id, bbox_y, bbox_x, id`: down and ACROSS each page, then
        the id as a total tie-break. Two reasons, and both matter. It is stable, so a
        page break falls in the same place every time and two requests cannot show one
        row twice while never showing another — `created_at` cannot do that, because
        rows written in one transaction share a timestamp. And it is the same order
        `segment_order_key` uses for a page's reading order, so a scoped list reads
        the way the page reads rather than in some third sequence.

        NOT `box_index`: a real row has no such column. The engine's index for a row
        lives in `metadata["box_index"]` and is resolved per pass by the read seam
        (`segment_read_from_row`'s own docstring says so), so ordering by it here would
        have to unpack JSON for every row in the scope — and would order by a value
        that is only meaningful within one pass.

        Raw SQL lives here rather than in a route, per the persistence rule (#1876).
        """
        from fichero_server.models import Segment

        if limit < 1 or offset < 0:
            raise ValueError("limit must be positive and offset must not be negative")
        if not document_ids:
            return [], 0

        self._ensure_table(Segment)
        sql_table = self._sql_table_name(Segment)

        placeholders = ", ".join(f"$doc{index}" for index in range(len(document_ids)))
        params: dict[str, Any] = {
            f"doc{index}": value for index, value in enumerate(document_ids)
        }
        clauses = [f"document_id IN ({placeholders})", "deleted_at IS NULL"]
        if kind is not None:
            clauses.append("kind = $kind")
            params["kind"] = kind
        if pass_id is not None:
            clauses.append("pass_id = $pass_id")
            params["pass_id"] = pass_id
        if not include_furniture:
            # A running head is on the page and is not the text of the document; a
            # project-wide list of lines should be able to leave it out.
            clauses.append("(is_furniture IS NULL OR is_furniture = FALSE)")
        where = f" WHERE {' AND '.join(clauses)}"

        total_row = self._execute(
            f"SELECT COUNT(*) FROM {sql_table}{where}", dict(params), fetch="one"
        )
        total = int(total_row[0]) if total_row else 0

        rows, columns = self._execute_fetch_with_columns(
            f"SELECT * FROM {sql_table}{where} "
            "ORDER BY document_id ASC, bbox_y ASC NULLS LAST, bbox_x ASC NULLS LAST, id ASC "
            "LIMIT $page_limit OFFSET $page_offset",
            {**params, "page_limit": limit, "page_offset": offset},
        )
        items = [
            hydrated
            for row in rows
            if (hydrated := self._hydrate_row(Segment, columns, row)) is not None
        ]
        return items, total

    def commit(self) -> None:
        """Commit pending DuckDB work through the typed DB wrapper."""
        with self._volume_guard():
            self.conn.commit()

    def knowledge_claim_entity_id_values(
        self,
        *,
        source_document_id: str | None = None,
        entity_id: str | None = None,
    ) -> list[Any]:
        """Return raw ``entity_ids`` column values from knowledge claims.

        The column stores JSON/list payloads depending on migration vintage;
        callers keep the existing defensive parsing behavior.
        """
        if source_document_id is not None and entity_id is not None:
            rows = self._execute(
                """
                SELECT entity_ids FROM knowledgeclaims
                WHERE source_document_id = $source_document_id
                  AND entity_ids LIKE $needle
                """,
                {
                    "source_document_id": source_document_id,
                    "needle": f'%"{entity_id}"%',
                },
                fetch="all",
            )
        elif source_document_id is not None:
            rows = self._execute(
                "SELECT entity_ids FROM knowledgeclaims WHERE source_document_id = $id",
                {"id": source_document_id},
                fetch="all",
            )
        elif entity_id is not None:
            rows = self._execute(
                "SELECT entity_ids FROM knowledgeclaims WHERE entity_ids LIKE $needle",
                {"needle": f'%"{entity_id}"%'},
                fetch="all",
            )
        else:
            rows = self._execute("SELECT entity_ids FROM knowledgeclaims", fetch="all")
        return [row[0] for row in rows]

    def knowledge_claim_source_document_ids_for_entity(
        self, entity_id: str
    ) -> list[str | None]:
        """Return source document ids for claims whose entity list mentions an id."""
        rows = self._execute(
            "SELECT source_document_id FROM knowledgeclaims WHERE entity_ids LIKE $needle",
            {"needle": f'%"{entity_id}"%'},
            fetch="all",
        )
        return [row[0] for row in rows]

    def knowledge_claims_for_seed_documents(
        self, doc_ids: set[str]
    ) -> list[Any]:
        """Claims linked to any seed document by source_document_id or source_ids."""
        from fichero_server.models.knowledge import KnowledgeClaim as KnowledgeClaimModel

        if not doc_ids:
            return []

        claims_by_id = {
            claim.id: claim
            for claim in self.query_in(
                KnowledgeClaimModel, "source_document_id", list(doc_ids)
            )
        }
        extra_ids: set[str] = set()
        doc_id_list = list(doc_ids)
        for start in range(0, len(doc_id_list), 200):
            chunk = doc_id_list[start : start + 200]
            clauses = " OR ".join(f"source_ids LIKE $d{i}" for i in range(len(chunk)))
            params = {f"d{i}": f'%"{doc_id}"%' for i, doc_id in enumerate(chunk)}
            rows = self.execute_fetchall(
                f"SELECT id FROM knowledgeclaims WHERE {clauses}",
                params,
            )
            extra_ids.update(claim_id for (claim_id,) in rows if claim_id)

        missing_ids = extra_ids - set(claims_by_id)
        if missing_ids:
            for claim in self.query_in(KnowledgeClaimModel, "id", list(missing_ids)):
                claims_by_id[claim.id] = claim
        return list(claims_by_id.values())

    def knowledge_claims_for_entity_frontier(
        self,
        entity_ids: set[str],
        *,
        exclude_ids: set[str] | None = None,
        limit: int | None = None,
    ) -> list[Any]:
        """Claims whose entity_ids JSON list intersects the frontier ids."""
        from fichero_server.models.knowledge import KnowledgeClaim as KnowledgeClaimModel

        if not entity_ids or limit == 0:
            return []

        claim_ids: list[str] = []
        seen: set[str] = set()
        entity_id_list = list(entity_ids)
        excluded = list(exclude_ids or [])

        for start in range(0, len(entity_id_list), 50):
            remaining = None if limit is None else limit - len(claim_ids)
            if remaining is not None and remaining <= 0:
                break

            chunk = entity_id_list[start : start + 50]
            clauses = " OR ".join(f"entity_ids LIKE $e{i}" for i in range(len(chunk)))
            params = {f"e{i}": f'%"{entity_id}"%' for i, entity_id in enumerate(chunk)}
            sql = f"SELECT id FROM knowledgeclaims WHERE ({clauses})"
            if excluded:
                exclude_placeholders = ",".join(f"$x{i}" for i in range(len(excluded)))
                sql += f" AND id NOT IN ({exclude_placeholders})"
                params.update({f"x{i}": claim_id for i, claim_id in enumerate(excluded)})
            if remaining is not None:
                sql += f" LIMIT {remaining}"

            rows = self.execute_fetchall(sql, params)
            for (claim_id,) in rows:
                if not claim_id or claim_id in seen:
                    continue
                seen.add(claim_id)
                claim_ids.append(claim_id)

        return self.query_in(KnowledgeClaimModel, "id", claim_ids)

    def knowledge_entity_canonical_name(self, entity_id: str) -> str | None:
        """Return a single entity's canonical name, if present."""
        row = self._execute(
            "SELECT canonical_name FROM knowledgeentitys WHERE id = $id",
            {"id": entity_id}, fetch="one"
        )
        return row[0] if row and row[0] else None

    def person_entity_names(self) -> list[str]:
        """The canonical names of this project's knowledge-graph entities of kind person."""
        rows = self._execute("SELECT canonical_name FROM knowledgeentitys WHERE entity_type = 'person'", {}, fetch="all")
        return [r[0] for r in rows or [] if r[0]]

    def knowledge_entity_ids_scoped_to_documents(self, doc_ids: set[str]) -> set[str]:
        """Entity ids whose ``source_document_ids`` JSON list intersects doc ids."""
        if not doc_ids:
            return set()

        found: set[str] = set()
        doc_id_list = list(doc_ids)
        for start in range(0, len(doc_id_list), 200):
            chunk = doc_id_list[start : start + 200]
            clauses = " OR ".join(
                f"source_document_ids LIKE $d{i}" for i in range(len(chunk))
            )
            params = {f"d{i}": f'%"{doc_id}"%' for i, doc_id in enumerate(chunk)}
            rows = self._execute(
                f"SELECT id FROM knowledgeentitys WHERE {clauses}",
                params,
                fetch="all",
            )
            for (entity_id,) in rows:
                if entity_id:
                    found.add(entity_id)
        return found

    def entity_document_link_rows(self, entity_id: str, limit: int) -> list[tuple]:
        """Documents that mention an entity, with claim count and first excerpt."""
        return self._execute(
            """
            SELECT c.source_document_id,
                   d.name,
                   d.doc_type,
                   d.file_type,
                   COUNT(*) AS claim_count,
                   MIN(c.source_excerpt) AS first_excerpt
            FROM knowledgeclaims c
            LEFT JOIN documents d ON d.id = c.source_document_id
            WHERE c.entity_ids LIKE $needle
            GROUP BY c.source_document_id, d.name, d.doc_type, d.file_type
            ORDER BY claim_count DESC, d.name
            LIMIT $limit
            """,
            {"needle": f'%"{entity_id}"%', "limit": limit},
            fetch="all",
        )

    def knowledge_claim_excerpts_for_entity(
        self, entity_id: str, limit: int
    ) -> list[str]:
        """Representative non-empty claim excerpts for an entity."""
        rows = self._execute(
            """
            SELECT source_excerpt FROM knowledgeclaims
            WHERE entity_ids LIKE $needle
              AND source_excerpt IS NOT NULL
              AND length(source_excerpt) > 0
            ORDER BY length(source_excerpt) ASC
            LIMIT $limit
            """,
            {"needle": f'%"{entity_id}"%', "limit": limit},
            fetch="all",
        )
        return [excerpt for (excerpt,) in rows if excerpt]

    def entity_document_claim_counts(
        self, entity_id: str, limit: int
    ) -> list[tuple[str, int]]:
        """Source document ids and claim counts for biography assembly."""
        rows = self._execute(
            """
            SELECT source_document_id, COUNT(*) AS claim_count
            FROM knowledgeclaims
            WHERE entity_ids LIKE $needle
            GROUP BY source_document_id
            ORDER BY claim_count DESC
            LIMIT $limit
            """,
            {"needle": f'%"{entity_id}"%', "limit": limit},
            fetch="all",
        )
        return [(doc_id, int(claim_count or 0)) for doc_id, claim_count in rows]

    def artifact_data_for_types(self, artifact_types: Sequence[str]) -> list[Any]:
        """Return artifact data blobs for a fixed set of artifact types."""
        if not artifact_types:
            return []
        placeholders = ",".join(f"$t{i}" for i in range(len(artifact_types)))
        params = {f"t{i}": artifact_type for i, artifact_type in enumerate(artifact_types)}
        rows = self._execute(
            f"SELECT data FROM artifacts WHERE artifact_type IN ({placeholders})",
            params,
            fetch="all",
        )
        return [row[0] for row in rows]

    def document_page_content(self, document_id: str) -> str | None:
        """Return a document's full page content by id."""
        row = self._execute(
            "SELECT page_content FROM documents WHERE id = $id",
            {"id": document_id}, fetch="one"
        )
        return row[0] if row else None

    def live_document_identity_rows(self, document_ids: Sequence[str]) -> list[tuple]:
        """(id, name, doc_type, file_type) for each document in `document_ids` that is not deleted."""
        ids = [doc_id for doc_id in dict.fromkeys(document_ids) if doc_id]
        if not ids:
            return []
        placeholders = ",".join(f"$d{i}" for i in range(len(ids)))
        return self._execute(
            f"SELECT id, name, doc_type, file_type FROM documents "
            f"WHERE id IN ({placeholders}) AND deleted_at IS NULL",
            {f"d{i}": doc_id for i, doc_id in enumerate(ids)},
            fetch="all",
        )

    def artifact_entity_document_matches(
        self,
        *,
        query: str,
        limit: int,
        artifact_types: Sequence[str],
    ) -> list[tuple]:
        """Documents whose extracted artifact JSON contains a query substring."""
        if not query.strip() or not artifact_types:
            return []
        placeholders = ",".join(f"$t{i}" for i in range(len(artifact_types)))
        params: dict[str, object] = {
            "needle": f"%{query.strip().lower()}%",
            "limit": limit,
        }
        for i, artifact_type in enumerate(artifact_types):
            params[f"t{i}"] = artifact_type
        return self._execute(
            f"""
            SELECT DISTINCT a.document_id, d.name, d.doc_type, d.file_type
            FROM artifacts a
            JOIN documents d ON d.id = a.document_id
            WHERE a.artifact_type IN ({placeholders})
              AND d.deleted_at IS NULL
              AND lower(CAST(a.data AS VARCHAR)) LIKE $needle
            LIMIT $limit
            """,
            params,
            fetch="all",
        )

    def artifact_content_matches(self, *, query: str, limit: int) -> list[tuple]:
        """Artifacts whose text content or structured data contains the query.

        The unified-object leg of search (#4118): transcriptions, summaries,
        translations, catalogues — anything a workflow emitted. Returns
        (document_id, document_name, artifact_type, body) rows; the route
        builds the display snippet. ponytail: substring match like the entity
        bridge — swap in FTS when artifact volume makes LIKE measurably slow.
        """
        if not query.strip():
            return []
        return self._execute(
            """
            SELECT a.document_id, d.name, a.artifact_type,
                   COALESCE(a.content, CAST(a.data AS VARCHAR)) AS body
            FROM artifacts a
            JOIN documents d ON d.id = a.document_id
            WHERE d.deleted_at IS NULL
              AND (
                lower(COALESCE(a.content, '')) LIKE $needle
                OR lower(COALESCE(CAST(a.data AS VARCHAR), '')) LIKE $needle
              )
            ORDER BY a.created_at DESC
            LIMIT $limit
            """,
            {"needle": f"%{query.strip().lower()}%", "limit": limit},
            fetch="all",
        )

    def recent_content_document_rows(self, limit: int) -> list[tuple]:
        """Most recently updated documents with non-empty page content."""
        return self._execute(
            """
            SELECT d.id, d.name, d.doc_type, d.file_type, d.updated_at, d.page_content
            FROM documents d
            WHERE d.deleted_at IS NULL
              AND d.page_content IS NOT NULL
              AND length(d.page_content) > 0
            ORDER BY d.updated_at DESC
            LIMIT $limit
            """,
            {"limit": limit},
            fetch="all",
        )

    def keyword_artifact_rows(self) -> list[tuple[Any, str]]:
        """Keyword artifact data plus document id for keyword cloud counts."""
        return self._execute(
            "SELECT data, document_id FROM artifacts WHERE artifact_type = 'keywords'",
            fetch="all",
        )

    def knowledge_table_signature(self, table_name: str) -> tuple[int, str]:
        """Return ``(count, max_updated_at)`` for cacheable KG tables."""
        if not _VALID_IDENTIFIER.match(table_name):
            raise ValueError(f"Invalid table name: {table_name}")
        if table_name not in {"knowledgeclaims", "knowledgeentitys"}:
            raise ValueError(f"Unsupported knowledge table: {table_name}")
        row = self._execute(
            f"SELECT COUNT(*), MAX(updated_at) FROM {table_name}", fetch="one"
        )
        if not row:
            return (0, "")
        return (int(row[0] or 0), str(row[1]) if row[1] is not None else "")

    def delete(self, obj: BaseModel) -> None:
        """Delete an object by ID."""
        sql_table = self._sql_table_name(obj)
        self._ensure_table(type(obj))

        with self.transaction() if type(obj).__name__ == "KnowledgeClaim" else nullcontext():
            self._execute(f"DELETE FROM {sql_table} WHERE id = $id", {"id": obj.id})
            if type(obj).__name__ == "KnowledgeClaim":
                self._delete_kg_mentions([obj.id])
        if type(obj).__name__ == "SavedSearch":
            self._delete_saved_search_document(obj.id)
        if type(obj).__name__ == "KnowledgeEntity":
            self._delete_filed_entity_document(obj.id)
        if type(obj).__name__ == "SpatialRoom":
            self._delete_spatial_room_document(obj.id)
        if type(obj).__name__ == "ResearchProject":
            self._delete_research_workspace_document(obj.id)
        if type(obj).__name__ in {"ResearchPlan", "ResearchTask", "ResearchStep"}:
            self._delete_research_content_document(obj.id)
        if type(obj).__name__ == "Note":
            self._delete_note_document(obj.id)
        if type(obj).__name__ == "Milestone":
            self._delete_milestone_document(obj.id)
        if type(obj).__name__ == "Workflow":
            self._delete_workflow_document(obj.id)
        if type(obj).__name__ == "ImageEditChain":
            from fichero_server.db.storage import drop_edited_pictures

            drop_edited_pictures(self.path.parent, obj.document_id)

    def _save_saved_search_document(self, saved: BaseModel) -> None:
        """Mirror a SavedSearch row into the document tree as a smart folder."""
        from fichero_server.models import DocType, Document

        existing = self.get(Document, saved.id)
        metadata = (
            dict(existing.metadata)
            if existing is not None and isinstance(existing.metadata, dict)
            else {}
        )
        metadata.update({
            "node_class": "smart_folder",
            "saved_search_id": saved.id,
            "saved_search_query": saved.query,
            "saved_search_filters": saved.filters,
            "saved_search_is_smart_search": saved.is_smart_search,
            "saved_search_type": saved.search_type,
            "saved_search_sort_by": saved.sort_by,
            "saved_search_sort_direction": saved.sort_direction,
            "saved_search_created_by": saved.created_by,
            "saved_search_folder_path": saved.folder_path,
        })

        attributes = (
            dict(existing.attributes)
            if existing is not None and isinstance(existing.attributes, dict)
            else {}
        )
        attributes.update({
            "query": saved.query,
            "name": saved.name,
            "filters": saved.filters,
            "is_smart_search": saved.is_smart_search,
            "search_type": saved.search_type,
            "sort_by": saved.sort_by,
            "sort_direction": saved.sort_direction,
            "created_by": saved.created_by,
            "folder_path": saved.folder_path,
        })

        doc = existing or Document(id=saved.id, name=saved.name or saved.query)
        doc.name = saved.name or saved.query
        doc.node_kind = _SAVED_SEARCH_NODE_KIND
        doc.doc_type = DocType.folder
        doc.prototype_key = _SAVED_SEARCH_PROTOTYPE_KEY
        doc.sort_order = saved.sort_order
        doc.metadata = metadata
        doc.attributes = attributes
        doc.curated_items = [{
            "id": _SAVED_SEARCH_QUERY_ITEM_ID,
            "kind": "saved_search_query",
            "query": saved.query,
        }]
        doc.created_at = saved.created_at
        doc.updated_at = saved.updated_at
        self.save(doc)

    def _save_note_document(self, note: BaseModel) -> None:
        """Mirror a note row into the document tree."""
        from fichero_server.models import DocType, Document

        existing = self.get(Document, note.id)
        metadata = (
            dict(existing.metadata)
            if existing is not None and isinstance(existing.metadata, dict)
            else {}
        )
        metadata.update({"node_class": _NOTE_NODE_KIND, "note_id": note.id})
        attributes = (
            dict(existing.attributes)
            if existing is not None and isinstance(existing.attributes, dict)
            else {}
        )
        attributes.update({
            "body": note.body,
            "kind": note.kind.value,
            "tags": note.tags,
            "linked_note_ids": note.linked_note_ids,
            "linked_entity_ids": note.linked_entity_ids,
            "linked_claim_ids": note.linked_claim_ids,
            "linked_document_ids": note.linked_document_ids,
            "page_id": note.page_id,
            "folder_id": note.folder_id,
            "linked_structure_node_id": note.linked_structure_node_id,
            "address": note.address,
            "parent_address": note.parent_address,
            "author_type": note.author_type,
            "created_by": note.created_by,
        })

        doc = existing or Document(id=note.id, name=note.title or "Untitled note")
        doc.parent_id = self._note_parent_id(note)
        doc.name = note.title or note.address or "Untitled note"
        doc.node_kind = _NOTE_NODE_KIND
        doc.doc_type = DocType.file
        doc.prototype_key = _NOTE_PROTOTYPE_KEY
        doc.metadata = metadata
        doc.attributes = attributes
        doc.created_at = note.created_at
        doc.updated_at = note.updated_at
        self.save(doc)

    def _save_milestone_document(self, milestone: BaseModel) -> None:
        """Mirror a milestone row into the document tree."""
        from fichero_server.models import DocType, Document

        existing = self.get(Document, milestone.id)
        metadata = (
            dict(existing.metadata)
            if existing is not None and isinstance(existing.metadata, dict)
            else {}
        )
        metadata.update({
            "node_class": _MILESTONE_NODE_KIND,
            "milestone_id": milestone.id,
        })
        attributes = (
            dict(existing.attributes)
            if existing is not None and isinstance(existing.attributes, dict)
            else {}
        )
        attributes.update({
            "description": milestone.description,
            "status": milestone.status,
            "metadata": milestone.metadata,
            "created_by": milestone.created_by,
        })

        doc = existing or Document(id=milestone.id, name=milestone.title)
        doc.parent_id = milestone.parent_id
        doc.name = milestone.title
        doc.node_kind = _MILESTONE_NODE_KIND
        doc.doc_type = DocType.file
        doc.prototype_key = _MILESTONE_PROTOTYPE_KEY
        doc.metadata = metadata
        doc.attributes = attributes
        doc.created_at = milestone.created_at
        doc.updated_at = milestone.updated_at
        self.save(doc)

    def _save_workflow_document(self, workflow: BaseModel) -> None:
        """Mirror a Workflow row into the document tree for sidebar placement.

        MIRROR, not fold (#11 Phase 1): the ``workflows`` table stays the
        single source of truth — ``WorkflowStore``/the ``/api/workflows``
        routes keep reading and writing it directly, and ``get``/``all``/
        ``query`` for ``Workflow`` are deliberately NOT overridden here
        (unlike ``SavedSearch``). This mirror only exists so the workflow
        shows up as a node in the sidebar tree, same as
        ``_save_milestone_document``/``_save_note_document``.

        ``scope``/``read_only`` ride on the mirror document's ``attributes``
        dict (no new `workflows` table column): every system-seeded preset
        (``is_system=True``) is placed under the locked "Default Workflows"
        container and marked ``read_only``; everything else is a normal
        library-scoped, writable node at the tree root. ``read_only`` is
        ENFORCED on both write surfaces: workflow routes via
        ``_reject_if_read_only`` (403) and document update/move/delete via
        ``_reject_if_document_read_only`` in ``routes/document/documents.py``.
        Seeding bypasses both (direct ``db.save``), so re-seeds still work.
        """
        from fichero_server.models import DocType, Document

        is_system = bool(getattr(workflow, "is_system", False))
        if is_system:
            from fichero_server.workflows.validation import workflow_is_direct_runnable

            if not workflow_is_direct_runnable(getattr(workflow, "config", None)):
                # Sub-workflow components and internally-flagged presets
                # (#4324) are excluded from the workflow BAR's verb list —
                # WorkflowBarPolicy.families requires `canRunDirectly` — so
                # the "Default Workflows" sidebar folder must not show them
                # either; a folder full of entries that silently refuse to
                # run standalone is the mismatch Daniel hit. No mirror
                # document at all, rather than a hidden/locked one: keeping a
                # component addressable by id here would still let it be
                # opened and "run" from the sidebar's own context menu.
                #
                # Idempotent healing: seeding runs on every library open
                # (`DatabaseManager.get_database`), so a mirror created by an
                # older engine build before this rule existed is dropped the
                # next time this preset is (re-)saved, rather than lingering.
                self._execute(
                    "DELETE FROM documents WHERE id = $id", {"id": workflow.id}
                )
                return

            self._seed_default_workflows_container()
            container_parent_id = self._ensure_default_workflows_subfolder(
                workflow.folder_path
            )

        existing = self.get(Document, workflow.id)
        metadata = (
            dict(existing.metadata)
            if existing is not None and isinstance(existing.metadata, dict)
            else {}
        )
        metadata.update({
            "node_class": _WORKFLOW_NODE_KIND,
            "workflow_id": workflow.id,
        })
        attributes = (
            dict(existing.attributes)
            if existing is not None and isinstance(existing.attributes, dict)
            else {}
        )
        attributes.update({
            "format": workflow.format,
            "provider": workflow.provider,
            "tags": workflow.tags,
            "is_template": workflow.is_template,
            "is_system": is_system,
            "folder_path": workflow.folder_path,
            "scope": "global" if is_system else "library",
            "read_only": is_system,
        })

        doc = existing or Document(id=workflow.id, name=workflow.name)
        # SYSTEM presets must always render: pre-lock databases can hold
        # soft-deleted preset mirror rows (document deletes only started
        # refusing read_only nodes later), and without this a preset stays
        # invisible forever. Gated on is_system — resurrecting USER workflow
        # mirrors here would silently reverse a user's delete whenever any
        # save touches the workflow (e.g. a run updating updated_at).
        if is_system:
            doc.deleted_at = None
            doc.deleted_by = None
        doc.parent_id = (
            container_parent_id
            if is_system
            else (existing.parent_id if existing is not None and existing.parent_id else self._workflows_home())
        )
        doc.name = workflow.name
        doc.node_kind = _WORKFLOW_NODE_KIND
        doc.doc_type = DocType.file
        doc.prototype_key = _WORKFLOW_PROTOTYPE_KEY
        doc.sort_order = workflow.sort_order
        doc.metadata = metadata
        doc.attributes = attributes
        doc.created_at = workflow.created_at
        doc.updated_at = workflow.updated_at
        self.save(doc)

    def _seed_default_workflows_container(self) -> None:
        """Idempotently seed the locked, read-only "Default Workflows" folder.

        Deterministic id so reopening a library never mints a second
        container. Name/scope/read_only are re-asserted on every call —
        it's locked, so a user rename shouldn't stick.
        """
        if not hasattr(self.conn, "execute"):
            return

        from fichero_server.models import DocType, Document

        self._seed_workflows_container()
        existing = self.get(Document, _DEFAULT_WORKFLOWS_CONTAINER_ID)
        doc = existing or Document(
            id=_DEFAULT_WORKFLOWS_CONTAINER_ID, name="Default Workflows"
        )
        doc.name = "Default Workflows"
        doc.parent_id = _WORKFLOWS_CONTAINER_ID
        doc.doc_type = DocType.folder
        doc.node_kind = _WORKFLOW_CONTAINER_NODE_KIND
        doc.prototype_key = _FOLDER_PROTOTYPE_KEY
        attributes = (
            dict(existing.attributes)
            if existing is not None and isinstance(existing.attributes, dict)
            else {}
        )
        attributes.update({"scope": "global", "read_only": True, "system": True})
        doc.attributes = attributes
        self.save(doc)

        # Drop legacy subfolder rows minted with a slash in their id (the
        # pre-fix scheme, e.g. "system-default-workflows:/Transcribe"). Those
        # ids can't be routed by /api/documents/{doc_id}/children, so they'd
        # linger as un-expandable duplicates once the ":"-joined nodes are
        # re-seeded by the backfill. The container id itself has no "/", so
        # this LIKE never removes it.
        self._execute(
            "DELETE FROM documents WHERE node_kind = $kind AND id LIKE '%/%'",
            {"kind": _WORKFLOW_CONTAINER_NODE_KIND},
        )

    def _workflows_home(self) -> str | None:
        """Where a new workflow of the person's goes: the "Workflows" folder where this project has one."""
        from fichero_server.models import Document

        return _WORKFLOWS_CONTAINER_ID if self.get(Document, _WORKFLOWS_CONTAINER_ID) is not None else None

    def _seed_workflows_container(self) -> None:
        """Idempotently seed "Workflows": a root folder that holds the person's workflows and the locked
        "Default Workflows" folder. Its name is re-asserted (a system folder); it is not read-only, since the
        person's own workflows live in it. Workflows a library kept loose at its root move in (2026-10-11)."""
        from fichero_server.models import DocType, Document

        existing = self.get(Document, _WORKFLOWS_CONTAINER_ID)
        doc = existing or Document(id=_WORKFLOWS_CONTAINER_ID, name="Workflows")
        doc.name = "Workflows"
        doc.parent_id = None
        doc.deleted_at = None
        doc.doc_type = DocType.folder
        doc.node_kind = _WORKFLOW_CONTAINER_NODE_KIND
        doc.prototype_key = _FOLDER_PROTOTYPE_KEY
        attributes = dict(existing.attributes) if existing is not None and isinstance(existing.attributes, dict) else {}
        attributes.update({"scope": "global", "read_only": False, "system": True})
        doc.attributes = attributes
        self.save(doc)
        self._execute(
            "UPDATE documents SET parent_id = $parent WHERE node_kind = $kind AND parent_id IS NULL",
            {"parent": _WORKFLOWS_CONTAINER_ID, "kind": _WORKFLOW_NODE_KIND},
        )

    def delete_default_workflow_container_nodes(self) -> None:
        """Drop the locked "Default Workflows" container and its subfolders.

        Used when healing a non-global library that was seeded with the
        presets before they became global-only (#4102). Scoped to the
        system container node kind, so a user's own workflow folders are
        untouched.
        """
        if not hasattr(self.conn, "execute"):
            return

        self._execute(
            # "Workflows" shares the kind but holds the person's own workflows: never dropped here.
            "DELETE FROM documents WHERE node_kind = $kind AND id <> $keep",
            {"kind": _WORKFLOW_CONTAINER_NODE_KIND, "keep": _WORKFLOWS_CONTAINER_ID},
        )

    def _ensure_default_workflows_subfolder(self, folder_path: str | None) -> str:
        """Get-or-create the locked subfolder for a preset's ``folder_path``.

        Presets ship with a flat ``folder_path`` like ``"/Convert"`` or
        ``"/Transcribe"`` (see ``src/fichero_server/resources/default_workflows/*.json``).
        Root-level presets (``folder_path`` unset or ``"/"``) sit directly in
        the container — no subfolder. Everything else gets one locked
        subfolder node per distinct path segment, nested under the
        container, so the sidebar tree matches "Default Workflows > Convert
        > <preset>". The subfolder id is deterministic (derived from the
        path, not `_new_id()`), so re-seeding never mints a duplicate.

        Returns the id of the ``Document`` a preset mirror should use as its
        ``parent_id`` — either the subfolder id or the container id itself.
        """
        normalized = (folder_path or "/").strip()
        if normalized in ("", "/"):
            return _DEFAULT_WORKFLOWS_CONTAINER_ID

        from fichero_server.models import DocType, Document

        # A raw "/" in a document id breaks every /api/documents/{doc_id}/...
        # route: FastAPI's default `{doc_id}` param matches a single path
        # segment, so an id like "system-default-workflows:/Transcribe" fails to
        # route (children/ancestors/parent all 404). Join the path segments with
        # ":" instead so the id stays a single URL path segment (#11).
        segments = [seg for seg in normalized.split("/") if seg]
        subfolder_id = ":".join([_DEFAULT_WORKFLOWS_CONTAINER_ID, *segments])
        existing = self.get(Document, subfolder_id)
        doc = existing or Document(id=subfolder_id, name=normalized.strip("/"))
        doc.name = normalized.strip("/") or normalized
        doc.doc_type = DocType.folder
        doc.node_kind = _WORKFLOW_CONTAINER_NODE_KIND
        doc.prototype_key = _FOLDER_PROTOTYPE_KEY
        doc.parent_id = _DEFAULT_WORKFLOWS_CONTAINER_ID
        attributes = (
            dict(existing.attributes)
            if existing is not None and isinstance(existing.attributes, dict)
            else {}
        )
        attributes.update({
            "scope": "global",
            "read_only": True,
            "system": True,
            "source_folder_path": normalized,
        })
        doc.attributes = attributes
        self.save(doc)
        return subfolder_id

    def _all_folded_workflows(self) -> list[BaseModel]:
        """Return the mirrored ``Document`` nodes for every workflow.

        Unlike ``_all_folded_saved_searches`` this returns raw ``Document``
        rows, not hydrated ``Workflow`` objects — reads for ``Workflow``
        stay on the real `workflows` table (see ``_save_workflow_document``).
        This is a tree-side helper for callers that want the mirror nodes
        (e.g. sidebar listing, tests), not a replacement read path.
        """
        from fichero_server.models import Document

        return self.query(Document, node_kind=_WORKFLOW_NODE_KIND)

    def _save_filed_entity_document(self, entity: BaseModel) -> None:
        """Mirror a filed KnowledgeEntity into the document tree."""
        from fichero_server.models import DocType, Document

        if getattr(entity, "parent_id", None) is None:
            self._delete_filed_entity_document(entity.id)
            return

        existing = self.get(Document, entity.id)
        metadata = (
            dict(existing.metadata)
            if existing is not None and isinstance(existing.metadata, dict)
            else {}
        )
        metadata.update({
            "node_class": _ENTITY_NODE_KIND,
            "knowledge_entity_id": entity.id,
        })
        attributes = (
            dict(existing.attributes)
            if existing is not None and isinstance(existing.attributes, dict)
            else {}
        )
        attributes.update({
            "entity_type": entity.entity_type.value,
            "aliases": entity.aliases,
            "description": entity.description,
            "language": entity.language,
            "entity_metadata": entity.metadata,
            "curation_state": entity.curation_state.value,
            "corroboration_count": entity.corroboration_count,
            "merged_into_id": entity.merged_into_id,
            "source_document_ids": entity.source_document_ids,
        })

        doc = existing or Document(id=entity.id, name=entity.canonical_name)
        doc.parent_id = entity.parent_id
        doc.name = entity.canonical_name
        doc.node_kind = _ENTITY_NODE_KIND
        doc.doc_type = DocType.file
        doc.metadata = metadata
        doc.attributes = attributes
        doc.created_at = entity.created_at
        doc.updated_at = entity.updated_at
        self.save(doc)

    def _delete_saved_search_document(self, saved_search_id: str) -> None:
        """Remove the mirrored document row for a saved search, if present."""
        from fichero_server.models import Document

        doc = self.get(Document, saved_search_id)
        if doc is None:
            return
        self._execute("DELETE FROM documents WHERE id = $id", {"id": saved_search_id})

    def _delete_filed_entity_document(self, entity_id: str) -> None:
        """Remove the mirrored document row for a filed entity, if present."""
        from fichero_server.models import Document

        doc = self.get(Document, entity_id)
        if doc is None:
            return
        self._execute("DELETE FROM documents WHERE id = $id", {"id": entity_id})

    def _delete_note_document(self, note_id: str) -> None:
        """Remove the mirrored document row for a note, if present."""
        from fichero_server.models import Document

        doc = self.get(Document, note_id)
        if doc is None:
            return
        self._execute("DELETE FROM documents WHERE id = $id", {"id": note_id})

    def _delete_milestone_document(self, milestone_id: str) -> None:
        """Remove the mirrored document row for a milestone, if present."""
        from fichero_server.models import Document

        doc = self.get(Document, milestone_id)
        if doc is None:
            return
        self._execute("DELETE FROM documents WHERE id = $id", {"id": milestone_id})

    def _delete_workflow_document(self, workflow_id: str) -> None:
        """Remove the mirrored document row for a workflow, if present.

        Never touches ``_DEFAULT_WORKFLOWS_CONTAINER_ID`` — only the
        per-workflow shadow shares an id with the deleted workflow row, so
        this can't accidentally delete the locked container.
        """
        from fichero_server.models import Document

        doc = self.get(Document, workflow_id)
        if doc is None:
            return
        self._execute("DELETE FROM documents WHERE id = $id", {"id": workflow_id})

    def _backfill_saved_search_documents(self) -> None:
        """Backfill existing saved_searches rows into same-id document nodes."""
        # ponytail: mocked connections in unit tests may only support close().
        if not hasattr(self.conn, "execute"):
            return

        from fichero_server.models import SavedSearch

        table_name = self._table_name(SavedSearch)
        table_exists = self.execute_fetchone(
            """
            SELECT COUNT(*) FROM information_schema.tables
            WHERE table_name = $table_name
            """,
            {"table_name": table_name},
        )
        if not table_exists or int(table_exists[0] or 0) == 0:
            return

        for saved in self._legacy_all_saved_search_rows():
            self._save_saved_search_document(saved)

    def _backfill_filed_entity_documents(self) -> None:
        """Backfill filed entities into same-id document nodes."""
        if not hasattr(self.conn, "execute"):
            return

        from fichero_server.models.knowledge import KnowledgeEntity

        table_name = self._table_name(KnowledgeEntity)
        table_exists = self.execute_fetchone(
            """
            SELECT COUNT(*) FROM information_schema.tables
            WHERE table_name = $table_name
            """,
            {"table_name": table_name},
        )
        if not table_exists or int(table_exists[0] or 0) == 0:
            return

        # FILED entities only, then one statement for the rest (#5228). This ran over EVERY entity at
        # every open: each unfiled one cost a document lookup that found nothing to delete -- 14,721
        # of them on the maintainer's library, ~4.5 s of a 6 s open, repeated on every launch. Filed
        # entities are the few a person placed in the tree, so they are still re-synced one by one;
        # an unfiled entity's stray mirror row (entity-kind documents only) goes in one DELETE.
        for entity in self._legacy_all_knowledge_entity_rows(where="parent_id IS NOT NULL"):
            self._save_filed_entity_document(entity)
        from fichero_server.models import Document

        self._execute(
            f"DELETE FROM {self._sql_table_name(Document)} WHERE node_kind = $kind "
            f"AND id IN (SELECT id FROM {self._sql_table_name(KnowledgeEntity)} WHERE parent_id IS NULL)",
            {"kind": _ENTITY_NODE_KIND},
        )

    def _backfill_note_documents(self) -> None:
        """Backfill legacy notes into same-id document nodes."""
        if not hasattr(self.conn, "execute"):
            return

        from fichero_server.models.knowledge import Note

        table_name = self._table_name(Note)
        table_exists = self.execute_fetchone(
            """
            SELECT COUNT(*) FROM information_schema.tables
            WHERE table_name = $table_name
            """,
            {"table_name": table_name},
        )
        if not table_exists or int(table_exists[0] or 0) == 0:
            return

        # Only a note whose mirror is missing or older than it needs writing: every save already
        # rewrites its mirror, which carries the note's `updated_at` (#5228).
        from fichero_server.models import Document

        stale = f"""
            NOT EXISTS (
                SELECT 1 FROM {self._sql_table_name(Document)} AS d
                WHERE d.id = n.id AND d.updated_at IS NOT DISTINCT FROM n.updated_at
            )
        """
        for note in self._legacy_all_note_rows(where=stale):
            self._save_note_document(note)

    def _backfill_milestone_documents(self) -> None:
        """Backfill legacy milestones into same-id document nodes."""
        if not hasattr(self.conn, "execute"):
            return

        from fichero_server.models.knowledge import Milestone

        table_name = self._table_name(Milestone)
        table_exists = self.execute_fetchone(
            """
            SELECT COUNT(*) FROM information_schema.tables
            WHERE table_name = $table_name
            """,
            {"table_name": table_name},
        )
        if not table_exists or int(table_exists[0] or 0) == 0:
            return

        for milestone in self._legacy_all_milestone_rows():
            self._save_milestone_document(milestone)

    def _backfill_workflow_documents(self) -> None:
        """Backfill existing workflow rows into same-id mirrored document nodes."""
        if not hasattr(self.conn, "execute"):
            return

        from fichero_server.models import Document, Workflow

        table_name = self._table_name(Workflow)
        table_exists = self.execute_fetchone(
            """
            SELECT COUNT(*) FROM information_schema.tables
            WHERE table_name = $table_name
            """,
            {"table_name": table_name},
        )
        if not table_exists or int(table_exists[0] or 0) == 0:
            return

        # Only a workflow whose mirror is missing, older than it, or a deleted SYSTEM preset's
        # (which must render) needs writing: every save already rewrites its mirror, and the
        # mirror carries the workflow's `updated_at`. Rewriting all of them on every open cost
        # the global library ~1 s per launch (#5228).
        documents_table = self._sql_table_name(Document)
        stale = f"""
            NOT EXISTS (
                SELECT 1 FROM {documents_table} AS d
                WHERE d.id = w.id
                  AND d.updated_at IS NOT DISTINCT FROM w.updated_at
                  AND (d.deleted_at IS NULL OR NOT COALESCE(w.is_system, FALSE))
            )
        """
        for workflow in self._legacy_all_workflow_rows(where=stale):
            self._save_workflow_document(workflow)

    def _save_research_workspace_document(self, project: BaseModel) -> None:
        """Mirror a ResearchProject row into the document tree as a workspace."""
        from fichero_server.models import DocType, Document

        existing = self.get(Document, project.id)
        metadata = (
            dict(existing.metadata)
            if existing is not None and isinstance(existing.metadata, dict)
            else {}
        )
        metadata.update({
            "node_class": "research_workspace",
            "research_project_id": project.id,
        })
        attributes = (
            dict(existing.attributes)
            if existing is not None and isinstance(existing.attributes, dict)
            else {}
        )
        attributes.update({
            "description": project.description,
            "status": project.status.value,
            "created_by": project.created_by,
            "library_destination_folder_id": project.library_destination_folder_id,
            "metadata": project.metadata,
        })

        doc = existing or Document(id=project.id, name=project.name)
        doc.name = project.name
        doc.node_kind = _RESEARCH_WORKSPACE_NODE_KIND
        doc.doc_type = DocType.folder
        doc.prototype_key = _RESEARCH_WORKSPACE_PROTOTYPE_KEY
        doc.is_workspace = True
        doc.metadata = metadata
        doc.attributes = attributes
        doc.created_at = project.created_at
        doc.updated_at = project.updated_at
        self.save(doc)

    def _save_spatial_room_document(self, room: BaseModel) -> None:
        """Mirror a SpatialRoom row into the document tree as a room node."""
        from fichero_server.models import DocType, Document

        existing = self.get(Document, room.id)
        metadata = (
            dict(existing.metadata)
            if existing is not None and isinstance(existing.metadata, dict)
            else {}
        )
        metadata.update({
            "node_class": _ROOM_NODE_KIND,
            "mind_palace_room_id": room.id,
        })
        attributes = (
            dict(existing.attributes)
            if existing is not None and isinstance(existing.attributes, dict)
            else {}
        )
        attributes.update({
            "description": room.description,
            "room_type": room.room_type.value,
            "owner_id": room.owner_id,
            "metadata": room.metadata,
        })

        doc = existing or Document(id=room.id, name=room.name)
        doc.name = room.name
        doc.node_kind = _ROOM_NODE_KIND
        doc.doc_type = DocType.folder
        doc.prototype_key = _ROOM_PROTOTYPE_KEY
        doc.metadata = metadata
        doc.attributes = attributes
        doc.created_at = room.created_at
        doc.updated_at = room.updated_at
        self.save(doc)

    def _save_research_plan_document(self, plan: BaseModel) -> None:
        """Mirror a ResearchPlan row into the document tree."""
        from fichero_server.models import DocType, Document

        existing = self.get(Document, plan.id)
        metadata = (
            dict(existing.metadata)
            if existing is not None and isinstance(existing.metadata, dict)
            else {}
        )
        metadata.update({"node_class": "research_plan", "research_plan_id": plan.id})
        attributes = (
            dict(existing.attributes)
            if existing is not None and isinstance(existing.attributes, dict)
            else {}
        )
        attributes.update({
            "description": plan.description,
            "status": plan.status.value,
            "order_index": plan.order_index,
            "metadata": plan.metadata,
        })

        doc = existing or Document(id=plan.id, name=plan.name)
        doc.parent_id = plan.project_id
        doc.name = plan.name
        doc.node_kind = _RESEARCH_PLAN_NODE_KIND
        doc.doc_type = DocType.folder
        doc.prototype_key = _RESEARCH_PLAN_PROTOTYPE_KEY
        doc.metadata = metadata
        doc.attributes = attributes
        doc.created_at = plan.created_at
        doc.updated_at = plan.updated_at
        self.save(doc)

    def _save_research_task_document(self, task: BaseModel) -> None:
        """Mirror a ResearchTask row into the document tree."""
        from fichero_server.models import DocType, Document

        existing = self.get(Document, task.id)
        metadata = dict(existing.metadata) if existing is not None and isinstance(existing.metadata, dict) else {}
        metadata.update({"node_class": "research_task", "research_task_id": task.id})
        attributes = dict(existing.attributes) if existing is not None and isinstance(existing.attributes, dict) else {}
        attributes.update({
            "description": task.description,
            "status": task.status.value,
            "priority": task.priority,
            "assigned_to": task.assigned_to,
            **task.model_dump(mode="json", include={"milestone", "outcome"}),
            "metadata": task.metadata,
            "completed_at": task.completed_at,
        })

        doc = existing or Document(id=task.id, name=task.name)
        doc.parent_id = task.plan_id
        doc.name = task.name
        doc.node_kind = _RESEARCH_TASK_NODE_KIND
        doc.doc_type = DocType.folder
        doc.prototype_key = _RESEARCH_TASK_PROTOTYPE_KEY
        doc.metadata = metadata
        doc.attributes = attributes
        doc.created_at = task.created_at
        doc.updated_at = task.updated_at
        self.save(doc)

    def _save_research_step_document(self, step: BaseModel) -> None:
        """Mirror a ResearchStep row into the document tree."""
        from fichero_server.models import DocType, Document

        existing = self.get(Document, step.id)
        metadata = (
            dict(existing.metadata)
            if existing is not None and isinstance(existing.metadata, dict)
            else {}
        )
        metadata.update({"node_class": "research_step", "research_step_id": step.id})
        attributes = (
            dict(existing.attributes)
            if existing is not None and isinstance(existing.attributes, dict)
            else {}
        )
        attributes.update({
            "tool": step.tool.value,
            "description": step.description,
            "config": step.config,
            "status": step.status.value,
            "result": step.result,
            "error": step.error,
            "order_index": step.order_index,
            "completed_at": step.completed_at,
        })

        doc = existing or Document(id=step.id, name=step.label)
        doc.parent_id = step.task_id
        doc.name = step.label
        doc.node_kind = _RESEARCH_STEP_NODE_KIND
        doc.doc_type = DocType.file
        doc.prototype_key = _RESEARCH_STEP_PROTOTYPE_KEY
        doc.metadata = metadata
        doc.attributes = attributes
        doc.created_at = step.created_at
        doc.updated_at = step.updated_at
        self.save(doc)

    def _delete_research_workspace_document(self, project_id: str) -> None:
        """Remove the mirrored document row for a research workspace, if present."""
        from fichero_server.models import Document

        doc = self.get(Document, project_id)
        if doc is None:
            return
        self._execute("DELETE FROM documents WHERE id = $id", {"id": project_id})

    def _delete_spatial_room_document(self, room_id: str) -> None:
        """Remove the mirrored document row for a room, if present."""
        from fichero_server.models import Document

        doc = self.get(Document, room_id)
        if doc is None:
            return
        self._execute("DELETE FROM documents WHERE id = $id", {"id": room_id})

    def _delete_research_content_document(self, doc_id: str) -> None:
        """Remove the mirrored document row for a folded research content node."""
        from fichero_server.models import Document

        doc = self.get(Document, doc_id)
        if doc is None:
            return
        self._execute("DELETE FROM documents WHERE id = $id", {"id": doc_id})

    def _backfill_research_workspace_documents(self) -> None:
        """Backfill legacy research projects into workspace documents."""
        if not hasattr(self.conn, "execute"):
            return

        from fichero_server.models.research import ResearchProject

        table_name = self._table_name(ResearchProject)
        table_exists = self.execute_fetchone(
            """
            SELECT COUNT(*) FROM information_schema.tables
            WHERE table_name = $table_name
            """,
            {"table_name": table_name},
        )
        if not table_exists or int(table_exists[0] or 0) == 0:
            return

        table = self._sql_table_name(ResearchProject)
        for project in self._legacy_all_research_project_rows():
            self._save_research_workspace_document(project)
        self._execute(f"DELETE FROM {table}")

        # A folder made by saving a chat was marked `agent`: it is a research folder too.
        from fichero_server.models import Document

        for doc in self.query(Document, node_kind=_RESEARCH_WORKSPACE_NODE_KIND, is_workspace=True):
            metadata = doc.metadata if isinstance(doc.metadata, dict) else {}
            if metadata.get("workspace_kind") != "agent":
                continue
            doc.metadata = {**metadata, "workspace_kind": "research"}
            doc.prototype_key = _RESEARCH_WORKSPACE_PROTOTYPE_KEY
            self.save(doc)

    def _backfill_spatial_room_documents(self) -> None:
        """Backfill legacy mind-palace rooms into room document nodes."""
        if not hasattr(self.conn, "execute"):
            return

        from fichero_server.models.canvas import SpatialRoom

        table_name = self._table_name(SpatialRoom)
        table_exists = self.execute_fetchone(
            """
            SELECT COUNT(*) FROM information_schema.tables
            WHERE table_name = $table_name
            """,
            {"table_name": table_name},
        )
        if not table_exists or int(table_exists[0] or 0) == 0:
            return

        for room in self._legacy_all_spatial_room_rows():
            self._save_spatial_room_document(room)

    def _backfill_research_plan_task_step_documents(self) -> None:
        """Backfill legacy research plan/task/step rows into document nodes."""
        if not hasattr(self.conn, "execute"):
            return

        from fichero_server.models.research import ResearchPlan, ResearchStep, ResearchTask

        for model_cls, saver in (
            (ResearchPlan, self._save_research_plan_document),
            (ResearchTask, self._save_research_task_document),
            (ResearchStep, self._save_research_step_document),
        ):
            table_name = self._table_name(model_cls)
            table_exists = self.execute_fetchone(
                """
                SELECT COUNT(*) FROM information_schema.tables
                WHERE table_name = $table_name
                """,
                {"table_name": table_name},
            )
            if not table_exists or int(table_exists[0] or 0) == 0:
                continue
            for row in self._legacy_all_research_rows(model_cls):
                saver(row)

    def _migrate_authority_links_to_typed_links(self) -> None:
        """An entity's earlier `metadata["authority_links"]` becomes `same_as` typed links to the
        authority's canonical URI, on open (maps D3, #5123; `knowledge.authorities`). Idempotent:
        migrated entries leave the dict, so a second open finds nothing to do; a malformed entry is
        refused and kept under `authority_links_refused`, named with why, and logged."""
        if not hasattr(self.conn, "execute"):
            return
        from fichero_server.knowledge.authorities import migrate_authority_links
        from fichero_server.models.knowledge import KnowledgeEntity

        table = self._table_name(KnowledgeEntity)
        try:
            rows = self.conn.execute(
                f"SELECT id FROM {table} WHERE CAST(metadata AS VARCHAR) LIKE '%authority_links\"%'"
            ).fetchall()
        except Exception:
            return  # no entity table yet: nothing to migrate
        history = None
        for (entity_id,) in rows:
            entity = self.get(KnowledgeEntity, entity_id)
            if entity is None or not (entity.metadata or {}).get("authority_links"):
                continue
            if history is None:
                from fichero_server.knowledge.merge_history import merge_records

                history = merge_records(self)
            for refused in migrate_authority_links(self, entity, history):
                logger.warning("authority link on entity %s refused in migration: %s", entity_id, refused)

    def _backfill_claim_links_to_library_links(self) -> None:
        """Mirror legacy claim-link rows into generic library-link rows."""
        if not hasattr(self.conn, "execute"):
            return

        from fichero_server.models.knowledge import (
            KnowledgeClaimLink,
            LibraryItemLink,
            LibraryItemType,
        )

        self._ensure_table(LibraryItemLink)

        table_name = self._table_name(KnowledgeClaimLink)
        table_exists = self.execute_fetchone(
            """
            SELECT COUNT(*) FROM information_schema.tables
            WHERE table_name = $table_name
            """,
            {"table_name": table_name},
        )
        if not table_exists or int(table_exists[0] or 0) == 0:
            return

        for link in self.all(KnowledgeClaimLink):
            self.save(LibraryItemLink(
                id=link.id,
                source_id=link.claim_id,
                source_type=LibraryItemType.claim,
                target_id=link.related_claim_id,
                target_type=LibraryItemType.claim,
                relation_type=link.relation_type,
                link_quality=link.link_quality,
                evidence=link.evidence,
                metadata=link.metadata,
                created_at=link.created_at,
            ))

    # ---- Source-model slice 8b (#4924): the conversion runner's questions ----
    #
    # These live HERE, not in `maintenance/project_conversion.py`, because of
    # rule #1876: raw SQL belongs in the persistence layer behind typed methods.
    # The runner had them inline and the guardrail was right to refuse it — and
    # the rule improved the code: `unconverted_geometry_scope` was two queries in
    # the runner and is one here, and the next person needing "what is left to
    # convert" can find it where the other queries are instead of inside a
    # maintenance pass.

    def unconverted_geometry_scope(self) -> "UnconvertedScope":
        """How much of this library still has stored geometry, in ONE query.

        An unconverted result is an `Artifact` with boxes and no
        `geometry_superseded_by_pass_id`. That marker IS the progress record, so
        this is a question rather than a stored counter: ask it again after a
        crash and the answer is still right.

        A missing `artifacts` table means a library with no artifacts, which
        genuinely has nothing to convert — the one case where an empty answer is
        the true answer rather than blindness.
        """
        from fichero_server.models.conversion import UnconvertedScope

        sql = """
            SELECT
                count(*) AS results,
                count(DISTINCT document_id) AS documents,
                coalesce(sum(json_array_length(json_extract(ocr_geometry, '$.boxes'))), 0) AS boxes
            FROM artifacts
            WHERE ocr_geometry IS NOT NULL
              AND geometry_superseded_by_pass_id IS NULL
              AND json_array_length(json_extract(ocr_geometry, '$.boxes')) > 0
        """
        try:
            row = self._execute(sql, fetch="one")
        except Exception as exc:
            message = str(exc).lower()
            if "artifacts" in message and ("not exist" in message or "catalog" in message):
                return UnconvertedScope()
            raise
        if row is None:
            raise RuntimeError(
                "counting unconverted geometry returned no row at all, which is "
                "not the same as counting zero"
            )
        return UnconvertedScope(
            results=int(row[0] or 0), documents=int(row[1] or 0), boxes=int(row[2] or 0)
        )

    def documents_with_unconverted_geometry(self) -> list[str]:
        """Document ids with an unconverted result, OLDEST FIRST.

        Oldest first because a person working through an archive starts at the
        beginning, and because it is STABLE: the same order on a resumed run,
        which is what lets "stop after page n and start again" end somewhere a
        test can compare.
        """
        sql = """
            SELECT document_id, min(created_at) AS first_seen
            FROM artifacts
            WHERE ocr_geometry IS NOT NULL
              AND geometry_superseded_by_pass_id IS NULL
              AND json_array_length(json_extract(ocr_geometry, '$.boxes')) > 0
            GROUP BY document_id
            ORDER BY first_seen, document_id
        """
        try:
            rows = self._execute(sql, fetch="all")
        except Exception as exc:
            message = str(exc).lower()
            if "artifacts" in message and ("not exist" in message or "catalog" in message):
                return []
            raise
        return [row[0] for row in rows or []]

    def converted_results_without_origins(self) -> list[str]:
        """Artifact ids converted before `ConvertedBoxOrigin` existed and not yet recorded (#5066).

        One query, ids only: it runs at every running-engine open, and a library with thousands of
        results must not load each one to learn that every origin is already there.
        """
        sql = """
            SELECT a.id FROM artifacts a
            WHERE a.geometry_superseded_by_pass_id IS NOT NULL
              AND NOT EXISTS (SELECT 1 FROM convertedboxorigins o WHERE o.artifact_id = a.id)
            ORDER BY a.created_at, a.id
        """
        return [row[0] for row in self._execute(sql, fetch="all") or []]

    def reading_order_neighbours(
        self, order_id: str, *, position: float, parent_entry_id: str | None
    ) -> tuple[str | None, str | None]:
        """The segment ids either side of one position in one order's level.

        TWO INDEXED LOOKUPS, not a read of the order (source-model slice 10,
        #4930). `neighbours` answered by fetching the order's entries and picking
        in memory is bounded by the ORDER's size -- fine for a fifty-line page,
        wrong for a flow across a codex, where one order holds thousands of
        entries and the cost would grow with the manuscript
        (`source.store.bounded-reads`).

        `ORDER BY position LIMIT 1` either side, over
        `idx_readingorderentrys_order_position`, so the read is two rows whatever
        the order's length.

        Here rather than in the route because #1876 puts raw SQL in the
        persistence layer behind a typed method -- the route asks a question and
        is handed two ids.
        """
        parent_clause = (
            "parent_entry_id IS NULL" if parent_entry_id is None else "parent_entry_id = $parent"
        )
        params: dict[str, Any] = {"order_id": order_id, "position": position}
        if parent_entry_id is not None:
            params["parent"] = parent_entry_id

        previous = self._execute(
            "SELECT segment_id FROM readingorderentrys "
            f"WHERE order_id = $order_id AND {parent_clause} AND position < $position "
            "ORDER BY position DESC LIMIT 1",
            params,
            fetch="all",
        ) or []
        following = self._execute(
            "SELECT segment_id FROM readingorderentrys "
            f"WHERE order_id = $order_id AND {parent_clause} AND position > $position "
            "ORDER BY position ASC LIMIT 1",
            params,
            fetch="all",
        ) or []
        return (
            previous[0][0] if previous else None,
            following[0][0] if following else None,
        )

    def segment_ids_with_box_index(self, pass_id: str) -> list[str]:
        """The ids of one pass's segments that recorded their box in a machine artifact
        (`metadata.box_index`) -- the rows whose provisional reading the page text needs.

        One scan, ids only: the derivation (`_text_bearing_rows`, slice 12) must not hydrate a
        20,000-shape pass to find the few hundred rows that can carry text. Here, not in the
        route, per #1876."""
        from fichero_server.models.segments import Segment

        self._ensure_table(Segment)
        rows = self.execute_fetchall(
            f"SELECT id FROM {self._sql_table_name(Segment)} WHERE pass_id = $pass_id "
            "AND json_extract(metadata, '$.box_index') IS NOT NULL",
            {"pass_id": pass_id},
        )
        return [row[0] for row in rows]

    def unread_lines_with_read_words(
        self,
        pass_id: str | None = None,
        *,
        after: tuple[str, str] | None = None,
        limit: int | None = None,
    ) -> list[tuple[str, str, str]]:
        """`(pass_id, line_id, kind)` for live lines with NO reading of `kind` whose live words have
        one (#5433): the lines a words-only import left unread. Ids only -- it runs at every
        running-engine open, and a library whose lines all read must answer that without loading a
        row. `pass_id` narrows it to one pass (the import that just wrote it).

        A PAGE of it at a time for an ~80,000-page archive: ordered by `(pass_id, line_id)` so a page
        holds whole passes where it can, `after` is the last `(pass_id, line_id)` already handled
        (keyset, so a line nothing could be composed for is never asked about again in one run), and
        `limit` counts LINES -- every kind of a line is in the same page."""
        from fichero_server.models import ContentRepresentation
        from fichero_server.models.segments import Segment

        self._ensure_table(Segment)
        self._ensure_table(ContentRepresentation)
        segments = self._sql_table_name(Segment)
        readings = self._sql_table_name(ContentRepresentation)
        params: dict[str, Any] = {}
        where = ""
        if pass_id:
            where += "AND l.pass_id = $pass_id "
            params["pass_id"] = pass_id
        if after is not None:
            where += "AND (l.pass_id > $after_pass OR (l.pass_id = $after_pass AND l.id > $after_line)) "
            params["after_pass"], params["after_line"] = after
        candidates = (
            f"SELECT DISTINCT l.pass_id, l.id, wr.kind FROM {segments} l "
            f"JOIN {segments} w ON w.parent_segment_id = l.id AND w.kind = 'word' AND w.deleted_at IS NULL "
            f"JOIN {readings} wr ON wr.segment_id = w.id "
            "WHERE l.kind = 'line' AND l.deleted_at IS NULL " + where
            + f"AND NOT EXISTS (SELECT 1 FROM {readings} lr WHERE lr.segment_id = l.id AND lr.kind = wr.kind)"
        )
        if limit is None:
            sql = f"SELECT * FROM ({candidates}) ORDER BY 1, 2, 3"
        else:
            params["limit"] = int(limit)
            sql = (
                f"WITH c AS ({candidates}), "
                "page AS (SELECT DISTINCT pass_id, id FROM c ORDER BY pass_id, id LIMIT $limit) "
                "SELECT c.pass_id, c.id, c.kind FROM c JOIN page ON page.pass_id = c.pass_id AND page.id = c.id "
                "ORDER BY 1, 2, 3"
            )
        rows = self.execute_fetchall(sql, params or None)
        return [(row[0], row[1], row[2]) for row in rows]

    def pass_ids_with_shapes(self, document_id: str) -> set[str]:
        """The ids of a page's passes holding at least one live segment with a place on the image:
        a box with size and no `shape: unstated` (a file that gave no place, stored on a whole-page
        box only because a segment must be somewhere). One query, no rows hydrated -- the drawn
        pass (`resolve_drawn_pass`, #5467) asks it on every segments read."""
        from fichero_server.models.segments import Segment

        self._ensure_table(Segment)
        return {
            row[0]
            for row in self.execute_fetchall(
                f"SELECT DISTINCT pass_id FROM {self._sql_table_name(Segment)} "
                "WHERE document_id = $document_id AND deleted_at IS NULL AND (bbox_w > 0 OR bbox_h > 0) "
                "AND COALESCE(json_extract_string(metadata, '$.shape'), '') <> 'unstated'",
                {"document_id": document_id},
            )
        }

    def reading_order_entry_rows(self, order_id: str) -> list[tuple[str, str, str | None, float]]:
        """Every entry of one reading order as `(entry_id, segment_id, parent_entry_id,
        position)`, unhydrated: the as-written walk needs only these four columns, for every
        entry of a dense page (#1876: SQL lives here, behind a typed method)."""
        from fichero_server.models.reading_orders import ReadingOrderEntry

        self._ensure_table(ReadingOrderEntry)
        return [
            (row[0], row[1], row[2], row[3])
            for row in self.execute_fetchall(
                f"SELECT id, segment_id, parent_entry_id, position FROM "
                f"{self._sql_table_name(ReadingOrderEntry)} WHERE order_id = $order_id",
                {"order_id": order_id},
            )
        ]

    def live_readings_containing(self, text: str) -> list[tuple[str, str | None, str | None, str]]:
        """Every live (unretracted) reading whose content contains `text`, as `(id, segment_id,
        document_id, content)`, by one query ordered by document then id (a declared sign's
        instances, `source.sign.gather-instances`). A line's reading joined from its words (#5433)
        is left out: it is those words' letters again, and counting it would count each use twice."""
        from fichero_server.models import ContentRepresentation

        self._ensure_table(ContentRepresentation)
        return [
            (row[0], row[1], row[2], row[3])
            for row in self.execute_fetchall(
                f"SELECT id, segment_id, document_id, content FROM "
                f"{self._sql_table_name(ContentRepresentation)} "
                "WHERE retracted_at IS NULL AND strpos(content, $text) > 0 "
                "AND COALESCE(producer_tool, '') <> 'line-from-its-words' ORDER BY document_id, id",
                {"text": text},
            )
        ]

    def live_reading_segments(self, document_ids: list[str]) -> list[tuple[str, str, str]]:
        """`(document_id, segment_id, content)` of every live reading of these documents that reads one segment,
        oldest first. A line's reading joined from its words is left out, as in `live_readings_containing`."""
        from fichero_server.models import ContentRepresentation

        if not document_ids:
            return []
        self._ensure_table(ContentRepresentation)
        marks = ", ".join("?" for _ in document_ids)
        return [
            (row[0], row[1], row[2])
            for row in self.execute_fetchall(
                f"SELECT document_id, segment_id, content FROM {self._sql_table_name(ContentRepresentation)} "
                f"WHERE retracted_at IS NULL AND segment_id IS NOT NULL AND document_id IN ({marks}) "
                "AND COALESCE(producer_tool, '') <> 'line-from-its-words' ORDER BY created_at, id",
                list(document_ids),
            )
        ]

    #: Every page, and every file that has no pages. Live material only: a deleted document, a workflow stored as a
    #: node, or a diary entry split from a page (#5581) is not a page to read, and a page's entries do not make it
    #: a file with pages.
    _UNIT_OF_WORK_WHERE = (
        # A page hidden as blank (`media.blank_page.mark_blank`: excluded AND `metadata.blank.blank` true) is never a unit of
        # work. A page excluded for any other reason stays one, as it was before blank marking existed: no migration, and
        # pages a person excluded in earlier libraries are still counted, sampled and run.
        # CASE, not AND: inside a NOT, an AND parses every row's metadata as JSON (line boxes and all).
        "d.deleted_at IS NULL AND NOT (CASE WHEN COALESCE(d.exclude_from_processing, FALSE) "
        "THEN COALESCE(json_extract_string(d.metadata, '$.blank.blank'), '') = 'true' ELSE FALSE END) "
        "AND COALESCE(d.node_kind, '') NOT IN ('workflow', 'entry') "
        "AND (d.doc_type = 'page' OR (d.doc_type = 'file' AND NOT EXISTS (SELECT 1 FROM documents c "
        "WHERE c.parent_id = d.id AND c.deleted_at IS NULL AND COALESCE(c.node_kind, '') <> 'entry')))")

    def documents_attributes_naming(self, value: str) -> list[tuple[str, Any]]:
        """(id, attributes) of the documents whose attributes mention `value`: one scan of one column for a whole library."""
        rows = self.execute_fetchall(
            "SELECT id, attributes FROM documents WHERE contains(CAST(attributes AS VARCHAR), ?)", [f'"{value}"'], committed=True)
        return [(row[0], json.loads(row[1]) if isinstance(row[1], str) else row[1]) for row in rows]

    def cut_pages_of(self, ids: list[str]) -> list[tuple[str, str | None]]:
        """(id, parent_id) of these `chunk` rows that are pages cut from a photograph and not hidden as blank: JSON read
        here, a batch at a time, so a cut page's line boxes never reach Python (`recipes.done.split_pages`)."""
        return [tuple(row) for row in self.execute_fetchall(
            f"""SELECT id, parent_id FROM documents WHERE id IN ({",".join("?" * len(ids))})
                AND COALESCE(json_extract_string(metadata, '$.split_source_id'), '') NOT IN ('', 'false', '0')
                AND NOT (CASE WHEN COALESCE(exclude_from_processing, FALSE)
                         THEN COALESCE(CAST(json_extract(metadata, '$.blank.blank') AS VARCHAR), '') = 'true' ELSE FALSE END)""",
            ids, committed=True)]

    def unit_of_work_count(self) -> int:
        """Every page, and every file that has no pages: what a recipe's estimate counts (`_UNIT_OF_WORK_WHERE`)."""
        return int(self.execute_fetchall(
            f"SELECT COUNT(*) FROM documents d WHERE {self._UNIT_OF_WORK_WHERE}")[0][0])

    def prepare_check_rows(self) -> list[tuple[str, str, str | None, str | None, str | None, str | None, str | None]]:
        """`(id, name, prep_proposals json, page_region.method, page_kind, show_through_included, show_through_of)` of every
        unit of work: Prepare Images' worklist."""
        return self.execute_fetchall(
            "SELECT d.id, d.name, json_extract_string(d.metadata, '$.prep_proposals'), "
            "json_extract_string(d.metadata, '$.page_region.method'), "
            "json_extract_string(d.metadata, '$.page_kind'), json_extract_string(d.metadata, '$.show_through_included'), "
            "json_extract_string(d.metadata, '$.show_through_of') "
            f"FROM documents d WHERE {self._UNIT_OF_WORK_WHERE}", committed=True)

    def unit_of_work_ids(self) -> list[str]:
        """The ids `unit_of_work_count` counts, in Finder order (#5849): by the full path from the project's root (at
        each level the order a person set, else the name read naturally), then a page's own place: the order a person
        set, its place in its file, and its name (`IMG_2` before `IMG_10`). Two boxes that each hold a `Folder 1`
        stay apart. What a started recipe runs over, so its pages are queued and read in that order."""
        from fichero_server.core.naturalsort import in_folder_order

        rows = {r[0]: r[1:] for r in self.execute_fetchall(
            "SELECT id, name, sort_order, sequence, parent_id FROM documents WHERE deleted_at IS NULL",
            committed=True)}
        wanted = [r[0] for r in self.execute_fetchall(
            f"SELECT d.id FROM documents d WHERE {self._UNIT_OF_WORK_WHERE}", committed=True)]

        keys: dict[str, tuple] = {}  # each folder's key once, shared by the pages under it: a key a page was 400 MB at 70k

        def node(doc_id: str) -> tuple:
            if doc_id not in keys:
                name, sort_order, sequence, _parent = rows[doc_id]
                keys[doc_id] = in_folder_order(SimpleNamespace(id=doc_id, name=name, sort_order=sort_order, sequence=sequence))
            return keys[doc_id]

        def path(doc_id: str) -> tuple:
            out, seen, parent = [], {doc_id}, rows[doc_id][3]
            while parent in rows and parent not in seen:  # root first; a cycle ends the walk
                out.append(node(parent))
                seen.add(parent)
                parent = rows[parent][3]
            return (tuple(reversed(out)), node(doc_id))

        return sorted((i for i in wanted if i in rows), key=path)

    def table_row_counts(self) -> dict[str, int]:
        """Every table in this library and its row count.

        Used to PROVE a snapshot: the counts here are compared table by table
        against the snapshot's exported Parquet, because a snapshot having been
        written is not evidence that it can be read back.

        Raises when the library reports no tables at all: an open library always
        has dozens, so an empty answer means this has gone blind rather than
        found an empty project.
        """
        rows = self._execute("SHOW TABLES", fetch="all") or []
        tables = [row[0] for row in rows]
        if not tables:
            raise RuntimeError(
                "the library reports NO tables, which cannot be true of an open "
                "library — this has gone blind rather than found an empty project"
            )
        counts: dict[str, int] = {}
        for table in tables:
            if not _VALID_IDENTIFIER.match(table):
                # A table name that is not an identifier cannot be quoted
                # safely, and skipping it silently would understate the proof.
                raise ValueError(f"refusing to count a table with an odd name: {table!r}")
            row = self._execute(f'SELECT count(*) FROM "{table}"', fetch="one")
            counts[table] = int((row[0] if row else 0) or 0)
        return counts

    def row_counts_of_database_file(self, path: str) -> dict[str, int]:
        """Every table and its row count in ANOTHER DuckDB file, read-only.

        For proving a snapshot against the artefact a restore would actually use
        — the copied `.duckdb` file — rather than against a Parquet sidecar
        derived from it. Opening a DIFFERENT path read-only conflicts with
        nothing, which is the whole reason #5070's fix works.

        Raises rather than returning `{}` on a file it cannot read or one with no
        tables: an empty answer and an unreadable snapshot are the same value and
        opposite facts, and this is the check that decides whether there is a way
        back.
        """
        from fichero_server.core.duckdb_session import connect_utc

        conn = connect_utc(str(path), read_only=True)
        try:
            tables = [row[0] for row in conn.execute("SHOW TABLES").fetchall()]
            if not tables:
                raise RuntimeError(
                    f"{path} has no tables, so it would restore an empty library"
                )
            counts: dict[str, int] = {}
            for table in tables:
                if not _VALID_IDENTIFIER.match(table):
                    raise ValueError(f"refusing to count a table with an odd name: {table!r}")
                row = fetch_one(conn.execute(f'SELECT count(*) FROM "{table}"'))
                counts[table] = int((row[0] if row else 0) or 0)
            return counts
        finally:
            conn.close()

    def parquet_row_count(self, path: str) -> int:
        """Rows in a Parquet file, read through this connection.

        For reading a SNAPSHOT's exports back. Raises rather than returning 0 on
        an unreadable file: "I could not read it" and "it holds nothing" are the
        same number and opposite facts.
        """
        row = self._execute("SELECT count(*) FROM read_parquet(?)", [str(path)], fetch="one")
        if row is None:
            raise RuntimeError(f"counting {path} returned no row")
        return int(row[0] or 0)

    def checkpoint(self, wait: float = 10.0) -> None:
        """Flush this connection's pending writes to the library file (#5070).

        A FLUSH, not a close: the connection stays usable afterwards.

        Needed because a file-level copy — which is what a snapshot is — reads
        the FILE, and writes still sitting in this connection's WAL are not in
        it. `db_manager.quiesce_database` checkpoints connections the MANAGER
        owns; a `Database` constructed directly is not one of those, so anything
        about to copy the file has to be able to ask this one to flush.

        Measured on DuckDB: copying without a checkpoint produced a file with NO
        TABLES, copying after one produced the full schema. That failure was
        silent — the copy was a valid, non-empty, entirely empty database.
        """
        with gate_then_lock(self, wait, "checkpoint"), self._volume_guard():
            self.conn.execute("CHECKPOINT")

    def count(self, model: Type[T], **filters) -> int:
        """Count objects matching filters."""
        sql_table = self._sql_table_name(model)
        self._ensure_table(model)

        if not filters:
            result = self._execute(f"SELECT COUNT(*) FROM {sql_table}", fetch="one")
        else:
            # Validate column names to prevent SQL injection
            for k in filters.keys():
                if not _VALID_IDENTIFIER.match(k):
                    raise ValueError(f"Invalid column name: {k}")

            # `None` means IS NULL, not `= NULL` (#4924). SQL's `= NULL` is
            # never true, so without this a soft-delete filter -- the most
            # natural thing to count by, "how many live rows" -- silently
            # returns 0 rather than the answer. Safe to add: no caller
            # passes filters to `count` today, so nothing can change
            # behaviour underneath.
            where = " AND ".join(
                f"{k} IS NULL" if filters[k] is None else f"{k} = ${k}"
                for k in filters.keys()
            )
            params = {k: v for k, v in filters.items() if v is not None}
            result = self._execute(
                f"SELECT COUNT(*) FROM {sql_table} WHERE {where}", params or None, fetch="one"
            )

        return result[0] if result else 0

    # =========================================================================
    # LanceDB (Vector Storage)
    # =========================================================================

    @property
    def lance(self):
        """Lazy-load LanceDB connection. A re-embed swap a crash cut short is finished or undone before the folder is opened
        (`db.vector_swap.recover`), and the connection is made again when the project's embedding choice changed under it
        (another connection swapped the folder, #6122)."""
        package = self._lance_path.parent
        try:
            stamp = (package / "embedding.json").stat().st_mtime_ns
        except OSError:
            stamp = None
        # The connection is held in a local and returned from it: another thread on this Database may reset the
        # attribute (its stamp changed) between our connect and our return, and the caller got None (#6122).
        connection = self._lance_db
        if connection is not None and getattr(self, "_lance_stamp", stamp) != stamp:
            connection = self._lance_db = None
        if connection is None:
            import lancedb

            from fichero_server.db.vector_swap import package_lock, recover

            with package_lock(package):  # a swap in progress finishes first: its marker is not read as a crash
                if getattr(self, "_embedding_space_override", None) is None:  # not a re-embed run's own shadow folder
                    recover(package, self._lance_path)
                self._lance_path.mkdir(parents=True, exist_ok=True)
                connection = self._lance_db = lancedb.connect(str(self._lance_path))
                try:
                    self._lance_stamp = (package / "embedding.json").stat().st_mtime_ns
                except OSError:
                    self._lance_stamp = None
        return connection

    def _lance_tables(self) -> list[str]:
        """Return LanceDB table names across API versions."""
        raw_tables = (
            self.lance.list_tables()
            if hasattr(self.lance, "list_tables")
            else self.lance.table_names()
        )
        if hasattr(raw_tables, "tables"):
            raw_tables = raw_tables.tables
        elif isinstance(raw_tables, dict):
            raw_tables = raw_tables.get("tables", raw_tables)
        table_names: list[str] = []
        for table in raw_tables:
            if isinstance(table, str):
                table_names.append(table)
            elif hasattr(table, "name"):
                table_names.append(str(table.name))
            else:
                table_names.append(str(table))
        return table_names

    def _lance_table_field_names(self, table) -> set[str]:
        """Return the field names for a LanceDB table across API versions."""
        schema = getattr(table, "schema", None)
        if callable(schema):
            schema = schema()
        names = getattr(schema, "names", None)
        if names is not None:
            return {str(name) for name in names}
        fields = getattr(schema, "fields", None)
        if fields is not None:
            return {str(getattr(field, "name", field)) for field in fields}
        return set()

    def _lance_select_existing_fields(self, table, fields: list[str]) -> list[str]:
        """Keep Lance projections compatible with persisted table schemas."""
        available = self._lance_table_field_names(table)
        return [field for field in fields if not available or field in available]

    def _coerce_vectors_to_existing_schema(
        self, table_name: str, table, data: list[dict]
    ) -> list[dict]:
        """Evolve a legacy LanceDB table schema before append, then coerce.

        For each field present in the data but absent from the table:
        1. Attempt ``table.add_columns()`` to add the column in-place (#2225).
           ``embedding_model_id`` is the common case — legacy tables lack it so
           every append silently discards the model stamp.
        2. If the column add fails (e.g. older LanceDB or concurrent writer),
           fall through to stripping the field from the rows so the append
           succeeds rather than crashing.
        """
        fields = self._lance_table_field_names(table)
        if not fields:
            return data

        # Heal Null-typed columns (2026-08-18 live: a table created from an
        # all-None batch pins e.g. ``file_type`` to arrow Null, and EVERY
        # later append carrying a real string fails "cannot cast field from
        # Utf8 to Null" — each derivative embed burned seconds then failed).
        # Prefer altering the column to string; if that isn't supported,
        # null the field in the rows so the append lands.
        try:
            import pyarrow as pa

            null_fields = [
                f.name for f in table.schema if pa.types.is_null(f.type)
            ]
        except Exception:  # pragma: no cover - schema introspection best-effort
            null_fields = []
        for field_name in null_fields:
            sample = next(
                (row[field_name] for row in data if row.get(field_name) is not None),
                None,
            )
            if sample is None:
                continue
            # Type-aware target (the live table had THREE poisoned columns:
            # file_type/str, vector_scale/float, vector_int8/list — retyping
            # a list column to string would poison it differently).
            if isinstance(sample, str):
                target = pa.string()
            elif isinstance(sample, bool):
                target = pa.bool_()
            elif isinstance(sample, int):
                target = pa.int64()
            elif isinstance(sample, float):
                target = pa.float64()
            elif isinstance(sample, (list, tuple)) and sample and isinstance(sample[0], int):
                target = pa.list_(pa.int8())
            elif isinstance(sample, (list, tuple)):
                target = pa.list_(pa.float32())
            else:
                target = None
            try:
                if target is None:
                    raise TypeError(f"no arrow target for {type(sample).__name__}")
                table.alter_columns({"path": field_name, "data_type": target})
                logger.info(
                    "LanceDB table %s: healed Null-typed column %r to %s",
                    table_name, field_name, target,
                )
            except Exception as exc:  # noqa: BLE001
                logger.warning(
                    "LanceDB table %s: could not retype Null column %r (%s); "
                    "nulling the field on this append",
                    table_name, field_name, exc,
                )
                for row in data:
                    row[field_name] = None

        extra_fields = set().union(*(row.keys() - fields for row in data))
        if not extra_fields:
            return data

        still_extra: set[str] = set()
        for field_name in extra_fields:
            # Infer SQL expression: nullable varchar for string fields, else cast null.
            sample = next(
                (row[field_name] for row in data if row.get(field_name) is not None),
                None,
            )
            sql = "cast(null as string)" if sample is None or isinstance(sample, str) else "cast(null as double)"
            try:
                table.add_columns({field_name: sql})
                logger.info(
                    "LanceDB table %s: migrated legacy schema — added column %r",
                    table_name, field_name,
                )
            except Exception as exc:  # noqa: BLE001
                logger.warning(
                    "LanceDB table %s: could not add column %r (%s); "
                    "omitting field from append",
                    table_name, field_name, exc,
                )
                still_extra.add(field_name)

        if not still_extra:
            return data

        return [{key: value for key, value in row.items() if key not in still_extra} for row in data]

    def save_vectors(
        self,
        table_name: str,
        data: list[dict],
        *,
        replace: bool = False,
        key_field: str = "id",
    ) -> None:
        """Save data to LanceDB table (creates or appends).

        When ``replace`` is True, existing rows with the same key are deleted
        first so reindex/backfill passes stay idempotent.
        """
        if not data:
            return

        with self._lance_lock:
            if table_name in self._lance_tables():
                table = self.lance.open_table(table_name)
                data = self._coerce_vectors_to_existing_schema(table_name, table, data)
                replaced = False
                if replace:
                    rows_before = table.count_rows()
                    for row in data:
                        key = row.get(key_field)
                        if key is None:
                            continue
                        safe_key = str(key).replace("'", "''")
                        table.delete(f"{key_field} = '{safe_key}'")
                    replaced = table.count_rows() < rows_before
                table.add(data)
                if replaced:
                    # A re-embed that replaced a row leaves the old row's table version on disk; compact now, not at
                    # the next interval, so the repair does not grow the vector table (#4617).
                    self.compact_vectors(table_name, grace=timedelta(0))
            else:
                # EXPLICIT types for columns that are all-None in the first
                # batch: letting arrow infer them pins the column to Null and
                # every later append with a real value fails "cannot cast"
                # (2026-08-18/19 live — twice: the original poisoning AND the
                # rebuilt table, because alter_columns cannot retype Null).
                import pyarrow as pa

                known_types = {
                    "file_type": pa.string(),
                    "doc_type": pa.string(),
                    "name": pa.string(),
                    "language": pa.string(),
                    "page_id": pa.string(),
                    "char_start": pa.int64(),
                    "char_end": pa.int64(),
                    "vector_scale": pa.float64(),
                }
                inferred = pa.Table.from_pylist(data)
                fields = []
                drop: list[str] = []
                for f in inferred.schema:
                    if not pa.types.is_null(f.type):
                        fields.append(f)
                    elif f.name in known_types:
                        fields.append(pa.field(f.name, known_types[f.name]))
                    else:
                        # An all-None column with no known scalar type (e.g.
                        # vector_int8, a LIST that lancedb's dim inference
                        # cannot handle when empty) — creating it Null-typed
                        # is the poison; drop it and let a later append that
                        # actually carries values add the column.
                        drop.append(f.name)
                if drop:
                    inferred = inferred.drop_columns(drop)
                schema = pa.schema(fields)
                self.lance.create_table(table_name, inferred.cast(schema))
            # One append == one LanceDB fragment. Count appends per table and
            # run a bounded compaction every N of them so 100k micro-appends
            # don't rot read performance (#2542). Compacting on every write
            # would be strictly worse, so it's gated on the interval.
            self._note_vector_append(table_name)
        if table_name == EMBEDDINGS_TABLE:
            self._invalidate_embedded_doc_ids_cache()

    def _note_vector_append(self, table_name: str) -> None:
        """Increment the per-table append counter and compact at the interval."""
        interval = _vector_compaction_interval()
        if interval <= 0:
            return
        count = self._vector_append_counts.get(table_name, 0) + 1
        if count >= interval:
            self._vector_append_counts[table_name] = 0
            self.compact_vectors(table_name)
        else:
            self._vector_append_counts[table_name] = count

    def compact_vectors(
        self, table_name: str | None = None, grace: timedelta | None = None
    ) -> dict[str, bool]:
        """Compact (optimize) one or all LanceDB vector tables.

        Merges accumulated micro-fragments into larger files and prunes old
        versions via ``table.optimize()`` (#2542). Safe to call explicitly at
        the end of a bulk import; also fired automatically by the append-count
        trigger. Data is never lost — optimize only rewrites storage layout.

        Returns a map of ``table_name -> compacted?`` so callers/tests can see
        which tables were touched. A per-table failure is logged loudly and
        recorded as ``False`` rather than aborting the others; the data is
        intact either way (optimize is atomic per table).
        """
        results: dict[str, bool] = {}
        with self._lance_lock:
            available = set(self._lance_tables())
            targets = (
                [table_name] if table_name is not None else sorted(available)
            )
            for name in targets:
                if name not in available:
                    results[name] = False
                    continue
                try:
                    self.lance.open_table(name).optimize(cleanup_older_than=_VECTOR_PRUNE_GRACE if grace is None else grace)
                    self._vector_append_counts[name] = 0
                    results[name] = True
                except Exception as exc:  # noqa: BLE001
                    logger.warning(
                        "LanceDB compaction failed for table %s: %s", name, exc
                    )
                    results[name] = False
        return results

    def stored_vector(self, table_name: str, row_id: str) -> list[float] | None:
        """The vector a row already has in a LanceDB table, or None (no table, no row). Reads; never embeds."""
        if table_name not in self._lance_tables():
            return None
        safe_id = row_id.replace("'", "''")
        rows = self.lance.open_table(table_name).search().where(f"id = '{safe_id}'").limit(1).to_list()
        vector = rows[0].get("vector") if rows else None
        return list(vector) if vector is not None else None

    def _passage_noise_ceiling(self, table_name: str, query_vector: list[float], sample: int = 64) -> float:
        """The cosine a passage of this project reaches against the query by chance (#6787).

        The 90th percentile of the vector-leg scores of a random sample of the table's passages. A page found by meaning alone is shown only
        when its cosine is above this."""
        table = self.lance.open_table(table_name)
        rows = table.to_lance().sample(min(sample, table.count_rows()), columns=["vector"]).column("vector").to_pylist()
        # Scored as the vector leg scores a hit: Lance's `_distance` is 2 - 2·dot for unit vectors, and the leg
        # maps it with 1 - distance²/2, so the sample goes through the same map to be comparable.
        cosines = sorted(
            max(0.0, min(1.0, 1.0 - (2.0 - 2.0 * sum(a * b for a, b in zip(v, query_vector, strict=True))) ** 2 / 2.0))
            for v in rows
        )
        return cosines[min(len(cosines) - 1, int(0.9 * len(cosines)))] if cosines else 0.0

    def search_vectors(
        self, table_name: str, query_vector: list[float], limit: int = 10, *, where: str | None = None
    ) -> list[dict]:
        """Search LanceDB table by vector similarity. `where` keeps only the rows it matches before the nearest `limit`
        are taken."""
        if table_name not in self._lance_tables():
            return []

        table = self.lance.open_table(table_name)
        self.assert_vector_table_model_compatible(table_name)
        self._start_vector_index_build(table_name, table)
        query = table.search(query_vector)
        if where:
            query = query.where(where, prefilter=True)
        return query.limit(limit).to_list()

    @staticmethod
    def _vector_index_due(table: Any) -> bool:
        """True when the table is past `VECTOR_INDEX_MIN_ROWS` and has no vector index, or more than
        `VECTOR_INDEX_REBUILD_FRACTION` of its rows are not in the one it has. Reads the table's metadata."""
        rows = table.count_rows()
        if rows < VECTOR_INDEX_MIN_ROWS:
            return False
        existing = [i for i in table.list_indices() if list(i.columns) == ["vector"]]
        return not existing or existing[0].num_unindexed_rows > rows * VECTOR_INDEX_REBUILD_FRACTION

    def _start_vector_index_build(self, table_name: str, table: Any) -> None:
        """Start `_ensure_vector_index` on a daemon thread when a build is due and none is running, so the search that
        finds it due goes on with the exact scan. The thread is `self._vector_index_thread`."""
        thread = getattr(self, "_vector_index_thread", None)
        if thread is not None and thread.is_alive():
            return
        try:
            due = self._vector_index_due(table)
        except Exception as exc:  # noqa: BLE001 -- search still runs, exact and slower
            logger.error("could not check whether the vector index is due (search stays exact): %s", exc)
            return
        if due:
            self._vector_index_thread = threading.Thread(
                target=lambda: self._ensure_vector_index(self.lance.open_table(table_name)),
                name=f"vector-index-{table_name}",
                daemon=True,
            )
            self._vector_index_thread.start()

    def _ensure_vector_index(self, table: Any) -> None:
        """Past `VECTOR_INDEX_MIN_ROWS` rows, keep the `vector` column as half-precision floats and build an approximate
        IVF_PQ index on it (the vectors kept as one-byte codes, 16 dimensions to a code), built again when more than
        `VECTOR_INDEX_REBUILD_FRACTION` of the rows are not in it. Below the threshold the search scans every vector and
        is exact. Runs on the thread `_start_vector_index_build` starts."""
        try:
            if not self._vector_index_due(table):
                return
            import pyarrow as pa
            from lancedb.index import IvfPq

            rows = table.count_rows()
            vector_type = table.schema.field("vector").type
            dim = vector_type.list_size
            started = time.perf_counter()
            with self._lance_lock:
                if vector_type.value_type == pa.float32():
                    table.alter_columns({"path": "vector", "data_type": pa.list_(pa.float16(), dim)})
                table.create_index(
                    "vector",
                    config=IvfPq(num_partitions=max(2, int(rows**0.5)), num_sub_vectors=max(1, dim // 16),
                                 distance_type="l2"),
                    replace=True,
                )
            logger.info("built the vector index over %d rows in %.1fs", rows, time.perf_counter() - started)
        except Exception as exc:  # noqa: BLE001 -- search still runs, exact and slower
            logger.error("could not build the vector index (search stays exact): %s", exc)

    # =========================================================================
    # Embedding Convenience Methods
    # =========================================================================

    def _ensure_text_search_index(self, table: Any) -> None:
        """A full-text index on the passages' text, folding case and accents (#5307).

        Without one, Lance's full-text search matched tokens exactly: "manor" missed "Manor house",
        and since the folded fallback scan runs only when the search finds NOTHING, every page whose
        word had another case was dropped whenever any page had it in the query's case. Rows added
        after the index is built are still searched, with the same tokenizer (measured on lancedb
        0.37), so it is built once, not on every write. Token-for-token otherwise as before: no
        stemming, no stop words, no length cap (a CJK line is one long token).

        ponytail: checked per search by listing the table's indexes (metadata only); built on the
        first full-text search of a library, which costs one pass over the text.
        """
        try:
            if any(i.index_type == "FTS" and list(i.columns) == ["text"] for i in table.list_indices()):
                return
            from lancedb.index import FTS

            started = time.perf_counter()
            with self._lance_lock:
                table.create_index(
                    "text",
                    config=FTS(lower_case=True, ascii_folding=True, stem=False,
                               remove_stop_words=False, max_token_length=None),
                    replace=True,
                )
            logger.info("built the full-text index in %.1fs", time.perf_counter() - started)
        except Exception as exc:  # noqa: BLE001 -- search still runs, case-sensitive as before
            logger.error("could not build the full-text index (search stays case-sensitive): %s", exc)

    def _delete_embedding_rows(self, field: str, value: str) -> None:
        """Delete embedding rows by a trusted field/value pair."""
        with self._lance_lock:
            if EMBEDDINGS_TABLE not in self._lance_tables():
                return
            safe_value = value.replace("'", "''") if value else ""
            table = self.lance.open_table(EMBEDDINGS_TABLE)
            table.delete(f"{field} = '{safe_value}'")
        self._invalidate_embedded_doc_ids_cache()

    def _page_text_changed_ids(self, objs: Sequence[BaseModel]) -> list[str]:
        """The ids of the documents among ``objs`` whose page text is about to change: a stored row already holds other text.

        Read under the write's lock, before the write, so the comparison and the write are one step (#8475).
        """
        from fichero_server.models import Document

        pages = {obj.id: obj.page_content or "" for obj in objs if isinstance(obj, Document)}
        if not pages:
            return []
        params = {f"d{i}": doc_id for i, doc_id in enumerate(pages)}
        placeholders = ", ".join(f"$d{i}" for i in range(len(pages)))
        rows = self._execute(
            f"SELECT id, page_content FROM {self._sql_table_name(Document)} WHERE id IN ({placeholders})",
            params,
            fetch="all",
        ) or []
        stored = {row[0]: row[1] or "" for row in rows}
        return [doc_id for doc_id, text in pages.items() if doc_id in stored and stored[doc_id] != text]

    def _drop_passages_of_changed_pages(self, document_ids: list[str]) -> None:
        """Take out the passages of pages whose text changed (#8475, `search.reads-the-current-reading`).

        The passages are the old reading's words; once the page holds other text they must not match. The page is then
        uncovered, so a keyword search reads its current text until the page is embedded again.
        """
        if document_ids:
            self._delete_embedding_rows_for_documents(document_ids)

    def _delete_embedding_rows_for_documents(self, document_ids: list[str]) -> None:
        """Delete the embedding rows of several documents with one ``where`` (one Lance delete, not one per document)."""
        if not document_ids:
            return
        quoted = ", ".join("'" + str(doc_id).replace("'", "''") + "'" for doc_id in document_ids)
        with self._lance_lock:
            if EMBEDDINGS_TABLE not in self._lance_tables():
                return
            self.lance.open_table(EMBEDDINGS_TABLE).delete(f"document_id IN ({quoted})")
        self._invalidate_embedded_doc_ids_cache()

    def save_embedding(
        self, doc: BaseModel, vector: list[float], text: str | None = None
    ) -> None:
        """Save one page/document-level embedding to LanceDB.

        Passage-level indexing is the default path through ``embed()``. This
        method remains the explicit fallback for legacy page/document vectors
        and tests that need to seed one vector by hand.

        Args:
            doc: Document model with id attribute
            vector: Embedding vector
            text: Optional text content (for retrieval display)
        """
        content = text or ""
        if hasattr(doc, "page_content") and doc.page_content:
            content = content or doc.page_content[:500]
        elif hasattr(doc, "name"):
            content = content or doc.name

        stored_vector = vector
        quantized_vector: list[int] | None = None
        quantized_scale: float | None = None
        if self._use_int8_embeddings():
            quantized_vector, quantized_scale = _quantize_int8(vector)
            stored_vector = _dequantize_int8(quantized_vector, quantized_scale)

        record = {
            "id": doc.id,
            "document_id": doc.id,
            "text": content,
            "vector": stored_vector,
            "embedding_scope": "page",
            "passage_id": "",
            "page_id": doc.id,
            "char_start": 0,
            "char_end": len(content) if content else None,
            # Store document metadata for search results display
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

        with self._lance_lock:
            self._delete_embedding_rows("document_id", doc.id)
            self.save_vectors(EMBEDDINGS_TABLE, [record], replace=True)

    def _standing_text_records(self, doc: BaseModel, text: str | None) -> list[dict[str, Any]]:
        """Rows for the page's STANDING text, deletions left out (#5179,
        `source.sure.search-finds-what-stands`), beside its passages, so full-text search finds a
        `<subst>` read "XY" (Y struck) by X alone: the index tokenizes "XY" as one word. Only for a
        page that has one (`page_text_cache.STANDING_TEXT`). Scope `standing`, ids suffixed, and no
        char span: their offsets are into the standing text, not the page's, so an excerpt from one
        is shown without a highlight rather than with a wrong one."""
        from fichero_server.actions.page_text_cache import STANDING_TEXT

        standing = (getattr(doc, "metadata", None) or {}).get(STANDING_TEXT)
        if not standing or standing == text:
            return []
        rows = self.passage_embedding_records(doc, text=standing)
        for row in rows:
            row["id"] = f"{row['id']}:standing"
            row["passage_id"] = row["id"]
            row["embedding_scope"] = "standing"
            row["char_start"] = None
            row["char_end"] = None
        return rows

    def save_passage_embeddings(self, doc: BaseModel, *, text: str | None = None) -> int:
        """Save passage/chunk-level embeddings for a document."""
        records = self.passage_embedding_records(doc, text=text)
        if not records:
            return 0
        records += self._standing_text_records(doc, text if text is not None else getattr(doc, "page_content", None))
        with self._lance_lock:
            self._delete_embedding_rows("document_id", doc.id)
            self.save_vectors(EMBEDDINGS_TABLE, records)
        return len(records)

    def search_similar(
        self, query_vector: list[float], limit: int = 10, model: Type[T] | None = None
    ) -> list[dict] | list[T]:
        """Find similar documents by vector search.

        Args:
            query_vector: Query embedding vector
            limit: Maximum results
            model: Optional model class to return full objects

        Returns:
            List of dicts (or model instances if model provided)
        """
        results = self.search_vectors(EMBEDDINGS_TABLE, query_vector, limit)

        if model is None:
            return results

        # Convert to model instances
        doc_ids = [r.get("document_id") or r.get("id") for r in results]
        return [self.get(model, id) for id in doc_ids if id]

    def semantic_related_documents(
        self, doc_id: str, limit: int = 10
    ) -> list[tuple[str, float]]:
        """Other documents semantically near ``doc_id``, best-first.

        Uses the document's own STORED vectors (no re-embedding), runs a
        neighbor search per vector, and keeps the best cosine similarity per
        other document. Returns [] when the doc has no embeddings — an honest
        empty, not a failure. Similarities are real cosine values in [0, 1]
        (vectors are L2-normalised; see the search() conversion, #481).
        """
        if EMBEDDINGS_TABLE not in self._lance_tables():
            return []

        safe_id = doc_id.replace("'", "''") if doc_id else ""
        table = self.lance.open_table(EMBEDDINGS_TABLE)
        self.assert_vector_table_model_compatible(EMBEDDINGS_TABLE)
        # ponytail: cap the seed vectors at 8 — enough passages to represent
        # a document; raise if long-doc recall ever measurably suffers.
        own_rows = (
            table.search()
            .where(f"id = '{safe_id}' OR document_id = '{safe_id}'")
            .limit(8)
            .to_list()
        )
        if not own_rows:
            return []

        best: dict[str, float] = {}
        for row in own_rows:
            vector = row.get("vector")
            if vector is None:
                continue
            hits = table.search(list(vector)).limit(limit * 4).to_list()
            for hit in hits:
                other_id = hit.get("document_id") or hit.get("id")
                if not other_id or other_id == doc_id:
                    continue
                distance = hit.get("_distance", 2.0)
                cos_sim = 1.0 - (distance * distance) / 2.0
                score = max(0.0, min(1.0, cos_sim))
                if score > best.get(other_id, -1.0):
                    best[other_id] = score

        ranked = sorted(best.items(), key=lambda kv: kv[1], reverse=True)
        return ranked[:limit]

    def delete_embedding(self, doc_id: str) -> bool:
        """Delete embedding for a document.

        Args:
            doc_id: Document ID

        Returns:
            True if deleted
        """
        try:
            if EMBEDDINGS_TABLE not in self._lance_tables():
                return False

            # Validate doc_id to prevent injection
            if not doc_id or not _VALID_IDENTIFIER.match(doc_id.replace("-", "")):
                # UUIDs contain hex chars and hyphens - just sanitize quotes
                safe_id = doc_id.replace("'", "''")
            else:
                safe_id = doc_id

            table = self.lance.open_table(EMBEDDINGS_TABLE)
            table.delete(f"id = '{safe_id}' OR document_id = '{safe_id}'")
            self._invalidate_embedded_doc_ids_cache()
            return True
        except Exception as e:
            error = handle_error(
                e,
                default_message=f"Failed to delete embedding for document {doc_id}",
                category=ErrorCategory.DATABASE,
                context={"document_id": doc_id},
            )
            logger.warning("Embedding deletion failed: %s", error.message)
            return False

    def has_embedding(self, doc_id: str) -> bool:
        """Check if document has an embedding.

        Args:
            doc_id: Document ID

        Returns:
            True if embedding exists
        """
        try:
            if EMBEDDINGS_TABLE not in self._lance_tables():
                return False

            # Sanitize doc_id to prevent injection
            safe_id = doc_id.replace("'", "''") if doc_id else ""

            table = self.lance.open_table(EMBEDDINGS_TABLE)
            results = (
                table.search()
                .where(f"id = '{safe_id}' OR document_id = '{safe_id}'")
                .limit(1)
                .to_list()
            )
            return len(results) > 0
        except Exception:
            return False

    # =========================================================================
    # Semantic Search
    # =========================================================================

    def _embedding_text_for_document(self, doc: BaseModel) -> str:
        """Return the text payload that should be embedded for a document."""
        text = ""
        if hasattr(doc, "page_content") and doc.page_content:
            stripped = doc.page_content.strip()
            if _is_content_marker_only(stripped):
                text = doc.name if hasattr(doc, "name") and doc.name else ""
            else:
                text = doc.page_content
        elif hasattr(doc, "name") and doc.name:
            text = doc.name

        if not text or len(text.strip()) < MIN_CONTENT_LENGTH:
            logger.debug("Skipping embedding for %s: content too short", doc.id)
            return ""
        return text

    def embed(self, doc: BaseModel, *, mode: str = "passage") -> EmbedOutcome:
        """Create embedding for a document.

        Uses document's page_content if available, otherwise name. Passage
        embeddings are the default; page-level embedding remains available via
        ``mode="page"`` for legacy fallback/reindexing.

        Args:
            doc: Document model with id and optionally page_content

        Returns:
            The outcome, truthy only if vectors were written; its ``reason`` tells a skip
            (no text, excluded) from a malfunction (no passages) and an outage (#4395).
        """
        # #4580: an excluded document must not spend an embed or leave a
        # vector that a later query-time filter has to hide.
        if getattr(doc, "exclude_from_search", False):
            self.last_embed_outcome = EmbedOutcome(
                embedded=False, reason="excluded_from_search", document_id=doc.id
            )
            return self.last_embed_outcome

        # Marker-only content guard: when transcribe runs against a blank
        # or unreadable page it sets page_content to '[sin texto]' (or
        # '[ilegible]'). Embedding that literal string makes every
        # marker-only doc share an identical vector, and they cluster at
        # the top of every semantic query (the 95%-on-blank-doc bug
        # seen in a social-license search). Treat marker-only
        # content as 'no content' and fall back to the doc's name —
        # which at least varies per-doc and reflects the legal-case
        # / archive structure the user is browsing.
        text = self._embedding_text_for_document(doc)
        if not text:
            self.last_embed_outcome = EmbedOutcome(
                embedded=False, reason="no_embeddable_text", document_id=doc.id
            )
            return self.last_embed_outcome

        try:
            if mode == "page":
                vector = self._embed_text(text, role="passage")
                self.save_embedding(doc, vector, text[:500])
            else:
                count = self.save_passage_embeddings(doc, text=text)
                if count == 0:
                    # Text in, no vectors out: a malfunction, never a quiet skip.
                    logger.warning("No passages produced for %s (%d chars of text)", doc.id, len(text))
                    self.last_embed_outcome = EmbedOutcome(
                        embedded=False,
                        reason="no_passages_produced",
                        document_id=doc.id,
                    )
                    return self.last_embed_outcome
            logger.debug("Created %s embedding for %s", mode, doc.id)
            self.last_embed_outcome = EmbedOutcome(embedded=True, document_id=doc.id)
            return self.last_embed_outcome
        except Exception as e:
            # #4395: the bool alone cannot distinguish "this document has no
            # embeddable text" (a legitimate skip) from "the embedding model
            # could not be loaded" (a broken library). Both were `False`, both
            # were a warning nobody reads, and the caller discarded the value
            # anyway — so an entirely unembedded library looked identical to a
            # fully embedded one. The outcome now carries its reason so a
            # caller can count and report causes rather than a bare failure.
            from fichero_server.core import failure_ledger
            from fichero_server.core.log_throttle import log_collapsed
            from fichero_server.db.embed_process import EmbedderUnavailable

            # A model that cannot load is said ONCE, by the loader (`embeddings._get_shared_embedder`); the Air logged
            # this warning 31,385 times for one cause (2026-10-30). The outcome below still carries the words.
            # A failing loop repeats this per document (380,611 lines in one engine.log): collapse it; the ledger counts the
            # cause once through `note`, so the record carries `ledgered` and the handler stays out.
            log_collapsed(logger, logging.DEBUG if isinstance(e, EmbedderUnavailable) else logging.WARNING,
                          "Failed to create embedding for %s: %s", doc.id, e, cause=e, extra={"ledgered": True})
            failure_ledger.note(
                "search", "embed", type(e.__cause__ or e).__name__,
                sentence="Search is not indexing new pages: the search model cannot be loaded"
                if isinstance(e, EmbedderUnavailable) else "Search is not indexing new pages: embedding fails",
            )

            from fichero_server.execution.throttle import MemoryShortError

            self.last_embed_outcome = EmbedOutcome(
                embedded=False,
                # The model could not be loaded or answer: the queue waits and says why, it does not count pages failed.
                # Memory short (Kraken reading, #6808) is its own reason, so the re-embed job can wait for it.
                reason="embedder_unavailable" if isinstance(e, EmbedderUnavailable)
                else "memory_short" if isinstance(e, MemoryShortError) else "embedding_failed",
                document_id=doc.id,
                error=str(e),
            )
            return self.last_embed_outcome

    def _collect_folder_descendants(self, folder_id: str) -> set[str]:
        """Wrap the free helper so callers don't reach into module level."""
        return _collect_folder_descendants_helper(self.conn, folder_id)

    def _embedded_doc_ids_cache_key(self) -> str:
        return str(self.path)

    def _get_embedded_doc_ids(self) -> set[str]:
        """The set of document ids that have an embedding — process-wide
        cached, keyed by library path (#4236 perf follow-up, 2026-09-19).

        Measured this session on a 200k-row synthetic embeddings table:
        the underlying `.select(["document_id"]).to_arrow()` scan costs
        ~0.27s COLD. That is a real, per-search cost on a busy library and
        is exactly what this cache exists to avoid paying more than once.

        NOT keyed on the Lance table's `.version`, on measured evidence:
        reaching `.version` requires calling `self.lance.open_table(...)`
        first, and on the SAME 200k-row table that call alone cost ~0.17s
        — most of the scan it would be gating, which would make a
        version-checked "cache hit" barely cheaper than a miss. A cached
        TABLE HANDLE was tried too and rejected on correctness, not just
        cost: a handle opened before another handle's write does NOT see
        that write reflected in its own `.version` (measured directly),
        so reusing one handle across calls is not merely slow to
        invalidate, it is silently wrong.

        Invalidated explicitly instead, at every write site that touches
        `EMBEDDINGS_TABLE`: `save_vectors` (the single choke point every
        addition — `embed()`, `save_passage_embeddings()`, batch
        reindex — goes through), `_delete_embedding_rows`, and
        `delete_embedding`. A cache hit costs one dict lookup under a
        lock: no Lance call at all.
        """
        if EMBEDDINGS_TABLE not in self._lance_tables():
            with _EMBEDDED_DOC_IDS_CACHE_LOCK:
                _EMBEDDED_DOC_IDS_CACHE.pop(self._embedded_doc_ids_cache_key(), None)
            return set()

        key = self._embedded_doc_ids_cache_key()
        with _EMBEDDED_DOC_IDS_CACHE_LOCK:
            cached = _EMBEDDED_DOC_IDS_CACHE.get(key)
        if cached is not None:
            return cached

        try:
            table = self.lance.open_table(EMBEDDINGS_TABLE)
            id_rows = (
                table.search()
                .select(["document_id"])
                .limit(10_000_000)
                .to_arrow()
            )
            embedded_doc_ids = set(id_rows["document_id"].to_pylist())
        except Exception:
            # Coverage unknown is NOT "assume covered" — that would
            # silently reopen #4236. Do not cache a failure; try fresh
            # again next search rather than pinning a bad/empty result.
            return set()

        with _EMBEDDED_DOC_IDS_CACHE_LOCK:
            _EMBEDDED_DOC_IDS_CACHE[key] = embedded_doc_ids
        return embedded_doc_ids

    def _invalidate_embedded_doc_ids_cache(self) -> None:
        """Call at every write site that touches EMBEDDINGS_TABLE (#4236)."""
        with _EMBEDDED_DOC_IDS_CACHE_LOCK:
            _EMBEDDED_DOC_IDS_CACHE.pop(self._embedded_doc_ids_cache_key(), None)

    def _has_indexed_page_children(self, document_id: str | None) -> bool:
        """True when a file-level document has page children in the vector index.

        Search should rank and return the matching page rows when they exist,
        not the parent PDF's whole-document text blob. If a legacy library has
        only the parent embedded, keep the parent result so search still works.
        """
        if not document_id:
            return False

        try:
            from fichero_server.models import DocType, Document

            doc = self.get(Document, document_id)
            if doc is None or doc.doc_type != DocType.file:
                return False

            pages = self.query(Document, parent_id=document_id, doc_type=DocType.page)
        except Exception as exc:  # noqa: BLE001
            logger.debug("Page-child lookup failed for search result %s: %s", document_id, exc)
            return False

        return any(self.has_embedding(page.id) for page in pages)

    def _kg_evidence_results(
        self, query: str, matched_entity_ids: list[str], limit: int = 20
    ) -> list[dict[str, Any]]:
        """Third RRF leg (#1833 M1): documents RANKED by knowledge-graph
        evidence, fused into the hybrid merge instead of stapled on after.

        Evidence, strongest first:
        * claims that cite a query-matched entity, ranked by semantic
          similarity of the CLAIM TEXT to the query (the stored
          kg_claim_embeddings finally influence document ranking) — each
          contributes its source document with weight by claim rank;
        * the matched entities' own source documents, weighted by how many
          matched entities cite each doc.

        Display fields come from the Document row so a KG-only hit — a page
        that mentions Andagoya only through its entity link — still renders.
        [] on no matched entities; failures degrade loudly to [] (search
        must not fail because the KG leg did).
        """
        if not matched_entity_ids:
            return []
        try:
            from collections import Counter

            from fichero_server.models import Document
            from fichero_server.models.knowledge import KnowledgeClaim, KnowledgeEntity

            weights: Counter[str] = Counter()
            for entity_id in matched_entity_ids:
                entity = self.get(KnowledgeEntity, entity_id)
                for doc_id in (entity.source_document_ids or []) if entity else []:
                    weights[doc_id] += 1

            claims = [
                claim
                for claim in self.query_json_list_intersects(
                    KnowledgeClaim, "entity_ids", matched_entity_ids
                )
                if set(matched_entity_ids).intersection(claim.entity_ids or [])
            ]
            claim_by_id = {c.id: c for c in claims}
            ranked_claim_ids = self.rank_claim_ids_by_query(
                query, set(claim_by_id), limit
            )
            # The best-ranked claims PER DOCUMENT, in rank order: their
            # verbatim quotes are the passages this row is about (#4669).
            passages_by_doc: dict[str, list[tuple[str, int | None]]] = {}
            for rank, claim_id in enumerate(ranked_claim_ids):
                claim = claim_by_id[claim_id]
                doc_id = claim.source_document_id
                if not doc_id:
                    continue
                weights[doc_id] += max(1, limit - rank)
                quote = (claim.metadata or {}).get("source_text") or claim.source_excerpt
                if quote:
                    passages_by_doc.setdefault(doc_id, []).append(
                        (str(quote), claim.source_char_start)
                    )

            surfaces_by_entity: list[str] = []
            for entity_id in matched_entity_ids:
                entity = self.get(KnowledgeEntity, entity_id)
                if entity is None:
                    continue
                surfaces_by_entity.append(entity.canonical_name)
                surfaces_by_entity.extend(entity.aliases or [])

            leg: list[dict[str, Any]] = []
            for doc_id, _weight in weights.most_common(limit):
                doc = self.get(Document, doc_id)
                if doc is None:
                    continue
                # SHOW THE RELEVANT PART OF THE PAGE, not its opening line.
                # This used to be `page_content[:500]` for every KG hit.
                passage, passage_start = _kg_leg_passage(
                    doc.page_content or "",
                    surfaces_by_entity,
                    passages_by_doc.get(doc_id, []),
                )
                leg.append(
                    {
                        "document_id": doc_id,
                        "score": 0.0,
                        "content": passage,
                        "metadata": {
                            "name": doc.name,
                            # The passage's offset in the document, on the same
                            # key a semantic hit uses — so the row's excerpt
                            # anchors where the passage IS and click-through
                            # lands on it rather than on char 0.
                            "char_start": passage_start,
                            "doc_type": doc.doc_type.value
                            if hasattr(doc.doc_type, "value") else doc.doc_type,
                            "file_type": doc.file_type.value
                            if getattr(doc, "file_type", None) is not None
                            and hasattr(doc.file_type, "value") else None,
                        },
                    }
                )
            return leg
        except Exception as exc:  # noqa: BLE001 — degrade, loudly
            logger.warning("KG evidence leg failed; ranking without it: %s", exc)
            return []

    def _is_active_document_id(self, document_id: str | None) -> bool:
        """True when the document may appear in search results: it exists,
        is not soft-deleted, and is not excluded from search (#4580 — the
        one gate every semantic/fulltext/hybrid leg passes through, so the
        exclusion flag cannot miss a path)."""
        if not document_id:
            return False
        try:
            from fichero_server.models import Document

            doc = self.get(Document, document_id)
        except Exception as exc:  # noqa: BLE001
            logger.debug(
                "Active-document lookup failed for %s: %s", document_id, exc
            )
            return False
        return bool(
            doc
            and getattr(doc, "deleted_at", None) is None
            and not getattr(doc, "exclude_from_search", False)
        )

    def enrich_search_results_with_kg(
        self, results: list[SearchResult], query: str
    ) -> list[SearchResult]:
        """Attach matching KG claim/entity ids for each result document.

        Uses KG rows and the result's indexed transcript excerpt only; it
        does not fetch document bodies. This keeps search responses rich
        without turning every hit into a whole-document read.
        """
        if not results or not query.strip():
            return results

        try:
            from fichero_server.models.knowledge import KnowledgeEntity
        except Exception as exc:  # noqa: BLE001
            logger.debug("KG models unavailable during search enrichment: %s", exc)
            return results

        doc_ids = {r.document_id for r in results}
        terms = _search_match_terms(query)
        if not terms:
            return results

        try:
            claims = self._claims_of_documents(doc_ids)
            entities = self._rows_by_ids(
                KnowledgeEntity, "id", sorted({eid for c in claims for eid in self._claim_entity_ids(c)})
            )
        except Exception as exc:  # noqa: BLE001
            logger.debug("KG lookup failed during search enrichment: %s", exc)
            return results

        entity_by_id = {entity.id: entity for entity in entities}
        matched_claims_by_doc: dict[str, set[str]] = {doc_id: set() for doc_id in doc_ids}
        matched_entities_by_doc: dict[str, set[str]] = {doc_id: set() for doc_id in doc_ids}

        def _matches(values: list[str | None]) -> bool:
            folded_values = [_fold_for_search(v or "") for v in values]
            return any(term in value for term in terms for value in folded_values)

        def _entity_matches(entity_id: str) -> bool:
            entity = entity_by_id.get(entity_id)
            if entity is None:
                return False
            values = [entity.canonical_name, entity.description, *entity.aliases]
            return _matches(values)

        for claim in claims:
            claim_doc_ids = set(claim.source_ids or [])
            if claim.source_document_id:
                claim_doc_ids.add(claim.source_document_id)
            relevant_doc_ids = claim_doc_ids & doc_ids
            if not relevant_doc_ids:
                continue

            entity_ids = self._claim_entity_ids(claim)
            matched_entity_ids = {
                entity_id for entity_id in entity_ids if _entity_matches(entity_id)
            }
            claim_matches = _matches(
                [
                    claim.text,
                    claim.source_excerpt,
                    claim.subject_canonical,
                    claim.predicate_verb,
                    claim.object_phrase,
                    claim.svo_subject,
                    claim.svo_verb,
                    claim.svo_object,
                ]
            )

            if not claim_matches and not matched_entity_ids:
                continue

            for doc_id in relevant_doc_ids:
                matched_claims_by_doc[doc_id].add(claim.id)
                matched_entities_by_doc[doc_id].update(matched_entity_ids)

        for result in results:
            result.kg_claim_ids = sorted(matched_claims_by_doc[result.document_id])
            result.kg_entity_ids = sorted(matched_entities_by_doc[result.document_id])
        return results

    @staticmethod
    def _claim_entity_ids(claim: Any) -> set[str]:
        """Every entity id a claim names: its list and its subject, speaker, inquiry, scribe and editor."""
        return {
            entity_id
            for entity_id in [
                *(claim.entity_ids or []),
                claim.subject_entity_id,
                claim.speaker_entity_id,
                claim.subject_of_inquiry_entity_id,
                claim.scribe_entity_id,
                claim.editor_entity_id,
            ]
            if entity_id
        }

    def _rows_where(self, model: Type[T], where: str, params: list[Any]) -> list[T]:
        """The rows of `model` matching a trusted `where` (bound `params`), hydrated; no other row is read into a model."""
        self._ensure_table(model)
        rows, columns = self._execute_fetch_with_columns(f"SELECT * FROM {self._sql_table_name(model)} WHERE {where}", params)
        return [m for row in rows if (m := self._hydrate_row(model, columns, row)) is not None]

    def _rows_by_ids(self, model: Type[T], column: str, ids: list[str]) -> list[T]:
        """The rows of `model` whose `column` is one of `ids`."""
        if not ids:
            return []
        if not _VALID_IDENTIFIER.match(column):
            raise ValueError(f"Invalid column name: {column}")
        return self._rows_where(model, f"{column} IN (SELECT unnest(?))", [list(ids)])

    def _claims_of_documents(self, doc_ids: set[str]) -> list[Any]:
        """The claims whose source document, or one of whose source ids, is in `doc_ids`.

        ponytail: the database still scans the claim table's two source columns to find them; an index on the source
        id replaces the scan once a library holds more claims than that scan can read in a search's time."""
        from fichero_server.models.knowledge import KnowledgeClaim

        ids = sorted(doc_ids)
        return self._rows_where(
            KnowledgeClaim,
            "source_document_id IN (SELECT unnest(?)) OR list_has_any(from_json(source_ids, '[\"VARCHAR\"]'), ?)",
            [ids, ids],
        )

    def _entities_named_by(self, terms: list[str]) -> list[Any]:
        """The entities whose name or an alias is a whole-word match of one of `terms` (folded), hydrated; the match runs
        inside the database over the name columns, so no other entity is read into a model.

        ponytail: the database still scans the entity table's name columns on each search; a folded-name index replaces
        the scan once a library's entities outgrow that scan."""
        from fichero_server.models.knowledge import KnowledgeEntity

        self._ensure_table(KnowledgeEntity)
        self._register_entity_name_match()
        rows, _cols = self._execute_fetch_with_columns(
            f"SELECT id FROM {self._sql_table_name(KnowledgeEntity)} "
            "WHERE fichero_entity_names_match(canonical_name, aliases, ?)",
            [json.dumps(terms)],
        )
        return self._rows_by_ids(KnowledgeEntity, "id", [r[0] for r in rows])

    def _register_entity_name_match(self) -> None:
        """Give the connection `fichero_entity_names_match(canonical_name, aliases_json, terms_json)`: true when a term
        equals a folded surface or, at three characters or more, is a whole word inside it."""
        if getattr(self, "_entity_match_conn", None) is self.conn:
            return

        def _match(canonical: str | None, aliases_json: str | None, terms_json: str) -> bool:
            terms = json.loads(terms_json)
            surfaces = [canonical, *(json.loads(aliases_json) if aliases_json else [])]
            for surface in surfaces:
                folded = _fold_for_search(surface or "")
                if not folded:
                    continue
                for term in terms:
                    if term == folded or (len(term) >= 3 and len(folded) >= 3 and f" {term} " in f" {folded} "):
                        return True
            return False

        with self._lock:
            try:
                self.conn.create_function("fichero_entity_names_match", _match, null_handling="special")
            except duckdb.Error as exc:
                if "already" not in str(exc).lower():
                    raise
        self._entity_match_conn = self.conn

    def _expand_query_with_entity_aliases(self, query: str) -> tuple[list[str], set[str]]:
        """Expand a query with canonical + alias forms from matching entities."""
        terms = _search_match_terms(query)
        if not terms:
            return [], set()

        try:
            entities = self._entities_named_by(terms)
        except Exception as exc:  # noqa: BLE001
            # Degrade to the raw terms, but don't hide WHY alias expansion is
            # off — a silent empty here masks a real KG/DB fault (#2507).
            logger.warning(
                "Query-term entity expansion failed; searching without aliases: %s",
                exc,
            )
            return terms, set()

        expanded = list(terms)
        matched_entity_ids: set[str] = set()
        seen_folded = set(terms)

        # WHOLE-WORD matching (Daniel, 2026-09-02: "entity alias matching
        # might be an issue" — it was). The old bidirectional substring test
        # let "cat" match "cattle" and any two-letter NER fragment match
        # half the dictionary, and those phantom entities then fed the KG
        # leg and alias expansion. A term matches a surface only when it
        # equals it or appears as a whole word inside it, and only at three
        # characters or more.
        def _term_hits_surface(term: str, folded_surface: str) -> bool:
            if len(term) < 3 or len(folded_surface) < 3:
                return term == folded_surface
            if term == folded_surface:
                return True
            return f" {term} " in f" {folded_surface} "

        for entity in entities:
            surfaces = [entity.canonical_name, *entity.aliases]
            folded_surfaces = [_fold_for_search(s or "") for s in surfaces]
            if not any(
                _term_hits_surface(term, folded_surface)
                for term in terms
                for folded_surface in folded_surfaces
                if folded_surface
            ):
                continue
            matched_entity_ids.add(entity.id)
            for folded_surface in folded_surfaces:
                if (
                    folded_surface
                    and len(folded_surface) > 1
                    and folded_surface not in seen_folded
                ):
                    expanded.append(folded_surface)
                    seen_folded.add(folded_surface)
        return expanded[:12], matched_entity_ids

    def _entity_bonus_doc_ids(self, matched_entity_ids: set[str]) -> set[str]:
        """Documents linked to claims mentioning matched entities."""
        if not matched_entity_ids:
            return set()
        try:
            from fichero_server.models.knowledge import KnowledgeClaim

            ids = sorted(matched_entity_ids)
            in_ids = "IN (SELECT unnest(?))"
            claims = self._rows_where(
                KnowledgeClaim,
                f"list_has_any(from_json(entity_ids, '[\"VARCHAR\"]'), ?) OR subject_entity_id {in_ids} "
                f"OR speaker_entity_id {in_ids} OR subject_of_inquiry_entity_id {in_ids} "
                f"OR scribe_entity_id {in_ids} OR editor_entity_id {in_ids}",
                [ids] * 6,
            )
        except Exception as exc:  # noqa: BLE001
            # Rank without the entity boost, but surface the fault rather than
            # silently returning no boosted docs (#2507).
            logger.warning(
                "Entity-bonus doc lookup failed; ranking without entity boost: %s",
                exc,
            )
            return set()

        boosted: set[str] = set()
        for claim in claims:
            claim_entity_ids = set(claim.entity_ids or [])
            if claim.subject_entity_id:
                claim_entity_ids.add(claim.subject_entity_id)
            if claim.speaker_entity_id:
                claim_entity_ids.add(claim.speaker_entity_id)
            if claim.subject_of_inquiry_entity_id:
                claim_entity_ids.add(claim.subject_of_inquiry_entity_id)
            if claim.scribe_entity_id:
                claim_entity_ids.add(claim.scribe_entity_id)
            if claim.editor_entity_id:
                claim_entity_ids.add(claim.editor_entity_id)
            if not (claim_entity_ids & matched_entity_ids):
                continue
            if claim.source_document_id:
                boosted.add(claim.source_document_id)
            boosted.update(claim.source_ids or [])
        return boosted

    def _search_scope(self, filters: dict | None) -> tuple[str | None, set[str] | None]:
        """The search's scope as a Lance `where` on the passage rows and the page ids it allows (None: any page), so the
        scope is applied before the candidates are cut (#6781): the folder and everything under it, the written-date
        range (a page with no written date is outside any range), and the doc and file type.

        ponytail: the folder and date scopes are an id list in the `where`; past tens of thousands of pages in one scope,
        store the folder path and written date on the passage rows and filter on those columns instead."""
        filters = filters or {}
        ids: set[str] | None = None
        if filters.get("folder_id"):
            ids = self._collect_folder_descendants(str(filters["folder_id"]))
        if "date_jdn_from" in filters or "date_jdn_to" in filters:
            rows = self._execute(
                """
                SELECT id FROM documents
                WHERE date_jdn IS NOT NULL
                  AND ($from IS NULL OR coalesce(date_jdn_end, date_jdn) >= $from)
                  AND ($to IS NULL OR date_jdn <= $to)
                """,
                {
                    "from": int(filters["date_jdn_from"]) if "date_jdn_from" in filters else None,
                    "to": int(filters["date_jdn_to"]) if "date_jdn_to" in filters else None,
                },
                fetch="all",
            )
            dated = {row[0] for row in rows}
            ids = dated if ids is None else ids & dated
        clauses = []
        if ids is not None:
            quoted = ", ".join("'" + str(i).replace("'", "''") + "'" for i in sorted(ids))
            clauses.append(f"document_id IN ({quoted})" if quoted else "false")
        for column in ("doc_type", "file_type"):
            if column in filters:
                value = str(getattr(filters[column], "value", filters[column]))
                clauses.append(f"{column} = '" + value.replace("'", "''") + "'")
        return (" AND ".join(clauses) or None), ids

    def search(
        self,
        query: str,
        limit: int = 10,
        min_score: float = 0.0,
        search_type: str = "hybrid",
        filters: dict | None = None,
        sort_by: str = "relevance",
        sort_order: str = "desc",
        offset: int = 0,
        use_fuzzy_match: bool = False,
        highlight_results: bool = True,
    ) -> tuple[list[SearchResult], int, dict]:
        """Enhanced search for documents with hybrid search capabilities.

        Args:
            query: Search query text
            limit: Maximum results to return
            min_score: Minimum similarity score (0-1)
            search_type: "semantic", "fulltext", "hybrid", or "hybrid_graph".
                The tiers are Daniel's ladder (2026-09-02): full text /
                semantic / semantic+graph (+RAG later). Plain "hybrid" fuses
                the TEXT legs only — the knowledge-graph leg joins ONLY in
                "hybrid_graph", because on a library with noisy NER entities
                the KG leg reordered results for queries the graph knows
                nothing about ("cattle").
            filters: Advanced filters (doc_type, file_type, date ranges, etc.)
            sort_by: "relevance", "date", "name", "size"
            sort_order: "asc" or "desc"
            offset: Pagination offset
            use_fuzzy_match: Use fuzzy matching for full-text search
            highlight_results: Highlight search terms in results

        Returns:
            Tuple of (results, total_count, search_stats)
        """

        if not query or not query.strip():
            return [], 0, {"search_type": "none"}

        # The graph tier is OPT-IN (Daniel's ladder, 2026-09-02); internally
        # it is hybrid fusion plus the KG leg.
        include_graph = search_type == "hybrid_graph"
        if include_graph:
            search_type = "hybrid"

        start_time = time.time()
        results = []
        total_count = 0
        expanded_terms, matched_entity_ids = self._expand_query_with_entity_aliases(query)
        base_terms = _search_match_terms(query)
        alias_terms = frozenset(expanded_terms) - frozenset(base_terms)
        # Embed the user's ACTUAL sentence, plus any alias surfaces the query
        # resolved to. The old `" ".join(expanded_terms)` embedded the folded
        # phrase followed by its own tokens again ("where was the dam built
        # dam built") — a bag of words in a vector space trained on prose,
        # which is not what the documents were embedded as.
        semantic_query = " ".join([query, *sorted(alias_terms)]) if alias_terms else query
        search_stats = {
            "search_type": search_type,
            "execution_time_ms": 0,
            "filters_applied": filters or {},
        }

        try:
            scope_where, scope_ids = self._search_scope(filters)
            # Initialize results storage
            semantic_results = []
            fulltext_results = []
            fulltext_candidates_capped = False
            semantic_noise_ceiling = 0.0

            # Check if embeddings table exists
            has_embeddings = EMBEDDINGS_TABLE in self._lance_tables()
            # Report what actually RAN: with no embeddings table the vector
            # leg is skipped, so a "hybrid"/"semantic" request is keyword-only
            # and must say so (the client's semantic-search notice keys off
            # this, 2026-08-31).
            if search_type in ("semantic", "hybrid") and not has_embeddings:
                search_stats["search_type"] = "fulltext"

            # Perform semantic search if requested and available
            if search_type in ["semantic", "hybrid"] and has_embeddings:
                try:
                    # Embed query
                    query_vector = self._embed_text(semantic_query)

                    # Search vectors. Candidate count mirrors the FTS leg
                    # (#4113): the old `limit * 2` ignored `offset`, so deep
                    # pages ran out of semantic candidates and silently
                    # degraded toward fulltext-only ordering.
                    raw_results = self.search_vectors(
                        EMBEDDINGS_TABLE,
                        query_vector,
                        max(limit * 4, offset + limit * 2),
                        where=scope_where,
                    )

                    if search_type == "hybrid" and raw_results:
                        semantic_noise_ceiling = self._passage_noise_ceiling(EMBEDDINGS_TABLE, query_vector)
                        search_stats["semantic_noise_ceiling"] = semantic_noise_ceiling

                    # Convert to SearchResult, filter by score
                    for r in raw_results:
                        document_id = r.get("document_id") or r.get("id")
                        if not self._is_active_document_id(document_id):
                            continue
                        if self._has_indexed_page_children(document_id):
                            continue

                        # LanceDB returns _distance (L2; lower is better).
                        # Vectors are L2-normalised at index + query time
                        # (see db_embeddings._l2_normalize), so L2² = 2 - 2·cos.
                        # That makes `cos = 1 - L2²/2` a real cosine similarity
                        # in [-1, 1], clamped to [0, 1] for ranking.
                        # Without normalisation distances are 200–500 and the
                        # old `1/(1+d)` collapsed everything to ~0.003 (#481).
                        distance = r.get("_distance", 2.0)
                        cos_sim = 1.0 - (distance * distance) / 2.0
                        score = max(0.0, min(1.0, cos_sim))

                        if score < min_score:
                            continue

                        semantic_results.append(
                            {
                                "document_id": document_id,
                                "score": score,
                                "content": r.get("text", ""),
                                "metadata": {
                                    "name": r.get("name"),
                                    "doc_type": r.get("doc_type"),
                                    "file_type": r.get("file_type"),
                                    "created_at": r.get("created_at"),
                                    "updated_at": r.get("updated_at"),
                                    "embedding_scope": r.get("embedding_scope"),
                                    "passage_id": r.get("passage_id"),
                                    "page_id": r.get("page_id"),
                                    "char_start": r.get("char_start"),
                                    "char_end": r.get("char_end"),
                                    # The RAW cosine survives fusion (Daniel,
                                    # 2026-09-02): the fused rank score gets
                                    # projected to ~1.0 for the top hit, which
                                    # dressed a weak 0.73 neighbour as an 87%
                                    # match in the UI. The UX can now say what
                                    # the match actually was.
                                    "semantic_similarity": score,
                                },
                            }
                        )
                except EmbeddingSpaceMismatchError:
                    raise
                except Exception as e:
                    logger.warning("Semantic search failed: %s", e)
                    # The vector leg produced nothing: a hybrid request is now
                    # keyword-only; a pure semantic request ran no search at
                    # all. Under-claims on a partial failure — never a false
                    # promise of meaning-based matching.
                    search_stats["search_type"] = (
                        "fulltext" if search_type == "hybrid" else "none"
                    )

            # Perform full-text search if requested
            # BEST PASSAGE PER DOCUMENT before any fusion (2026-09-02,
            # Daniel's 'cattle' case): the vector table holds PASSAGE rows,
            # and RRF sums a contribution per ROW — so a long page with many
            # mediocre passages (Σ 1/(k+rank) over five 0.6s) out-ranked a
            # page whose single best passage was the corpus's closest match.
            # A document's semantic rank is its BEST passage, and that
            # passage's text/offsets are exactly what the excerpt should
            # show. Order by cosine so downstream rank-based fusion sees the
            # honest per-document ordering.
            if semantic_results:
                best_by_doc: dict[str, dict] = {}
                for row in semantic_results:
                    doc_id = row["document_id"]
                    prior = best_by_doc.get(doc_id)
                    if prior is None or row["score"] > prior["score"]:
                        best_by_doc[doc_id] = row
                semantic_results = sorted(
                    best_by_doc.values(), key=lambda r: r["score"], reverse=True
                )

            if search_type in ["fulltext", "hybrid"]:
                try:
                    # Use DuckDB for full-text search
                    folded_terms = expanded_terms or [_fold_for_search(query)]
                    if has_embeddings:
                        table = self.lance.open_table(EMBEDDINGS_TABLE)
                        self._ensure_text_search_index(table)
                        candidate_limit = max(limit * 4, offset + limit * 2)
                        raw_fulltext_hits: list[dict] = []
                        if not use_fuzzy_match:
                            fts_query = table.search(query, query_type="fts", fts_columns="text")
                            if scope_where:
                                fts_query = fts_query.where(scope_where, prefilter=True)
                            raw_fulltext_hits = (
                                fts_query
                                .select(
                                    self._lance_select_existing_fields(
                                        table,
                                        [
                                        "document_id",
                                        "id",
                                        "text",
                                        "name",
                                        "doc_type",
                                        "file_type",
                                        "created_at",
                                        "updated_at",
                                        "embedding_scope",
                                        "passage_id",
                                        "page_id",
                                        "char_start",
                                        "char_end",
                                        ],
                                    )
                                )
                                .limit(candidate_limit)
                                .to_list()
                            )

                        fulltext_candidates_capped = len(raw_fulltext_hits) >= candidate_limit
                        if raw_fulltext_hits:
                            for row in raw_fulltext_hits:
                                document_id = row.get("document_id") or row.get("id")
                                if not self._is_active_document_id(document_id):
                                    continue
                                if self._has_indexed_page_children(document_id):
                                    continue
                                folded_content = _fold_for_search(str(row.get("text") or ""))
                                if not any(term and term in folded_content for term in folded_terms):
                                    continue

                                lexical_score = float(row.get("_score", 0.0))
                                fulltext_results.append(
                                    {
                                        "document_id": document_id,
                                        "score": lexical_score,
                                        "lexical_strength": _lexical_evidence_strength(
                                            folded_content, base_terms, alias_terms
                                        ),
                                        "content": row.get("text", ""),
                                        "metadata": {
                                            "name": row.get("name"),
                                            "doc_type": row.get("doc_type"),
                                            "file_type": row.get("file_type"),
                                            "created_at": row.get("created_at"),
                                            "updated_at": row.get("updated_at"),
                                            "bm25_score": lexical_score,
                                            "embedding_scope": row.get("embedding_scope"),
                                            "passage_id": row.get("passage_id"),
                                            "page_id": row.get("page_id"),
                                            "char_start": row.get("char_start"),
                                            "char_end": row.get("char_end"),
                                        },
                                    }
                                )
                        else:
                            # ponytail: fuzzy matching and zero-hit accent edge cases still
                            # scan the passage text until we can index folded text; the scan never reads vectors.
                            all_docs = table.to_lance().to_table(
                                columns=self._lance_select_existing_fields(
                                    table,
                                    [
                                        "document_id", "id", "text", "name", "doc_type", "file_type", "created_at",
                                        "updated_at", "embedding_scope", "passage_id", "page_id", "char_start", "char_end",
                                    ],
                                )
                            ).to_pandas()
                            if scope_ids is not None:
                                all_docs = all_docs[all_docs["document_id"].isin(scope_ids)]
                            normalised_text = all_docs["text"].astype(str).map(_fold_for_search)
                            mask = (
                                _fuzzy_contains_any_term(normalised_text, folded_terms)
                                if use_fuzzy_match
                                else _contains_any_term(normalised_text, folded_terms)
                            )

                            fulltext_docs = all_docs[mask].copy()
                            fulltext_docs["folded_text"] = (
                                fulltext_docs["text"].astype(str).map(_fold_for_search)
                            )
                            bm25_scores = _bm25_scores(
                                fulltext_docs["folded_text"].tolist(),
                                [t for t in folded_terms if t],
                            )
                            fulltext_docs["bm25"] = bm25_scores

                            for _, row in fulltext_docs.sort_values("bm25", ascending=False).iterrows():
                                document_id = row.get("document_id") or row.get("id")
                                if not self._is_active_document_id(document_id):
                                    continue
                                if self._has_indexed_page_children(document_id):
                                    continue

                                lexical_score = float(row.get("bm25", 0.0))
                                fulltext_results.append(
                                    {
                                        "document_id": document_id,
                                        "score": lexical_score,
                                        "lexical_strength": _lexical_evidence_strength(
                                            str(row.get("folded_text") or ""),
                                            base_terms,
                                            alias_terms,
                                        ),
                                        "content": row.get("text", ""),
                                        "metadata": {
                                            "name": row.get("name"),
                                            "doc_type": row.get("doc_type"),
                                            "file_type": row.get("file_type"),
                                            "created_at": row.get("created_at"),
                                            "updated_at": row.get("updated_at"),
                                            "bm25_score": lexical_score,
                                            "embedding_scope": row.get("embedding_scope"),
                                            "passage_id": row.get("passage_id"),
                                            "page_id": row.get("page_id"),
                                            "char_start": row.get("char_start"),
                                            "char_end": row.get("char_end"),
                                        },
                                    }
                                )

                        max_bm25 = max((result["score"] for result in fulltext_results), default=0.0)
                        for result in fulltext_results:
                            result["score"] = (
                                max(0.0, min(1.0, result["score"] / max_bm25))
                                if max_bm25 > 0
                                else 1.0
                            )
                    # COVERAGE-SCOPED CONTENT-SCAN FALLBACK (2026-08-10,
                    # Daniel: "search doesn't seem to work"; narrowed to
                    # per-document coverage #4236, 2026-09-19). The
                    # vector-backed leg above can only ever surface a
                    # document that HAS AN EMBEDDING. Until #4236 this ran
                    # gated on `if not fulltext_results:` — the WHOLE result
                    # set being empty — which was wrong the moment a library
                    # is PARTIALLY embedded (the ordinary, ongoing-import
                    # case, not an edge case): once ANY OTHER embedded
                    # document's passage genuinely matched the query term,
                    # the gate never opened again for the rest of the query,
                    # and a different, never-embedded document holding the
                    # SAME term verbatim in its own page_content silently
                    # disappeared. Proven live against a real maintainer
                    # complaint (#4236), not assumed.
                    #
                    # Fixed by making coverage PER-DOCUMENT and UNIONING the
                    # scan into fulltext_results, never gating it on
                    # emptiness: scan the raw page_content of exactly the
                    # documents that have NO embedding at all, and trust an
                    # embedded document to its own FTS leg above — which is
                    # also what guarantees no duplicate hit between the two
                    # legs (a document is scanned by at most one of them).
                    #
                    # The hard constraint (never scan every document's text
                    # on every search): coverage is resolved in TWO cheap,
                    # id-only queries before any text is touched — one Lance
                    # query for the SET of embedded document ids (same
                    # `.select(["document_id"])` pattern `embedding_stats()`
                    # already uses, not a per-document `has_embedding()` call
                    # per document), and one DuckDB query for the SET of
                    # content-bearing document ids (no `page_content` in the
                    # SELECT list). Only their SET DIFFERENCE — documents
                    # with content and no embedding — ever has its actual
                    # text fetched, folded, and BM25-scored. On a fully
                    # embedded library that difference is empty and the
                    # expensive per-row work (fold + BM25) never runs at
                    # all; on a library with nothing embedded it is exactly
                    # today's fallback, scoped to every content-bearing
                    # document, because none of them has coverage.
                    # Process-wide cache keyed by library path, invalidated
                    # explicitly at every embeddings write site (see
                    # `_get_embedded_doc_ids`'s own docstring for the
                    # measured cost this cache avoids paying per search).
                    embedded_doc_ids = self._get_embedded_doc_ids()

                    candidate_id_rows = self._execute(
                        """
                        SELECT d.id
                        FROM documents d
                        WHERE d.deleted_at IS NULL
                          AND d.page_content IS NOT NULL
                          AND length(d.page_content) > 0
                        """,
                        fetch="all",
                    )
                    uncovered_ids = [
                        row[0] for row in candidate_id_rows
                        if row[0] not in embedded_doc_ids
                        and (scope_ids is None or row[0] in scope_ids)
                    ]

                    if uncovered_ids:
                        rows: list[Any] = []
                        for chunk_start in range(0, len(uncovered_ids), 500):
                            chunk = uncovered_ids[chunk_start: chunk_start + 500]
                            chunk_placeholders = ",".join(
                                f"$u{i}" for i in range(len(chunk))
                            )
                            chunk_params = {
                                f"u{i}": doc_id for i, doc_id in enumerate(chunk)
                            }
                            rows.extend(
                                self._execute(
                                    f"""
                                    SELECT d.id, d.name, d.doc_type, d.file_type,
                                           d.created_at, d.updated_at, d.page_content
                                    FROM documents d
                                    WHERE d.id IN ({chunk_placeholders})
                                    """,
                                    chunk_params,
                                    fetch="all",
                                )
                            )
                        matched = []
                        for row in rows:
                            document_id = row[0]
                            if not self._is_active_document_id(document_id):
                                continue
                            if self._has_indexed_page_children(document_id):
                                continue
                            folded_content = _fold_for_search(str(row[6] or ""))
                            if not any(term and term in folded_content for term in folded_terms):
                                continue
                            matched.append((row, folded_content))
                        if matched:
                            bm25_scores = _bm25_scores(
                                [folded for _, folded in matched],
                                [t for t in folded_terms if t],
                            )
                            # Normalized within this group only, exactly as
                            # before #4236 — the fallback's own best match
                            # scores 1.0 among fallback hits, independent of
                            # (never compared against) the index leg's own
                            # normalization just above. Both groups reach the
                            # RRF combiner below on the same terms an index
                            # hit and a fallback hit always have: unchanged.
                            max_bm25 = max(bm25_scores, default=0.0)
                            for (row, _), raw_score in zip(matched, bm25_scores):
                                score = (
                                    max(0.0, min(1.0, raw_score / max_bm25))
                                    if max_bm25 > 0
                                    else 1.0
                                )
                                fulltext_results.append(
                                    {
                                        "document_id": row[0],
                                        "score": score,
                                        # The content-scan fallback only ever
                                        # covers documents the index leg
                                        # cannot see at all (#4245/#4236), so
                                        # its hits are the only evidence
                                        # there is — never floor them away.
                                        "lexical_strength": 1.0,
                                        "content": str(row[6] or ""),
                                        "metadata": {
                                            "name": row[1],
                                            "doc_type": row[2],
                                            "file_type": row[3],
                                            "created_at": row[4],
                                            "updated_at": row[5],
                                            "bm25_score": score,
                                            "match_source": "content-scan",
                                        },
                                    }
                                )
                            fulltext_results.sort(key=lambda r: r["score"], reverse=True)
                except Exception as e:
                    logger.warning("Full-text search failed: %s", e)

            # Hybrid combiner: Reciprocal Rank Fusion (RRF).
            #
            # RRF ranks each list independently and sums 1/(k+rank) across
            # lists. A doc that ranks #1 in fulltext AND #1 in semantic
            # scores 2/(k+1); ranking only in one list scores half that.
            # The k=60 constant is the standard literature value (Cormack
            # et al., 2009) — small enough that top ranks dominate, large
            # enough that lower ranks still contribute.
            #
            # RRF replaces an earlier max(score) hack which broke when
            # semantic + fulltext scores live on different scales. With
            # L2-normalised embeddings semantic scores are real cosines
            # in [0,1], but fulltext is still 1.0 perfect-match —
            # combining them by max() over-weighted any string match. RRF
            # ignores absolute scores and uses only ordering, which is
            # exactly the right thing when the two retrievers are
            # calibrated differently. (#481)
            combined_results = []
            if search_type == "hybrid":
                rrf_k = 60
                merged: dict[str, dict] = {}

                def _rrf_add(items: list[dict], source: str) -> None:
                    for rank, item in enumerate(items):
                        doc_id = item["document_id"]
                        contribution = 1.0 / (rrf_k + rank + 1)
                        if doc_id in merged:
                            prior = merged[doc_id]
                            prior["_rrf"] += contribution
                            if source == "fulltext":
                                prior["_lexical_score"] = max(
                                    prior.get("_lexical_score", 0.0),
                                    item.get("score", 0.0),
                                )
                                prior["lexical_strength"] = max(
                                    prior.get("lexical_strength", 0.0),
                                    item.get("lexical_strength", 0.0),
                                )
                            prior["match_sources"] = sorted(
                                set(prior["match_sources"]) | {source}
                            )
                            # Prefer fulltext content snippet (real text)
                            # over semantic excerpt when both available.
                            if source == "fulltext" and item.get("content"):
                                prior["content"] = item["content"]
                        else:
                            enriched = dict(item)
                            enriched["_rrf"] = contribution
                            enriched["_lexical_score"] = (
                                item.get("score", 0.0) if source == "fulltext" else 0.0
                            )
                            enriched["match_sources"] = [source]
                            merged[doc_id] = enriched

                _rrf_add(semantic_results, "semantic")
                _rrf_add(fulltext_results, "fulltext")
                # KG evidence as a REAL fusion leg (#1833 M1) — but ONLY on
                # the graph tier (Daniel, 2026-09-02): claims and entity
                # links rank documents alongside text similarity when asked
                # for, instead of silently reordering every hybrid search on
                # whatever entities a noisy NER pass left behind.
                kg_results = (
                    self._kg_evidence_results(query, matched_entity_ids)
                    if include_graph
                    else []
                )
                _rrf_add(kg_results, "kg")

                # Project the RRF score into [0, 1] for UI display: the
                # theoretical max with every contributing list ranking the
                # doc #1 is legs/(k+1); divide by that for a normalised [0, 1].
                legs = 2 + (1 if kg_results else 0)
                rrf_max = float(legs) / (rrf_k + 1)
                for item in merged.values():
                    item["score"] = min(1.0, item["_rrf"] / rrf_max)
                    item.pop("_rrf", None)
                    # ponytail: exact/keyword matches need a small edge over
                    # semantic-only neighbours when RRF ties them at 0.5.
                    item["score"] = min(
                        1.0,
                        item["score"] + (0.1 * item.pop("_lexical_score", 0.0)),
                    )
                # Apply min_score to the normalised RRF projection.
                # Docs that appear only in semantic results and rank poorly
                # get RRF scores of ~0.40-0.44 in a 15-doc corpus — the
                # tight 42-50% band that returns the whole library for a
                # rare query (#1054). The pre-RRF semantic filter (above)
                # already removed scores below min_score in cosine space;
                # this second pass catches docs that scraped past that floor
                # but then ranked near the bottom of the fusion list.
                #
                # FULLTEXT and KG hits are EXEMPT (#4236 / SEARCH_PLAN M2 +
                # #1833 M1): a doc the keyword leg matched projects to
                # ~0.5 + 0.1×BM25norm, and a KG-evidence-only doc to ~1/legs,
                # so with the app's default min_score=0.55 both classes were
                # dropped before the user saw them — a confident, wrong,
                # EMPTY answer for rare terms ('jemseg') and entity-linked
                # pages. A keyword match and a curated entity/claim link are
                # EVIDENCE, not fuzzy neighbours; the floor exists to cut
                # semantic-only noise.
                #
                # The full-text exemption is now conditional on the STRENGTH
                # of the lexical evidence (2026-09-01). "Where was the dam
                # built" put a diary page about river velocities and cattle at
                # the top: the page contained one query token and nothing
                # else, but "matched the keyword leg" was enough to ride the
                # exemption past the floor. A hit that contains the phrase, an
                # entity alias, or at least half the query's content tokens is
                # still evidence and still exempt; a one-word-out-of-five
                # brush has to earn its place on rank like anything else.
                if min_score > 0:
                    def _is_evidence(row: dict) -> bool:
                        sources = row.get("match_sources", [])
                        if "kg" in sources:
                            return True
                        return (
                            "fulltext" in sources
                            and row.get("lexical_strength", 0.0)
                            >= _LEXICAL_EVIDENCE_FLOOR
                        )

                    def _stands_clear(row: dict) -> bool:
                        # A page found by meaning alone is judged by its own cosine against the
                        # project's noise level, not by its fused rank score (#6787).
                        if row.get("match_sources") != ["semantic"]:
                            return row["score"] >= min_score
                        cosine = (row.get("metadata") or {}).get("semantic_similarity", 0.0)
                        return cosine >= min_score and cosine > semantic_noise_ceiling + _NOISE_CEILING_MARGIN

                    combined_results = [
                        r for r in merged.values()
                        if _is_evidence(r) or _stands_clear(r)
                    ]
                    # Keyword and graph pages first, pages found by meaning alone under them.
                    combined_results.sort(
                        key=lambda r: (r.get("match_sources") == ["semantic"], -r["score"])
                    )
                else:
                    combined_results = list(merged.values())

                # Discrimination floor (#4630): see
                # ``_drop_semantic_only_below_discrimination_floor``.
                combined_results = _drop_semantic_only_below_discrimination_floor(
                    combined_results, semantic_results
                )
            elif search_type == "semantic":
                combined_results = semantic_results
            elif search_type == "fulltext":
                # One row a page: the best passage, and how many passages matched.
                by_page: dict[str, dict] = {}
                for item in sorted(fulltext_results, key=lambda r: r["score"], reverse=True):
                    kept = by_page.get(item["document_id"])
                    if kept is None:
                        item["metadata"]["passages_matched"] = 1
                        by_page[item["document_id"]] = item
                    else:
                        kept["metadata"]["passages_matched"] += 1
                combined_results = list(by_page.values())

            # Entity-aware rank bonus for the SINGLE-leg search types only:
            # hybrid now fuses KG evidence as its own RRF leg above, and the
            # same evidence must not count twice (#1833 M1). Graph evidence
            # is OPT-IN everywhere (Daniel, 2026-09-02): with no graph — or
            # a garbage one — it must be possible to keep it out of the
            # ranking entirely rather than pollute the results.
            if search_type != "hybrid" and include_graph:
                boosted_doc_ids = self._entity_bonus_doc_ids(matched_entity_ids)
                if boosted_doc_ids:
                    for item in combined_results:
                        if item["document_id"] in boosted_doc_ids:
                            item["score"] = min(1.0, item["score"] + 0.1)

            # Apply filters
            if filters:
                # Per-folder scope: when filters['folder_id'] is set, drop
                # results that aren't descendants of that folder. Fully
                # recursive (#4236 comment fix, 2026-09-19: this used to say
                # "one hop at a time... the recursive variant could be added
                # later" — stale since _collect_folder_descendants_helper
                # already walks parent_id level by level with no depth
                # limit, confirmed correct for a folder holding subfolders
                # by direct reproduction). Resolved once before the
                # per-result loop.
                folder_descendants: set[str] | None = None
                if "folder_id" in filters and filters["folder_id"]:
                    folder_descendants = self._collect_folder_descendants(
                        str(filters["folder_id"])
                    )

                filtered_results = []
                for result in combined_results:
                    metadata = result["metadata"]
                    match = True

                    if folder_descendants is not None:
                        if result["document_id"] not in folder_descendants:
                            match = False

                    # Filter by doc_type
                    if (
                        "doc_type" in filters
                        and metadata.get("doc_type") != filters["doc_type"]
                    ):
                        match = False

                    # Filter by file_type
                    if (
                        "file_type" in filters
                        and metadata.get("file_type") != filters["file_type"]
                    ):
                        match = False

                    # Filter by date range
                    if "date_from" in filters or "date_to" in filters:
                        created_at = metadata.get("created_at")
                        if created_at:
                            try:
                                created_date = datetime.fromisoformat(created_at)
                                if "date_from" in filters:
                                    from_date = datetime.fromisoformat(
                                        filters["date_from"]
                                    )
                                    if created_date < from_date:
                                        match = False
                                if "date_to" in filters:
                                    to_date = datetime.fromisoformat(filters["date_to"])
                                    if created_date > to_date:
                                        match = False
                            except (ValueError, TypeError):
                                pass

                    # Filter by HISTORICAL date range (#3322): JDN ints, no
                    # datetime. Docs without a date_jdn are excluded when a
                    # JDN filter is active — a JDN filter asks about the
                    # written date, and "unknown" cannot satisfy a range.
                    if "date_jdn_from" in filters or "date_jdn_to" in filters:
                        from fichero_server.models import Document as _JdnDoc

                        jdn_doc = self.get(_JdnDoc, result["document_id"])
                        doc_jdn = jdn_doc.date_jdn if jdn_doc is not None else None
                        doc_jdn_end = (
                            jdn_doc.date_jdn_end
                            if jdn_doc is not None and jdn_doc.date_jdn_end is not None
                            else doc_jdn
                        )
                        if doc_jdn is None:
                            match = False
                        else:
                            if (
                                "date_jdn_from" in filters
                                and doc_jdn_end < int(filters["date_jdn_from"])
                            ):
                                match = False
                            if (
                                "date_jdn_to" in filters
                                and doc_jdn > int(filters["date_jdn_to"])
                            ):
                                match = False

                    if match:
                        filtered_results.append(result)
                combined_results = filtered_results

            # Sort results
            if sort_by == "relevance":
                combined_results.sort(
                    key=lambda x: x["score"], reverse=(sort_order == "desc")
                )
            elif sort_by == "date" and any(
                r["metadata"].get("created_at") for r in combined_results
            ):
                combined_results.sort(
                    key=lambda x: x["metadata"].get("created_at", ""),
                    reverse=(sort_order == "desc"),
                )
            elif sort_by == "document_date":
                # #3322: order by the HISTORICAL date. THE key is
                # histdate.document_date_sort_key — one implementation,
                # shared with the document listing routes; do not inline a
                # copy here or anywhere.
                from fichero_server.histdate import document_date_sort_key
                from fichero_server.models import Document as _DateDoc

                date_keys: dict[str, tuple[int, int, str]] = {}
                for item in combined_results:
                    doc = self.get(_DateDoc, item["document_id"])
                    date_keys[item["document_id"]] = (
                        document_date_sort_key(doc) if doc is not None else (0, 9, "")
                    )
                combined_results.sort(
                    key=lambda x: date_keys.get(x["document_id"], (0, 9, "")),
                    reverse=(sort_order == "desc"),
                )
            elif sort_by == "name":
                combined_results.sort(
                    key=lambda x: x["metadata"].get("name", ""),
                    reverse=(sort_order == "desc"),
                )
            elif sort_by == "size":
                # sort_by="size" was validated at the route but silently fell
                # through to insertion order (#4109). The result rows don't
                # carry a size, so look it up per document — the candidate
                # set is at most a few multiples of `limit`, so per-id gets
                # are fine here. Docs without a recorded file_size sort last.
                from fichero_server.models import Document as _SizeDoc

                doc_sizes: dict[str, int] = {}
                for item in combined_results:
                    doc = self.get(_SizeDoc, item["document_id"])
                    size = doc.file_size if doc is not None else None
                    doc_sizes[item["document_id"]] = (
                        size if isinstance(size, int) else -1
                    )
                combined_results.sort(
                    key=lambda x: doc_sizes.get(x["document_id"], -1),
                    reverse=(sort_order == "desc"),
                )

            # Apply pagination
            total_count = len(combined_results)
            paginated_results = combined_results[offset : offset + limit]

            # Convert to SearchResult objects with highlighting
            for result in paginated_results:
                content = result["content"]
                highlights = None
                # A semantic hit's content is the matched PASSAGE; anchor its
                # excerpt where the passage actually sits in the document.
                raw_offset = result["metadata"].get("char_start")
                content_offset = raw_offset if isinstance(raw_offset, int) else 0
                transcript_excerpts = _build_transcript_excerpts(
                    document_id=result["document_id"],
                    content=content,
                    query=query,
                    content_offset=max(0, content_offset),
                )

                if highlight_results and query:
                    # Simple highlighting - find query in content
                    # Escape special regex characters in query
                    escaped_query = re.escape(query)
                    # Find all occurrences (case insensitive)
                    matches = re.finditer(escaped_query, content, re.IGNORECASE)
                    highlights = []
                    for match in matches:
                        start = max(0, match.start() - 20)
                        end = min(len(content), match.end() + 20)
                        snippet = content[start:end]
                        # Highlight the matched text
                        highlighted = snippet.replace(
                            match.group(), f"**{match.group()}**"
                        )
                        highlights.append(highlighted)

                # WHICH LEGS matched this row rides the metadata (Daniel,
                # 2026-09-02, visibility): without it, a surprising #1 hit
                # cannot even be diagnosed, let alone explained in the UI.
                row_metadata = dict(result["metadata"] or {})
                if result.get("match_sources"):
                    row_metadata["match_sources"] = result["match_sources"]
                if result.get("lexical_strength"):
                    row_metadata["lexical_strength"] = result["lexical_strength"]
                results.append(
                    SearchResult(
                        document_id=result["document_id"],
                        score=result["score"],
                        content_preview=_search_result_preview(
                            result["content"],
                            transcript_excerpts,
                        ),
                        metadata=row_metadata,
                        highlights=highlights,
                        transcript_excerpts=transcript_excerpts,
                    )
                )

            self.enrich_search_results_with_kg(results, query)

            # Calculate execution time
            execution_time = time.time() - start_time
            search_stats["execution_time_ms"] = execution_time * 1000
            search_stats["total_results"] = total_count
            search_stats["returned_results"] = len(results)
            # A full-text total counts the pages among the candidates kept; when
            # the candidate cut was reached it is a floor, not the count.
            search_stats["total_is_lower_bound"] = (
                search_type == "fulltext" and fulltext_candidates_capped
            )
            search_stats["has_more"] = (
                offset + len(results)
            ) < total_count or search_stats["total_is_lower_bound"]
            # LEG VISIBILITY (Daniel, 2026-09-02: "the human ought to know in
            # search options what's going on"): which retrievers ran and what
            # each contributed, so the UX can SAY "semantic only, no literal
            # matches" instead of presenting a fused rank as confidence.
            best_semantic = max(
                (r.get("score", 0.0) for r in semantic_results), default=0.0
            )
            kg_leg_count = len(kg_results) if include_graph else 0
            search_stats["legs"] = {
                "semantic": len(semantic_results),
                "fulltext": len(fulltext_results),
                "kg": kg_leg_count,
            }
            search_stats["graph_leg_enabled"] = include_graph
            search_stats["best_semantic_similarity"] = round(best_semantic, 4)
            # Curation visibility (Daniel: "check uncurated or curated —
            # make it all visible"): how many query-matched entities fed the
            # graph leg, and how many of those a human has reviewed.
            if include_graph and matched_entity_ids:
                from fichero_server.models.knowledge import KnowledgeEntity

                reviewed = 0
                for entity_id in matched_entity_ids:
                    entity = self.get(KnowledgeEntity, entity_id)
                    if entity is not None and entity.curation_state != "unreviewed":
                        reviewed += 1
                search_stats["kg_entities"] = {
                    "matched": len(matched_entity_ids),
                    "reviewed": reviewed,
                }
            # No literal matches anywhere and only weak neighbours: the
            # honest headline is "closest pages", not "45 results".
            search_stats["weak_semantic_only"] = bool(
                not fulltext_results
                and kg_leg_count == 0
                and semantic_results
                and best_semantic < _SEMANTIC_DISCRIMINATION_FLOOR
            )

            return results, total_count, search_stats

        except EmbeddingSpaceMismatchError:
            raise
        except Exception as e:
            # Prefer raise over silent fallback (#4109): returning ([], 0,
            # {"error": ...}) made a FAILED search indistinguishable from an
            # empty one — HTTP 200 with zero results. Raise typed so the route
            # can answer 500 and the UI can say "search failed", not "no hits".
            logger.error("Search failed: %s", e)
            raise SearchExecutionError(f"search failed: {e}") from e

    # =========================================================================
    # Trace JSONL Export (for debug logs)
    # =========================================================================
    # reindex_all, embedding_stats, and embedding helpers are in DatabaseEmbeddingMixin
    # (fichero_server.db.embeddings)

    def export_traces_jsonl(self, run_id: str, path: str | Path | None = None) -> Path:
        """Export all traces for a run to JSONL file.

        Per DATA_MODEL_PLAN: Full trace logs go to JSONL files for debug.

        Args:
            run_id: Run ID to export traces for
            path: Output path, or auto-generates in traces/ dir

        Returns:
            Path to the JSONL file
        """
        from fichero_server.models import Trace

        traces = self.query(Trace, run_id=run_id)

        if path is None:
            traces_dir = self.path.parent / "traces"
            traces_dir.mkdir(exist_ok=True)
            path = traces_dir / f"{run_id}.jsonl"
        else:
            path = Path(path)
            path.parent.mkdir(parents=True, exist_ok=True)

        with open(path, "w") as f:
            for trace in traces:
                f.write(trace.model_dump_json() + "\n")

        logger.debug("Exported %s traces to %s", len(traces), path)
        return path

    def import_traces_jsonl(self, path: str | Path) -> int:
        """Import traces from JSONL file.

        Args:
            path: Path to JSONL file

        Returns:
            Number of traces imported
        """
        from fichero_server.models import Trace

        path = Path(path)
        if not path.exists():
            raise FileNotFoundError(f"Trace file not found: {path}")

        count = 0
        with open(path) as f:
            for line in f:
                if line.strip():
                    trace = Trace.model_validate_json(line)
                    self.save(trace)
                    count += 1

        logger.debug("Imported %s traces from %s", count, path)
        return count

    # =========================================================================
    # Parquet Export/Import
    # =========================================================================

    def export_parquet(self, model: Type[T], path: str | Path) -> None:
        """Export a table to Parquet file."""
        sql_table = self._sql_table_name(model)
        self._ensure_table(model)
        self.conn.execute(f"COPY {sql_table} TO '{path}' (FORMAT PARQUET)")

    def export_jsonl_as_parquet(
        self,
        jsonl_path: str | Path,
        output_path: str | Path,
        *,
        empty: bool = False,
    ) -> None:
        """Convert JSON Lines to Parquet through the managed DuckDB connection."""
        destination_path = str(output_path).replace("'", "''")
        relation = "read_json_auto(?)"
        if empty:
            relation = f"(SELECT * FROM {relation} WHERE FALSE)"
        self.execute(
            f"COPY (SELECT * FROM {relation}) TO '{destination_path}' (FORMAT PARQUET)",
            (str(jsonl_path),),
        )

    def import_parquet(self, model: Type[T], path: str | Path) -> int:
        """Import from Parquet file, returns count of imported rows."""
        sql_table = self._sql_table_name(model)
        self._ensure_table(model)
        library_root = self.path.parent
        candidate = Path(path)
        if not candidate.is_absolute():
            candidate = library_root / candidate
        confined_path = resolve_under_allowed_roots(candidate, [library_root])
        if confined_path is None:
            raise ValueError(f"Parquet path must stay inside the library package: {path}")

        parquet_columns = self.conn.from_parquet(str(confined_path)).columns
        for column in parquet_columns:
            _validated_identifier(column, kind="Parquet column name")

        # Count before
        before = self.count(model)

        # Import
        self.conn.execute(f"""
            INSERT INTO {sql_table}
            SELECT * FROM read_parquet(?)
        """, [str(confined_path)])

        # Return new rows
        after = self.count(model)
        return after - before

    # =========================================================================
    # Helpers
    # =========================================================================

    #: Per-model hydration plans (perf audit 2026-08-19): the typing
    #: introspection below ran per FIELD per ROW — ~48 `get_origin`/`get_args`
    #: walks per row, 152k calls per 2,000-row listing, two-thirds of the
    #: hydrate time. The annotations are static per model class, so the plan
    #: is computed once and shared across every Database instance.
    _FIELD_PLAN_CACHE: ClassVar[dict[type, dict[str, tuple]]] = {}

    @classmethod
    def _field_plan(cls, model: Type[BaseModel]) -> dict[str, tuple]:
        """(kind, unwrapped annotation, on-NULL default) per field.

        kind ∈ {"container", "tuple", "model", "plain"}; the on-NULL default is
        ("factory", f) | ("scalar", v) | None, applied only to non-Optional
        fields — the same rules the inline branches used to re-derive per row.
        """
        plan = cls._FIELD_PLAN_CACHE.get(model)
        if plan is not None:
            return plan
        plan = {}
        for name, field_info in model.model_fields.items():
            annotation = field_info.annotation
            raw_origin = get_origin(annotation)
            is_optional = raw_origin is Union or raw_origin is UnionType
            if is_optional:
                for arg in get_args(annotation):
                    if arg is not type(None):
                        annotation = arg
                        break
            inner_origin = get_origin(annotation)

            if (annotation is dict or inner_origin is dict
                    or annotation is list or inner_origin is list):
                kind = "container"
            elif annotation is tuple or inner_origin is tuple:
                kind = "tuple"
            elif isinstance(annotation, type) and issubclass(annotation, BaseModel):
                kind = "model"
            else:
                kind = "plain"

            none_default = None
            if not is_optional:
                if kind == "container":
                    default_factory = getattr(field_info, "default_factory", None)
                    if callable(default_factory):
                        none_default = ("factory", default_factory)
                if none_default is None and not isinstance(
                    field_info.default, PydanticUndefinedType
                ):
                    none_default = ("scalar", field_info.default)

            plan[name] = (kind, annotation, none_default)
        cls._FIELD_PLAN_CACHE[model] = plan
        return plan

    def _parse_json_fields(self, model: Type[BaseModel], data: dict) -> dict:
        """Parse JSON string fields back to Python dicts/lists/tuples."""
        result = {}
        for name, (kind, annotation, none_default) in self._field_plan(model).items():
            value = data.get(name)
            if value is None:
                # For non-Optional fields, substitute the field's default when
                # the DB returns NULL (common after a schema migration adds a
                # new column).
                if none_default is not None:
                    mode, payload = none_default
                    result[name] = payload() if mode == "factory" else payload
                else:
                    result[name] = value
                continue

            # If field expects dict/list and we got a string, parse it
            if kind == "container":
                if isinstance(value, str):
                    try:
                        result[name] = json.loads(value)
                    except (json.JSONDecodeError, TypeError):
                        result[name] = value
                else:
                    result[name] = value
            # If field expects tuple, parse JSON and convert to tuple
            elif kind == "tuple":
                if isinstance(value, str):
                    try:
                        parsed = json.loads(value)
                        result[name] = (
                            tuple(parsed) if isinstance(parsed, list) else value
                        )
                    except (json.JSONDecodeError, TypeError):
                        result[name] = value
                elif isinstance(value, list):
                    result[name] = tuple(value)
                else:
                    result[name] = value
            # If field expects a nested Pydantic model, parse JSON and
            # reconstruct the typed instance. Without this, fields like
            # `KnowledgeClaim.claim_geo: GeoPoint | None` (#1123) and the
            # latent `KnowledgeClaim.source_metadata: SourceMetadata | None`
            # come back as raw JSON strings and fail Pydantic validation
            # on load. Save side already JSON-encodes BaseModel via the
            # `_json_safe` recursion in `Database.save`; this is the
            # symmetric read-side handling.
            elif kind == "model":
                if isinstance(value, str):
                    try:
                        parsed = json.loads(value)
                        result[name] = (
                            annotation.model_validate(parsed)
                            if isinstance(parsed, dict)
                            else value
                        )
                    except (json.JSONDecodeError, TypeError):
                        result[name] = value
                else:
                    result[name] = value
            else:
                result[name] = value

        # #4347: DuckDB TIMESTAMP columns are naive. Writes now go in as aware
        # UTC (connections are pinned to TimeZone='UTC'), so a naive value read
        # back IS UTC — re-attach the offset here, at the one typed-read seam,
        # so models never mix aware defaults with naive stored values and the
        # serialized ISO string carries +00:00.
        for name, value in result.items():
            if isinstance(value, datetime) and value.tzinfo is None:
                result[name] = ensure_utc(value)

        return result

    def _hydrate_row(
        self,
        model: Type[T],
        columns: Sequence[str],
        row: Sequence[Any],
    ) -> T | None:
        """Convert a raw DuckDB row to a typed model, skipping null-PK ghosts.

        DuckDB can surface legacy/corrupt rows with every field NULL even when
        the table declares ``PRIMARY KEY (id)``. Those rows are not addressable
        by the typed API and should not make ordinary table scans fail.
        """
        raw = dict(zip(columns, row))
        if "id" in model.model_fields and raw.get("id") is None:
            logger.warning(
                "Skipping invalid %s row with NULL id in %s",
                model.__name__,
                self.path,
            )
            return None
        return model(**self._parse_json_fields(model, raw))

    def _table_name(self, obj_or_model) -> str:
        """Get table name from model class (lowercase + 's')."""
        name = (
            obj_or_model.__name__
            if isinstance(obj_or_model, type)
            else type(obj_or_model).__name__
        )
        if name == "CanvasLayout":
            return "canvas_layout"
        # source-model slice 3 (#4921): the bare rule gives "segmentpasss",
        # which reads badly -- same override CanvasLayout already gets.
        if name == "SegmentPass":
            return "segment_passes"
        return name.lower() + "s"

    def document_ids_mentioning_package_folder(self) -> list[str]:
        """Ids of documents whose path is absolute through a `.fichero/` folder, or whose metadata mentions one (#7093)."""
        from fichero_server.models import Document

        table = self._sql_table_name(Document)
        self._ensure_table(Document)
        rows, _ = self._execute_fetch_with_columns(
            f"SELECT id FROM {table} WHERE path LIKE '/%.fichero/%' OR CAST(metadata AS VARCHAR) LIKE '%.fichero/%'")
        return [r[0] for r in rows]

    def rendition_ids_mentioning_package_folder(self) -> list[str]:
        """Ids of renditions whose path is absolute through a `.fichero/` folder (#7093)."""
        from fichero_server.models import Rendition

        table = self._sql_table_name(Rendition)
        self._ensure_table(Rendition)
        rows, _ = self._execute_fetch_with_columns(f"SELECT id FROM {table} WHERE path LIKE '/%.fichero/%'")
        return [r[0] for r in rows]

    def _sql_table_name(self, obj_or_model) -> str:
        """Quote a table name for DuckDB SQL."""
        return f'"{self._table_name(obj_or_model)}"'

    def _ensure_table(self, model: Type[BaseModel], preexisting: set[str] | None = None) -> None:
        """Create table if it doesn't exist. `preexisting` (lower-case table names, read once by the caller) lets a
        table this call creates skip reconciling the columns it was just created with."""
        table = self._table_name(model)
        sql_table = self._sql_table_name(model)

        with self._lock:
            # The schema is immutable for the lifetime of a healthy connection.
            # _materialize_schema() discards each entry before reconciliation,
            # and _reconnect_after_invalidated() clears the whole set, so both
            # existing invalidation paths still force a fresh check.
            if table in self._tables_created:
                return

            def _execute_locked(sql: str, params: Any | None = None):
                for attempt in range(_DUCKDB_WRITE_CONFLICT_RETRIES + 1):
                    try:
                        return self.conn.execute(sql, params)
                    except duckdb.Error as exc:
                        if (down := volume_dropped.classify(self.path, exc)) is not None:
                            raise down from exc
                        if self._is_invalidated_error(exc):
                            logger.warning(
                                "DuckDB connection for %s was invalidated during schema reconciliation; see the next line for what was done",
                                self.path,
                            )
                            self._reconnect_after_invalidated()
                            continue
                        if not self._is_write_conflict_error(exc):
                            raise
                        if attempt >= _DUCKDB_WRITE_CONFLICT_RETRIES:
                            raise RuntimeError(
                                "DuckDB write conflict did not resolve after "
                                f"{_DUCKDB_WRITE_CONFLICT_RETRIES} retries for {self.path}. "
                                "The library is receiving concurrent writes; retry the operation."
                            ) from exc
                        delay = _DUCKDB_WRITE_CONFLICT_BACKOFF_SECONDS * (attempt + 1)
                        logger.warning(
                            "DuckDB write conflict for %s during schema reconciliation; retrying in %.3fs (%s/%s)",
                            self.path,
                            delay,
                            attempt + 1,
                            _DUCKDB_WRITE_CONFLICT_RETRIES,
                        )
                        time.sleep(delay)
                raise RuntimeError("DuckDB schema reconciliation retry loop exited unexpectedly")

            first_reconcile_this_connection = table not in self._tables_created

            # Build column definitions from Pydantic model
            transient = transient_field_names(model)
            columns = []
            for name, field_info in model.model_fields.items():
                if name in transient:
                    continue
                col_type = self._python_to_duckdb_type(field_info.annotation)
                columns.append(f"{name} {col_type}")

            if first_reconcile_this_connection:
                _execute_locked(f"""
                    CREATE TABLE IF NOT EXISTS {sql_table} (
                        {", ".join(columns)},
                        PRIMARY KEY (id)
                    )
                """)

            # Reconcile columns for tables that already existed from an earlier
            # schema. The 0.0.x no-migration rule says "add the field to the model
            # and fresh DBs pick it up" — but a pre-existing library (created before
            # the field was added) keeps its old table and CREATE TABLE IF NOT
            # EXISTS is a no-op for it. Without this, `save()` of a model with a new
            # field hits "Table X does not have a column named Y" (e.g.
            # provenance_chain on a Document table from before that field landed).
            # ADD COLUMN is non-destructive and idempotent, so this is the generic
            # mechanism that makes the no-migration rule hold for existing DBs too.
            if first_reconcile_this_connection and preexisting is not None and table.lower() not in preexisting:
                self._tables_created.add(table)  # just created from the model: nothing to add, nothing to widen
                self._after_table_ready(table, first_reconcile_this_connection)
                return
            table_info = None
            try:
                table_info = _execute_locked(f"PRAGMA table_info({sql_table})").fetchall()
                existing = {row[1] for row in table_info}
            except Exception:
                existing = {
                    row[0]
                    for row in _execute_locked(
                        f"SELECT column_name FROM information_schema.columns "
                        f"WHERE table_name = '{table}'"
                    ).fetchall()
                }
            added = False
            for name, field_info in model.model_fields.items():
                if name in transient or name in existing:
                    continue
                col_type = self._python_to_duckdb_type(field_info.annotation)
                alter_table(_execute_locked, sql_table, f"ADD COLUMN {name} {col_type}", checkpoint=self._checkpoint_after_migrations)
                self._columns_added.add((table, name))
                added = True

            # WIDEN INT32 COLUMNS TO INT64 (#5059). Changing the type map above
            # only helps libraries created afterwards; every existing library
            # keeps its INTEGER columns and keeps the ceiling — including the
            # real research libraries, which are the ones that matter.
            #
            # INT32 to INT64 is LOSSLESS, so there is no backfill and no decision
            # about data: every value that fitted still fits, and the rows are
            # untouched. That is why this can sit beside the ADD COLUMN reconcile
            # rather than being a migration somebody has to run — it is the same
            # mechanism ("a pre-existing library keeps its old table and CREATE
            # TABLE IF NOT EXISTS is a no-op for it") extended to a column whose
            # type changed rather than a column that is missing.
            #
            # Idempotent: a column already BIGINT is skipped, so a second open
            # does nothing.
            self._widen_int_columns(model, sql_table, table, _execute_locked, table_info if not added else None)

            self._tables_created.add(table)
            self._after_table_ready(table, first_reconcile_this_connection)

    def _after_table_ready(self, table: str, first_reconcile_this_connection: bool) -> None:
        """The indices that wait for a table (and its partners) to exist on this connection."""
        # Apply knowledge-table indices once both knowledgeclaims AND
        # knowledgeentitys exist. Cheap (each CREATE INDEX IF NOT EXISTS
        # is a no-op when already present); critical for query latency
        # at 50K+ claims. (#991 — scaling-review bottleneck 2)
        if first_reconcile_this_connection and table in {"knowledgeclaims", "knowledgeentitys"}:
            from fichero_server.db.migrations.schema import migrate_knowledge_indices
            migrate_knowledge_indices(self.conn)

        # Source-model slice 3 (#4921): wait for BOTH tables (unlike the
        # knowledge indices above, some of this migration's statements
        # target segment_passes specifically) -- since `_all_schema_models`
        # now creates both at open, "both already created" is true by the
        # second of the two, one connection-reconcile pass apart, so this
        # never logs the noisy "table does not exist yet" warning that
        # firing on the FIRST of the two would guarantee on every fresh
        # library.
        if (
            first_reconcile_this_connection
            and table in {"activityeventrecords", "workflowrunrecords", "workflowrunloglines"}
            and {"activityeventrecords", "workflowrunrecords", "workflowrunloglines"} <= self._tables_created
        ):
            from fichero_server.db.migrations.schema import migrate_activity_record_indices
            migrate_activity_record_indices(self.conn)

        if (
            first_reconcile_this_connection
            and table in {"segments", "segment_passes"}
            and {"segments", "segment_passes"} <= self._tables_created
        ):
            from fichero_server.db.migrations.schema import migrate_segment_indices
            migrate_segment_indices(self.conn)

    #: DuckDB's narrower integer types, all of which a Python `int` field may
    #: now legitimately overflow. Widening any of them to BIGINT is lossless.
    _NARROW_INT_TYPES = frozenset({"INTEGER", "INT", "INT4", "SIGNED", "SMALLINT",
                                   "INT2", "SHORT", "TINYINT", "INT1"})

    #: The INT32 columns an index keeps from widening on a pre-#5059 library, JUDGED bounded (a
    #: year, a stacking order, revision and forwarding counters). Not attempted at all (#5191):
    #: the ALTER always fails on them, so every library open logged six warnings and paid six
    #: failed DDL statements for a decision already made. Pinned against a measured library by
    #: `TestTheExemptionListIsCompleteAndJudged`, so a seventh column cannot hide here.
    JUDGED_NARROW_INT_COLUMNS = frozenset({
        "references.year", "canvas_layout.z_index", "segments.version", "segmentversions.version",
        "readingorderentrys.version", "segmentforwardings.sequence", "workflowrunloglines.seq",
    })

    def _widen_int_columns(self, model, sql_table: str, table: str, execute, table_info=None) -> None:
        """Widen this table's INT32 columns to BIGINT where the model says `int`.

        Only columns the MODEL declares as `int` are touched, and only when the
        database currently has them narrower. A column the model declares as
        something else is left alone whatever its type, because this is about one
        specific mismatch and not about reconciling every type in general —
        changing a VARCHAR to a DOUBLE, say, is a data decision and this is not.

        Best-effort, and the granularity is the TABLE, not the column — measured
        against DuckDB 2026-09-27, correcting what this said before. Altering an
        indexed column raises `CatalogException: an index depends on it!`, and
        altering any OTHER column of that same table then raises
        `DependencyException: Cannot alter entry "<table>" because there are
        entries that depend on it` — an error about the table. So one index freezes
        the integer width of every column beside it, and the question to ask of an
        index-blocked table is whether ANY of its int columns can overflow, not
        just the indexed one.

        A library that cannot be widened is a library that still works exactly as
        it did, and refusing to open it over a column that has held every value it
        ever needed would be worse than the ceiling. The warning names the column
        so it is findable.

        The six columns this leaves at INT32 on a pre-#5059 library are enumerated
        and shape-checked by TestTheExemptionListIsCompleteAndJudged in
        tests/unit/db/test_int_columns_are_bigint.py, so a seventh fails a test
        rather than appearing in a log nobody reads. This docstring named two of
        them and four had never been judged.
        """
        try:
            rows = table_info if table_info is not None else execute(f"PRAGMA table_info({sql_table})").fetchall()
        except Exception as exc:
            logger.debug("cannot read %s's column types to widen them: %s", table, exc)
            return
        # PRAGMA table_info: (cid, name, type, notnull, dflt_value, pk)
        current = {row[1]: str(row[2] or "").upper() for row in rows}
        blocked: list[tuple[str, str | None, Exception]] = []
        for name, field_info in model.model_fields.items():
            if self._python_to_duckdb_type(field_info.annotation) != "BIGINT":
                continue
            if current.get(name) not in self._NARROW_INT_TYPES:
                continue
            if f"{sql_table.strip(chr(34))}.{name}" in self.JUDGED_NARROW_INT_COLUMNS:
                continue  # judged bounded; see JUDGED_NARROW_INT_COLUMNS (#5191)
            try:
                alter_table(execute, sql_table, f"ALTER COLUMN {name} TYPE BIGINT", checkpoint=self._checkpoint_after_migrations)
                logger.info("widened %s.%s from %s to BIGINT (#5059)", table, name, current[name])
            except (duckdb.CatalogException, duckdb.DependencyException) as exc:
                blocked.append((name, current.get(name), exc))
        # An INDEX anywhere on the table blocks every column's type change (#5250: the one index on
        # `documents.parent_id` froze five integer columns in every older library, retried and warned
        # at every open). Drop the table's indexes, widen, recreate each from its own SQL -- one
        # transaction, so a failure leaves the table exactly as it was. Only then warn.
        if blocked and self._widen_behind_indexes(sql_table, [name for name, _, _ in blocked], execute):
            for name, old, _ in blocked:
                logger.info("widened %s.%s from %s to BIGINT behind its table's indexes (#5250)", table, name, old)
            return
        for name, old, exc in blocked:
            # NARROW on purpose (#4395): only the two refusals we understand
            # are swallowed. A broad `except Exception` here would also hide
            # a full disk or a corrupt file behind a warning, and the whole
            # point of this migration is that a widening either happens or
            # is reported — the same silent-failure shape #5070 was.
            #
            # Reached only when the widening behind the table's indexes (#5250) also failed -- an
            # index with no recorded SQL, or an ALTER DuckDB still refuses -- so the column keeps
            # its width and every value it held, and this says so by name.
            #
            # Known and deliberate (#5059), SIX of them, not the two this
            # listed until 2026-09-27: `references.year`,
            # `canvas_layout.z_index`, `segments.version`,
            # `segmentversions.version`, `readingorderentrys.version` and
            # `segmentforwardings.sequence`. A publication year, a layout
            # stacking order, three revision counters and a forwarding
            # ordinal are all inherently bounded — cases where, as the
            # reviewer put it, the DECLARATION should be narrower rather than
            # the column wider. The four that were missing here had never
            # been judged at all; they are now, and the list is pinned by a
            # test so the next one cannot arrive unseen.
            # Their CREATE TABLE is BIGINT now, so new libraries are clean.
            #
            # THOSE TWO ARE NOT A PRECEDENT, and the reason is luck. The
            # obstacle (an index) and the exemption (a column that cannot
            # overflow) coincided BY CHANCE. Had the index sat on a genuine
            # byte count, skipping the widening would have left the original
            # bug in place on a real library — so a future index-blocked
            # column must be judged on whether ITS values can exceed
            # 2,147,483,647, not on these two having been let through.
            # If one can, the answer is to drop the index, alter, and
            # recreate it, verifying the recreate.
            logger.warning(
                "could not widen %s.%s from %s to BIGINT; it still holds every "
                "value it held before, but large ones will be refused: %s",
                table, name, old, exc,
            )

    def _widen_behind_indexes(self, sql_table: str, columns: list[str], execute) -> bool:
        """Widen `columns` on a table whose indexes block the ALTER (#5250). True when all widened.

        Every index on the table is dropped, the columns altered, and each index RECREATED from the
        SQL DuckDB recorded for it -- in a `finally`, so the indexes come back whatever happens. Not one
        transaction: DuckDB checks the dependency against the committed catalogue, so an index dropped
        inside the same transaction still blocks the ALTER (measured 2026-09-28). An index is a speed-up,
        never data, so the window without it loses nothing; a recreate that fails is logged as an ERROR.
        An index with no recorded SQL cannot be recreated, so such a table is left alone.
        """
        bare = sql_table.strip('"')
        try:
            indexes = execute(
                f"SELECT index_name, sql FROM duckdb_indexes() WHERE table_name = '{bare}'"
            ).fetchall()
        except Exception as exc:  # noqa: BLE001 -- no catalogue read, no surgery; the caller warns
            logger.debug("cannot list %s's indexes: %s", bare, exc)
            return False
        if not indexes or any(not sql for _, sql in indexes):
            return False
        widened = True
        try:
            for index_name, _ in indexes:
                execute(f'DROP INDEX "{index_name}"')
            for column in columns:
                try:
                    alter_table(execute, sql_table, f"ALTER COLUMN {column} TYPE BIGINT", checkpoint=self._checkpoint_after_migrations)
                except duckdb.Error as exc:
                    logger.debug("widening %s.%s behind its indexes failed: %s", bare, column, exc)
                    widened = False
        finally:
            for index_name, sql in indexes:
                try:
                    execute(sql)
                except duckdb.Error as exc:
                    logger.error("index %s on %s could not be recreated after widening: %s", index_name, bare, exc)
        return widened

    def _python_to_duckdb_type(self, python_type) -> str:
        """Map Python types to DuckDB types."""
        type_map = {
            str: "VARCHAR",
            # BIGINT, not INTEGER (#5059). Python's `int` is arbitrary-precision,
            # so a field declared `int` reads as "any whole number" — while
            # INTEGER is INT32 and stops at 2,147,483,647. A disk with 20 GB free
            # is 20,688,982,016 and the save failed outright with "value is out of
            # range for the destination type INT32". Found by handing a real value
            # to the real database, not by reading this line.
            #
            # Ruled 2026-09-26 (maintainer): fix the type system rather than the
            # one field that tripped over it. An `int` that means bytes,
            # microseconds or a row count of a large table is ordinary, and the
            # declaration should not have to know about a storage limit the model
            # never mentions. INT64 costs four bytes a row more and removes a
            # whole class of silent-ceiling bug.
            int: "BIGINT",
            float: "DOUBLE",
            bool: "BOOLEAN",
            datetime: "TIMESTAMP",
            dict: "JSON",
            list: "JSON",
            tuple: "JSON",
        }

        # Handle Optional, Union types (including | syntax)
        origin = get_origin(python_type)
        if origin is Union or origin is UnionType:
            args = get_args(python_type)
            # Get first non-None type
            for arg in args:
                if arg is not type(None):
                    python_type = arg
                    break

        # Handle Enum
        if hasattr(python_type, "__mro__") and any(
            c.__name__ == "Enum" for c in getattr(python_type, "__mro__", [])
        ):
            return "VARCHAR"

        # Handle parameterized types like tuple[int, int, int, int]
        origin = get_origin(python_type)
        if origin is not None:
            return type_map.get(origin, "VARCHAR")

        return type_map.get(python_type, "VARCHAR")

    def close(self) -> None:
        """Release database and vector-store handles, and the embedding worker's own connection to this file (#6238: it
        stayed open after the library closed). The worker is closed under its gate and lock, so a statement an embed has
        in flight finishes first; the embed's next statement fails with DuckDB's closed-connection error."""
        worker = self.__dict__.pop("_embed_worker_db", None)
        if worker is not None:
            with worker._transaction_gate, worker._lock:
                worker.close()
        # The library's own connection likewise (#6247): a Set Up cancelled mid-import closed it under a running
        # statement, a native crash in the app's engine.
        with gate_then_lock(self, CLOSE_GATE_WAIT_SECONDS, "close"):
            self._closed_for_good = True
            self._lance_db = None
            self.conn.close()

    def _migrate_workflow_table(self) -> None:
        """Delegate to db_migrations.migrate_workflow_table."""
        from fichero_server.db.migrations.schema import migrate_workflow_table
        migrate_workflow_table(self.conn, self.migration_failures)

    def _migrate_saved_search_table(self) -> None:
        """Delegate to db_migrations.migrate_saved_search_table."""
        from fichero_server.db.migrations.schema import migrate_saved_search_table
        migrate_saved_search_table(self.conn, self.migration_failures)

    def _migrate_provider_refs_table(self) -> None:
        """Delegate to db_migrations.migrate_provider_refs_table."""
        from fichero_server.db.migrations.schema import migrate_provider_refs_table
        migrate_provider_refs_table(self.conn, self.migration_failures)

    def _migrate_activity_tables(self) -> None:
        """Delegate to db_migrations.migrate_activity_tables."""
        from fichero_server.db.migrations.schema import migrate_activity_tables
        migrate_activity_tables(self.conn, self.migration_failures)

    def _migrate_checkpoint_tables(self) -> None:
        """Delegate to db_migrations.migrate_checkpoint_tables."""
        from fichero_server.db.migrations.schema import migrate_checkpoint_tables
        migrate_checkpoint_tables(self.conn, self.migration_failures)

    def read_library_uuid(self) -> str | None:
        """The library's stable sync UUID, or ``None`` if not yet minted.

        Typed persistence-layer entry point (#1876) for
        ``db_migrations.read_library_uuid`` — a route reaching ``db.conn``
        directly (as ``api/routes/library/sync.py`` used to) bypasses this
        choke point. Delegates verbatim: degrades to ``None`` on a
        not-yet-migrated library rather than raising, same as the
        migrations-layer function it wraps.
        """
        from fichero_server.db.migrations.schema import read_library_uuid
        return read_library_uuid(self.conn)


# Backward-compatibility alias used by older tests/tooling that patch `fichero_server.db.db`.
db = db_manager
