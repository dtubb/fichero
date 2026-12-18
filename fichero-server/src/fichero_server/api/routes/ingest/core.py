"""
Ingest Routes

File and folder ingestion endpoints.
"""

import asyncio
import logging
import tempfile
import time
from pathlib import Path
from typing import Any, Literal, Optional
from uuid import uuid4

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from fichero_server.actions.registry import ActionContext, registry
from fichero_server.api.auth import actor_from_request
from fichero_server.api.errors import ErrorDetail
from fichero_server.api.library_header import require_library_path
from fichero_server.api.main import (
    LibraryAccessDeniedError, _is_allowed_local_path, db_manager, get_library_database_for_write,
)
from fichero_server.db import Database
from fichero_server.importers.derivatives import queue_derivatives
from fichero_server.importers.sources_folder import import_parent_id
from fichero_server.models import Document, Status
from fichero_server.security import authz

#: The 403 code for a path outside every allowed root and grant (#5219).
INGEST_PATH_OUTSIDE_ALLOWED = "library_outside_allowed_locations"

logger = logging.getLogger(__name__)
router = APIRouter()

# In-memory task tracking. Terminal tasks are short-lived so a long-running
# embedded engine does not retain every import's document id list indefinitely.
_tasks: dict[str, dict] = {}
_TASK_TTL_SECONDS = 15 * 60
_MAX_TERMINAL_TASKS = 100


def _validate_ingest_path(raw_path: str) -> None:
    if not _is_allowed_local_path(raw_path):
        # Name the path: "not in an allowed location" alone sends the user
        # looking at permissions when the answer is which directory it is in
        # (#4230). This is the ONLY gate — a path that passes here is servable,
        # because ingest and serving now consult the same authority.
        logger.warning("Refusing ingest of a path outside every allowed root: %s", raw_path)
        # Flat `{detail, code, path}` (#5219): the app keys "Grant Access…" off `code`, never off
        # the sentence. `exc.detail` stays the sentence for every caller that reads it.
        raise LibraryAccessDeniedError({
            # #5484: the sentence says how to allow it in one step -- picking the folder in
            # Fichero's own panel is the permission -- never "grant, then drop it again".
            "detail": (
                f"Ingest path is not in an allowed location: {raw_path}. To allow it, choose its "
                "folder with Add a Folder\u2026 or File \u203a Import\u2026 in Fichero."
            ),
            "code": INGEST_PATH_OUTSIDE_ALLOWED,
            "path": raw_path,
        })


def _require_ingest_owner(request: Request) -> None:
    if getattr(request.state, "bootstrap_auth", False):
        return
    user = getattr(request.state, "user", None)
    signed_in = getattr(request.state, "device", None) is not None or getattr(request.state, "session", None) is not None
    if signed_in or authz.multiuser_enabled():
        # The host's disk is the ENGINE owner's: a paired device or a signed-in person reaches it only as that
        # owner, whatever role they hold in a library (a library-owner person is not the engine owner) (S1).
        if user is None or not getattr(user, "is_owner", False):
            raise HTTPException(status_code=403, detail="Owner access required for server-path ingest")


def _ingest_action_context(
    request: Request,
    library_path: str,
    *,
    on_progress=None,
    on_document=None,
    should_cancel=None,
) -> ActionContext:
    return ActionContext(
        actor=actor_from_request(request),
        library_path=library_path,
        is_bootstrap=bool(getattr(request.state, "bootstrap_auth", False)),
        on_progress=on_progress,
        on_document=on_document,
        should_cancel=should_cancel,
    )


def _prune_tasks(now: float | None = None) -> None:
    """Discard expired terminal task results and cap the remaining history."""
    now = time.monotonic() if now is None else now
    terminal = [
        (task_id, task)
        for task_id, task in _tasks.items()
        if task["status"] in {"completed", "failed", "cancelled"}
    ]
    for task_id, task in terminal:
        if now - task["finished_at"] >= _TASK_TTL_SECONDS:
            del _tasks[task_id]

    remaining = sorted(
        (
            (task["finished_at"], task_id)
            for task_id, task in _tasks.items()
            if task["status"] in {"completed", "failed", "cancelled"}
        )
    )
    for _, task_id in remaining[:-_MAX_TERMINAL_TASKS]:
        del _tasks[task_id]


# Request/Response models
class IngestFileRequest(BaseModel):
    """Request model for file ingestion."""

    path: str
    parent_id: Optional[str] = None
    copy_mode: bool = False  # Link (default) or copy into library
    mode: Literal["link", "copy", "move"] | None = None
    extract_text: bool = True
    # Deferred by default (2026-08-09): embeddings are produced by the
    # post-ingest derivative stage (importers/derivatives.py), so the import
    # returns as soon as rows land and the document stays `pending` until
    # embedded. Pass true to embed inline (blocking) — tests/CLI only.
    auto_embed: bool = False


class IngestFolderRequest(BaseModel):
    """Request model for folder ingestion."""

    path: str
    parent_id: Optional[str] = None
    copy_mode: bool = False
    # `index` (#4952): link the files AND adopt the folder as a synced folder, so work done in
    # Fichero is written back into its own layout files in place (`source.sync.four-ways-in`).
    mode: Literal["link", "copy", "move", "index"] | None = None
    recursive: bool = True
    extract_text: bool = True
    # The folder's layout files hold CORRECTED transcriptions (#5513): each pass they become is marked
    # ground truth (`format.import`'s `ground_truth`). Off by default: a file of unknown origin is often
    # a machine's.
    ground_truth: bool = False
    # Deferred by default (2026-08-09) — see IngestFileRequest.auto_embed.
    # The old inline default made a first import pay the ~19s model load
    # plus per-page compute before the request finished; searchability now
    # arrives moments later via the derivative stage instead.
    auto_embed: bool = False


class IngestTaskResponse(BaseModel):
    """Response for async ingest task."""

    task_id: str
    status: str
    path: str
    folder_id: Optional[str] = Field(default=None, description=(
        "The folder the import fills, made before any file is copied (#7066), so the app shows its row at once. "
        "Absent for a corpus or a 1.0 archive, which build their own folders."))


class IngestTaskStatus(BaseModel):
    """Status of an ingest task."""

    task_id: str
    status: str  # pending, running, cancelling, cancelled, completed, failed
    path: str
    progress: float  # 0.0 to 1.0
    total: int
    processed: int
    error: Optional[str] = None
    document_ids: list[str] = []
    failed: int = 0
    failures: list[dict[str, str]] = []
    files_per_second: float = 0.0
    # The pairing report (#5132, surfaced by #5140): which layout files in the
    # folder became passes on their images, and which did not and why. It
    # reached only the engine log before, so the person was never told that a
    # PAGE/ALTO file they dropped was left out.
    imported_as_passes: list[str] = []
    not_imported: dict[str, str] = {}
    unpaired: dict[str, str] = {}
    folder_id: Optional[str] = Field(default=None, description=(
        "the folder document the import made (or found already there) for the folder dropped, once it "
        "has finished; null while it runs and for an import that made no one folder "
        "(`importer.folder-status-names-its-folder`, #5584)"))
    in_icloud: Optional[dict[str, Any]] = Field(default=None, description=(
        "once finished: the pages it linked whose originals are in iCloud and not on this Mac, with the offer to copy "
        "them into the project (#5669), shaped as GET /api/documents/in-icloud answers; null when none"))


class IngestCancelResponse(BaseModel):
    task_id: str
    status: str


# Shared mutation logic (the proven algorithm wrapped by both the route and the
# audited action — iterate-not-replace, EPIC #1848 / #2014). Validation raises
# HTTPException(400) before any ingest work; ingest failures wrap to 500 — the
# exact behavior the routes had before the extraction.


def folder_is_not_a_file(name: str) -> str:
    """A folder is never recorded as one file (`importer.a-folder-is-never-one-file`; seen 2026-10-11, a document
    whose file was a folder, its picture failing "Is a directory" on every ask)."""
    return f"Not a file: {name} is a folder. Add it as a folder, and its files come in one by one."


def import_file_impl(
    db: Database,
    request: IngestFileRequest,
    package_path: Path,
    known_checksum: str | None = None,
    original_filename: str | None = None,
) -> Document:
    """Validate + ingest a single file. Returns the created Document.

    The one body that imports a file: the ``POST /file`` route, the ``import.file`` action, the upload action
    (``import.upload_file``) and the research browser save all call it. ``original_filename`` is the name the
    bytes had where they came from, for callers that stage them under a temp name; it is the document's name
    and the temp path is not recorded as its source.
    """
    from fichero_server.importers.ingest import ingest_file as do_ingest, IngestMode

    path = Path(request.path)
    _validate_ingest_path(request.path)
    if not path.exists():
        raise HTTPException(status_code=400, detail=f"File not found: {request.path}")
    if path.is_symlink():
        raise HTTPException(status_code=400, detail=f"Refusing to ingest symlinked file: {request.path}")
    if path.is_dir():
        raise HTTPException(status_code=400, detail=folder_is_not_a_file(path.name))
    if not path.is_file():
        raise HTTPException(status_code=400, detail=f"Not a file: {request.path}")

    mode = IngestMode(request.mode) if request.mode else (
        IngestMode.COPY if request.copy_mode else IngestMode.LINK
    )
    try:
        doc = do_ingest(
            path,
            mode=mode,
            parent_id=import_parent_id(db, request.parent_id),
            extract_text=request.extract_text,
            auto_embed=request.auto_embed,
            db=db,
            package_path=package_path,
            # A link import hashes again: the check that the file did not change while it was read (as a folder's).
            known_checksum=None if mode == IngestMode.LINK else known_checksum,
            original_filename=original_filename,
        )
        logger.info(f"Ingested file: {path.name} -> {doc.id}")
        # Its thumbnail and embedding are queued by the caller once the document is final (#4225): a TEI,
        # PAGE or ALTO file becomes a document of its pages first, and its raw XML is not its text to embed.
        return doc
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Ingest failed: {path}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


class _InProcessManifestClient:
    """``ManifestApiClient`` that calls THIS server's own routes in process.

    The folder-drop UX path (2026-08-17): a dropped folder carrying
    ``manifest.jsonl`` routes through the manifest importer, which speaks the
    same FastAPI routes the app does. In process means a ``TestClient`` bound
    to our own ``app`` object — no network, no self-connect deadlock — and the
    server authorizes itself with its own bootstrap token
    (``initialize_token`` is an idempotent read once the key file exists).
    """

    def __init__(self, library_path: str) -> None:
        from fastapi.testclient import TestClient

        from fichero_server.api.auth import initialize_token
        from fichero_server.api.main import app
        from fichero_server.api.uds_transport import UDS_TRANSPORT_SCOPE_KEY

        # The scope builder auth.py's loopback rule documents: only a
        # server-side transport may stamp `fichero.transport`, and this shim
        # IS one — it exists solely inside this process, wrapping our own app
        # object. Without the stamp the middleware correctly answers
        # "loopback only" (live failure, 2026-08-17 first drop attempt):
        # TestClient's synthetic host is trusted under pytest alone.
        async def _inmemory_app(scope, receive, send):
            if scope.get("type") == "http":
                scope = {**scope, UDS_TRANSPORT_SCOPE_KEY: "inmemory"}
            await app(scope, receive, send)

        # A truthful hostname: TestClient's default "http://testserver"
        # read as a phantom server in the log (Daniel 2026-08-18), and httpx
        # logging one INFO line per request buried the log during imports —
        # these calls are internal plumbing, not traffic worth a line each.
        import logging as _logging

        _logging.getLogger("httpx").setLevel(_logging.WARNING)
        self._client = TestClient(_inmemory_app, base_url="http://fichero-internal")
        self._headers = {
            "Authorization": f"Bearer {initialize_token()}",
            "X-Fichero-Library-Path": library_path,
        }

    def request(self, method: str, path: str, body=None):
        url = f"/api{path}"
        resp = self._client.request(method, url, json=body, headers=self._headers)
        # Preview-warm GETs are best-effort, mirroring the CLI transport: an
        # unrenderable image is a warning, never an import failure.
        if method == "GET" and path.startswith("/storage/") and resp.status_code >= 400:
            return None
        if resp.status_code >= 400:
            raise RuntimeError(f"{method} {url} -> {resp.status_code}: {resp.text[:300]}")
        if resp.content:
            try:
                return resp.json()
            except ValueError:
                return None
        return None


def _is_sidecar_like(path: Path) -> bool:
    """The staging sidecars share the image's stem — never stamp one as the
    document's path."""
    name = path.name.lower()
    return name.endswith((".json", ".txt", ".jsonl", ".xmp"))


def _import_manifest_folder(
    db: Database,
    manifest_path: Path,
    request: "IngestFolderRequest",
    package_path: Path,
    on_progress=None,
    manifest_client=None,
) -> list[Document]:
    """A dropped folder that carries ``manifest.jsonl`` IS a corpus import.

    Runs the same importer as ``fichero import-manifest`` — folders, pages,
    transcripts into ``page_content``, entities, claims — through the app's
    own routes, so change events fire and the sidebar populates live. The
    drop target (``request.parent_id``) becomes the corpus root's parent, and
    the drop's copy/link choice is honoured as the ingest mode.

    ``manifest_client`` is injectable for tests; production builds the
    in-process client above.
    """
    from fichero_server.importers.manifest_import import import_manifest

    client = manifest_client or _InProcessManifestClient(str(package_path))
    ingest_mode = request.mode or ("copy" if request.copy_mode else "link")
    # Import first, embed separately (Daniel 2026-08-18): per-write embedding
    # made the entity phase crawl (5-30s per step) — rows must appear in the
    # app fast, vectors follow in one background batch after the import.
    with db.defer_embeddings():
        summary = import_manifest(
            client,
            manifest_path,
            str(package_path),
            ingest_mode=ingest_mode,
            root_parent_id=request.parent_id,
            on_progress=on_progress,
        )
    db.flush_deferred_embeddings()
    for warning in summary.warnings:
        logger.warning("manifest import: %s", warning)
    # SEEN, not just created: a re-drop of an already-imported corpus must
    # REPAIR it (stamp pathless pages, queue their thumbnails) instead of
    # skipping everything and returning empty (2026-08-17 live: a failed
    # delete + idempotent skip made the second drop a silent no-op).
    docs = [
        doc
        for doc_id in summary.seen_document_ids
        if (doc := db.get(Document, doc_id)) is not None
    ]
    # ENGINE-RECORDED source paths (#4230 contract): the routes rightly
    # refuse client-supplied absolute paths, so linked pages arrive pathless
    # — and pathless means no thumbnails (2026-08-17 first live drop). This
    # is the engine, holding the db, recording a path it verified against
    # the SAME ingest authority plain link-ingest uses — exactly the "path
    # the engine itself wrote at ingest" the serving allowlist trusts.
    from fichero_server.importers.manifest_import import preferred_image
    from fichero_server.security.path_security import is_allowed_ingest_path

    drop_root = Path(request.path).expanduser()
    for doc in docs:
        if doc.path:
            continue
        # FIRST authority: the dropped folder itself. The request already
        # passed _validate_ingest_path for it, and the staging convention
        # puts each page's image (a symlink) right there — so the stamp
        # cannot be defeated by unresolvable security-scoped bookmarks for
        # the EXTERNAL source tree (2026-08-18 live: every bookmark for
        # ~/code/marshall_diaries failed to resolve in the engine process
        # and all 153 stamps declined).
        source: str | None = None
        in_drop = next(
            (c for c in sorted(drop_root.glob(f"{doc.name}.*"))
             if c.is_file() and not _is_sidecar_like(c)),
            None,
        )
        if in_drop is not None:
            source = str(in_drop)
        else:
            image = preferred_image({"images": (doc.metadata or {}).get("images") or []})
            candidate = image.get("source_path") if image else None
            if candidate and Path(str(candidate)).is_file() and is_allowed_ingest_path(candidate):
                source = str(candidate)
        if source:
            doc.path = source
            db.save(doc)
    # A manifest node's ``date`` makes the page DATED on arrival (2026-08-19:
    # 125/157 dated pages in a staged diary imported with date_original=None —
    # the date rode only in metadata). Same parser/columns/precedence as the
    # .iffy.json sidecar path, provenance recorded as "manifest".
    from fichero_server.importers.ingest import apply_import_date

    dated = 0
    for doc in docs:
        if apply_import_date(doc, (doc.metadata or {}).get("date"), source="manifest"):
            db.save(doc)
            dated += 1
    if dated:
        logger.info("Manifest folder import: dated %d documents on arrival", dated)

    # RENDITION ROWS. The importer speaks HTTP and there is no rendition write
    # route, so a corpus import used to leave its variants as a metadata blob:
    # one displayable path and nothing else — no swipe between renditions, no
    # record of which tool made which pass, nowhere for a crop's geometry to
    # live. This is the engine, holding the db, for the same reason the two
    # blocks above are.
    from fichero_server.importers.manifest_renditions import attach_renditions

    rendition_count, _refusals = attach_renditions(docs, db)
    if rendition_count:
        logger.info(
            "Manifest folder import: wrote %d rendition rows", rendition_count
        )

    # A LINKED page with no path renders no thumbnail and opens to nothing —
    # an unshippable outcome, and one that has happened live (2026-08-18: every
    # security-scoped bookmark for the source tree failed to resolve and all
    # 153 stamps declined). Fail loudly, naming the cause, rather than handing
    # back a library of blank pages. A re-drop repairs, so this is recoverable.
    from fichero_server.models import DocType as _DocType

    pathless = [
        doc for doc in docs if doc.doc_type == _DocType.page and not doc.path
    ]
    if pathless:
        raise HTTPException(
            status_code=500,
            detail=(
                f"Import left {len(pathless)} of {len(docs)} pages with no file "
                "path, so they would render blank. The engine could not verify "
                "the source files — usually the folder grant does not cover "
                f"where the images actually live (e.g. {_first_image_hint(pathless[0])}). "
                "Grant access to that location and drop the folder again; the "
                "import is idempotent and will repair in place."
            ),
        )

    # Entity-merge PROPOSALS, written where they can be reviewed. Alias data
    # says some entities already in the library are one entity; nothing merges
    # on an import, so the rows land as an artifact on the corpus root for a
    # person (or a later checker) to judge. Strictly additive and isolated:
    # a failure here must never cost a completed import.
    if summary.alias_merge_proposals or summary.alias_ambiguous:
        try:
            _write_merge_proposals(db, docs, summary)
        except Exception:
            logger.exception("Could not write entity-merge proposals")

    queue_derivatives(docs, library_path=package_path, db=db)
    logger.info(
        "Manifest folder import: %s -> %d documents, %d entities, %d skipped",
        manifest_path,
        summary.documents_created,
        summary.entities_created,
        summary.documents_skipped,
    )
    return docs


def _first_image_hint(document) -> str:
    """A concrete path from a pathless document, for the error message."""
    from fichero_server.importers.manifest_import import preferred_image

    images = (document.metadata or {}).get("images") or []
    image = preferred_image({"images": images})
    return str(image.get("source_path")) if image else "an unrecorded location"


def _convert_legacy_10_archive(path: Path) -> Path | None:
    """Convert a dropped Fichero 1.0 archive to a canonical manifest.

    Returns the manifest path (in a temp dir — never inside the archive, which
    holds the only copy of the corpus), or ``None`` when this is not a 1.0
    archive. A conversion failure is logged and returns ``None`` so the drop
    degrades to plain ingest rather than failing outright.
    """
    from fichero_server.importers import legacy_10_archive as legacy

    try:
        if not legacy.looks_like_legacy_archive(path):
            return None
        scan = legacy.scan_archives([path], corpus_name=path.name)
        if not scan.folders:
            return None
        out = Path(tempfile.mkdtemp(prefix="fichero10-import-")) / "manifest.jsonl"
        nodes = legacy.write_manifest(scan, out)
    except Exception:
        logger.exception("Fichero 1.0 conversion failed for %s", path)
        return None
    logger.info(
        "Fichero 1.0 archive %s -> %d nodes (%d folders, %d pages, "
        "%d segment strips deferred)",
        path,
        nodes,
        len(scan.folders),
        scan.page_count,
        scan.segment_count,
    )
    return out


def _write_merge_proposals(db: Database, docs: list, summary) -> None:
    """Put the merge proposals on the corpus root as a reviewable artifact."""
    from fichero_server.models import Artifact, DocType

    root = next(
        (d for d in docs if d.doc_type == DocType.folder and d.parent_id is None),
        None,
    ) or next((d for d in docs if d.doc_type == DocType.folder), None)
    if root is None:
        return
    proposals = summary.alias_merge_proposals
    ambiguous = summary.alias_ambiguous
    lines = [
        f"# Entity merge proposals ({len(proposals)})",
        "",
        "Proposed from aliases the source archive recorded. NOTHING HAS BEEN "
        "MERGED — each row needs a decision.",
        "",
    ]
    for row in proposals[:500]:
        lines.append(
            f"- **{row['absorbed_name']}** -> **{row['absorber_name']}** "
            f"({row['entity_type']}, basis: {row['basis']})"
        )
    if ambiguous:
        lines += [
            "",
            f"## Ambiguous, refused ({len(ambiguous)})",
            "",
            "An alias claimed by more than one canonical. Merging these needs a "
            "human choice; the importer will not guess.",
            "",
        ]
        for row in ambiguous[:200]:
            lines.append(
                f"- `{row['alias']}` claimed by {', '.join(row['canonicals'])}"
            )
    content = "\n".join(lines) + "\n"
    data = {
        "proposals": proposals,
        "ambiguous": ambiguous,
        "applied": False,
        "source": "alias",
    }
    existing = [
        a
        for a in db.query(Artifact, document_id=root.id)
        if a.artifact_type == "entity_merge_proposals"
    ]
    if existing:
        artifact = existing[0]
        artifact.content = content
        artifact.data = data
        db.save(artifact)
        return
    db.save(
        Artifact(
            document_id=root.id,
            artifact_type="entity_merge_proposals",
            content=content,
            data=data,
            provider="manifest-importer",
            step_name="alias_resolution",
        )
    )


def import_folder_impl(
    db: Database,
    request: IngestFolderRequest,
    package_path: Path,
    on_progress=None,
    on_document=None,
    should_cancel=None,
    ctx: "ActionContext | None" = None,
    interchange_report: "dict | None" = None,
) -> list[Document]:
    """Validate + synchronously ingest a folder. Returns the created Documents.

    The ``POST /folder`` route runs this in a BackgroundTask (returning a
    task_id); the ``import.folder`` action runs it synchronously so it can audit
    the created doc ids. Both share this one validated ingest.

    ``on_progress(current, total)`` fires after every file (advance a progress
    bar); ``on_document(doc)`` fires once per successfully ingested file so the
    route can emit a per-file ``document.created`` change event and the sidebar
    populates incrementally (#4065 — folder-of-folders no longer shows a
    blocking spinner until the whole import finishes).
    """
    from fichero_server.importers.ingest import ingest_folder as do_ingest, IngestMode

    path = Path(request.path)
    _validate_ingest_path(request.path)
    if not path.exists():
        raise HTTPException(status_code=400, detail=f"Path not found: {request.path}")
    if path.is_symlink():
        raise HTTPException(status_code=400, detail=f"Refusing to ingest symlinked folder: {request.path}")
    if not path.is_dir():
        raise HTTPException(status_code=400, detail=f"Not a directory: {request.path}")
    # Every branch below (corpus, 1.0 archive, plain folder) lands where the import names, else
    # in the project's Sources folder (#5413).
    request = request.model_copy(update={"parent_id": import_parent_id(db, request.parent_id)})

    # A folder carrying manifest.jsonl is a CORPUS, not a pile of files —
    # route it through the manifest importer (Daniel 2026-08-17: "is there a
    # way in UX to do it. if not, that's priority"). Same importer as the
    # CLI's import-manifest; a plain folder is untouched by this branch.
    manifest_path = path / "manifest.jsonl"
    if manifest_path.is_file():
        return _import_manifest_folder(
            db, manifest_path, request, package_path, on_progress=on_progress
        )

    # A dropped FICHERO 1.0 archive carries no manifest.jsonl — its manifests
    # are `assets/manifests/documents_manifest.jsonl`, one per document folder,
    # several levels down. Without this branch the drop falls through to plain
    # file ingest, which would import every rendition copy and every .txt as a
    # sibling document (~2,700 junk nodes per document folder). Convert to the
    # canonical format first, then take the same path a corpus drop takes.
    legacy_manifest = _convert_legacy_10_archive(path)
    if legacy_manifest is not None:
        return _import_manifest_folder(
            db, legacy_manifest, request, package_path, on_progress=on_progress
        )

    indexing = request.mode == "index"
    mode = IngestMode.LINK if indexing else IngestMode(request.mode) if request.mode else (
        IngestMode.COPY if request.copy_mode else IngestMode.LINK
    )
    # #5132: layout files paired with their images become PASSES on those images, not
    # text documents of raw XML. Paired only with an action context to write the pass as.
    plan = _interchange_plan(path, request.recursive) if ctx is not None else None
    docs = do_ingest(
        path,
        mode=mode,
        parent_id=request.parent_id,
        recursive=request.recursive,
        extract_text=request.extract_text,
        auto_embed=request.auto_embed,
        on_progress=on_progress,
        on_document=on_document,
        should_cancel=should_cancel,
        db=db,
        package_path=package_path,
        skip_paths=(set(plan.pairs) | set(plan.pages)) if plan else None,
        # Each batch's jobs are written in the transaction that saves its pages (#6829).
        on_saved=lambda saved: queue_derivatives(saved, library_path=package_path, db=db),
    )
    if plan is not None:
        read: list[tuple[Path, str, str]] = []
        report = _import_paired_layout(db, docs, plan, ctx, read=read, ground_truth=request.ground_truth)
        if interchange_report is not None:
            interchange_report.update(report)
        if indexing:
            from fichero_server import sync_folder

            sync_folder.adopt(db, path.resolve(), read)
    not_arranged = _arrange_new_folders(db, docs, request.parent_id, ctx)
    if not_arranged and interchange_report is not None:
        interchange_report["not_arranged"] = not_arranged
    return docs


def _arrange_new_folders(
    db: Database, docs: list[Document], destination_id: str | None, ctx: "ActionContext | None"
) -> dict[str, str]:
    """Lay each folder this import filled out on its canvas, as filed (#5585,
    `library.canvas.arranged-at-import`): a new box opened every page "not placed".

    Each folder from the import (the files' folders and theirs, up to the destination, which is
    not new) with NO saved layout gets the one arrange action (`canvas.arrange`, the route the app
    and agents use): its children in folder order (`sort_order`, then name, as the canvas picture
    files them), on a grid, under the app's card ids (`doc:<id>`). A folder someone has already
    laid out is never touched. A failed arrangement is not the import's failure (the files are
    in): it is returned, folder id -> why, and the action's result carries it as `not_arranged`.
    """
    from fichero_server.api.routes.interpretation.canvas import _load_canvas_layout, arrange_impl

    folder_ids: list[str] = []
    for start in dict.fromkeys(d.parent_id for d in docs if d.parent_id):
        folder_id = start
        while folder_id and folder_id != destination_id and folder_id not in folder_ids:
            folder_ids.append(folder_id)
            parent = db.get(Document, folder_id)
            folder_id = parent.parent_id if parent is not None else None
    not_arranged: dict[str, str] = {}
    for folder_id in folder_ids:
        try:
            if _load_canvas_layout(db, folder_id):
                continue
            children = sorted(
                (d for d in db.query(Document, parent_id=folder_id) if d.deleted_at is None),
                key=lambda d: (d.sort_order or 0, d.name or ""),
            )
            if not children:
                continue
            node_ids = [f"doc:{d.id}" for d in children]
            if ctx is None:  # a direct call with no audited caller: the action's own impl
                arrange_impl(db, folder_id, node_ids, "grid")
            else:
                registry.invoke(
                    db, "canvas.arrange", {"folder_id": folder_id, "node_ids": node_ids, "strategy": "grid"}, ctx
                )
        except Exception as exc:
            logger.exception("Could not arrange folder %s on its canvas after import", folder_id)
            not_arranged[folder_id] = str(exc) or type(exc).__name__
    return not_arranged


def _interchange_plan(folder: Path, recursive: bool):
    from fichero_server.importers.ingest import _is_sidecar_file, discover_files
    from fichero_server.importers.interchange_pairing import plan_pairs

    files = [p.resolve() for p in discover_files(folder, recursive=recursive) if not _is_sidecar_file(p)]
    return plan_pairs(files)


def _import_paired_layout(
    db: Database, docs: list[Document], plan, ctx: "ActionContext",
    by_source: "dict[str, Document] | None" = None,
    read: "list[tuple[Path, str, str]] | None" = None,
    ground_truth: bool = False,
) -> dict:
    """Write each paired layout file as a pass on its image's document (#5132).

    Through `format.import`, the audited action the one-file menu import uses, so a pass
    from a folder is the same record as a pass from the menu: undoable, attributed, its
    re-import recognised. A pair that fails is reported BY NAME with the engine's reason
    and the folder goes on -- one bad file must not undo the rest. ``read`` collects
    (layout file, document id, format) for each file that became one document's pass whole,
    for an adopted folder to write back into (#4952).
    """
    # An UPLOADED set (`POST /api/documents/import-batch`) records no source path -- the temp
    # folder is never provenance -- so its caller hands the image -> document map in.
    by_source = by_source if by_source is not None else {
        str(Path(d.metadata.get("source_path")).resolve()): d
        for d in docs
        if isinstance(d.metadata, dict) and d.metadata.get("source_path")
    }
    imported: list[str] = []
    failed: dict[str, str] = {}
    for layout, image in sorted(plan.pairs.items()):
        document = by_source.get(str(image))
        if document is None:
            failed[layout.name] = (
                f"its image {image.name} was not imported in this run (already in the library, "
                "or it failed)"
            )
            continue
        try:
            registry.invoke(
                db,
                "format.import",
                {"document_id": document.id, "path": str(layout), "format": plan.formats[layout],
                 "ground_truth": ground_truth},
                ctx,
            )
            imported.append(layout.name)
            if read is not None:
                read.append((layout, document.id, plan.formats[layout]))
        except HTTPException as exc:
            failed[layout.name] = str(exc.detail)
        except Exception as exc:  # noqa: BLE001 -- reported by name; the folder goes on
            failed[layout.name] = f"{type(exc).__name__}: {exc}"
    # A multi-page file (TEI, #5143): each image gets the pages that name it, as ONE pass.
    for layout, by_image in sorted(plan.pages.items()):
        for image, numbers in sorted(by_image.items()):
            label = f"{layout.name} pages {', '.join(map(str, numbers))} -> {image.name}"
            document = by_source.get(str(image))
            if document is None:
                failed[label] = (
                    f"its image {image.name} was not imported in this run (already in the library, "
                    "or it failed)"
                )
                continue
            try:
                registry.invoke(
                    db,
                    "format.import",
                    {"document_id": document.id, "path": str(layout), "format": "tei", "pages": numbers,
                     "ground_truth": ground_truth},
                    ctx,
                )
                imported.append(label)
            except HTTPException as exc:
                failed[label] = str(exc.detail)
            except Exception as exc:  # noqa: BLE001 -- reported by name; the folder goes on
                failed[label] = f"{type(exc).__name__}: {exc}"
    unpaired = {layout.name: why for layout, why in plan.unpaired.items()}
    for name, why in {**unpaired, **failed}.items():
        logger.warning("layout file %s did not become a pass: %s", name, why)
    return {"imported_as_passes": imported, "not_imported": failed, "unpaired": unpaired}


def _nothing_was_imported(task: dict, doc_ids: list[str]) -> bool:
    """True when files were refused and not one file or pass went in (#5140).

    A partly failed folder stays ``completed``: its ``failed``/``failures``
    and pairing report name what was left out, and the app already shows
    them. Only an import that refused everything it was given is ``failed``.
    """
    if not task.get("failed"):
        return False
    refused = {f.get("document_id") for f in task.get("failures") or []}
    imported = [d for d in doc_ids if d not in refused]
    return not imported and not task.get("imported_as_passes")


def _refusal_summary(task: dict) -> str:
    """One line naming each refused file and why, for the task's ``error``."""
    reasons = [
        f"{Path(str(f.get('path') or '')).name}: {f.get('error')}"
        for f in task.get("failures") or []
    ]
    reasons += [f"{name}: {why}" for name, why in (task.get("not_imported") or {}).items()]
    return f"Nothing was imported; {task['failed']} file(s) refused: " + "; ".join(reasons)


# Routes


@router.post("/file")
async def ingest_file(
    request: IngestFileRequest,
    http_request: Request,
    db: Database = Depends(get_library_database_for_write),
    x_fichero_library_path: str = Depends(require_library_path),
) -> Document:
    """
    Ingest a single file into the library.

    Returns the created Document immediately.
    """
    _require_ingest_owner(http_request)
    result = await asyncio.to_thread(
        registry.invoke,
        db,
        "import.file",
        request.model_dump(mode="json"),
        _ingest_action_context(http_request, x_fichero_library_path),
    )
    return Document.model_validate(result.result)


class IngestFilesRequest(BaseModel):
    """Several files dropped together (#5220): ingested as ONE set so layout files pair."""

    paths: list[str]
    parent_id: Optional[str] = None
    mode: Literal["link", "copy", "move"] | None = None
    extract_text: bool = True
    auto_embed: bool = False


class IngestFilesResponse(BaseModel):
    documents: list[Document]
    imported_as_passes: list[str] = []
    not_imported: dict[str, str] = {}
    unpaired: dict[str, str] = {}


@router.post("/files")
async def ingest_files(
    request: IngestFilesRequest,
    http_request: Request,
    db: Database = Depends(get_library_database_for_write),
    x_fichero_library_path: str = Depends(require_library_path),
) -> IngestFilesResponse:
    """Ingest several files as one set: a layout file (PAGE, ALTO, hOCR, TEI, .box, a .txt
    beside its image) that pairs with an image in the set becomes a PASS on that image, never a
    document of its own -- the same pairing and report a folder drop gets (#5132, #5220).

    Before this, a drop of loose files went to /file one by one, the engine never saw the image
    and its layout together, and every .xml landed as a raw text document beside its image.
    """
    _require_ingest_owner(http_request)
    if not request.paths:
        raise HTTPException(status_code=400, detail="No files given")
    files: list[Path] = []
    for raw in request.paths:
        _validate_ingest_path(raw)
        path = Path(raw)
        if path.is_symlink():
            raise HTTPException(status_code=400, detail=f"Refusing to ingest a symlinked file: {raw}")
        if path.is_dir():
            raise HTTPException(status_code=400, detail=folder_is_not_a_file(path.name))
        if not path.is_file():
            raise HTTPException(status_code=400, detail=f"Not a file: {raw}")
        files.append(path.resolve())

    def run() -> IngestFilesResponse:
        ctx = _ingest_action_context(http_request, x_fichero_library_path)
        docs, report = import_file_set(db, files, ctx, parent_id=request.parent_id, mode=request.mode,
                                       extract_text=request.extract_text, auto_embed=request.auto_embed)
        return IngestFilesResponse(documents=docs, **report)

    return await asyncio.to_thread(run)


def _twin_images_reason(image_name: str, count: int) -> str:
    return f"{count} images in the drop are named {image_name!r}: imported as an ordinary file, paired with none of them"


def import_file_set(
    db: Database, files: list[Path], ctx: "ActionContext", *, parent_id: str | None = None,
    mode: str | None = None, extract_text: bool = True, auto_embed: bool = False,
    parent_of: "dict[Path, str] | None" = None,
    staged: "dict[Path, Path] | None" = None, same_named: "dict[Path, int] | None" = None,
) -> tuple[list[Document], dict]:
    """Import files that arrived TOGETHER as one set (#5220): a layout file that pairs with an image
    in the set becomes a pass on it, as in a folder import. The one path for a drop of files, for
    uploaded files (#7241) and for files arriving in a synced folder (#4952,
    `source.sync.one-import-path`). `parent_of`: a file's own place in the project where it is not
    `parent_id` (a synced folder's arrivals land in the project folder of the folder they were put
    in, #5495).

    `staged` (uploads): a listed path -> the uploaded temp file holding its bytes. Such a file is
    imported through `import.upload_file` under the listed path's name, and a refused one is
    reported in `failed` rather than raised; the report then also carries `failed`. `same_named`:
    a listed image path -> how many uploads carry its name; a layout file that paired with it pairs
    with none of them."""
    from fichero_server.importers.interchange_pairing import plan_pairs

    plan = plan_pairs(files)
    for layout, image in [(layout, image) for layout, image in plan.pairs.items() if image in (same_named or {})]:
        del plan.pairs[layout]
        plan.formats.pop(layout, None)
        plan.unpaired[layout] = _twin_images_reason(image.name, same_named[image])
    for layout in [layout for layout, by_image in plan.pages.items() if set(same_named or {}) & set(by_image)]:
        image = next(iter(set(same_named) & set(plan.pages.pop(layout))))
        plan.formats.pop(layout, None)
        plan.unpaired[layout] = _twin_images_reason(image.name, same_named[image])
    paired = set(plan.pairs) | set(plan.pages)
    docs: list[Document] = []
    by_source: dict[str, Document] = {}
    failed: dict[str, str] = {}
    for path in files:
        if path in paired:
            continue
        place = (parent_of or {}).get(path, parent_id)
        try:
            if staged is not None:
                result = registry.invoke(
                    db, "import.upload_file",
                    {"path": str(staged[path]), "original_filename": path.name, "parent_id": place}, ctx,
                )
            else:
                result = registry.invoke(
                    db,
                    "import.file",
                    {
                        "path": str(path),
                        "parent_id": place,
                        "copy_mode": mode == "copy",
                        "mode": mode,
                        "extract_text": extract_text,
                        "auto_embed": auto_embed,
                    },
                    ctx,
                )
        except HTTPException as exc:
            if staged is None:
                raise
            failed[path.name] = str(exc.detail)
            continue
        document = Document.model_validate(result.result)
        if staged is None and "pages_without_image" in (document.metadata or {}):
            # Not left as an ordinary file: it became a document of its pages (#5143).
            plan.unpaired.pop(path, None)
        docs.append(document)
        by_source[str(path)] = document
    report = _import_paired_layout(db, docs, plan, ctx, by_source=by_source if staged is not None else None)
    if staged is not None:
        report["failed"] = failed
    return docs, report


@router.post("/folder")
async def ingest_folder(
    request: IngestFolderRequest,
    background_tasks: BackgroundTasks,
    http_request: Request,
    db: Database = Depends(get_library_database_for_write),
    x_fichero_library_path: str = Depends(require_library_path),
) -> IngestTaskResponse:
    """
    Ingest a folder into the library.

    Returns immediately with a task_id. Use /status/{task_id} to check progress.
    """
    from fichero_server.importers import interrupted_import  # lazy (#3950)

    _require_ingest_owner(http_request)
    path = Path(request.path)
    _validate_ingest_path(request.path)
    if not path.exists():
        raise HTTPException(status_code=400, detail=f"Path not found: {request.path}")
    if path.is_symlink():
        raise HTTPException(status_code=400, detail=f"Refusing to ingest symlinked folder: {request.path}")

    if not path.is_dir():
        raise HTTPException(status_code=400, detail=f"Not a directory: {request.path}")

    folder_id = _make_destination_folder(db, request, path, http_request, x_fichero_library_path)

    # Create task
    task_id = uuid4().hex[:12]
    _tasks[task_id] = {
        "status": "pending",
        "path": str(path),
        "progress": 0.0,
        "total": 0,
        "processed": 0,
        "error": None,
        "document_ids": [],
        "failed": 0,
        "failures": [],
        "files_per_second": 0.0,
        "imported_as_passes": [],
        "not_imported": {},
        "unpaired": {},
        "folder_id": folder_id,
        "cancel_requested": False,
        "library_path": x_fichero_library_path,
    }
    _prune_tasks()

    # Background ingest (capture db and package_path for use in background task)
    def do_background_ingest():
        # Everything — INCLUDING the database acquisition — inside the try
        # (2026-08-09 wedge 4.8): `get_database` raises on migration/seed
        # failure, and when it did the task dict froze at "pending" forever
        # while the app polled /status indefinitely. Every exit path now
        # lands in a terminal task state.
        bg_db = None

        import_row: str | None = None

        def on_progress(current: int, total: int, fetching: float = 0.0):
            if import_row is not None and bg_db is not None:
                interrupted_import.record_progress(bg_db, import_row, current, total)
            # fetching: the share of the current file's slot while it comes down from Box or iCloud (#6248)
            _tasks[task_id]["processed"] = current
            _tasks[task_id]["total"] = total
            _tasks[task_id]["progress"] = (current + fetching) / total if total > 0 else 1.0
            elapsed = time.monotonic() - _tasks[task_id]["started_at"]
            _tasks[task_id]["files_per_second"] = current / elapsed if elapsed > 0 else 0.0

        # Progressive sidebar population (#4065): for each successfully ingested
        # document, accumulate its id in the task's running ``document_ids``
        # (so a status poll returns the growing list, not an empty one until
        # completion) AND emit a per-file ``document.created`` change event so
        # the DocumentStore's change stream patches the sidebar incrementally
        # — the spinner stops being the only signal and items appear as they
        # land. Completion is still signalled explicitly below + by the
        # action's trailing bulk event, so a lost per-file event is recovered
        # at the end (#4067).
        def on_document(doc):
            try:
                _tasks[task_id]["document_ids"].append(doc.id)
            except Exception:  # pragma: no cover - defensive
                pass
            if doc.status == Status.failed:
                metadata = doc.metadata or {}
                error = str(
                    metadata.get("ingest_error")
                    or metadata.get("text_extraction_error")
                    or "Import failed"
                )
                _tasks[task_id]["failed"] += 1
                _tasks[task_id]["failures"].append(
                    {"path": doc.path or doc.name, "error": error, "document_id": doc.id}
                )
            try:
                from fichero_server.api.change_stream import emit_change

                emit_change(
                    x_fichero_library_path,
                    type="document.created",
                    document_ids=[doc.id],
                    # #4205: lets the client skip fetching documents it cannot
                    # be showing. Omitted rather than defaulted when the
                    # document has no parent_id, because absent means
                    # "unknown", and a wrong "root" would file imported files
                    # at the top level.
                    document_parents=({doc.id: doc.parent_id} if doc.parent_id else {}),
                    actor=actor_from_request(http_request),
                    origin_window=getattr(http_request.state, "origin_window", None),
                    origin_user=actor_from_request(http_request),
                )
            except Exception as exc:  # pragma: no cover - best-effort
                logger.debug("per-file emit_change failed (ignored): %s", exc)

        try:
            _tasks[task_id]["started_at"] = time.monotonic()
            # Fresh handle for the background thread, not the request-scoped
            # one — avoids stale/contended connection state on long folder
            # ingests (#1216). Inside the try, see above.
            bg_db = db_manager.get_database(x_fichero_library_path)
            import_row = interrupted_import.begin(bg_db, request.model_dump(mode="json"))
            if not _tasks[task_id]["cancel_requested"]:
                _tasks[task_id]["status"] = "running"
                logger.info("ingest.task task_id=%s status=running path=%s", task_id, path)
            # Route through the shared impl so the background task and the
            # audited ``import.folder`` action ingest via the SAME code path.
            result = registry.invoke(
                bg_db,
                "import.folder",
                request.model_dump(mode="json"),
                _ingest_action_context(
                    http_request,
                    x_fichero_library_path,
                    on_progress=on_progress,
                    on_document=on_document,
                    should_cancel=lambda: _tasks[task_id]["cancel_requested"],
                ),
            )
            doc_ids = result.result["document_ids"]
            _tasks[task_id]["folder_id"] = result.result.get("folder_id") or _tasks[task_id]["folder_id"]
            interchange = result.result.get("interchange") or {}
            for key in ("imported_as_passes", "not_imported", "unpaired"):
                if interchange.get(key):
                    _tasks[task_id][key] = interchange[key]
            cancelled = _tasks[task_id]["cancel_requested"]
            if cancelled:
                _tasks[task_id]["status"] = "cancelled"
            elif _nothing_was_imported(_tasks[task_id], doc_ids):
                # #5140: every file was refused (e.g. scans over the pixel
                # cap) -- "completed" told the app and the CLI the folder
                # went in when nothing did.
                _tasks[task_id]["status"] = "failed"
                _tasks[task_id]["error"] = _refusal_summary(_tasks[task_id])
            else:
                _tasks[task_id]["status"] = "completed"
            _tasks[task_id]["finished_at"] = time.monotonic()
            if not cancelled:
                _tasks[task_id]["progress"] = 1.0
            _tasks[task_id]["document_ids"] = list(
                dict.fromkeys(_tasks[task_id]["document_ids"] + doc_ids)
            )
            interrupted_import.end(
                bg_db, import_row, "done" if _tasks[task_id]["status"] == "completed" else _tasks[task_id]["status"],
                _tasks[task_id]["error"],
            )
            logger.info(
                "ingest.task task_id=%s status=%s path=%s files=%d",
                task_id, _tasks[task_id]["status"], path, len(doc_ids),
            )
        except BaseException as e:  # noqa: BLE001 — a dying worker THREAD must
            # still leave a terminal, pollable state (2026-08-09 wedge 4.9):
            # `except Exception` let MemoryError/SystemExit escape and the app
            # polled a permanently-"running" task. Re-raise the interpreter's
            # own exits after recording.
            _tasks[task_id]["status"] = "failed"
            _tasks[task_id]["finished_at"] = time.monotonic()
            _tasks[task_id]["error"] = str(e) or type(e).__name__
            if bg_db is not None and import_row is not None:
                interrupted_import.end(bg_db, import_row, "failed", _tasks[task_id]["error"])
            logger.error(f"Folder ingest failed: {path}: {e!r}")
            if not isinstance(e, Exception):
                raise

    background_tasks.add_task(do_background_ingest)

    return IngestTaskResponse(
        task_id=task_id,
        status="pending",
        path=str(path),
        folder_id=folder_id,
    )


def _make_destination_folder(
    db: Database, request: IngestFolderRequest, path: Path, http_request: Request, library_path: str
) -> str | None:
    """Create the folder a plain folder import fills, and announce it, before the route answers (#7066): the app shows
    its row at once and the import then fills it. The import finds this same row (``ensure_folder_document``). A
    corpus (manifest.jsonl) or a 1.0 archive builds its own folders, so it gets none here."""
    from fichero_server.importers import legacy_10_archive
    from fichero_server.importers.ingest import ensure_folder_document

    if (path / "manifest.jsonl").is_file() or legacy_10_archive.looks_like_legacy_archive(path):
        return None
    folder_doc, made = ensure_folder_document(db, path.resolve(), import_parent_id(db, request.parent_id))
    if made:
        from fichero_server.api.change_stream import emit_change

        emit_change(
            library_path,
            type="document.created",
            document_ids=[folder_doc.id],
            document_parents={folder_doc.id: folder_doc.parent_id} if folder_doc.parent_id else {},
            actor=actor_from_request(http_request),
            origin_window=getattr(http_request.state, "origin_window", None),
            origin_user=actor_from_request(http_request),
        )
    return folder_doc.id


class XlsxIngestRequest(BaseModel):
    """Request model for XLSX spreadsheet import."""

    path: str
    column_map: Optional[dict[str, str]] = None
    sheet_index: int = 0
    parent_id: Optional[str] = None
    dry_run: bool = True


class XlsxIngestResponse(BaseModel):
    """Response for XLSX import — preview or created documents."""

    records: list[dict] = []
    document_ids: list[str] = []
    count: int
    errors: list[str] = []
    dry_run: bool


def import_xlsx_impl(db: Database, request: XlsxIngestRequest) -> XlsxIngestResponse:
    """Read an .xlsx spreadsheet; on ``dry_run=False`` create one Document per row.

    Extracted from the ``POST /xlsx`` route so the route and the ``import.xlsx``
    action share the SAME parse-and-create logic. A ``dry_run`` call mutates
    nothing — it only returns the parsed records for inspection.
    """
    from fichero_server.loaders.xlsx_reader import read_xlsx_records
    from fichero_server.models import DocType, FileType, Status

    path = Path(request.path)
    _validate_ingest_path(request.path)
    if not path.exists():
        raise HTTPException(status_code=400, detail=f"File not found: {request.path}")
    if not path.is_file():
        raise HTTPException(status_code=400, detail=f"Not a file: {request.path}")
    if path.suffix.lower() not in {".xlsx", ".xls", ".ods"}:
        raise HTTPException(status_code=400, detail=f"Not a spreadsheet file: {path.name}")

    try:
        records = read_xlsx_records(
            path,
            column_map=request.column_map,
            sheet_index=request.sheet_index,
        )
    except (ValueError, Exception) as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    if request.dry_run:
        return XlsxIngestResponse(
            records=records,
            count=len(records),
            dry_run=True,
        )

    # Non-dry-run: create one Document per row, where the import names, else in Sources (#5413)
    from fichero_server.models import Document
    parent_id = import_parent_id(db, request.parent_id)
    errors: list[str] = []
    doc_ids: list[str] = []

    for i, rec in enumerate(records):
        # Derive a name: prefer mapped "name" field, else first non-underscore value
        name = rec.get("name") or rec.get("titulo") or rec.get("title") or rec.get("nombre")
        if not name:
            name = next((v for k, v in rec.items() if not k.startswith("_") and v), None)
        if not name:
            errors.append(f"Row {i + 1}: could not determine a name; skipped")
            continue

        doc = Document(
            name=str(name),
            doc_type=DocType.file,
            file_type=FileType.spreadsheet,
            parent_id=parent_id,
            metadata={**rec, "xlsx_source": path.name, "xlsx_sheet_index": request.sheet_index},
            status=Status.completed,
        )
        try:
            db.save(doc)
            doc_ids.append(doc.id)
        except Exception as exc:
            errors.append(f"Row {i + 1} ({name!r}): {exc}")

    return XlsxIngestResponse(
        records=records,
        document_ids=doc_ids,
        count=len(doc_ids),
        errors=errors,
        dry_run=False,
    )


@router.post(
    "/xlsx",
    responses={403: {"model": ErrorDetail, "description": "Owner access required for server-path ingest."}},
)
async def ingest_xlsx(
    request: XlsxIngestRequest,
    http_request: Request,
    db: Database = Depends(get_library_database_for_write),
    x_fichero_library_path: str = Depends(require_library_path),
) -> XlsxIngestResponse:
    """
    Read an .xlsx spreadsheet and return its rows as structured records.

    Each data row becomes a dict keyed by column header (or by *column_map*
    when supplied).  Columns without a mapping go into ``_unmapped``.

    With ``dry_run=true`` (default) the records are returned for inspection
    and nothing is written to the library.  With ``dry_run=false``, one
    Document is created per row; the ``name`` field (or the first mapped
    field) is used as the document name.
    """
    _require_ingest_owner(http_request)
    result = registry.invoke(
        db,
        "import.xlsx",
        request.model_dump(mode="json"),
        _ingest_action_context(http_request, x_fichero_library_path),
    )
    return XlsxIngestResponse.model_validate(result.result)


@router.get("/status/{task_id}")
async def get_ingest_status(
    task_id: str,
    x_fichero_library_path: str = Depends(require_library_path),
) -> IngestTaskStatus:
    """Get status of an ingest task."""
    _prune_tasks()
    if task_id not in _tasks:
        raise HTTPException(status_code=404, detail=f"Task not found: {task_id}")

    task = _tasks[task_id]
    if task["library_path"] != x_fichero_library_path:
        raise HTTPException(status_code=404, detail=f"Task not found: {task_id}")
    in_icloud = None
    if task["status"] == "completed" and task.get("document_ids"):
        # An import from iCloud: the same warning and offer as Ready's (#5669).
        from fichero_server.db.manager import db_manager
        from fichero_server.importers.keep_a_copy import summary

        if "in_icloud" not in task:
            task["in_icloud"] = await asyncio.to_thread(
                summary, db_manager.get_database(x_fichero_library_path), set(task["document_ids"]))
        in_icloud = task["in_icloud"]
    return IngestTaskStatus(
        in_icloud=in_icloud,
        task_id=task_id,
        status=task["status"],
        path=task["path"],
        progress=task["progress"],
        total=task["total"],
        processed=task["processed"],
        error=task.get("error"),
        document_ids=task.get("document_ids", []),
        failed=task.get("failed", 0),
        failures=task.get("failures", []),
        files_per_second=task.get("files_per_second", 0.0),
        imported_as_passes=task.get("imported_as_passes", []),
        not_imported=task.get("not_imported", {}),
        unpaired=task.get("unpaired", {}),
        folder_id=task.get("folder_id"),
    )


@router.post("/folder/{task_id}/cancel")
async def cancel_ingest(
    task_id: str,
    http_request: Request,
    x_fichero_library_path: str = Depends(require_library_path),
) -> IngestCancelResponse:
    """Request cancellation between committed files; repeated calls are safe."""
    _require_ingest_owner(http_request)
    task = _tasks.get(task_id)
    if task is None or task["library_path"] != x_fichero_library_path:
        raise HTTPException(status_code=404, detail=f"Task not found: {task_id}")
    if task["status"] not in {"completed", "failed", "cancelled"}:
        task["cancel_requested"] = True
        task["status"] = "cancelling"
    return IngestCancelResponse(task_id=task_id, status=task["status"])


# ---------------------------------------------------------------------------
# Action layer registration (EPIC #1848 / #2014) — IMPORT domain
# ---------------------------------------------------------------------------
#
# Each action WRAPS the proven ``import_*_impl`` above (iterate-not-replace) and
# routes through ``registry.invoke`` — the single audited write path that writes
# the generic ActionAudit + emits the change event. The typed routes above are
# untouched and stay green; the actions are the *additional* uniform path that
# chat tools / App Intents / tests drive via ``POST /api/actions/invoke``.
#
# Undo semantics:
#   * import.file  — creates ONE document, so it inverts to ``document.delete``
#     (the document-domain action) just like ``document.create``. Reversible.
#   * import.folder / import.xlsx — create MANY documents (and, for a folder,
#     possibly a synthesized collection root). There is no single existing
#     action that deletes the whole set, and a folder ingested under an existing
#     parent has no root to cascade-delete, so these are ``undoable=False`` —
#     the audit still records the created ids for forensics / manual cleanup.

from fichero_server.actions.registry import ChangeSpec, action  # noqa: E402


def _invert_import_to_delete(
    before: dict | None, after: dict | None, ctx: ActionContext
) -> tuple[str, dict] | None:
    """Inverse for single-document imports: delete the created document.

    Mirrors ``document.create``'s inverse — the created id lives in ``after``.
    """
    if not after:
        return None
    document_id = after.get("document_id")
    if not document_id:
        return None
    return ("document.delete", {"doc_id": document_id})


@action(
    "import.file",
    IngestFileRequest,
    domains=["document"],
    undoable=True,
    invert=_invert_import_to_delete,
    owner_only=True,  # a server path is the engine owner's (#6325)
    owner_scope="app",
    # atomic=False (2026-08-09): the default atomic=True wrapped the ENTIRE
    # file ingest — text extraction, both PDF parses, every page save, every
    # page embedding, and (before the pre-warm fix) the 19s model load — in
    # ONE transaction holding the DuckDB gate. Every reader (thumbnails,
    # get_children, the loop itself via the storage routes) queued behind one
    # file for minutes. The folder action has been atomic=False for exactly
    # this reason; ingest_file's own writes commit per-step, and the undo
    # inversion (delete the created doc) does not depend on atomicity.
    atomic=False,
)
def _action_import_file(
    db: Database, params: IngestFileRequest, ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    package_path = Path(ctx.library_path) if ctx.library_path else Path(db.path).parent
    kept, checksum = _unchanged_import(db, params)
    if kept is not None:
        # The same file, unchanged, under the same parent: that page, with no new document, run or undo (#6225).
        return kept.model_dump(mode="json"), ChangeSpec(domains=["document"])
    doc = import_file_impl(db, params, package_path, known_checksum=checksum)
    # A TEI, PAGE or ALTO file on its own is a document of its pages (#5143).
    from fichero_server.api.routes.document.format_import import import_file_as_pages

    # Read the file where it now IS: with mode="move" the original path is gone by now, and reading
    # it failed the import after the file had already been moved into the library.
    stored = Path(params.path)
    if not stored.is_file() and doc.path:
        recorded = Path(doc.path)
        stored = recorded if recorded.is_absolute() else package_path / recorded
    import_file_as_pages(db, doc, stored, ctx)
    # Thumbnails and the embedding happen AFTER the row is final, on their own lane (#4225): queued only now, so
    # a file that became a document of its pages is never embedded as its raw XML (2026-10-11, the Genji chapter).
    queue_derivatives([doc], library_path=package_path, db=db)
    _upsert_sidecar_entities(db, [doc], ctx)
    _apply_sidecar_renditions(db, [doc], package_path)
    spec = ChangeSpec(
        domains=["document"],
        target_ids=[doc.id],
        after={"document_id": doc.id},
        emit_type="document.created",
        document_ids=[doc.id],
        # #4205: the document is in hand here, so the client need not fetch it
        # to learn where it belongs. Omitted when parent_id is None — absent
        # means "unknown", never "root".
        document_parents=({doc.id: doc.parent_id} if doc.parent_id else {}),
    )
    return doc.model_dump(mode="json"), spec


def _unchanged_import(db: Database, params: IngestFileRequest) -> tuple[Document | None, str | None]:
    """The page this file already is: same source path, same bytes, same parent (never re-read, #6127), and the
    file's hash, for the import to reuse. A cloud placeholder is left to the import, which refuses it, rather than
    downloaded here to be hashed."""
    from fichero_server.importers.ingest import _file_checksum
    from fichero_server.importers.dataless import dataless_reason

    path = Path(params.path)
    if path.is_symlink() or not path.is_file() or dataless_reason(path) is not None:
        return None, None
    path = path.resolve()
    checksum = _file_checksum(path)
    found = db.unchanged_import(str(path), checksum, import_parent_id(db, params.parent_id))
    return (db.get(Document, found) if found else None), checksum


def _apply_sidecar_renditions(
    db: Database, docs: list[Document], package_path: Path | None = None
) -> None:
    """Attach every ``.renditions.json`` in an import batch (2026-08-20).

    Mirrors ``_upsert_sidecar_entities``: a plain folder drop is
    self-describing per file. Failures are logged, never fatal — the documents
    are already committed by the time this runs.
    """
    from fichero_server.importers.ingest import apply_rendition_sidecars

    try:
        apply_rendition_sidecars(db, docs, package_path=package_path)
    except Exception:  # pragma: no cover - defensive, mirrors entity path
        logger.exception("ingest.renditions: sidecar application failed")


def _upsert_sidecar_entities(db: Database, docs: list[Document], ctx) -> None:
    """Upsert every ``.entities.json`` sidecar in an import batch (2026-08-19).

    Mirrors the transcript/iffy sidecar handling: a plain folder drop is
    self-describing per file, no manifest needed. ONE audited
    ``entity.bulk_upsert`` per import (the per-entity form took 10+ min live),
    page-scoped via ``source_document_ids``, emitting the same bulk
    ``entity.created`` event the manifest path emits. The documents are already
    committed when this runs, so a failure here is logged loudly rather than
    failing the whole import.
    """
    from fichero_server.importers.ingest import entity_sidecar_payload

    # Load-bearing import (#3950 pattern): registers the entity.* actions
    # that registry.invoke below depends on.
    import fichero_server.api.routes.entity.entities  # noqa: F401

    payload = entity_sidecar_payload(docs)
    if not payload:
        return
    try:
        result = registry.invoke(
            db, "entity.bulk_upsert", {"entities": payload}, ctx
        )
        logger.info(
            "ingest.entities sidecars -> %d unique, created=%d reused=%d warnings=%d",
            len(payload),
            len(result.result.get("created_ids") or []),
            len(result.result.get("reused_ids") or []),
            len(result.result.get("warnings") or []),
        )
    except Exception as exc:
        logger.error("Entity sidecar upsert failed (documents already imported): %s", exc)


@action(
    "import.folder",
    IngestFolderRequest,
    domains=["document"],
    undoable=False,
    # A folder is a resumable sequence of committed files/batches. Wrapping the
    # whole import hides every row behind one transaction until the last file.
    atomic=False,
    owner_only=True,
    owner_scope="app",
)
def _action_import_folder(
    db: Database, params: IngestFolderRequest, ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    from fichero_server.importers import interrupted_import  # lazy (#3950)

    # The route ingests in a BackgroundTask; the action ingests SYNCHRONOUSLY so
    # the audit can record the created doc ids in ``after``.
    package_path = Path(ctx.library_path) if ctx.library_path else Path(db.path).parent
    # Forward the route's streaming hooks (#4065) so per-file progress + the
    # ``on_document`` callback fire DURING the ingest, not only at completion.
    # The route and Continue already run this import under their own row; a caller with none (the command line) gets one.
    from fichero_server.execution import jobs

    own_row = None
    if jobs.running_row_of(db, interrupted_import.IMPORT_KIND, str(params.path)) is None:
        own_row = interrupted_import.begin(db, params.model_dump(mode="json"))
    on_progress = ctx.on_progress
    if own_row is not None:
        def on_progress(current: int, total: int, fetching: float = 0.0, _row=own_row) -> None:
            interrupted_import.record_progress(db, _row, current, total)
            if ctx.on_progress is not None:
                ctx.on_progress(current, total, fetching)
    try:
        docs = import_folder_impl(
            db,
            params,
            package_path,
            on_progress=on_progress,
            on_document=ctx.on_document,
            should_cancel=ctx.should_cancel,
            ctx=ctx,
            interchange_report=(interchange := {}),
        )
    except BaseException as exc:
        if own_row is not None:
            interrupted_import.end(db, own_row, "failed", str(exc) or type(exc).__name__)
        raise
    if own_row is not None:
        cancelled = ctx.should_cancel is not None and ctx.should_cancel()
        interrupted_import.end(db, own_row, "cancelled" if cancelled else "done")
    _upsert_sidecar_entities(db, docs, ctx)
    _apply_sidecar_renditions(db, docs, package_path)
    doc_ids = [d.id for d in docs]
    folder_id = _made_folder_id(db, docs, import_parent_id(db, params.parent_id), Path(params.path))
    spec = ChangeSpec(
        domains=["document"],
        target_ids=doc_ids,
        after={"document_ids": doc_ids, **({"interchange": interchange} if any(interchange.values()) else {})},
        emit_type="document.created" if doc_ids else None,
        document_ids=doc_ids,
        # #4205: this trailing bulk event repeats every id from the import. If
        # it carried no parents the client would treat all of them as
        # "unknown, fetch it" and re-flood itself with the fetches the
        # per-file events just let it skip — the optimisation would survive
        # the stream and die at the end. The Documents are in hand here, so
        # the parents cost nothing.
        document_parents={d.id: d.parent_id for d in docs if d.parent_id},
    )
    return {
        "document_ids": doc_ids,
        "count": len(doc_ids),
        "folder_id": folder_id,
        **({"interchange": interchange} if any(interchange.values()) else {}),
    }, spec


def _made_folder_id(db: Database, docs: list[Document], destination_id: str, path: Path) -> str | None:
    """The one folder document a folder import made, or found already there, for the folder dropped
    (#5584): the top of every imported document's chain of parents below the destination; for a folder
    that held nothing to import, the folder row for its path. None when there is no one such folder."""
    top_of: dict[str, str | None] = {}

    def top(doc: Document | None) -> str | None:
        chain: list[str] = []
        found: str | None = None
        while doc is not None and doc.id not in chain:
            if doc.id in top_of:
                found = top_of[doc.id]
                break
            chain.append(doc.id)
            if doc.parent_id == destination_id:
                found = doc.id
                break
            doc = db.get(Document, doc.parent_id) if doc.parent_id else None
        for doc_id in chain:
            top_of[doc_id] = found
        return found

    tops = {top(d) for d in docs}
    if not docs:
        resolved = str(path.resolve())
        tops = {d.id for d in db.query(Document, parent_id=destination_id)
                if not d.deleted_at and d.path == resolved}
    if len(tops) != 1 or None in tops:
        return None
    folder = db.get(Document, next(iter(tops)))
    is_folder = folder is not None and getattr(folder.doc_type, "value", folder.doc_type) == "folder"
    return folder.id if is_folder else None


@action(
    "import.xlsx",
    XlsxIngestRequest,
    domains=["document"],
    undoable=False,
    owner_only=True,
    owner_scope="app",
)
def _action_import_xlsx(
    db: Database, params: XlsxIngestRequest, ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    response = import_xlsx_impl(db, params)
    doc_ids = list(response.document_ids)
    # A dry_run mutates nothing → no created ids, no change event.
    spec = ChangeSpec(
        domains=["document"],
        target_ids=doc_ids,
        after={"document_ids": doc_ids} if doc_ids else None,
        emit_type="document.created" if doc_ids else None,
        document_ids=doc_ids,
    )
    return response.model_dump(mode="json"), spec
