"""What kind of volume a library lives on (#8082).

DuckDB's file lock is not reliable on a network volume (SMB, NFS, AFP, WebDAV), and a folder a sync service
covers can be uploaded mid-write or opened by a second Mac. This names the kind so the log and the open
response can say it. It is a warning, not a refusal: whether to refuse is the maintainer's ruling.

ponytail: macOS `statfs` through ctypes; another platform reports "unknown" and no warning.
"""

from __future__ import annotations

import ctypes
import logging
import sys
from pathlib import Path

logger = logging.getLogger(__name__)

NETWORK_FS = {"smbfs", "nfs", "afpfs", "webdav", "cifs", "ftp"}
# A synced folder is an ordinary local volume to statfs; the place on disk is what names it.
SYNC_MARKERS = (("/Library/CloudStorage/", "a File Provider folder"), ("/Library/Mobile Documents/", "iCloud Drive"))


class _Statfs(ctypes.Structure):  # struct statfs, 64-bit inode layout (macOS)
    _fields_ = [
        ("f_bsize", ctypes.c_uint32), ("f_iosize", ctypes.c_int32),
        ("f_blocks", ctypes.c_uint64), ("f_bfree", ctypes.c_uint64), ("f_bavail", ctypes.c_uint64),
        ("f_files", ctypes.c_uint64), ("f_ffree", ctypes.c_uint64),
        ("f_fsid", ctypes.c_int32 * 2), ("f_owner", ctypes.c_uint32), ("f_type", ctypes.c_uint32),
        ("f_flags", ctypes.c_uint32), ("f_fssubtype", ctypes.c_uint32),
        ("f_fstypename", ctypes.c_char * 16), ("f_mntonname", ctypes.c_char * 1024),
        ("f_mntfromname", ctypes.c_char * 1024), ("f_reserved", ctypes.c_uint32 * 8),
    ]


def _fstypename(path: str) -> str | None:
    """The filesystem type name of the volume holding `path` (`apfs`, `smbfs`, ...), or None when it cannot be read."""
    if sys.platform != "darwin":
        return None
    buf = _Statfs()
    if ctypes.CDLL(None, use_errno=True).statfs(path.encode(), ctypes.byref(buf)) != 0:
        logger.warning("statfs failed for %s: errno %s", path, ctypes.get_errno())
        return None
    return buf.f_fstypename.decode(errors="replace")


def volume_kind(path: str | Path) -> tuple[str, str | None]:
    """(kind, warning): kind is "local", "network", "synced" or "unknown"; the warning is None for "local"."""
    resolved = str(Path(path).expanduser().resolve())
    fstype = _fstypename(resolved)
    if fstype is not None and fstype.lower() in NETWORK_FS:
        return "network", (
            f"This library is on a network volume ({fstype}). DuckDB's file lock is not reliable there: "
            "two Macs opening it can corrupt it."
        )
    for marker, name in SYNC_MARKERS:
        if marker in resolved + "/":
            return "synced", (
                f"This library is in {name}. A sync service can upload it mid-write, and a second Mac opening "
                "the same package is not protected by any lock."
            )
    return ("local", None) if fstype is not None else ("unknown", None)
