"""
Source Tools

Tools that provide files as input to workflows.
- collection: Files from a library collection
- folder: Files from a specific folder
- search: Files matching a search query

All source tools output FILES (list of file paths) that can be consumed
by downstream processing tools like transcribe, describe, etc.
"""

from __future__ import annotations

import logging
import os
from typing import Any
from urllib.parse import urlparse

from fichero_server.workflows.types import State, PortDef, DataType
from fichero_server.workflows.registry import register_tool
from fichero_server.db import db_manager, document_paths
from fichero_server.db.embeddings import EmbeddingSpaceMismatchError
from fichero_server.models import Document, DocType, FileType
from fichero_server.llm import LLMConfig
from fichero_server.retrieval.graph_rag import GraphAwareRetriever

logger = logging.getLogger(__name__)


def _fetches_first(tool):
    """A source's pages whose originals are in iCloud are brought down before any step reads them (#5669), bounded
    and off the event loop, the count said on the run's row in Activity. The last line of defence: Ready offers to
    copy such pages into the project first. A page still not here after its bound is read by no step; its reader
    says why in words (`dataless.NOT_FETCHED`)."""
    import functools

    @functools.wraps(tool)
    async def wrapped(inputs: dict[str, Any], state: State, llm_config: LLMConfig) -> dict[str, Any]:
        import asyncio

        from fichero_server.importers import dataless

        result = await tool(inputs, state, llm_config)
        files = [f for f in (result.get("files") or []) if isinstance(f, str)] if isinstance(result, dict) else []
        if not files:
            return result
        say = _say_on_the_run(state)
        failed = await asyncio.to_thread(dataless.fetch_first, files, say=say)
        for path, why in failed.items():
            logger.warning("Not read, its original is not on this Mac: %s (%s)", path, why)
        return result

    return wrapped


def _say_on_the_run(state: State):
    """Words on the run's own row in Activity (its id is the run's thread id), quietly nothing without one."""
    run_id, library = state.get("task_id"), state.get("library_path")

    def say(words: str) -> None:
        if not run_id or not library:
            return
        try:
            from fichero_server.execution import jobs

            jobs.say(db_manager.get_database(library), run_id, words)
        except Exception as exc:  # noqa: BLE001 -- a progress line never fails a run
            logger.debug("Could not say %r on run %s: %s", words, run_id, exc)

    return say


def _resolve_abs_path(file_doc: "Document", library_root: "str | None") -> str:
    """Resolve a document's stored path to an absolute on-disk path for downstream
    file tools (vision/transcribe/audio).

    Stored paths are library-relative (``files/fi/<hash>_<name>.pdf``) for COPY
    ingests so the bundle can be moved/renamed (#1663). Downstream tools open the
    path directly, which fails when the engine CWD isn't the library root (#2183).
    ``resolve_source`` resolves bookmark (survives moves) → absolute → library-
    relative, confined to allowed roots via path_security. Falls back to the raw
    stored path when it can't resolve, so behaviour is never worse than before:
    a legitimate LINK-ingest file outside the library returns its raw absolute
    path (confinement rejects it, so resolve_source returns None → fallback).
    """
    from fichero_server.db.storage import resolve_source

    resolved = resolve_source(file_doc, library_root=library_root)
    if not resolved and not file_doc.path and library_root and (file_doc.metadata or {}).get("iiif_service"):
        # A page imported by reference (#5671): fetched now, at the size a step reads it, into the bounded cache.
        from pathlib import Path

        from fichero_server.importers.iiif_source import step_image

        fetched = step_image(file_doc, Path(library_root))
        return str(fetched) if fetched else ""
    return str(resolved) if resolved else (file_doc.path or "")


def _resolve_page_to_parent(doc: "Document", db) -> "Document | None":
    """Resolve a page document to its parent file, preserving page context.

    Page documents have path=None; their parent (typically a PDF) holds the
    file. The files tool emits the selected page document and only borrows the
    parent path; downstream vision tools use the page sequence to process that
    page.

    This helper keeps the path lookup observable:
    - `requested_page` on the returned document's metadata so downstream tools
      that opt into the hint can branch on it without a schema change
    - returned doc is a deep copy so the cached parent Document in the DB
      layer isn't mutated
    """
    if not doc.parent_id:
        return None
    parent = db.get(Document, doc.parent_id)
    if not parent or not parent.path:
        logger.warning(
            "files_tool: doc %s has no path; parent %s also has no path",
            doc.id, doc.parent_id,
        )
        return None
    requested = parent
    if doc.sequence is not None:
        requested = parent.model_copy(deep=True)
        requested.metadata = dict(parent.metadata or {})
        requested.metadata["requested_page"] = doc.sequence
    logger.info(
        "files_tool: page %s (seq=%s) resolved through parent %s path; "
        "downstream receives the selected page document.",
        doc.id, doc.sequence, parent.id,
    )
    return requested


# =============================================================================
# Selection resolution — ONE resolver for every source tool (#4523 #4396)
# =============================================================================
#
# The interface always sends an explicit selection; before this resolver the
# engine let each source tool decide independently whether to honor it
# (`files` yes, `collection` yes-via-bolt-on, `selection` yes, `folder` NO).
# Two representations of scope — the typed request selection and the authored
# source-node config — with nothing forcing agreement, which is how running a
# workflow on ONE selected file could run it on every file in the folder.
#
# Now the selection is resolved once, here, and every source tool reads the
# resolved set when a selection is present. The resolver also enforces both
# scope invariants:
#   * lower bound (#4467): a selection that resolves to nothing raises —
#     completing green on zero work is indistinguishable from success.
#   * upper bound (#4523): every resolved document must be a selected id or a
#     descendant of one (folder contents, PDF page children). Anything else
#     raises — the engine refuses to widen a run beyond what the user pointed
#     at, it never silently substitutes a bigger scope.


def _assert_selection_upper_bound(
    resolved: list[tuple[str, "Document"]], selected_doc_ids: list[str]
) -> None:
    """Raise unless every resolved work unit descends from a selected id.

    ``resolved`` pairs each emitted document with the selected id it was
    reached FROM (its origin): the selected id itself, or the selected
    folder/file whose expansion produced it. By construction
    `_resolve_selection_pairs` only walks DOWN from selected ids, so this
    should never fire — it exists so that a future edit that widens
    resolution (the #4396 defect class: one selected file becoming a whole
    folder) fails the run loudly instead of silently processing documents
    the user never pointed at.
    """
    selected = {str(i) for i in selected_doc_ids}
    for origin, doc in resolved:
        if origin not in selected:
            raise ValueError(
                f"workflow scope invariant violated: resolved document "
                f"{doc.id} was reached from {origin!r}, which is not in the "
                f"requested selection of {len(selected)} id(s). Refusing to "
                "widen the run beyond the user's selection (#4523/#4396)."
            )


def _resolve_selection_pairs(
    db,
    selected_doc_ids: list[str],
    library_path: str,
    *,
    source_label: str = "files source",
    expand_folders: bool = True,
) -> list[tuple[str, "Document"]]:
    """Resolve the request's selection into (abs_path, Document) work units.

    One (path, document) entry per ATOMIC UNIT of work:
    - Folder → recursively expand to file descendants (the default), UNLESS
      ``expand_folders`` is False, in which case the folder is itself the single
      work unit — the "This folder" scope (Daniel, 2026-09-06: "am I
      translating the folder, or all the children?"). Without this, "This
      folder" and "Everything inside" resolve to the identical leaf set, because
      the engine has always expanded a selected folder to every file inside it.
    - Parent PDF (or any file with page children) → one entry per page child,
      sharing the parent's on-disk path (downstream tools use document.id and
      .page_content, not just the path)
    - Leaf file (no page children) → one entry
    - Page selected directly → one entry, parent resolved for the path

    ``expand_folders`` scopes ONLY the first level: a folder selected directly
    stays whole when it is False, but a folder reached by expanding ANOTHER
    selected folder still recurses — a False flag never leaves descendant
    folders half-walked. (No current caller sends both a folder to keep whole
    and a parent folder to expand into it; the rule is stated so a future one is
    unsurprising.)

    Raises ``ValueError`` when the selection resolves to nothing (#4467) or
    when resolution would escape the selection's closure (#4523).
    """

    def _abs(file_doc: "Document") -> str:
        return _resolve_abs_path(file_doc, library_path)

    docs = [db.get(Document, doc_id) for doc_id in selected_doc_ids]
    docs = [d for d in docs if d is not None]
    if len(docs) < len(selected_doc_ids):
        missing = set(selected_doc_ids) - {d.id for d in docs}
        logger.warning(
            "%s: %d/%d selected_doc_ids not found (stale/invalid): %s",
            source_label,
            len(missing),
            len(selected_doc_ids),
            list(missing)[:5],
        )

    # `pairs` preserves order and supports duplicate paths (which parent PDFs
    # WILL have, one per page child). A path-keyed dict collapses page
    # children (#2242). `origins` records, per pair, WHICH selected id the
    # entry was reached from — the raw material for the upper-bound check.
    pairs: list[tuple[str, Document]] = []
    origins: list[str] = []
    seen_ids: set[str] = set()

    # Bound the eager load (#2544): selecting a 100k-image folder would
    # otherwise expand to 100k (path, Document) pairs. 0 = unbounded.
    _pairs_cap = _source_max_files()
    _cap_logged = False

    excluded_skipped = 0

    def _add(path: str, document: Document, origin: str) -> None:
        nonlocal _cap_logged, excluded_skipped
        if document.id in seen_ids:
            return
        # Curation is a promise (user, live 2026-08-20: excluded-everywhere
        # pages were processed by a folder run): a document excluded from
        # processing NEVER becomes a work unit, whether selected directly or
        # reached by folder/page expansion. Skipped loudly below, not
        # silently.
        if getattr(document, "exclude_from_processing", False):
            excluded_skipped += 1
            return
        if _pairs_cap > 0 and len(pairs) >= _pairs_cap:
            if not _cap_logged:
                logger.warning(
                    "%s: selection expands to MORE than the %d-file source "
                    "cap — taking the first %d files only; the remainder are "
                    "NOT processed this run. Raise FICHERO_SOURCE_MAX_FILES="
                    "<n> (or 0 for all files) to process everything.",
                    source_label,
                    _pairs_cap,
                    _pairs_cap,
                )
                _cap_logged = True
            return
        seen_ids.add(document.id)
        pairs.append((path, document))
        origins.append(origin)

    def _expand_to_pages(file_doc: Document, origin: str) -> bool:
        """If file_doc has page children, emit one entry per page and return
        True. Otherwise return False.

        Gated on file_type == .pdf because only PDFs currently get per-page
        children at ingest time (#891).
        """
        if not file_doc.path:
            return False
        if file_doc.file_type != FileType.pdf:
            return False
        page_children = db.query(
            Document, parent_id=file_doc.id, doc_type=DocType.page
        )
        if not page_children:
            # No page children — a PDF imported before per-page splitting
            # landed, or where the split silently failed at ingest (#2430).
            # Split on the spot so the workflow fans out per-page instead of
            # transcribing the whole PDF onto the parent. (no-silent-fallback)
            from pathlib import Path

            from fichero_server.importers.ingest import _create_pdf_page_children

            abs_path = _abs(file_doc)
            try:
                # #4395: embed the pages this backfill creates — a page
                # created here must not be silently less searchable for
                # having arrived by a different route.
                created = _create_pdf_page_children(
                    file_doc, Path(abs_path), db, auto_embed=True
                )
            except Exception as exc:
                logger.error(
                    "%s: on-the-spot PDF split failed for %s: %s",
                    source_label,
                    file_doc.id,
                    exc,
                )
                created = []
            if not created:
                return False
            logger.info(
                "%s: split %s into %d page children on the spot "
                "(was unsplit at ingest, #2430)",
                source_label,
                file_doc.id,
                len(created),
            )
            page_children = created
        ordered = sorted(page_children, key=lambda p: p.sequence or 0)
        abs_path = _abs(file_doc)  # resolve the parent file once, not per page
        for page in ordered:
            _add(abs_path, page, origin)
        return True

    def _expand_split_pages(page: Document, origin: str) -> None:
        """Collect the pages filed UNDER a page: the halves a spread was split
        into (#5518: the 1932 Marshall volume's 148 halves sit under their
        spread's page document and were never reached). Only PAGE documents:
        a diary entry or a region under a page is not a page and is not a work
        unit. A page with no file of its own borrows the spread's path, as a
        directly selected page borrows its parent's."""
        for child in db.query(Document, parent_id=page.id) or []:
            if child.doc_type == DocType.page:
                _add(_abs(child) if child.path else _abs(page), child, origin)
                _expand_split_pages(child, origin)

    remote_unfetched: list[Document] = []
    remote_total = 0

    def _add_remote_page(child: Document, origin: str) -> None:
        """A page imported by reference has no file: fetch its image once, at the size a step reads it (cached, #5671),
        and count it when the source does not give it, so the run says how many (#7040)."""
        nonlocal remote_total
        if child.id in seen_ids or getattr(child, "exclude_from_processing", False):
            return
        remote_total += 1
        fetched = _abs(child)
        if fetched:
            _add(fetched, child, origin)
        else:
            remote_unfetched.append(child)

    def _expand_folder(folder: Document, origin: str) -> None:
        """Recursively collect every page document under a folder (#5518).

        Folders AND groups are walked (a "Stack of 10" is a group; its pages
        were skipped); a PDF fans out to its pages; a page with pages under it
        (a split spread) yields itself and its halves.
        """
        children = db.query(Document, parent_id=folder.id)
        if folder.doc_type == DocType.group:
            # A group is read first page to last, in the order it was given (#5570, #5604).
            children = sorted(children, key=lambda child: child.sort_order or 0)
        for child in children:
            if child.doc_type in (DocType.folder, DocType.group):
                _expand_folder(child, origin)
            elif not child.path and (child.metadata or {}).get("iiif_service"):
                _add_remote_page(child, origin)
            elif child.path and not _expand_to_pages(child, origin):
                _add(_abs(child), child, origin)
                _expand_split_pages(child, origin)

    for doc in docs:
        if doc.doc_type in (DocType.folder, DocType.group):
            if not expand_folders:
                # "This folder" (Daniel, 2026-09-06): the folder IS the unit of
                # work, not its files. Emit it as its own pair — folder-aware
                # tools (catalogue writes onto the container, organize) key off
                # the document, and file tools that need a real path skip a
                # folder honestly rather than fanning out across its contents.
                _add(_abs(doc), doc, doc.id)
                logger.info(
                    "%s: folder %s kept whole (expand_folders=False) — run acts "
                    "on the folder itself, not its %d immediate children",
                    source_label,
                    doc.id,
                    len(db.query(Document, parent_id=doc.id) or []),
                )
                continue
            _expand_folder(doc, doc.id)
            logger.info(
                "%s: expanded folder %s → %d entries so far",
                source_label,
                doc.id,
                len(pairs),
            )
        elif doc.path:
            if not _expand_to_pages(doc, doc.id):
                _add(_abs(doc), doc, doc.id)
        elif (doc.metadata or {}).get("iiif_service"):
            # A page imported by reference, picked on its own: it has a parent folder but no file, so it must
            # not take the parent-file-path branch below (#8570); it is fetched like a page met in a folder.
            _add_remote_page(doc, doc.id)
        elif doc.parent_id:
            # Page selected directly — emit just this page, using the
            # parent's path as the file pointer.
            resolved_parent = _resolve_page_to_parent(doc, db)
            if resolved_parent is not None and resolved_parent.path:
                _add(_abs(resolved_parent), doc, doc.id)
        else:
            logger.warning(
                "%s: doc %s type=%s has no path and no parent — skipping",
                source_label,
                doc.id,
                doc.doc_type,
            )

    if excluded_skipped:
        logger.info(
            "%s: skipped %d document(s) excluded from processing "
            "(curation is a promise — an excluded doc never becomes a "
            "work unit)",
            source_label,
            excluded_skipped,
        )

    if remote_unfetched:
        # Held, not run on the rest: a run that read part of a manuscript would pass for the whole of it.
        host = urlparse(str((remote_unfetched[0].metadata or {})["iiif_service"])).netloc or "its source"
        raise ValueError(
            f"{source_label}: {len(remote_unfetched)} of {remote_total} pages of this IIIF folder could not be "
            f"fetched from {host}. The run is held; run it again when the source answers."
        )

    if not pairs:
        if excluded_skipped:
            # Everything the selection resolved to is EXCLUDED — say that,
            # not "resolved to nothing".
            raise ValueError(
                f"{source_label}: every document in this selection "
                f"({excluded_skipped}) is excluded from processing. "
                "Include them (context menu → Include in Processing) to run."
            )
        # #4467: the user POINTED AT something and it resolved to nothing —
        # stale/deleted ids, an empty folder, or docs with no on-disk file.
        # Completing green here is a run that "succeeded" at nothing,
        # indistinguishable from success in every client. Fail where the
        # cause is still attributable.
        raise ValueError(
            f"{source_label}: selection of {len(selected_doc_ids)} "
            f"document id(s) resolved to 0 processable files "
            f"(found {len(docs)} of {len(selected_doc_ids)} ids in "
            f"the library). Refusing to complete a run that would "
            f"process nothing. ids={list(selected_doc_ids)[:5]}"
        )

    # Upper bound (#4523): never widen beyond the selection's closure.
    _assert_selection_upper_bound(
        [(origin, doc) for origin, (_, doc) in zip(origins, pairs)],
        selected_doc_ids,
    )

    return pairs


# =============================================================================
# Eager-load cap (#2544)
# =============================================================================

# A folder/collection source otherwise loads ALL Documents eagerly into workflow
# state: a 100k-image folder materializes 100k Document objects + 100k JSON dicts
# before any processing starts, which blows up RAM up front. We bound that eager
# load with a generous default cap, overridable per install via the
# FICHERO_SOURCE_MAX_FILES env var. The default is high enough that normal
# folders (Marshall/Choco) are never clipped; only pathologically huge folders
# hit it, and when they do we LOG LOUDLY (no silent truncation).
_DEFAULT_SOURCE_MAX_FILES = 5000


def _source_max_files() -> int:
    """Resolve the default eager-load cap from FICHERO_SOURCE_MAX_FILES (#2544).

    Returns the configured cap, or ``_DEFAULT_SOURCE_MAX_FILES`` when unset/blank.
    A value of ``0`` (or negative) is the explicit opt-in for "all files" — no
    cap. An unparseable value falls back to the default with a loud warning.
    """
    raw = os.environ.get("FICHERO_SOURCE_MAX_FILES")
    if raw is None or raw.strip() == "":
        return _DEFAULT_SOURCE_MAX_FILES
    try:
        value = int(raw.strip())
    except ValueError:
        logger.warning(
            "FICHERO_SOURCE_MAX_FILES=%r is not an integer — using default cap %d",
            raw,
            _DEFAULT_SOURCE_MAX_FILES,
        )
        return _DEFAULT_SOURCE_MAX_FILES
    return value if value > 0 else 0  # <= 0 = unbounded (explicit "all files")


def _resolve_source_limit(requested: int) -> int:
    """Resolve the effective file cap for a source tool run (#2544).

    An explicit per-run ``limit`` from the tool inputs always wins (it is already
    a deliberate cap). When none is set — the common case, ``requested == 0`` —
    fall back to the env-configured default cap so a huge folder doesn't blow up
    RAM up front. Returns ``0`` for unbounded.
    """
    if requested and requested > 0:
        return requested
    return _source_max_files()


def _load_capped_folder_files(
    db,
    folder_id: str,
    *,
    recursive: bool,
    file_types: list[str] | None,
    status_filter: str,
    requested_limit: int,
    source_label: str,
) -> list["Document"]:
    """Load files in a folder, bounded by the effective source cap (#2544).

    Returns the (possibly truncated) list of Documents, preserving the existing
    ``_get_files_in_folder`` ordering so ``files``/``documents`` stay index-
    aligned downstream. When the cap clips the folder, logs LOUDLY that only the
    first N were taken and how to raise the cap — it never silently truncates as
    if it had processed everything.
    """
    cap = _resolve_source_limit(requested_limit)
    if cap <= 0:
        # Explicit opt-in to load every file (FICHERO_SOURCE_MAX_FILES=0).
        return _get_files_in_folder(
            db=db,
            folder_id=folder_id,
            recursive=recursive,
            file_types=file_types,
            status_filter=status_filter,
            limit=0,
        )
    # Fetch one extra so we can distinguish "exactly cap files, all taken" from
    # "more than cap exist, clipped" without a second full traversal.
    files = _get_files_in_folder(
        db=db,
        folder_id=folder_id,
        recursive=recursive,
        file_types=file_types,
        status_filter=status_filter,
        limit=cap + 1,
    )
    if len(files) > cap:
        taken = files[:cap]
        logger.warning(
            "%s: folder has MORE than the %d-file source cap — taking the first "
            "%d of (at least) %d+ files; the remainder are NOT processed this "
            "run. Raise FICHERO_SOURCE_MAX_FILES=<n> (or set it to 0 for all "
            "files) to process everything.",
            source_label,
            cap,
            cap,
            cap,
        )
        return taken
    return files


# =============================================================================
# Files Tool
# =============================================================================


def segment_work_units(db, segment_ids: list[str], library_path: str,
                       input_reading: str | None = None) -> tuple[list[str], list[dict]]:
    """Each segment as a work unit: its picture, and its page standing for it (#5604).

    `source.extract.run-on-any-level`: the file is the segment's own picture, cut to it by the one
    cutter (`media/segment_pictures.py`, which extends `region_crops`); the document is the page it
    is on, its text the segment's current reading, and it names the segment
    (`selection.SEGMENT_TARGET_KEY`), so what a reader reads is written on the segment. A segment
    whose picture cannot be cut honestly fails the run: it is never read as the whole page.

    `input_reading` is the reading each segment's text is taken from (`input_reading.choose_readings`): the current one by
    default. A segment without it is left out, and a run where none has it is refused in words (#7112).
    """
    from fichero_server.media.region_crops import RegionCropUnavailable  # noqa: PLC0415
    from fichero_server.media.segment_pictures import segment_picture  # noqa: PLC0415
    from fichero_server.workflows.input_reading import CURRENT, choose_or_refuse  # noqa: PLC0415
    from fichero_server.workflows.selection import SEGMENT_TARGET_KEY, live_segments  # noqa: PLC0415

    segments = live_segments(db, segment_ids)
    chosen = choose_or_refuse(db, segments, input_reading)
    if input_reading not in (None, CURRENT):
        segments = [s for s in segments if s.id in chosen]
    files: list[str] = []
    documents: list[dict] = []
    for segment in segments:
        page = db.get(Document, segment.document_id)
        if page is None:
            raise ValueError(f"files source: segment {segment.id}'s page is not in this project")
        if getattr(page, "exclude_from_processing", False):
            raise ValueError(f"files source: segment {segment.id} is on a page excluded from processing")
        try:
            picture = segment_picture(db, segment.id, library_path=library_path)
        except RegionCropUnavailable as exc:
            raise ValueError(f"files source: no picture of {segment.kind} {segment.id}: {exc}") from exc
        reading = chosen.get(segment.id)
        text = reading.content if reading is not None else ""
        unit = page.model_dump(mode="json")
        unit["page_content"] = text
        unit[SEGMENT_TARGET_KEY] = {"segment_id": segment.id, "level": segment.kind, "text": text,
                                    **({"input_reading_id": reading.id} if reading is not None and not getattr(reading, "provisional", False) else {})}
        files.append(str(document_paths.package_file(library_path, picture.path)))  # the stored path is package-relative (#7093)
        documents.append(unit)
    return files, documents


#: The fields a reference carries: who the document is and where it sits,
#: never its text, metadata or embedding.
_REF_FIELDS = ("id", "name", "doc_type", "parent_id", "sequence", "path")


def document_ref(doc: Document) -> dict[str, Any]:
    """A document as a reference, for a tool that reads each page itself.

    WHY (#5518): the Files source put every page's full dump into workflow
    state, so "Work Out Dates" over the whole Marshall Diaries project (4,292
    pages) failed at 16.8 MB against the 8 MB state cap before dating anything.
    A node configured ``documents_as: "refs"`` passes these instead; the tool
    downstream loads each page by id when it needs it. The cap stays.
    """
    dumped = doc.model_dump(mode="json", include=set(_REF_FIELDS))
    return {key: dumped.get(key) for key in _REF_FIELDS}


@register_tool(
    name="files",
    display_name="Files",
    description="Pass through input files from workflow context",
    category="source",
    icon="doc.on.doc",
    color="green",
    uses_llm=False,
    supports_batch=False,
    tested=True,  # part of the validated HTR transcription chain
    input_ports=[
        PortDef(
            id="query",
            name="Query",
            port_type="input",
            data_type=DataType.TEXT,
            required=False,
            description="Search query",
        ),
    ],
    output_ports=[
        PortDef(
            id="files",
            name="Files",
            port_type="output",
            data_type=DataType.FILES,
            description="Input file paths",
        ),
        PortDef(
            id="documents",
            name="Documents",
            port_type="output",
            data_type=DataType.JSON,
            description="Input document metadata",
        ),
        PortDef(
            id="count",
            name="Count",
            port_type="output",
            data_type=DataType.NUMBER,
            description="Number of input files",
        ),
    ],
    sort_order=1,
)
@_fetches_first
async def files_tool(
    inputs: dict[str, Any],
    state: State,
    llm_config: LLMConfig,
) -> dict[str, Any]:
    """Return files/documents already provided to this workflow execution.

    Priority:
    1. Explicit inputs["files"] from mapped upstream data
    2. state["selected_doc_ids"] — document IDs passed from the UI selection
    3. state["input_files"] from executor initialization
    """
    # Priority 1: explicit upstream mapping (skip if empty — fall through to state-based selection)
    raw_files = inputs.get("files")
    if raw_files:
        if isinstance(raw_files, str):
            files = [raw_files]
        else:
            files = list(raw_files or [])
        raw_documents = inputs.get("documents") or state.get("documents", [])
        documents = list(raw_documents or [])
        logger.info(f"Files source tool: {len(files)} files from explicit inputs")
        return {"files": files, "documents": documents, "count": len(files)}

    # Priority 2a: a run on segments (#5604): each segment on its own picture, with its reading.
    selected_segment_ids = list(state.get("selected_segment_ids") or [])
    if selected_segment_ids:
        library_path = state.get("library_path")
        if not library_path:
            raise ValueError("files source: a run on segments needs the project's path, and has none")
        files, documents = segment_work_units(
            db_manager.get_database(library_path), selected_segment_ids, library_path,
            input_reading=state.get("selected_segment_input_reading"),
        )
        logger.info(f"Files source tool: {len(files)} segment(s), each on its own picture")
        return {"files": files, "documents": documents, "count": len(files)}

    # Priority 2: UI selection passed via execute inputs
    selected_doc_ids = state.get("selected_doc_ids", [])
    if selected_doc_ids:
        library_path = state.get("library_path")
        if not library_path:
            logger.warning("files_tool: selected_doc_ids present but library_path missing — falling through to input_files")
        else:
            db = db_manager.get_database(library_path)
            # Shared resolver (#4523): one resolution, both scope invariants.
            pairs = _resolve_selection_pairs(
                db, list(selected_doc_ids), library_path,
                source_label="files source",
                expand_folders=bool(state.get("expand_folders", True)),
            )
            files = [path for path, _ in pairs]
            if inputs.get("documents_as") == "refs":
                documents = [document_ref(d) for _, d in pairs]
            else:
                documents = [d.model_dump(mode="json") for _, d in pairs]
            logger.info(
                f"Files source tool: {len(files)} entries from selected_doc_ids "
                f"({len(documents)} unique docs)"
            )
            return {"files": files, "documents": documents, "count": len(files)}

    # Priority 3: executor-level input_files
    raw_files = state.get("input_files", [])
    if isinstance(raw_files, str):
        files = [raw_files]
    else:
        files = list(raw_files or [])

    raw_documents = state.get("documents", [])
    documents = list(raw_documents or [])

    logger.info(f"Files source tool: {len(files)} files from input_files")
    return {"files": files, "documents": documents, "count": len(files)}


# =============================================================================
# Selection Tool
# =============================================================================


@register_tool(
    name="selection",
    display_name="Selection",
    description="Use the currently selected documents from the library UI",
    category="source",
    icon="cursorarrow.rays",
    color="green",
    uses_llm=False,
    supports_batch=False,
    input_ports=[],  # Source - no inputs
    output_ports=[
        PortDef(
            id="files",
            name="Files",
            port_type="output",
            data_type=DataType.FILES,
            description="File paths from current selection",
        ),
        PortDef(
            id="documents",
            name="Documents",
            port_type="output",
            data_type=DataType.JSON,
            description="Selected document metadata",
        ),
        PortDef(
            id="count",
            name="Count",
            port_type="output",
            data_type=DataType.NUMBER,
            description="Number of selected files",
        ),
    ],
    sort_order=2,
)
@_fetches_first
async def selection_tool(
    inputs: dict[str, Any],
    state: State,
    llm_config: LLMConfig,
) -> dict[str, Any]:
    """Resolve selected_doc_ids from workflow state into workflow files.

    Unlike ``files_tool``, this node fails fast when no selection is present.
    """
    selected_doc_ids = list(state.get("selected_doc_ids") or [])
    if not selected_doc_ids:
        return {
            "files": [],
            "documents": [],
            "count": 0,
            "error": "No documents selected. Select one or more documents before running this workflow.",
        }

    return await files_tool(inputs={}, state=state, llm_config=llm_config)


# =============================================================================
# Collection Tool
# =============================================================================


@register_tool(
    name="collection",
    display_name="Collection",
    description="Get all files from a library collection",
    category="source",
    icon="folder",
    color="green",
    uses_llm=False,
    supports_batch=False,
    input_ports=[],  # Source - no inputs
    output_ports=[
        # The container this node read from (#4404) — see `folder_tool`.
        PortDef(
            id="collection_id",
            name="Collection",
            port_type="output",
            data_type=DataType.TEXT,
            description="Id of the collection these files came from",
        ),
        PortDef(
            id="files",
            name="Files",
            port_type="output",
            data_type=DataType.FILES,
            description="File paths from collection",
        ),
        PortDef(
            id="documents",
            name="Documents",
            port_type="output",
            data_type=DataType.JSON,
            description="Full document metadata",
        ),
        PortDef(
            id="count",
            name="Count",
            port_type="output",
            data_type=DataType.NUMBER,
            description="Number of files",
        ),
    ],
    config_schema={
        "collection_id": {"type": "string", "description": "Collection"},
        "recursive": {
            "type": "boolean",
            "default": True,
            "description": "Include subfolders",
        },
        "file_types": {
            "type": "array",
            "items": {"type": "string"},
            "description": "File types",
        },
        "status_filter": {
            "type": "string",
            "enum": ["all", "pending", "completed"],
            "default": "all",
            "description": "Status",
        },
        "limit": {"type": "integer", "default": 0, "description": "Max files"},
    },
    sort_order=2,
)
@_fetches_first
async def collection_tool(
    inputs: dict[str, Any],
    state: State,
    llm_config: LLMConfig,
) -> dict[str, Any]:
    """Get files from a library collection.

    Args:
        inputs: Config containing collection_id and filters
        state: Workflow state (contains library_path)
        llm_config: Not used for this tool

    Returns:
        Dict with files (paths), documents (full metadata), count
    """
    collection_id = inputs.get("collection_id")
    if not collection_id:
        return {
            "files": [],
            "documents": [],
            "count": 0,
            "error": "No collection_id provided",
        }

    # Selection override (#4523): a request that carries an explicit selection
    # is scoped to that selection, whatever container this node was authored
    # to read. Same shared resolver as files_tool — one resolution, both
    # scope invariants — replacing the previous bolt-on that neither expanded
    # folders nor enforced any bound.
    selected_doc_ids = state.get("selected_doc_ids", [])
    if selected_doc_ids:
        library_path = state.get("library_path") or inputs.get("library_path")
        if library_path:
            db = db_manager.get_database(library_path)
            pairs = _resolve_selection_pairs(
                db, list(selected_doc_ids), library_path,
                source_label=f"collection source ({collection_id})",
                expand_folders=bool(state.get("expand_folders", True)),
            )
            files = [path for path, _ in pairs]
            documents = [d.model_dump(mode="json") for _, d in pairs]
            logger.info(
                f"collection_tool: {len(files)} files from selected_doc_ids "
                f"(overriding collection {collection_id})"
            )
            # Honesty at the seam (#4404): the node did NOT read the
            # configured collection, so it must not claim to have done so —
            # no collection_id in the override result.
            return {"files": files, "documents": documents, "count": len(files)}

    recursive = inputs.get("recursive", True)
    file_types = inputs.get("file_types", [])
    status_filter = inputs.get("status_filter", "all")
    limit = inputs.get("limit", 0)

    # Get library path from state or config
    library_path = state.get("library_path") or inputs.get("library_path")
    if not library_path:
        return {
            "files": [],
            "documents": [],
            "count": 0,
            "error": "No library_path in state",
        }

    try:
        db = db_manager.get_database(library_path)

        # Get all files in collection, bounded by the eager-load cap (#2544).
        files = _load_capped_folder_files(
            db,
            collection_id,
            recursive=recursive,
            file_types=file_types,
            status_filter=status_filter,
            requested_limit=limit,
            source_label=f"Collection {collection_id}",
        )

        # Keep file_paths and doc_data index-aligned: filter both by doc.path (#2240)
        aligned = [(doc, _resolve_abs_path(doc, library_path)) for doc in files if doc.path]
        file_paths = [path for _, path in aligned]
        doc_data = [doc.model_dump(mode="json") for doc, _ in aligned]

        logger.info(f"Collection {collection_id}: found {len(files)} files")

        return {
            # #4404: emit the container we read from — see `folder_tool`.
            "collection_id": collection_id,
            "files": file_paths,
            "documents": doc_data,
            "count": len(files),
        }

    except Exception as e:
        logger.error(f"Collection tool failed: {e}")
        return {"files": [], "documents": [], "count": 0, "error": str(e)}


# =============================================================================
# Folder Tool
# =============================================================================


@register_tool(
    name="folder",
    display_name="Folder",
    description="Get files from a specific folder",
    category="source",
    icon="folder.fill",
    color="green",
    uses_llm=False,
    supports_batch=False,
    input_ports=[
        PortDef(
            id="query",
            name="Query",
            port_type="input",
            data_type=DataType.TEXT,
            required=False,
            description="Search query",
        ),
    ],
    output_ports=[
        # The container this node read from (#4404). Without it the declared
        # graph has NO channel that can carry a folder id: `_expand_folder`
        # dissolves the folder into leaf descendants and its identity is lost
        # at this boundary. That is why `summarize_folder` declares a
        # `folder_id` input nothing could fill — it generated a folder summary
        # and silently dropped it — and why seventeen modules reach around the
        # graph into `state["selected_doc_ids"]`, the only other channel
        # carrying the information.
        PortDef(
            id="folder_id",
            name="Folder",
            port_type="output",
            data_type=DataType.TEXT,
            description="Id of the folder these files came from",
        ),
        PortDef(
            id="files",
            name="Files",
            port_type="output",
            data_type=DataType.FILES,
            description="File paths from folder",
        ),
        PortDef(
            id="documents",
            name="Documents",
            port_type="output",
            data_type=DataType.JSON,
            description="Full document metadata",
        ),
        PortDef(
            id="subfolders",
            name="Subfolders",
            port_type="output",
            data_type=DataType.JSON,
            description="Direct subfolder IDs",
        ),
        PortDef(
            id="count",
            name="Count",
            port_type="output",
            data_type=DataType.NUMBER,
            description="Number of files",
        ),
    ],
    config_schema={
        "folder_id": {"type": "string", "description": "Folder ID"},
        "folder_path": {"type": "string", "description": "Folder path"},
        "include_subfolders": {
            "type": "boolean",
            "default": False,
            "description": "Include subfolders",
        },
        "file_types": {
            "type": "array",
            "items": {"type": "string"},
            "description": "File types",
        },
        "limit": {"type": "integer", "default": 0, "description": "Max files"},
    },
    sort_order=3,
)
@_fetches_first
async def folder_tool(
    inputs: dict[str, Any],
    state: State,
    llm_config: LLMConfig,
) -> dict[str, Any]:
    """Get files from a specific folder.

    Unlike collection, folder is for targeting a specific subfolder
    and can output subfolders for hierarchical processing.
    """
    folder_id = inputs.get("folder_id")
    folder_path = inputs.get("folder_path")

    # Selection override (#4523/#4396): this was THE hole — folder_tool never
    # read `selected_doc_ids`, so a workflow authored with a folder source ran
    # on the WHOLE configured folder even when the request carried an explicit
    # one-file selection. A selection, when present, IS the run's scope; the
    # authored folder config only applies when no selection was sent. Same
    # shared resolver as files_tool/collection_tool — one resolution, both
    # scope invariants.
    selected_doc_ids = state.get("selected_doc_ids", [])
    if selected_doc_ids:
        library_path = state.get("library_path") or inputs.get("library_path")
        if library_path:
            db = db_manager.get_database(library_path)
            pairs = _resolve_selection_pairs(
                db, list(selected_doc_ids), library_path,
                source_label=f"folder source ({folder_id or folder_path})",
                expand_folders=bool(state.get("expand_folders", True)),
            )
            files = [path for path, _ in pairs]
            documents = [d.model_dump(mode="json") for _, d in pairs]
            logger.info(
                f"folder_tool: {len(files)} files from selected_doc_ids "
                f"(overriding folder {folder_id or folder_path})"
            )
            # Honesty at the seam (#4404): the node did NOT read the
            # configured folder, so it must not claim to have done so — no
            # folder_id in the override result, and no subfolder fan-out.
            return {
                "files": files,
                "documents": documents,
                "subfolders": [],
                "count": len(files),
            }

    if not folder_id and not folder_path:
        return {
            "files": [],
            "documents": [],
            "subfolders": [],
            "count": 0,
            "error": "No folder_id or folder_path provided",
        }

    include_subfolders = inputs.get("include_subfolders", False)
    file_types = inputs.get("file_types", [])
    limit = inputs.get("limit", 0)

    library_path = state.get("library_path") or inputs.get("library_path")
    if not library_path:
        return {
            "files": [],
            "documents": [],
            "subfolders": [],
            "count": 0,
            "error": "No library_path in state",
        }

    try:
        db = db_manager.get_database(library_path)

        # If folder_path provided, find the folder by path
        if not folder_id and folder_path:
            # Find folder by name/path - simplified for now
            folders = db.query(
                Document, doc_type=DocType.folder, name=folder_path.split("/")[-1]
            )
            if folders:
                folder_id = folders[0].id
            else:
                return {
                    "files": [],
                    "documents": [],
                    "subfolders": [],
                    "count": 0,
                    "error": f"Folder not found: {folder_path}",
                }

        # Get files, bounded by the eager-load cap (#2544).
        files = _load_capped_folder_files(
            db,
            folder_id,
            recursive=include_subfolders,
            file_types=file_types,
            status_filter="all",
            requested_limit=limit,
            source_label=f"Folder {folder_id}",
        )

        # Get direct subfolders (for hierarchical processing)
        subfolders = db.query(Document, parent_id=folder_id, doc_type=DocType.folder)
        subfolder_ids = [sf.id for sf in subfolders]

        # Resolve abs paths, keep file_paths/doc_data index-aligned, and
        # expand PDFs that already have per-page children (#2239/#2240).
        aligned_paths: list[str] = []
        aligned_docs: list[Document] = []
        for doc in files:
            if not doc.path:
                continue
            abs_path = _resolve_abs_path(doc, library_path)
            if doc.file_type == FileType.pdf:
                page_children = db.query(Document, parent_id=doc.id, doc_type=DocType.page)
                if page_children:
                    for page in sorted(page_children, key=lambda p: p.sequence or 0):
                        aligned_paths.append(abs_path)
                        aligned_docs.append(page)
                    continue
            aligned_paths.append(abs_path)
            aligned_docs.append(doc)
        file_paths = aligned_paths
        doc_data = [d.model_dump(mode="json") for d in aligned_docs]

        logger.info(
            f"Folder {folder_id}: found {len(files)} files, {len(subfolder_ids)} subfolders"
        )

        return {
            # #4404: emit the container we read from, so a folder-scoped
            # consumer can be wired to it on the canvas instead of reaching
            # into `state["selected_doc_ids"]` behind the graph's back.
            "folder_id": folder_id,
            "files": file_paths,
            "documents": doc_data,
            "subfolders": subfolder_ids,
            "count": len(files),
        }

    except Exception as e:
        logger.error(f"Folder tool failed: {e}")
        return {
            "files": [],
            "documents": [],
            "subfolders": [],
            "count": 0,
            "error": str(e),
        }


# =============================================================================
# Search Tool
# =============================================================================


@register_tool(
    name="search",
    display_name="Search",
    description="Find files matching a search query",
    category="source",
    icon="magnifyingglass",
    color="green",
    uses_llm=False,
    supports_batch=False,
    tested=True,  # part of the validated HTR transcription chain
    input_ports=[
        # The run function reads inputs.get("query"), and the shipped
        # transcription presets feed a draft transcription into it as the
        # search query. Declaring the port lets graph validation accept
        # that edge instead of rejecting an "unknown target port 'query'".
        PortDef(
            id="query",
            name="Query",
            port_type="input",
            data_type=DataType.TEXT,
            required=False,
            description="Search query",
        ),
    ],
    output_ports=[
        PortDef(
            id="files",
            name="Files",
            port_type="output",
            data_type=DataType.FILES,
            description="Matching file paths",
        ),
        PortDef(
            id="documents",
            name="Documents",
            port_type="output",
            data_type=DataType.JSON,
            description="Full document metadata with scores",
        ),
        PortDef(
            id="count",
            name="Count",
            port_type="output",
            data_type=DataType.NUMBER,
            description="Number of matches",
        ),
    ],
    config_schema={
        "query": {"type": "string", "description": "Search query"},
        "search_type": {
            "type": "string",
            "enum": ["hybrid", "semantic", "fulltext"],
            "default": "hybrid",
            "description": "Search type",
        },
        "collection_id": {"type": "string", "description": "Collection"},
        "file_types": {
            "type": "array",
            "items": {"type": "string"},
            "description": "File types",
        },
        "status_filter": {
            "type": "string",
            "enum": ["all", "pending", "completed"],
            "default": "all",
            "description": "Status",
        },
        "min_score": {"type": "number", "default": 0.0, "description": "Min score"},
        "limit": {"type": "integer", "default": 100, "description": "Max results"},
        "graph_hops": {
            "type": "integer",
            "default": 1,
            "description": "KG traversal depth for graph-aware retrieval",
        },
        "max_kg_claims": {
            "type": "integer",
            "default": 12,
            "description": "Max KG claim context rows to add",
        },
    },
    sort_order=4,
)
@_fetches_first
async def search_tool(
    inputs: dict[str, Any],
    state: State,
    llm_config: LLMConfig,
) -> dict[str, Any]:
    """Find files matching a search query.

    Uses the database's hybrid search (semantic + fulltext).
    Can be filtered by collection, file type, and status.
    """
    query = inputs.get("query")
    if not query:
        # #2613: a missing query is a graceful skip, not a systemic failure.
        # Downstream nodes receive empty arrays and the UI sees a clear
        # "skipped — no query" status instead of an aborted run.
        return {
            "files": [],
            "documents": [],
            "count": 0,
            "skipped": True,
            "skip_reason": "No search query provided",
        }

    search_type = inputs.get("search_type", "hybrid")
    collection_id = inputs.get("collection_id")
    file_types = inputs.get("file_types", [])
    status_filter = inputs.get("status_filter", "all")
    min_score = inputs.get("min_score", 0.0)
    limit = inputs.get("limit", 100)
    graph_hops = max(0, min(3, int(inputs.get("graph_hops", 1))))
    max_kg_claims = max(0, min(100, int(inputs.get("max_kg_claims", 12))))

    library_path = state.get("library_path") or inputs.get("library_path")
    if not library_path:
        return {
            "files": [],
            "documents": [],
            "count": 0,
            "error": "No library_path in state",
        }

    try:
        db = db_manager.get_database(library_path)

        # Build filters
        filters = {}
        if file_types:
            filters["file_type"] = file_types[0] if len(file_types) == 1 else file_types
        if status_filter != "all":
            filters["status"] = status_filter

        retrieval = GraphAwareRetriever(db).retrieve(
            query=query,
            max_sources=limit,
            include_sources=False,
            search_type=search_type,
            filters=filters,
            min_score=min_score,
            graph_hops=graph_hops,
            max_kg_claims=max_kg_claims,
        )

        files = []
        doc_data = []

        for item in retrieval.context_docs:
            if item.get("kind") == "document":
                doc = db.get(Document, item.get("id"))
                if doc is None:
                    continue
                # If collection_id filter, check ancestry
                if collection_id and not _is_descendant_of(db, doc, collection_id):
                    continue
                if doc.path:
                    files.append(_resolve_abs_path(doc, library_path))
                doc_dict = doc.model_dump(mode="json")
                doc_dict["search_score"] = item.get("search_score")
                doc_dict["highlights"] = None
                doc_data.append(doc_dict)
                continue

            # KG-augmented context rows are useful to researcher flows,
            # but are not filesystem inputs for downstream file tools.
            doc_data.append(
                {
                    "id": item.get("id"),
                    "name": item.get("name"),
                    "page_content": item.get("content"),
                    "doc_type": "kg_claim",
                    "file_type": None,
                    "path": None,
                    "search_score": None,
                    "highlights": None,
                    "kind": item.get("kind"),
                }
            )

        logger.info(
            "research_search query_len=%d search_type=%s limit=%d "
            "graph_hops=%d max_kg_claims=%d document_count=%d context_count=%d "
            "kg_claims_used=%d kg_entities_used=%d",
            len(query or ""),
            search_type,
            limit,
            graph_hops,
            max_kg_claims,
            len(files),
            len(doc_data),
            getattr(retrieval, "kg_claims_used", 0),
            getattr(retrieval, "kg_entities_used", 0),
        )

        return {
            "files": files,
            "documents": doc_data,
            "count": len(files),
            "document_count": len(files),
            "context_count": len(doc_data),
            "kg_claims_used": getattr(retrieval, "kg_claims_used", 0),
            "kg_entities_used": getattr(retrieval, "kg_entities_used", 0),
        }

    except EmbeddingSpaceMismatchError as e:
        # #4962: the refusal itself is correct (never search across two
        # embedding spaces) — but this library's stored vectors don't match
        # the active model, which is a library-state fact the string-matching
        # `_is_reference_search_unavailable_error` below never recognizes (the
        # message says "does not match", not "not found"/"missing"), so it
        # used to fall through to the generic branch and set "error", which
        # `builder.py` treats as a hard abort (#839's SystemicErrorDetected).
        # A typed catch, ahead of the generic one, degrades the SAME way an
        # empty-query search already does (#2613's "skipped" shape) — visible
        # in the run log and result, never silent (prefer raise over silent
        # fallback: here the degrade itself must be loud, not the fallback).
        skip_reason = (
            f"Library embeddings are out of date for the active model "
            f"({e.active_model_id!r}); re-embed before reference search works "
            f"again. Continuing without reference corpus context."
        )
        logger.warning("Search tool: %s — %s", skip_reason, e)
        return {
            "files": [],
            "documents": [],
            "count": 0,
            "document_count": 0,
            "context_count": 0,
            "kg_claims_used": 0,
            "kg_entities_used": 0,
            "skipped": True,
            "skip_reason": skip_reason,
        }

    except Exception as e:
        if _is_reference_search_unavailable_error(e):
            logger.info(
                "Search tool: reference corpus/index unavailable, returning empty result: %s",
                e,
            )
            return {
                "files": [],
                "documents": [],
                "count": 0,
                "document_count": 0,
                "context_count": 0,
                "kg_claims_used": 0,
                "kg_entities_used": 0,
            }
        logger.error(f"Search tool failed: {e}")
        return {
            "files": [],
            "documents": [],
            "count": 0,
            "document_count": 0,
            "context_count": 0,
            "kg_claims_used": 0,
            "kg_entities_used": 0,
            "error": str(e),
        }


# =============================================================================
# Helper Functions
# =============================================================================


def _is_reference_search_unavailable_error(exc: Exception) -> bool:
    """Return True when search infra is absent and reference search should be optional.

    Transcription presets use the search node as auxiliary context for pass-two
    review. A library with no vector/search index should produce an empty
    reference list, not abort the whole workflow after pass one already saved
    its artifacts.
    """
    message = str(exc).lower()
    infra_markers = (
        "embedding",
        "embeddings",
        "vector",
        "vectors",
        "lance",
        "search index",
        "fts",
        "full-text",
        "full text",
        "bm25",
        "index",
    )
    unavailable_markers = (
        "does not exist",
        "not found",
        "no such",
        "missing",
        "unavailable",
        "not available",
        "cannot open",
        "failed to open",
    )
    return any(marker in message for marker in infra_markers) and any(
        marker in message for marker in unavailable_markers
    )


def _get_files_in_folder(
    db,
    folder_id: str,
    recursive: bool = True,
    file_types: list[str] | None = None,
    status_filter: str = "all",
    limit: int = 0,
) -> list[Document]:
    """Get all files in a folder (optionally recursive).

    Args:
        db: Database instance
        folder_id: Parent folder ID
        recursive: Whether to include files from subfolders
        file_types: Optional filter by file type
        status_filter: "all", "pending", or "completed"
        limit: Max files to return (0 = no limit)

    Returns:
        List of Document objects
    """
    files = []

    # Get direct children that are files
    children = db.query(Document, parent_id=folder_id)

    for child in children:
        # If it's a file, add it
        if child.doc_type == DocType.file:
            # Apply filters
            if (
                file_types
                and child.file_type
                and child.file_type.value not in file_types
            ):
                continue
            if status_filter == "pending" and child.status.value != "pending":
                continue
            if status_filter == "completed" and child.status.value != "completed":
                continue

            files.append(child)

            if limit > 0 and len(files) >= limit:
                return files

        # If it's a folder and recursive, recurse
        elif child.doc_type == DocType.folder and recursive:
            subfolder_files = _get_files_in_folder(
                db=db,
                folder_id=child.id,
                recursive=True,
                file_types=file_types,
                status_filter=status_filter,
                limit=limit - len(files) if limit > 0 else 0,
            )
            files.extend(subfolder_files)

            if limit > 0 and len(files) >= limit:
                return files

    return files


def _is_descendant_of(db, doc: Document, ancestor_id: str) -> bool:
    """Check if document is a descendant of a folder.

    Walks up the parent chain to see if ancestor_id is in it.
    """
    current = doc
    visited = set()  # Prevent infinite loops

    while current and current.id not in visited:
        visited.add(current.id)

        if current.parent_id == ancestor_id:
            return True
        if current.parent_id is None:
            return False

        current = db.get(Document, current.parent_id)

    return False
