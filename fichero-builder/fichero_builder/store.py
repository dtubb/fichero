"""builder-console.store.one-database: one SQLite database, `<state>/harness.sqlite`, rebuilt from `journal.jsonl`.

The journal stays the append-only event log. The store copies each complete journal line into `events` and records how far it
has read (a byte offset and a line count) in the same transaction, so a line written to the journal but not yet copied (a
crash between the two writes) is copied on the next open. A torn last line (no newline) is left for the next sync.
Stdlib `sqlite3` only: the harness has no runtime dependencies, so the records are plain dataclasses, not Pydantic models.

Built: the events table, `sync`, `rebuild`, the crash repair. Not built: the ladder and review rows, the queue.json
migration, the pages and verbs reading through this module (today `console.py` still reads the files)."""
from __future__ import annotations

import json
import sqlite3
import sys
from dataclasses import dataclass
from pathlib import Path

from fichero_builder import throughput


BATCH = 5000  # rows per transaction


class StoreError(RuntimeError):
    pass


@dataclass(frozen=True)
class Event:
    line: int  # 1-based line number in journal.jsonl
    ts: str
    event: str
    body: dict


SCHEMA = """
CREATE TABLE IF NOT EXISTS events (line INTEGER PRIMARY KEY, ts TEXT NOT NULL, event TEXT NOT NULL, body TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
INSERT OR IGNORE INTO meta VALUES ('offset', '0');
INSERT OR IGNORE INTO meta VALUES ('lines', '0');
INSERT OR IGNORE INTO meta VALUES ('ino', '0');
INSERT OR IGNORE INTO meta VALUES ('head', '');
"""


class Store:
    def __init__(self, db: Path):
        db = Path(db)
        db.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(db)
        self.db.executescript(SCHEMA)

    def close(self) -> None:
        self.db.close()

    def _text(self, key: str) -> str:
        return self.db.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()[0]

    def _meta(self, key: str) -> int:
        return int(self._text(key))

    def _apply(self, rows: list[tuple], lines: int, **meta: int | str) -> None:
        with self.db:  # one transaction: the rows and how far they reach land together or not at all
            self.db.executemany("INSERT INTO events VALUES (?, ?, ?, ?)", rows)
            self.db.executemany("INSERT OR REPLACE INTO meta VALUES (?, ?)", [("lines", str(lines)), *((k, str(v)) for k, v in meta.items())])

    @staticmethod
    def _row(raw: bytes, n: int) -> tuple | None:
        if not raw.strip():
            return None
        body = json.loads(raw)  # a complete line that does not parse is a corrupt journal: fail loudly
        return (n, str(body.get("ts", "")), str(body.get("event", "")), json.dumps(body, sort_keys=True))

    def sync(self, journal: Path) -> int:
        """Copy the current journal's complete lines past what is applied, in one transaction; returns how many were copied.
        The journal's identity (inode and first bytes, as `journal.read_cached` checks) must be the one the store has applied:
        a rotated or rewritten journal refuses, because reading it from the old offset would copy unrelated lines."""
        journal = Path(journal)
        if not journal.exists():
            return 0
        offset, lines, ino, head = self._meta("offset"), self._meta("lines"), self._meta("ino"), bytes.fromhex(self._text("head"))
        st = journal.stat()
        with journal.open("rb") as f:
            now = f.read(256)
            if offset and (st.st_ino != ino or st.st_size < offset or not now.startswith(head[: len(now)]) or len(now) < len(head)):
                raise StoreError(f"{journal} was rotated or rewritten since the store read it: rebuild the store")
            f.seek(offset)
            rows, end, copied = [], offset, 0
            for raw in f:  # streamed: a 500 MB journal is never held whole
                if not raw.endswith(b"\n"):
                    break  # a line without its newline is still being written: left for the next sync
                lines += 1
                end += len(raw)
                if (r := self._row(raw, lines)):
                    rows.append(r)
                if len(rows) >= BATCH:  # a first sync of a huge journal commits as it goes, not at the end
                    self._apply(rows, lines, offset=end, ino=st.st_ino, head=now.hex())
                    copied, rows = copied + len(rows), []
        if rows or end > offset:
            self._apply(rows, lines, offset=end, ino=st.st_ino, head=now.hex())
        return copied + len(rows)

    def rows(self) -> list[Event]:
        return [Event(line, ts, event, json.loads(body)) for line, ts, event, body in
                self.db.execute("SELECT line, ts, event, body FROM events ORDER BY line")]


def open_store(db: Path, journal: Path) -> Store:
    """Open the store and copy whatever the journal has that the store lacks (the crash repair)."""
    s = Store(db)
    s.sync(journal)
    return s


def rebuild(db: Path, journal: Path) -> Store:
    """Drop the database and replay every journal file (rotated ones, oldest first, then `journal`) into a new one: the one
    command that makes the store equal the journal."""
    db = Path(db)
    for p in (db, Path(f"{db}-wal"), Path(f"{db}-shm"), Path(f"{db}-journal")):
        p.unlink(missing_ok=True)
    s, lines, rows = Store(db), 0, []
    for p in throughput.files(Path(journal).parent)[:-1]:  # rotated files, oldest first
        with throughput._open(p) as f:
            for raw in f:
                lines += 1
                if (r := s._row(raw, lines)):
                    rows.append(r)
                if len(rows) >= BATCH:  # a long history commits as it goes: the rotated rows are never all held at once
                    s._apply(rows, lines)
                    rows = []
    s._apply(rows, lines)
    s.sync(journal)  # the live journal: from offset 0, tracking its identity
    return s


if __name__ == "__main__":
    if len(sys.argv) != 4 or sys.argv[1] != "rebuild":
        raise SystemExit("usage: python -m fichero_builder.store rebuild <journal.jsonl> <harness.sqlite>")
    rebuild(Path(sys.argv[3]), Path(sys.argv[2])).close()
