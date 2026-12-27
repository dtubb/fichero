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
"""


class Store:
    def __init__(self, db: Path):
        db = Path(db)
        db.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(db)
        self.db.executescript(SCHEMA)

    def close(self) -> None:
        self.db.close()

    def _meta(self, key: str) -> int:
        return int(self.db.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()[0])

    def sync(self, journal: Path) -> int:
        """Copy the journal's complete lines past what is applied, in one transaction. Returns how many lines were copied.
        ponytail: reads from the applied byte offset to the end, so a sync costs the new bytes only."""
        journal = Path(journal)
        if not journal.exists():
            return 0
        offset, lines = self._meta("offset"), self._meta("lines")
        size = journal.stat().st_size
        if size < offset:
            raise StoreError(f"{journal} is {size} bytes, shorter than the {offset} the store has applied: rebuild the store")
        with journal.open("rb") as f:
            f.seek(offset)
            chunk = f.read()
        end = chunk.rfind(b"\n") + 1  # a line without its newline is still being written: left for the next sync
        if end == 0:
            return 0
        rows = []
        for raw in chunk[:end].split(b"\n")[:-1]:
            lines += 1
            if not raw.strip():
                continue
            body = json.loads(raw)  # a complete line that does not parse is a corrupt journal: fail loudly
            rows.append((lines, str(body.get("ts", "")), str(body.get("event", "")), json.dumps(body, sort_keys=True)))
        with self.db:  # one transaction: the rows and how far they reach land together or not at all
            self.db.executemany("INSERT INTO events VALUES (?, ?, ?, ?)", rows)
            self.db.execute("UPDATE meta SET value = ? WHERE key = 'offset'", (str(offset + end),))
            self.db.execute("UPDATE meta SET value = ? WHERE key = 'lines'", (str(lines),))
        return len(rows)

    def rows(self) -> list[Event]:
        return [Event(line, ts, event, json.loads(body)) for line, ts, event, body in
                self.db.execute("SELECT line, ts, event, body FROM events ORDER BY line")]


def open_store(db: Path, journal: Path) -> Store:
    """Open the store and copy whatever the journal has that the store lacks (the crash repair)."""
    s = Store(db)
    s.sync(journal)
    return s


def rebuild(db: Path, journal: Path) -> Store:
    """Drop the database and copy the whole journal into a new one. The one command that makes the store equal the journal."""
    db = Path(db)
    for p in (db, Path(f"{db}-wal"), Path(f"{db}-shm"), Path(f"{db}-journal")):
        p.unlink(missing_ok=True)
    s = Store(db)
    s.sync(journal)
    return s


if __name__ == "__main__":
    if len(sys.argv) != 4 or sys.argv[1] != "rebuild":
        raise SystemExit("usage: python -m fichero_builder.store rebuild <journal.jsonl> <harness.sqlite>")
    rebuild(Path(sys.argv[3]), Path(sys.argv[2])).close()
