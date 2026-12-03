"""The blind round is scored once (#6968, `hands.bench.blind-round-is-scored-once`).

A ledger is one JSON list of scoring rows. `record` stamps a row "blind" when the ledger holds no earlier row for the
same hand and manifest version, and "not blind" otherwise; the row carries the commit it ran at. `published` keeps the
blind rows only.
"""

from __future__ import annotations

import json
from pathlib import Path

BLIND = "blind"
NOT_BLIND = "not blind"


def load(path: Path) -> list[dict]:
    path = Path(path)
    return json.loads(path.read_text()) if path.exists() else []


def record(path: Path, *, hand: str, manifest_version: int, commit: str, figures: dict) -> dict:
    """Append a scoring row to the ledger and return it."""
    rows = load(path)
    seen = any(r["hand"] == hand and r["manifest_version"] == manifest_version for r in rows)
    row = {"hand": hand, "manifest_version": manifest_version, "commit": commit,
           "stamp": NOT_BLIND if seen else BLIND, "figures": figures}
    Path(path).write_text(json.dumps(rows + [row], indent=2, sort_keys=True))
    return row


def published(rows: list[dict]) -> list[dict]:
    return [r for r in rows if r["stamp"] == BLIND]
