"""Pins `sources_folder.ensure_sources_folder_on_open`: the first open of a project makes its top-level Sources
folder and records that it did; after that, the open never makes one again, even if the person deleted it.

Uses the unit `db` fixture, a real database under `tmp_path`.
"""

from __future__ import annotations

from fichero_server.importers.sources_folder import (
    SOURCES_FOLDER_NAME,
    ensure_sources_folder_on_open,
    find_sources_folder,
)
from fichero_server.models import DocType, Document
from fichero_server.models.knowledge import LibrarySetting

MARKER = "sources_folder.created"


def _sources_folders(db) -> list[Document]:
    return [
        d
        for d in db.query(Document, parent_id=None, name=SOURCES_FOLDER_NAME)
        if d.doc_type == DocType.folder and d.deleted_at is None
    ]


def test_the_first_open_makes_one_sources_folder_and_records_it(db):
    """Normal input: a project with no marker gets one top-level Sources folder, and the marker names its id.
    A second open adds no folder."""
    assert _sources_folders(db) == []

    ensure_sources_folder_on_open(db)
    ensure_sources_folder_on_open(db)

    folders = _sources_folders(db)
    assert len(folders) == 1
    marker = db.get(LibrarySetting, MARKER)
    assert marker is not None
    assert marker.value == folders[0].id
    assert find_sources_folder(db).id == folders[0].id


def test_a_deleted_sources_folder_is_not_made_again_after_the_first_open(db):
    """Edge: once the marker is set, an open leaves the project alone; a folder the person deleted stays
    deleted."""
    ensure_sources_folder_on_open(db)
    for folder in _sources_folders(db):
        db.delete(folder)

    ensure_sources_folder_on_open(db)

    assert _sources_folders(db) == []
