"""One file of a multipart upload, open only while it is read into the request (#4579)."""

from __future__ import annotations

from pathlib import Path
from typing import Any


class OpenedWhileRead:
    """One file of a multipart upload, open only while httpx reads it into the request (#4579), so a folder of
    more files than the process may hold open can be sent. httpx asks a part its length with ``tell`` and
    ``seek`` to the end, answered here from the file's size without opening it, then rewinds and reads to the end.
    A file that cannot be measured or opened raises the ``OSError`` of the failed call."""

    def __init__(self, path: Path):
        self._path = path
        self._size = path.stat().st_size
        self._handle: Any = None

    def tell(self) -> int:
        return self._handle.tell() if self._handle is not None else 0

    def seek(self, offset: int, whence: int = 0) -> int:
        if offset != 0 or whence not in (0, 2):
            raise OSError(f"an upload part is only rewound or measured, not sought to {offset} from {whence}")
        if whence == 2:
            return self._size
        self.close()
        return 0

    def read(self, size: int = -1) -> bytes:
        if self._handle is None:
            self._handle = self._path.open("rb")
        chunk = self._handle.read(size)
        if not chunk:
            self.close()
        return chunk

    def close(self) -> None:
        if self._handle is not None:
            self._handle.close()
            self._handle = None
