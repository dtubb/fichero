"""
File storage management for Fichero.

Handles derived files (thumbnails), path resolution, and file organization.
Uses Pydantic Settings for configuration and explicit functions for operations.

Location: ~/Library/Application Support/com.fichero.fichero/
├── library.duckdb          # Database (managed by db.py)
├── vectors/                # LanceDB embeddings
└── thumbnails/             # Sharded thumbnail storage
    └── {id[:2]}/{id}.jpg   # 256 buckets for scale

Usage:
    from fichero_server.db.storage import settings, ensure_thumbnail, resolve_source

    # Get settings
    print(settings.thumb_dir)

    # Generate thumbnail (explicit, not hidden)
    path = ensure_thumbnail(doc)

    # Resolve source file
    source = resolve_source(doc)

    # Cleanup orphaned thumbnails
    cleanup_orphans(valid_doc_ids)
"""

from __future__ import annotations

import base64
import logging
import os
import shutil
import tempfile
import threading
import zlib
from concurrent.futures import ThreadPoolExecutor, Future
from pathlib import Path
from typing import TYPE_CHECKING, Any, Callable

from pydantic import BaseModel, computed_field, model_validator
from fichero_server.security.path_security import (
    allowed_source_roots,
    resolve_document_source_path,
    resolve_under_allowed_roots,
)
from fichero_server.core.perf import perf_span
from fichero_server.db.paths import default_server_state_dir, mtime_ns_or_none
# Transparency -> WHITE, in one place for the whole engine. Imports no
# PIL at module scope, so storage.py's lazy _load_pil() still holds.

# PIL is bound lazily (#3985): storage is on the engine boot path, but only the
# thumbnail/display render helpers need Pillow, and only when they run. Eagerly
# importing it here put PIL (~80ms) on every engine boot. The `Image is None`
# sentinel is preserved — _load_pil() leaves the globals None when Pillow is
# missing, so callers degrade exactly as before.
Image = None  # type: ignore[assignment]  # bound by _load_pil()
ImageOps = None  # type: ignore[assignment]  # bound by _load_pil()


def _load_pil() -> None:
    """Bind the PIL globals on first render, keeping Pillow off engine boot."""
    global Image, ImageOps
    if Image is not None:
        return
    try:
        from PIL import Image as _Image, ImageOps as _ImageOps
    except ImportError:
        return
    Image, ImageOps = _Image, _ImageOps
    _register_heif()


def _register_heif() -> bool:
    """Teach Pillow to open HEIC/HEIF. Returns whether it is now supported.

    HEIC is the iPhone camera default, so without this an imported photo
    becomes a record with no thumbnail and NO error — Pillow raises
    UnidentifiedImageError deep in the render and the user concludes the app
    is broken (#4214). pillow-heif is declared in pyproject, but the import is
    still guarded: a partial install must degrade to "HEIC unsupported", not
    take every other format's thumbnail down with it.
    """
    try:
        import pillow_heif
    except ImportError:
        logger.info("pillow-heif is not installed — HEIC/HEIF images cannot be decoded")
        return False
    try:
        pillow_heif.register_heif_opener()
    except Exception as exc:  # pragma: no cover - defensive
        logger.warning("pillow-heif failed to register its Pillow opener: %s", exc)
        return False
    return True


def heif_supported() -> bool:
    """Whether this engine can decode HEIC/HEIF right now.

    A capability, answered honestly, so a caller can say "HEIC is unsupported
    on this install" instead of silently producing a blank record.
    """
    _load_pil()
    if Image is None:
        return False
    return "HEIF" in getattr(Image, "OPEN", {})

if TYPE_CHECKING:
    from fichero_server.db import Database
    from fichero_server.models import Document

logger = logging.getLogger(__name__)

THUMBNAIL_MAX_DIMENSION = 1024
# Display rendition long-edge cap. Raised from 1000 → 2200 so the reader's
# preview/zoom is sharp on ~3600×4800 archival scans (the old 1000px cap read
# as soft). Still bounded so display JPEGs stay small; true full-res is served
# separately by GET /api/storage/source/{doc_id}. Override via FICHERO_DISPLAY_WIDTH.
DISPLAY_MAX_DIMENSION = 2200
DEFAULT_MAX_UPLOAD_BYTES = 500 * 1024 * 1024
DEFAULT_UPLOAD_CHUNK_SIZE = 1024 * 1024


# =============================================================================
# Configuration (Pydantic Settings)
# =============================================================================


class StorageSettings(BaseModel):
    """Storage configuration.

    Override via environment variables:
        FICHERO_BASE_PATH=/custom/path
        FICHERO_THUMB_SIZE=150,150
        FICHERO_QUALITY=90
    """
    @model_validator(mode="before")
    @classmethod
    def _from_env(cls, values: object) -> dict:
        """FICHERO_<FIELD> fills the fields the caller did not pass (pydantic_settings costs ~50 modules)."""
        env = {k: v for k in cls.model_fields if (v := os.environ.get(f"FICHERO_{k.upper()}")) is not None}
        return env | (values if isinstance(values, dict) else {})

    # Base path - can be overridden for testing
    base_path: Path = default_server_state_dir()

    # Thumbnail settings
    thumb_width: int = THUMBNAIL_MAX_DIMENSION
    thumb_height: int = THUMBNAIL_MAX_DIMENSION
    display_width: int = DISPLAY_MAX_DIMENSION
    display_height: int = DISPLAY_MAX_DIMENSION
    quality: int = 85

    # Thread pool size for background generation
    max_workers: int = 2

    # Periodic snapshot scheduler polls for due libraries at this cadence.
    scheduled_snapshot_poll_interval_seconds: float = 300.0
    max_upload_bytes: int = DEFAULT_MAX_UPLOAD_BYTES

    @computed_field
    @property
    def thumb_dir(self) -> Path:
        """Directory for thumbnail storage."""
        return self.base_path / "thumbnails"

    @computed_field
    @property
    def db_path(self) -> Path:
        """Path to DuckDB database (legacy - per library)."""
        return self.base_path / "library.duckdb"

    @computed_field
    @property
    def app_db_path(self) -> Path:
        """Path to app-wide DuckDB database (providers, app settings)."""
        return self.base_path / "app.duckdb"

    @computed_field
    @property
    def global_library_path(self) -> Path:
        """Path to global library database (cross-library searches/chats/workflows)."""
        return self.base_path / "global.fichero"

    @computed_field
    @property
    def vectors_dir(self) -> Path:
        """Directory for LanceDB vectors."""
        return self.base_path / "vectors"

    @computed_field
    @property
    def snapshots_dir(self) -> Path:
        """Directory for library snapshots."""
        return self.base_path / "snapshots"

    @property
    def thumb_size(self) -> tuple[int, int]:
        """Thumbnail dimensions as tuple."""
        return (self.thumb_width, self.thumb_height)

    @property
    def display_size(self) -> tuple[int, int]:
        """Display image dimensions as tuple."""
        return (self.display_width, self.display_height)


# Global settings instance
settings = StorageSettings()


class UploadTooLargeError(ValueError):
    """Raised when an uploaded body exceeds the configured size cap."""

    def __init__(self, max_bytes: int):
        self.max_bytes = max_bytes
        super().__init__(f"Upload exceeds maximum allowed size of {max_bytes} bytes")


# =============================================================================
# Path Helpers
# =============================================================================


def _thumb_path(doc_id: str, package_path: Path | None = None) -> Path:
    """Get sharded thumbnail path.

    Uses first 2 chars of ID for sharding:
    thumbnails/a1/a1b2c3d4-e5f6-...jpg

    256 possible buckets = ~234 files each for 60k images.

    Args:
        doc_id: Document ID
        package_path: Path to .fichero package (if None, uses global base_path)
    """
    prefix = doc_id[:2].lower()
    if package_path:
        thumb_dir = package_path / "storage" / "thumbnails"
    else:
        thumb_dir = settings.thumb_dir
    return thumb_dir / prefix / f"{doc_id}.jpg"


def _thumbnail_cache_path(
    doc_id: str,
    size: tuple[int, int],
    source_mtime_ns: int,
    package_path: Path | None = None,
) -> Path:
    """Get the versioned thumbnail cache path for a source revision."""
    prefix = doc_id[:2].lower()
    if package_path:
        thumb_dir = package_path / "storage" / "thumbnails"
    else:
        thumb_dir = settings.thumb_dir
    width, height = size
    return thumb_dir / prefix / f"{doc_id}__{width}x{height}__{source_mtime_ns}.jpg"


def _display_path(doc_id: str, package_path: Path | None = None) -> Path:
    """Get path for display-size image.

    Args:
        doc_id: Document ID
        package_path: Path to .fichero package (if None, uses global base_path)
    """
    prefix = doc_id[:2].lower()
    if package_path:
        thumb_dir = package_path / "storage" / "thumbnails"
    else:
        thumb_dir = settings.thumb_dir
    return thumb_dir / prefix / f"{doc_id}_display.jpg"


def iiif_page_image(doc: "Document", package_path: Path | None = None) -> Path | None:
    """A page imported by reference over IIIF, fetched once at display size into this library's storage
    (`storage/iiif/`), so its thumbnail and display can be made. None when the document has no IIIF
    service, or when the server cannot be reached (the page shows no preview rather than an error).

    Only previews use this: a reading job fetches its own image, at the size its reader needs, off the Mac.
    """
    service = (doc.metadata or {}).get("iiif_service") if isinstance(doc.metadata, dict) else None
    if not service:
        return None
    base = (package_path / "storage") if package_path else settings.thumb_dir.parent
    dest = base / "iiif" / doc.id[:2].lower() / f"{doc.id}.jpg"
    if dest.exists():
        return dest
    from fichero_server.media.iiif_engine import engine_fetcher
    from fichero_server.media.iiif_fetch import FetchFailed, image_url

    try:
        data = engine_fetcher().fetch(image_url(str(service), longest=max(settings.display_size)))
    except (FetchFailed, OSError) as exc:
        logger.warning("No IIIF image for %s from %s: %s", doc.id, service, exc)
        return None
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(".part")
    tmp.write_bytes(data)
    os.replace(tmp, dest)
    return dest


def _derive_doc_id_from_thumb_name(stem: str) -> str:
    """Extract the document id from legacy and versioned thumbnail names."""
    stem = stem.replace("_display", "")
    if "__" in stem:
        return stem.split("__", 1)[0]
    return stem


def _source_mtime_ns(source: Path) -> int:
    return source.stat().st_mtime_ns


def save_image_atomically(image: Any, dest: Path, image_format: str, **save_kwargs: Any) -> None:
    """Write `image` to `dest` so a reader sees the whole file or none of it (#5187).

    `image.save(dest)` creates the file and then writes the encoded bytes: a reader in between --
    the thumbnail route answering while the derivative stage is still writing, under load -- found
    the file, served it, and the client got a 200 with an EMPTY body. Two writers of the same
    derivative could also interleave. Encoded into a staging name beside it (same filesystem, so
    the rename is atomic), then `os.replace`d into place, as `_sync_alias_to_cache` already does.
    """
    dest.parent.mkdir(parents=True, exist_ok=True)
    staging = dest.with_name(f".{dest.name}.writing-{os.getpid()}-{threading.get_ident()}")
    try:
        image.save(staging, image_format, **save_kwargs)
        os.replace(staging, dest)
    finally:
        if staging.exists():
            staging.unlink(missing_ok=True)


def _sync_alias_to_cache(cache_path: Path, alias_path: Path) -> None:
    """Keep the legacy doc-id.jpg path pointing at the latest cache entry.

    Idempotent, and non-fatal by design (#4231).

    The previous unlink-then-link sequence threw three different ways once the
    alias and the cache entry were already the same inode, which is the steady
    state after the first call: FileExistsError when the unlink lost a race,
    SameFileError from the copy2 fallback that existed to handle exactly this,
    and FileNotFoundError when the destination vanished between the two steps.
    It surfaced as intermittent 500s on thumbnails that had generated fine,
    because the exception escaped after the response headers were sent.

    Two changes. Short-circuit when the paths are already the same inode — the
    common case, and the one that used to throw. Then link into a temporary
    name and `os.replace` it into place: atomic, so there is no window in which
    the alias does not exist, and no unlink to lose a race with.

    Failure is logged and swallowed rather than raised. That is a deliberate
    exception to "raise loudly": the caller has already produced a valid
    thumbnail, and the alias is a legacy convenience path. Failing the request
    would discard good work over a bookkeeping copy — the image is served
    either way.
    """
    try:
        alias_path.parent.mkdir(parents=True, exist_ok=True)

        # Already pointing at this cache entry: nothing to do. This is the
        # steady state, and the case the old sequence crashed on.
        if alias_path.exists() and cache_path.exists():
            try:
                if os.path.samefile(cache_path, alias_path):
                    return
            except OSError:
                pass  # fall through and rewrite it

        # PID alone is not unique here: thumbnails are served from a threadpool,
        # so two threads in one process would share the staging path — one
        # thread's cleanup could delete the other's staging between its link
        # and replace, silently skipping the update.
        staging = alias_path.with_name(
            f"{alias_path.name}.sync-{os.getpid()}-{threading.get_ident()}"
        )
        try:
            try:
                os.link(cache_path, staging)
            except OSError:
                # Cross-device, or a filesystem without hard links.
                shutil.copy2(cache_path, staging)
            os.replace(staging, alias_path)
        finally:
            if staging.exists():
                staging.unlink(missing_ok=True)
    except OSError as exc:
        logger.warning(
            "Thumbnail alias sync failed for %s (the thumbnail itself is fine): %s",
            alias_path.name,
            exc,
        )


def _remove_stale_thumbnail_variants(
    doc_id: str, active_path: Path, package_path: Path | None = None
) -> None:
    shard_dir = active_path.parent
    if not shard_dir.exists():
        return
    for candidate in shard_dir.glob(f"{doc_id}__*.jpg"):
        if candidate == active_path:
            continue
        try:
            candidate.unlink()
        except OSError as exc:
            logger.debug("Failed to remove stale thumbnail cache %s: %s", candidate, exc)


def _thumbnail_identity(doc: "Document", source_path: Path, chain_ns: int, pdf_page: int | None,
                        package_path: Path | None) -> tuple[int, bool]:
    """What the thumbnail is keyed on, and whether the working rendition is its source. Cut from a rendition made for this
    content and chain, it is keyed like the rendition (a number from the same key), so a file whose modified time moved
    still hits; otherwise the source's modified time or the chain's version, as before (`image.enhance.working-rendition-once`)."""
    display = _display_path(doc.id, package_path)
    key = _display_key(doc, chain_ns, pdf_page)
    if key is not None and display.exists():
        try:
            if _display_key_path(display).read_text() == key:
                return zlib.crc32(key.encode()), True
        except OSError:
            pass
    return max(_source_mtime_ns(source_path), chain_ns), False


def _resolve_thumbnail_cache_candidate(
    doc: "Document",
    package_path: Path | None = None,
    db: "Database | None" = None,
    size: tuple[int, int] | None = None,
) -> tuple[Path | None, Path, Path | None, int | None]:
    """Resolve the active thumbnail cache file and supporting source paths."""
    size = size or settings.thumb_size
    alias_path = _thumb_path(doc.id, package_path)
    source = (
        resolve_edited_source(doc, db, wait=False)
        if db is not None
        else resolve_source(doc, library_root=package_path)
    )
    pdf_render = resolve_pdf_render_source(doc, db=db, library_root=package_path)
    if not source and not pdf_render:
        source = iiif_page_image(doc, package_path)  # a page imported by reference over IIIF

    if not source and not pdf_render:
        return alias_path if alias_path.exists() else None, alias_path, source, None

    source_path = pdf_render[0] if pdf_render else source
    assert source_path is not None
    # A PDF page's edits never touch the book on disk, so the chain's own
    # version has to be part of the cache identity or the edit is invisible.
    _ops, chain_ns = edit_chain_operations(
        doc, db, page=(pdf_render[1] + 1) if pdf_render else 1
    )
    source_mtime_ns, from_display = _thumbnail_identity(
        doc, source_path, chain_ns, pdf_render[1] if pdf_render else None, package_path
    )
    cache_path = _thumbnail_cache_path(doc.id, size, source_mtime_ns, package_path)

    if cache_path.exists():
        return cache_path, alias_path, source, source_mtime_ns

    # The alias is adopted only against a modified-time identity: a rendition key is a number, not a time, and an alias made
    # for the earlier content would pass it.
    if not from_display and (alias_ns := mtime_ns_or_none(alias_path)) is not None and alias_ns >= source_mtime_ns:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            os.replace(alias_path, cache_path)
        except OSError:
            shutil.copy2(alias_path, cache_path)
        _sync_alias_to_cache(cache_path, alias_path)
        return cache_path, alias_path, source, source_mtime_ns

    return None, alias_path, source, source_mtime_ns


# =============================================================================
# Source Resolution
# =============================================================================


def _exists(path: Path) -> bool:
    """`Path.exists()`, but a path this process may not stat (a folder it holds no grant for) is not there: it raises
    PermissionError on Python 3.12, and a caller that wants a source answers "not available", not a 500."""
    try:
        return path.exists()
    except OSError:
        return False


def _expanded(value: object) -> Path | None:
    """`Path(value).expanduser()`, or None for a recorded path that cannot be one: not a path, or `~name` of a user this
    machine does not have (RuntimeError)."""
    try:
        return Path(value).expanduser()  # type: ignore[arg-type]
    except (TypeError, RuntimeError):
        return None


def resolve_source(
    doc: "Document", library_root: "Path | str | None" = None
) -> Path | None:
    """Resolve the source file for a document.

    Priority:
    1. macOS bookmark (survives moves/renames)
    2. doc.path
    3. metadata.source_path
    4. metadata.full_path
    5. metadata.local_path
    6. library-relative fallback — re-root a copied-in ``files/…`` path under the
       CURRENT library package, so a renamed/moved ``.fichero`` still resolves
       images even though the stored absolute path baked in the old name.

    Args:
        doc: Document to resolve source for
        library_root: the current ``.fichero`` package dir (e.g. ``db.path.parent``)

    Returns:
        Path to existing file, or None if not found
    """
    allowed_roots = allowed_source_roots(library_root, storage_base=settings.base_path)

    def confined_existing(candidate: Path) -> Path | None:
        """Confine a candidate to the library/storage/derived roots."""
        if not _exists(candidate):
            return None
        return resolve_under_allowed_roots(candidate, allowed_roots)

    def linked_existing(candidate: Path) -> Path | None:
        """Confine an ABSOLUTE path this engine recorded at ingest (#4230).

        LINK mode — the default — records the ORIGINAL path, so the library
        package roots alone reject every linked source and the caller reports
        "No source found" for a file sitting where the user left it.
        ``resolve_document_source_path`` also admits the roots INGEST accepts:
        the grant is "this document was imported", and it is handed only paths
        the engine itself wrote, never a path from a request.

        Used ONLY for absolute recorded paths and bookmark resolutions. A
        package-RELATIVE path keeps the narrow ``confined_existing`` above,
        because "inside the package" is what relative means — widening it
        would let ``../outside.txt`` and an escaping symlink out.
        """
        if not _exists(candidate):
            return None
        return resolve_document_source_path(
            candidate, library_root, storage_base=settings.base_path
        )

    def library_confined_existing(candidate: Path) -> Path | None:
        if library_root is None or not _exists(candidate):
            return None
        library_roots = allowed_source_roots(
            library_root,
            storage_base=None,
            include_engine_temp=False,
        )
        return resolve_under_allowed_roots(candidate, library_roots)

    def package_candidate(path_value: object) -> Path | None:
        if not path_value or library_root is None:
            return None
        p = _expanded(path_value)
        if p is None:
            return None
        root = Path(library_root).expanduser()
        if not p.is_absolute():
            return root / p
        if "/files/" in str(p):
            tail = str(p).split("/files/", 1)[1]
            return root / "files" / tail
        return p

    # Prefer copied/in-package storage before macOS bookmarks. Remote engines
    # should use package-confined files and avoid resolving client-host bookmarks.
    package_candidates = [doc.path] + [
        (doc.metadata or {}).get(k)
        for k in ("source_path", "full_path", "display_path", "local_path")
    ]
    for path_value in package_candidates:
        if candidate := package_candidate(path_value):
            if confined := library_confined_existing(candidate):
                return confined

    # Try bookmark next when enabled (embedded macOS only by default).
    if bookmark_data := _get_bookmark(doc):
        try:
            from fichero_server.bookmarks import is_available as bookmarks_available
            from fichero_server.bookmarks import resolve_bookmark

            if bookmarks_available() and (path := resolve_bookmark(bookmark_data)):
                if confined := linked_existing(path):
                    return confined
        except ImportError:
            pass  # bookmarks module not available

    # Fall back to paths
    if doc.path:
        p = _expanded(doc.path)
        if p is not None:
            # A relative path (e.g. "files/nc/<id>_<name>.jpg") is stored for
            # COPY/MOVE ingests so the library bundle can be renamed/moved
            # without breaking image paths (#1663). Resolve it against the
            # CURRENT library root rather than the process CWD.
            if not p.is_absolute() and library_root is not None:
                candidate = Path(library_root).expanduser() / p
                if confined := confined_existing(candidate):
                    return confined
            elif p.is_absolute():
                if confined := linked_existing(p):
                    return confined

    # Check metadata fields
    if doc.metadata:
        for key in ["source_path", "full_path", "display_path", "local_path"]:
            if path_str := doc.metadata.get(key):
                p = _expanded(path_str)
                if p is None:
                    continue
                if not p.is_absolute() and library_root is not None:
                    p = Path(library_root).expanduser() / p
                    resolver = confined_existing
                else:
                    resolver = linked_existing
                if confined := resolver(p):
                    return confined

    # Library-relative fallback: the library was renamed/moved, so the stored
    # absolute path (which bakes in the old package name) no longer exists, but
    # the copied-in file still lives under <library_root>/files/<tail>.
    if library_root is not None:
        root = Path(library_root).expanduser()
        candidates = [doc.path] + [
            (doc.metadata or {}).get(k)
            for k in ("source_path", "full_path", "display_path", "local_path")
        ]
        for path_str in candidates:
            if not path_str or "/files/" not in str(path_str):
                continue
            tail = str(path_str).split("/files/", 1)[1]
            p = root / "files" / tail
            if confined := confined_existing(p):
                return confined

    return None


def edit_chain_operations(
    doc: "Document", db: "Database | None", *, page: int
) -> tuple[list[dict], int]:
    """Return a document's saved edits for one page, and their version in ns.

    The version is what makes an edit VISIBLE in a cached rendition. A PDF
    page's thumbnail and display image are keyed on the source PDF's mtime,
    and editing a page does not touch the book on disk — so without mixing the
    chain's own timestamp into that key, a rotated page keeps serving the
    unrotated thumbnail for ever, and the edit reads as "didn't work".
    """
    if db is None:
        return [], 0
    from fichero_server.models import ImageEditChain

    # committed read (#4523, #6020): this runs on every thumbnail ask, which must not queue behind an import's transaction gate
    chains = list(db.query_committed(ImageEditChain, document_id=doc.id))
    if not chains:
        return [], 0
    chain = chains[0]
    operations = [op for op in chain.operations if int(op.get("page", page)) == page]
    return operations, int(chain.updated_at.timestamp() * 1_000_000_000)


#: The most the edited-picture cache of one library may hold; past it the least recently used pictures are removed.
EDITED_CACHE_CAP_BYTES = 2 * 1024**3
_EDITED_JPEG_QUALITY = 90


def _edited_folder(library_root: Path, doc_id: str) -> Path:
    return library_root / "storage" / "edited" / doc_id[:2]


def drop_edited_pictures(library_root: Path, doc_id: str, *, page: int | None = None) -> None:
    """Remove a page's cached edited pictures (every version, whatever the file type), or only one page's of them."""
    mark = f"__p{page}__" if page is not None else "__p"
    for older in _edited_folder(library_root, doc_id).glob(f"{doc_id}{mark}*"):
        older.unlink(missing_ok=True)


def edited_picture_replaced(db: "Database", doc_id: str) -> None:
    """A page's edit chain was saved: the pictures of the earlier versions go now, and the new one is made by a
    background job once the save has committed (`importers.derivatives.EDITED_KIND`)."""
    drop_edited_pictures(db.path.parent, doc_id)
    from fichero_server.importers.derivatives import enqueue_edited_picture

    db.add_after_commit_hook(lambda: enqueue_edited_picture(db, doc_id))


def _enforce_edited_cache_cap(library_root: Path, keep: Path) -> None:
    """Remove the least recently used cached pictures until the folder is within `EDITED_CACHE_CAP_BYTES`; `keep` stays.

    A file another job's cap removes between the listing and its stat is skipped, so parallel jobs do not fail here."""
    stats = {}
    for f in (library_root / "storage" / "edited").glob("*/*"):
        if f.is_file() and not f.name.startswith("."):
            try:
                stats[f] = f.stat()
            except FileNotFoundError:
                continue
    total = sum(st.st_size for st in stats.values())
    for oldest in sorted(stats, key=lambda f: stats[f].st_mtime_ns):
        if total <= EDITED_CACHE_CAP_BYTES:
            return
        if oldest != keep:
            oldest.unlink(missing_ok=True)
            total -= stats[oldest].st_size


def _jpeg_ready(image: Any) -> Any:
    """`image` in a mode JPEG can hold: transparency is flattened onto white."""
    if image.mode in ("RGBA", "LA", "PA") or (image.mode == "P" and "transparency" in image.info):
        rgba = image.convert("RGBA")
        flat = Image.new("RGB", rgba.size, "white")
        flat.paste(rgba, mask=rgba.getchannel("A"))
        return flat
    return image if image.mode in ("RGB", "L") else image.convert("RGB")


def _chain_is_identity(operations: list[dict]) -> bool:
    """True when the chain is only quarter turns, flips and pixel-free marks that cancel out (#7409).

    The turns and flips are composed on a 2x3 picture of six distinct values: it comes back as it was only when the
    net transform is the identity."""
    from fichero_server.media.image_ops import apply_operation

    probe = Image.frombytes("L", (2, 3), bytes(range(6)))
    image = probe
    for op in operations:
        name = str(op.get("op", "")).strip().lower()
        if name in {"mark_blank", "segment", "flip_horizontal", "flip_vertical"}:
            image = apply_operation(image, op)
        elif (
            name == "rotate"
            and float((op.get("params") or {}).get("angle", 0)) % 90 == 0
        ):
            image = apply_operation(image, op)
        else:
            return False
    return image.tobytes() == probe.tobytes() and image.size == probe.size


def resolve_edited_source(
    doc: "Document", db: "Database", *, page: int = 1, wait: bool = True
) -> Path | None:
    """Return the cached replay of a document's saved edit chain, if any.

    The picture is one full-size JPEG (quality 90) per page, the newest edit's, made from the photograph in one pass; a
    chain whose turns and flips cancel returns the photograph itself, not a re-encode (#7409). With `wait` it is made here when missing
    (an export or a workflow step needs the edited page itself). Without `wait` (a thumbnail or display request) a missing
    picture is queued for the background job and the original is returned until it exists.
    """
    from fichero_server.media.image_ops import apply_operation
    from fichero_server.models import ImageEditChain

    source = resolve_source(doc, library_root=db.path.parent)
    if source is None:
        return None
    # committed read (#4523, #6020): this runs on every thumbnail ask, which must not queue behind an import's transaction gate
    chains = list(db.query_committed(ImageEditChain, document_id=doc.id))
    if not chains:
        return source
    chain = chains[0]
    operations = [op for op in chain.operations if int(op.get("page", page)) == page]
    if not operations:
        return source
    _load_pil()
    if Image is None:
        raise RuntimeError("Pillow is required to render saved image edits")
    # Nothing to re-encode: the photograph itself is the edited page (#7409).
    if _chain_is_identity(operations):
        return source
    version = int(chain.updated_at.timestamp() * 1_000_000)
    cache = _edited_folder(db.path.parent, doc.id) / f"{doc.id}__p{page}__{version}.jpg"
    if cache.exists():
        os.utime(cache)  # used: the cap removes the least recently used first
        return cache
    if not wait:
        if source.suffix.lower() != ".pdf":
            from fichero_server.importers.derivatives import enqueue_edited_picture

            enqueue_edited_picture(db, doc.id)
        return source
    with Image.open(source) as opened:
        image = ImageOps.exif_transpose(opened).copy()
    for op in operations:
        image = apply_operation(image, op)
    save_image_atomically(_jpeg_ready(image), cache, "JPEG", quality=_EDITED_JPEG_QUALITY)
    for older in cache.parent.glob(f"{doc.id}__p{page}__*"):  # one file per page: the earlier edits' copies go (#6834)
        if older != cache and not older.name.startswith("."):
            older.unlink(missing_ok=True)
    _enforce_edited_cache_cap(db.path.parent, keep=cache)
    return cache


def _get_bookmark(doc: "Document") -> bytes | None:
    """Extract bookmark data from document metadata."""
    if not doc.metadata:
        return None
    b64 = doc.metadata.get("bookmark")
    if b64:
        try:
            return base64.b64decode(b64, validate=True)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Document {doc.id} has invalid bookmark metadata") from exc
    return None


def resolve_pdf_render_source(
    doc: "Document",
    *,
    db: "Database | None" = None,
    library_root: Path | None = None,
) -> tuple[Path, int] | None:
    """Return ``(pdf_path, page_index)`` when ``doc`` should render from a PDF.

    Top-level PDF documents render page 0. Page-child documents render their
    own ``sequence`` from the parent PDF path instead of trusting any stale
    per-page ``metadata.pdf_path`` left behind from ingest.
    """
    from fichero_server.models import Document as DocumentModel, DocType, FileType

    if doc.doc_type == DocType.page:
        if db is None or not doc.parent_id:
            return None
        parent = db.get(DocumentModel, doc.parent_id)
        if not parent or parent.file_type != FileType.pdf:
            return None
        source = resolve_source(parent, library_root=library_root)
        if not source:
            return None
        try:
            page_number = int(doc.sequence or (doc.metadata or {}).get("page_number") or 1)
        except (TypeError, ValueError):
            page_number = 1
        return source, max(page_number - 1, 0)

    if getattr(doc, "file_type", None) != FileType.pdf:
        return None

    source = resolve_source(doc, library_root=library_root)
    if not source:
        return None
    return source, 0


# =============================================================================
# Thumbnail Generation
# =============================================================================


def ensure_thumbnail(
    doc: "Document",
    force: bool = False,
    package_path: Path | None = None,
    db: "Database | None" = None,
) -> Path | None:
    """Generate thumbnail if needed.

    Args:
        doc: Document to generate thumbnail for
        force: If True, regenerate even if exists
        package_path: Path to .fichero package (if None, uses global base_path)

    Returns:
        Path to thumbnail, or None on failure
    """
    # Serialise generation for THIS document (see _thumbnail_lock): the second
    # caller waits, then finds the finished file and takes the cache-hit path,
    # instead of rewriting the file while the first response is being sent.
    with _thumbnail_lock(doc.id), perf_span(
        "library.thumbnail.ensure",
        logger=logger,
        doc_id=doc.id,
        force=force,
    ) as perf:
        _load_pil()
        if Image is None:
            logger.error("Pillow not installed - cannot generate thumbnails")
            perf["cache_state"] = "pillow_missing"
            return None

        cached_path, alias_path, source, source_mtime_ns = _resolve_thumbnail_cache_candidate(
            doc,
            package_path=package_path,
            db=db,
            size=settings.thumb_size,
        )

        if not force and cached_path and cached_path.exists():
            perf["cache_state"] = "hit"
            perf["thumbnail_path"] = cached_path.name
            perf["source_mtime_ns"] = source_mtime_ns
            return cached_path

        pdf_render = resolve_pdf_render_source(doc, db=db, library_root=package_path)
        source_path = pdf_render[0] if pdf_render else source
        if not source_path:
            logger.warning(f"No source found for {doc.id}")
            perf["cache_state"] = "missing_source"
            return None

        operations, chain_ns = edit_chain_operations(
            doc, db, page=(pdf_render[1] + 1) if pdf_render else 1
        )
        source_mtime_ns, made_for_this = _thumbnail_identity(
            doc, source_path, chain_ns, pdf_render[1] if pdf_render else None, package_path
        )
        cache_path = _thumbnail_cache_path(doc.id, settings.thumb_size, source_mtime_ns, package_path)
        perf["cache_state"] = "regenerated" if force else "miss"
        perf["source_mtime_ns"] = source_mtime_ns
        display = _display_path(doc.id, package_path)

        if made_for_this:
            result = _generate_image(display, cache_path, settings.thumb_size)
        elif pdf_render:
            pdf_path, page_index = pdf_render
            result = _generate_pdf_image(
                pdf_path, page_index, cache_path, settings.thumb_size, operations
            )
        else:
            result = _generate_image(source_path, cache_path, settings.thumb_size)

        if result:
            _sync_alias_to_cache(result, alias_path or _thumb_path(doc.id, package_path))
            _remove_stale_thumbnail_variants(doc.id, result, package_path)
            perf["thumbnail_path"] = result.name
        return result


def _display_key_path(display: Path) -> Path:
    return display.with_suffix(".key")


def _display_key(doc: "Document", chain_ns: int, pdf_page: int | None) -> str | None:
    """What the working rendition was made from: the file's checksum, the side it was cut to, the edit chain's version and,
    for a PDF, the page. None when the document has no checksum, which is nothing to identify the content by."""
    if not doc.checksum:
        return None
    return f"{doc.checksum}:{max(settings.display_size)}:{chain_ns}:{'' if pdf_page is None else pdf_page}"


def made_display(doc: "Document", package_path: Path | None = None, db: "Database | None" = None) -> Path | None:
    """The working rendition when it has already been made for this content and edit chain, else None. Never renders and never opens
    the source (`image.enhance.working-rendition-once`, #6200): a reader that wants the reduced page asks here and falls back to
    the page it holds when there is none."""
    path = _display_path(doc.id, package_path)
    pdf_hint = resolve_pdf_render_source(doc, db=db, library_root=package_path)
    _, chain_ns = edit_chain_operations(doc, db, page=(pdf_hint[1] + 1) if pdf_hint else 1)
    key = _display_key(doc, chain_ns, pdf_hint[1] if pdf_hint else None)
    if key is None or not path.exists():
        return None
    try:
        return path if _display_key_path(path).read_text() == key else None
    except OSError:
        return None


def ensure_display(
    doc: "Document",
    force: bool = False,
    package_path: Path | None = None,
    db: "Database | None" = None,
) -> Path | None:
    """The working rendition: the display-size image, made once for a (content checksum, longest side, edit-chain version) key.

    A display image whose recorded key equals the current one is returned without opening the source (the source may be
    unmounted) and without a render, whatever the source file's modified time is. With no recorded key (a file made before
    keys, or a document with no checksum) the picture is re-made when the source is newer than it. With no readable source
    and a picture already made, that picture is returned; with neither, None.

    Args:
        doc: Document to generate display image for
        force: If True, regenerate even if exists
        package_path: Path to .fichero package (if None, uses global base_path)

    Returns:
        Path to display image, or None on failure
    """
    _load_pil()
    if Image is None:
        return None

    path = _display_path(doc.id, package_path)
    pdf_hint = resolve_pdf_render_source(doc, db=db, library_root=package_path)
    operations, chain_ns = edit_chain_operations(
        doc, db, page=(pdf_hint[1] + 1) if pdf_hint else 1
    )
    key = _display_key(doc, chain_ns, pdf_hint[1] if pdf_hint else None)
    keyfile = _display_key_path(path)
    if path.exists() and not force and key is not None:
        try:
            if keyfile.read_text() == key:
                return path
        except OSError:
            pass

    source = (
        resolve_edited_source(doc, db, wait=False)
        if db is not None
        else resolve_source(doc, library_root=package_path)
    )
    pdf_render = pdf_hint
    if not source and not pdf_render:
        source = iiif_page_image(doc, package_path)  # a page imported by reference over IIIF

    if not source and not pdf_render:
        return path if path.exists() and not force else None  # unmounted: the picture already made is still the page's

    if path.exists() and not force and key is None:
        source_mtime = pdf_render[0].stat().st_mtime if pdf_render else source.stat().st_mtime
        # An edit is a newer revision of the page even though the file on disk
        # is untouched; comparing the file alone serves a stale rendition.
        source_mtime = max(source_mtime, chain_ns / 1_000_000_000)
        if source_mtime <= path.stat().st_mtime:
            return path

    if pdf_render:
        pdf_path, page_index = pdf_render
        made = _generate_pdf_image(
            pdf_path, page_index, path, settings.display_size, operations
        )
    else:
        made = _generate_image(source, path, settings.display_size)
    # A picture cut from the original while the edit's own is still being made is not the edit's: it carries no key until
    # the background job remakes it (`made_display` readers trust a key).
    awaiting_edit = bool(operations) and not pdf_render and source == resolve_source(doc, library_root=package_path)
    if made is not None and key is not None and not awaiting_edit:
        keyfile.write_text(key)
    elif keyfile.exists():
        keyfile.unlink(missing_ok=True)
    return made


def _generate_pdf_image(
    source: Path,
    page_index: int,
    dest: Path,
    size: tuple[int, int],
    operations: list[dict] | None = None,
) -> Path | None:
    """Render a PDF page to a cached JPEG, with its saved edits applied.

    ``operations`` is the page's edit chain. Without it the editor and the
    library disagreed about what a page looks like: rotating a PDF page
    changed the editor's own preview and nothing else, because every other
    rendition re-rendered straight from the book.
    """
    _load_pil()
    if Image is None:
        return None

    from fichero_server.media.pdf_render import PdfPages

    try:
        dest.parent.mkdir(parents=True, exist_ok=True)

        with PdfPages(source) as pdf:
            if page_index < 0 or page_index >= pdf.count:
                logger.warning(
                    "PDF page %s out of range for %s (page_count=%s)",
                    page_index,
                    source.name,
                    pdf.count,
                )
                return None

            page_width, page_height = pdf.size(page_index)
            width_scale = size[0] / max(page_width, 1)
            height_scale = size[1] / max(page_height, 1)
            scale = max(min(width_scale, height_scale), 0.1)
            img = pdf.render(page_index, scale)
            if operations:
                from fichero_server.media.image_ops import apply_operation

                for operation in operations:
                    img = apply_operation(img, operation)
                img = img.convert("RGB")
            save_image_atomically(img, dest, "JPEG", quality=settings.quality)

        logger.info(
            "Generated PDF-derived image: %s from %s page %s",
            dest,
            source.name,
            page_index + 1,
        )
        return dest
    except Exception as exc:
        logger.warning(
            "PDF image generation failed for %s page %s: %s",
            source.name,
            page_index + 1,
            exc,
        )
        return None


#: Folders already said to have no picture (a folder recorded as a file), so each is said once.
_folders_said: set[str] = set()


def _seek_reduced_level(img, size: tuple[int, int]) -> None:
    """Move a pyramidal TIFF to the smallest reduced level still at least as big as the fitted box (#6200).

    Only frames flagged reduced-resolution (NewSubfileType bit 0) count, so the next page of a multi-page scan is
    never mistaken for a smaller copy. JPEG already decodes reduced through `thumbnail`'s draft.
    """
    if getattr(img, "format", None) != "TIFF" or getattr(img, "n_frames", 1) < 2:
        return
    w0, h0 = img.size
    scale = min(size[0] / w0, size[1] / h0)
    if scale >= 1:
        return
    need_w, need_h = w0 * scale, h0 * scale
    best = 0
    for i in range(1, img.n_frames):
        img.seek(i)
        reduced = bool(img.tag_v2.get(254, 0) & 1)
        w, h = img.size
        if reduced and w < w0 and w >= need_w and h >= need_h:
            best = i
    img.seek(best)


def _generate_image(source: Path, dest: Path, size: tuple[int, int]) -> Path | None:
    """Generate a resized image.

    Args:
        source: Source image path
        dest: Destination path
        size: (width, height) tuple

    Returns:
        Path to generated image, or None on failure
    """
    from fichero_server.media.image_flatten import flatten_for_opaque_format
    _load_pil()
    if source.is_dir():
        # A folder recorded as a file (`importer.a-folder-is-never-one-file`): no picture, said once a folder,
        # never a failed open on every ask.
        if str(source) not in _folders_said:
            _folders_said.add(str(source))
            logger.warning("No picture for %s: it is a folder, not an image file", source.name)
        return None
    # Text-based formats get a rendered text thumbnail.
    _text_suffixes = {".json", ".txt", ".md", ".rst", ".csv", ".xml", ".yaml", ".yml", ".toml"}
    if source.suffix.lower() in _text_suffixes:
        return _generate_text_thumbnail(source, dest, size)

    # Skip non-image suffixes up-front — PIL would raise
    # UnidentifiedImageError and the traceback clutters the log.
    # Thumbnail generation for videos, audio, office docs, etc. is
    # handled by different pipelines (or absent entirely); letting
    # the storage endpoint return 404 is the right behaviour.
    _non_image_suffixes = {
        ".mp4", ".mov", ".m4v", ".avi", ".mkv", ".webm",
        ".mp3", ".wav", ".aiff", ".m4a", ".flac",
        ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx",
        ".zip", ".tar", ".gz",
    }
    if source.suffix.lower() in _non_image_suffixes:
        logger.debug(f"Skipping thumbnail for non-image type: {source.name}")
        return None

    try:
        dest.parent.mkdir(parents=True, exist_ok=True)

        logger.debug(f"Opening image: {source} (suffix: {source.suffix})")
        with Image.open(source) as img:
            logger.debug(f"Image opened successfully: mode={img.mode}, size={img.size}")

            # Shrink first, then turn upright (#6193): `thumbnail` decodes a JPEG reduced (draft) and the EXIF turn
            # then copies the small image, never a second full-resolution one. A quarter turn can leave the small
            # image past the box, so it is fitted once more (cheap at this size; Pillow 12 already turns a TIFF at load).
            _seek_reduced_level(img, size)
            img.thumbnail(size, Image.Resampling.LANCZOS)
            if ImageOps:
                img = ImageOps.exif_transpose(img)
                img.thumbnail(size, Image.Resampling.LANCZOS)

            # Convert to RGB for JPEG. Transparency composites onto white —
            # see media/image_flatten; dropping the alpha channel is what made
            # background-removed images render on black.
            if img.mode not in ("RGB", "L"):
                logger.debug(f"Flattening {img.mode} onto white for JPEG")
            img = flatten_for_opaque_format(img)

            save_image_atomically(img, dest, "JPEG", quality=settings.quality)

        logger.info(f"Generated thumbnail: {dest} from {source.name}")
        return dest

    except Exception as e:
        # PIL can't handle some JPEGs (CMYK, unusual encodings, old-format).
        # On macOS, try sips as a fallback normalisation step (#624).
        if source.suffix.lower() in (".jpg", ".jpeg"):
            converted = _sips_convert(source)
            if converted:
                try:
                    with Image.open(converted) as img:
                        img.thumbnail(size, Image.Resampling.LANCZOS)
                        img = flatten_for_opaque_format(img)
                        save_image_atomically(img, dest, "JPEG", quality=settings.quality)
                    logger.info(f"Generated thumbnail via sips fallback: {source.name}")
                    return dest
                except Exception as fallback_exc:
                    logger.debug(
                        "sips fallback image open failed for %s: %s",
                        source.name,
                        fallback_exc,
                    )
                finally:
                    try:
                        converted.unlink(missing_ok=True)
                    except OSError as unlink_exc:
                        logger.debug(
                            "Failed to remove temporary sips conversion %s: %s",
                            converted,
                            unlink_exc,
                        )

        logger.warning(
            f"Image generation failed for {source.name} ({source.suffix}): {e}"
        )
        return None


def _generate_text_thumbnail(source: Path, dest: Path, size: tuple[int, int]) -> Path | None:
    """Render a text file's content as a thumbnail image.

    Pretty-prints JSON; shows raw text for other formats. Renders up to the
    first 60 lines in monospaced text on a white background.
    """
    _load_pil()
    if Image is None:
        return None

    try:
        raw = source.read_text(encoding="utf-8", errors="replace")
    except Exception as e:
        logger.warning(f"Text thumbnail: could not read {source.name}: {e}")
        return None

    # Pretty-print JSON; strip to first 60 lines for all formats.
    if source.suffix.lower() == ".json":
        try:
            import json
            raw = json.dumps(json.loads(raw), indent=2, ensure_ascii=False)
        except Exception:
            pass  # fall through to plain text

    lines = raw.splitlines()[:60]
    text = "\n".join(lines)

    try:
        from PIL import ImageDraw, ImageFont

        w, h = size
        img = Image.new("RGB", (w, h), color=(255, 255, 255))
        draw = ImageDraw.Draw(img)

        # Use a basic monospaced font; fall back to default if unavailable.
        font_size = max(8, w // 28)
        font = None
        for candidate in ("Courier New", "Courier", "Monaco", "monospace"):
            try:
                font = ImageFont.truetype(candidate, font_size)
                break
            except Exception:
                pass
        if font is None:
            font = ImageFont.load_default()

        # Draw text with a small left margin
        margin = 6
        draw.text((margin, margin), text, fill=(30, 30, 30), font=font)

        dest.parent.mkdir(parents=True, exist_ok=True)
        save_image_atomically(img, dest, "JPEG", quality=settings.quality)
        logger.info(f"Generated text thumbnail: {dest} from {source.name}")
        return dest
    except Exception as e:
        logger.warning(f"Text thumbnail failed for {source.name}: {e}")
        return None


def _sips_convert(source: Path) -> Path | None:
    """Use macOS sips to re-encode a JPEG that PIL can't open.

    Returns a temp path to the converted file, or None if sips is unavailable
    or the conversion fails. Caller is responsible for deleting the temp file.
    """
    import os
    import subprocess
    import tempfile

    # The output file is made here, not only named (bandit B306: a name alone can be claimed by another process
    # before sips writes it); sips writes over it. A failed conversion removes it.
    fd, name = tempfile.mkstemp(suffix=".jpg")
    os.close(fd)
    tmp = Path(name)
    try:
        result = subprocess.run(
            ["sips", "-s", "format", "jpeg", str(source), "--out", str(tmp)],
            capture_output=True,
            timeout=30,
        )
        if result.returncode == 0 and tmp.stat().st_size > 0:
            return tmp
        logger.debug(
            "sips thumbnail conversion failed for %s: returncode=%s stderr=%s",
            source.name,
            result.returncode,
            result.stderr.decode("utf-8", errors="replace").strip(),
        )
    except FileNotFoundError as exc:
        logger.debug("sips thumbnail conversion unavailable for %s: %s", source.name, exc)
    except subprocess.TimeoutExpired as exc:
        logger.debug("sips thumbnail conversion timed out for %s: %s", source.name, exc)
    tmp.unlink(missing_ok=True)
    return None


# =============================================================================
# Batch Generation (Background)
# =============================================================================

# Background executor (lazy-initialized)
_executor: ThreadPoolExecutor | None = None
# One generation at a time PER DOCUMENT.
#
# Two concurrent requests for the same doc both saw a cache miss and both
# generated, writing the same output path underneath each other. Observed
# 2026-08-05: doc 3b96464c generated twice (458ms and 583ms) and uvicorn raised
# `RuntimeError: Response content shorter than Content-Length` — one response
# had measured the file, the other rewrote it mid-send, so the promised byte
# count no longer existed. Intermittent, and it corrupts an in-flight response
# rather than failing the generation.
#
# Keyed per document, not global: different documents must still generate in
# parallel, and a global lock would serialise a whole grid of thumbnails.
# The registry itself is guarded so the keys can be created concurrently.
_thumbnail_locks: dict[str, threading.Lock] = {}
_thumbnail_locks_guard = threading.Lock()


def _thumbnail_lock(doc_id: str) -> threading.Lock:
    with _thumbnail_locks_guard:
        return _thumbnail_locks.setdefault(doc_id, threading.Lock())


_executor_lock = threading.Lock()


def _get_executor() -> ThreadPoolExecutor:
    """Get or create the background executor."""
    global _executor
    with _executor_lock:
        if _executor is None:
            _executor = ThreadPoolExecutor(
                max_workers=settings.max_workers, thread_name_prefix="thumb"
            )
    return _executor


def ensure_thumbnails(
    docs: list["Document"],
    on_progress: Callable[[str, Path | None], None] | None = None,
) -> list[Future]:
    """Batch generate thumbnails in background threads.

    Args:
        docs: Documents to generate thumbnails for
        on_progress: Callback when each thumbnail is ready.
            Called with (doc_id, path) - path is None on failure.

    Returns:
        List of futures for tracking completion
    """
    executor = _get_executor()
    futures = []

    for doc in docs:
        if not _thumb_path(doc.id).exists():
            future = executor.submit(ensure_thumbnail, doc)
            if on_progress:
                # Capture doc.id for callback
                doc_id = doc.id
                future.add_done_callback(
                    lambda f, did=doc_id: on_progress(did, f.result())
                )
            futures.append(future)

    return futures


def ensure_displays(
    docs: list["Document"],
    on_progress: Callable[[str, Path | None], None] | None = None,
) -> list[Future]:
    """Batch generate display images in background threads."""
    executor = _get_executor()
    futures = []

    for doc in docs:
        if not _display_path(doc.id).exists():
            future = executor.submit(ensure_display, doc)
            if on_progress:
                doc_id = doc.id
                future.add_done_callback(
                    lambda f, did=doc_id: on_progress(did, f.result())
                )
            futures.append(future)

    return futures


# =============================================================================
# Cleanup
# =============================================================================


def cleanup_orphans(valid_doc_ids: set[str]) -> int:
    """Remove thumbnails for documents that no longer exist.

    Args:
        valid_doc_ids: Set of document IDs that still exist

    Returns:
        Number of files removed
    """
    removed = 0
    thumb_dir = settings.thumb_dir

    if not thumb_dir.exists():
        return 0

    for shard in thumb_dir.iterdir():
        if not shard.is_dir():
            continue

        for thumb_file in shard.iterdir():
            if not thumb_file.is_file():
                continue

            # Extract doc ID from filename
            doc_id = _derive_doc_id_from_thumb_name(thumb_file.stem)

            if doc_id not in valid_doc_ids:
                try:
                    thumb_file.unlink()
                    removed += 1
                except OSError as e:
                    logger.warning(f"Failed to remove {thumb_file}: {e}")

        # Remove empty shard directories
        if not any(shard.iterdir()):
            try:
                shard.rmdir()
            except OSError:
                pass

    if removed > 0:
        logger.info(f"Cleaned up {removed} orphaned thumbnails")

    return removed


def clear_all() -> int:
    """Remove all thumbnails. Use with caution.

    Returns:
        Number of files removed
    """

    thumb_dir = settings.thumb_dir
    if not thumb_dir.exists():
        return 0

    count = sum(1 for _ in thumb_dir.rglob("*.jpg"))

    shutil.rmtree(thumb_dir)
    thumb_dir.mkdir(parents=True, exist_ok=True)

    logger.info(f"Cleared {count} thumbnails")
    return count


# =============================================================================
# Stats
# =============================================================================


def stats(package_path: Path | None = None) -> dict:
    """Get storage statistics.

    Args:
        package_path: Package path for library-specific stats.
                     If None, uses global thumb_dir (backward compat).

    Returns:
        Dict with count, size_mb, shards
    """
    if package_path:
        thumb_dir = package_path / "storage" / "thumbnails"
    else:
        thumb_dir = settings.thumb_dir

    if not thumb_dir.exists():
        return {"count": 0, "size_mb": 0.0, "shards": 0}

    count = 0
    size = 0

    for f in thumb_dir.rglob("*.jpg"):
        count += 1
        size += f.stat().st_size

    return {
        "count": count,
        "size_mb": round(size / (1024 * 1024), 2),
        "shards": sum(1 for d in thumb_dir.iterdir() if d.is_dir()),
    }


async def save_uploaded_file(
    file,
    *,
    max_bytes: int | None = None,
    content_length: int | str | None = None,
    chunk_size: int = DEFAULT_UPLOAD_CHUNK_SIZE,
) -> Path:
    """Save an uploaded FastAPI file to a temporary location.

    Args:
        file: FastAPI UploadFile object

    Returns:
        Path to saved temporary file

    Note:
        The caller is responsible for cleanup of the temp file.
        Use this with ingest_file(mode=IngestMode.COPY) which will
        copy the file to library storage.
    """
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")

    max_allowed = settings.max_upload_bytes if max_bytes is None else int(max_bytes)
    if max_allowed <= 0:
        raise ValueError("max_bytes must be positive")

    if content_length not in (None, ""):
        try:
            declared_length = int(content_length)
        except (TypeError, ValueError):
            declared_length = None
        if declared_length is not None and declared_length > max_allowed:
            raise UploadTooLargeError(max_allowed)

    # Create temp file with same extension as uploaded file
    suffix = Path(file.filename).suffix if file.filename else ""

    # Create temp file (not auto-deleted, caller must clean up)
    fd, temp_path = tempfile.mkstemp(suffix=suffix, prefix="fichero_upload_")
    temp_path = Path(temp_path)

    try:
        total_bytes = 0
        with os.fdopen(fd, "wb") as f:
            while True:
                chunk = await file.read(chunk_size)
                if not chunk:
                    break
                total_bytes += len(chunk)
                if total_bytes > max_allowed:
                    raise UploadTooLargeError(max_allowed)
                f.write(chunk)

        logger.debug(f"Saved upload to temp: {temp_path}")
        return temp_path

    except Exception as e:
        # Clean up on error
        try:
            temp_path.unlink()
        except OSError:
            pass
        raise e


def shutdown() -> None:
    """Shutdown background executor. Call on app exit."""
    global _executor
    with _executor_lock:
        if _executor is not None:
            _executor.shutdown(wait=False)
            _executor = None


# =============================================================================
# Convenience - Document Path Properties
# =============================================================================


def expected_thumbnail_path(doc_id: str, package_path: Path | None = None) -> Path:
    """Get expected thumbnail path (may not exist yet).

    Args:
        doc_id: Document ID
        package_path: Package path for library-specific path.
                     If None, uses global thumb_dir (backward compat).

    Returns:
        Path to expected thumbnail location
    """
    return _thumb_path(doc_id, package_path)


def expected_display_path(doc_id: str, package_path: Path | None = None) -> Path:
    """Get expected display image path (may not exist yet).

    Args:
        doc_id: Document ID
        package_path: Package path for library-specific path.
                     If None, uses global thumb_dir (backward compat).

    Returns:
        Path to expected display image location
    """
    return _display_path(doc_id, package_path)


def has_thumbnail(doc_id: str, package_path: Path | None = None) -> bool:
    """Check if thumbnail exists on disk.

    Args:
        doc_id: Document ID
        package_path: Package path for library-specific check.
                     If None, uses global thumb_dir (backward compat).

    Returns:
        True if thumbnail file exists
    """
    return _thumb_path(doc_id, package_path).exists()


def has_display(doc_id: str, package_path: Path | None = None) -> bool:
    """Check if display image exists on disk.

    Args:
        doc_id: Document ID
        package_path: Package path for library-specific check.
                     If None, uses global thumb_dir (backward compat).

    Returns:
        True if display image file exists
    """
    return _display_path(doc_id, package_path).exists()


def get_thumbnail(
    doc: "Document",
    package_path: Path | None = None,
    db: "Database | None" = None,
) -> Path | None:
    """Get thumbnail path if it exists, else None.

    Does NOT generate - use ensure_thumbnail() for that.

    Args:
        doc: Document to get thumbnail for
        package_path: Path to .fichero package (if None, uses global base_path)
    """
    path, _, _, _ = _resolve_thumbnail_cache_candidate(
        doc,
        package_path=package_path,
        db=db,
        size=settings.thumb_size,
    )
    return path


def last_good_thumbnail(doc: "Document", package_path: Path | None = None) -> Path | None:
    """The newest thumbnail already on disk for this document, whatever source revision it was cut from, else None.

    A request that finds no thumbnail for the CURRENT revision (an edit or a run moved it) serves this one at once and has
    the current one made after, so a thumbnail never waits on a run (#7117). Touches no database."""
    shard = _thumb_path(doc.id, package_path).parent
    try:
        found = [p for p in shard.glob(f"{doc.id}__*.jpg") if p.is_file()]
        alias = _thumb_path(doc.id, package_path)
        if alias.is_file():
            found.append(alias)
        return max(found, key=lambda p: p.stat().st_mtime_ns, default=None)
    except OSError:
        return None


def thumbnail_is_being_made(doc_id: str) -> bool:
    """True while some thread holds this document's thumbnail lock (a refresh or a run's regeneration is writing it)."""
    lock = _thumbnail_lock(doc_id)
    if lock.acquire(blocking=False):
        lock.release()
        return False
    return True


def get_display(
    doc: "Document", package_path: Path | None = None, db: "Database | None" = None
) -> Path | None:
    """Get display image path if it exists, else None.

    Args:
        doc: Document to get display image for
        package_path: Path to .fichero package (if None, uses global base_path)
    """
    path = _display_path(doc.id, package_path)
    source = (
        resolve_edited_source(doc, db, wait=False)
        if db is not None
        else resolve_source(doc, library_root=package_path)
    )
    return path if path.exists() and source and path.stat().st_mtime_ns >= source.stat().st_mtime_ns else None


# =============================================================================
# Snapshot functions — implemented in storage_snapshots.py, re-exported here
# =============================================================================

from fichero_server.db.storage_snapshots import (  # noqa: F401, E402 (re-exported)
    _delete_snapshot_record,
    _enforce_retention,
    _load_all_snapshot_records,
    _save_snapshot_record,
    _snapshot_records_path,
    auto_snapshot_before_risky_operation,
    delete_snapshot,
    has_scheduled_snapshots_enabled,
    list_snapshots,
    periodic_snapshot_loop,
    restore_snapshot,
    run_due_scheduled_snapshots,
    snapshot_library,
    start_periodic_snapshot_task,
    stop_periodic_snapshot_task,
)
