"""One type per entity across runs: a re-run keeps the stored type (#8183)."""
from __future__ import annotations

import tempfile
from pathlib import Path

from fichero_server.db import Database
from fichero_server.models.knowledge import EntityType
from fichero_server.workflows.tools._entity_writer import upsert_entity


def _upsert(db, kind, page):
    return upsert_entity(db, canonical_name="Nóvita", entity_type=kind, source_document_id=page)


def test_a_rerun_over_the_same_page_keeps_the_stored_type():
    with tempfile.TemporaryDirectory() as tmp:
        db = Database(Path(tmp) / "t.fichero")
        first = _upsert(db, EntityType.location, "page-1")
        again = _upsert(db, EntityType.organization, "page-1")
        assert again == first


def test_another_page_with_another_type_is_still_a_separate_row():
    with tempfile.TemporaryDirectory() as tmp:
        db = Database(Path(tmp) / "t.fichero")
        first = _upsert(db, EntityType.location, "page-1")
        other = _upsert(db, EntityType.organization, "page-2")
        assert other != first
