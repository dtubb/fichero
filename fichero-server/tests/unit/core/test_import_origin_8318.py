"""An import records who or what made each line, never the person who ran it (#8318, item 2).

WHY: lines of a pass imported from a model carried `read_by: owner` -- the importing person -- so unchecked
machine text read as a person's reading. A file's own named person is kept; every other line has no maker of
a person, and a reading of it names itself "unknown" until a person edits or checks it.
"""
from __future__ import annotations

import pytest

import fichero_server.api.main  # noqa: F401  (registers every action)
from fichero_server.actions.registry import ActionContext, registry
from fichero_server.formats import write_page
from fichero_server.models import ContentRepresentation, DocType, Document, FileType, Status
from fichero_server.models.knowledge import ProvenanceKind
from fichero_server.page_export import page_from_library
from tests.unit.core.test_export_reads_the_record import LINES, library  # noqa: F401  (fixture)
from tests.unit.core.test_who_made_it_round_trips_6802 import made  # noqa: F401  (fixture)

pytestmark = pytest.mark.source_model

OWNER = ActionContext(actor="owner", library_path=None, is_bootstrap=True)


def test_an_import_names_no_person_for_a_line_nobody_signed(db, made, tmp_path):  # noqa: F811
    page, _ = page_from_library(db, made["doc"].id)
    data, _report = write_page("pagexml", page)
    path = tmp_path / "acta.page.xml"
    path.write_bytes(data)
    fresh = Document(name="acta.jpg", doc_type=DocType.file, file_type=FileType.image,
                     path=made["doc"].path, status=Status.completed)
    db.save(fresh)
    registry.invoke(db, "format.import", {"document_id": fresh.id, "path": str(path)}, OWNER)

    stored = [r for r in db.query(ContentRepresentation, document_id=fresh.id)
              if r.kind == "transcription" and r.level is None]
    assert stored
    by_text = {r.content: r for r in stored}
    assert by_text[LINES[1]].created_by is None
    assert by_text[LINES[1]].provenance_kind is ProvenanceKind.external_import
    assert "owner" not in {r.created_by for r in stored}
    # a person the file names is still restored
    assert by_text[LINES[0]].created_by == "Ana Ruiz"


def test_the_migration_clears_the_importing_person_from_existing_rows(db, made):  # noqa: F811
    from fichero_server.maintenance.converted_readings import clear_import_actor

    (row,) = [r for r in db.query(ContentRepresentation, document_id=made["doc"].id)
              if r.kind == "transcription" and r.content == LINES[1]]
    row.provenance_kind, row.created_by, row.producer_tool, row.producer_model = ProvenanceKind.external_import, "owner", None, None
    db.save(row)
    clear_import_actor(db)
    clear_import_actor(db)
    after = db.get(ContentRepresentation, row.id)
    assert (after.created_by, after.producer_tool) == (None, "file-import")
