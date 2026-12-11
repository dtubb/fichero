"""Every document's id, stored path and trash mark, for Empty Trash's storage plan (`safety.trash.empty-says-what-will-go`). The SQL lives
here, behind one typed function, so `api/routes/document/trash_storage.py` holds none (the #1876 rule)."""
from __future__ import annotations

from typing import Any


def id_path_deleted(db: Any) -> list[tuple[str, Any, Any]]:
    """(id, path, deleted_at) of every document, trashed ones included."""
    return [tuple(r) for r in db.execute_fetchall("SELECT id, path, deleted_at FROM documents") or []]


def stored_path_in_package(dest: Any, package: Any) -> str:
    """What to record for a file the engine wrote: `files/<shard>/<name>` when it is inside `package`, else the absolute path
    unchanged. A package-relative path survives the package being copied or moved (#7093)."""
    from pathlib import Path

    if package is None:
        return str(dest)
    try:
        return Path(dest).relative_to(Path(package)).as_posix()
    except ValueError:
        return str(dest)


def package_file(package: Any, stored: str) -> Any:
    """The file a stored path names: a relative one is under `package`, an absolute one is itself."""
    from pathlib import Path

    candidate = Path(stored)
    return candidate if candidate.is_absolute() else Path(package) / candidate
