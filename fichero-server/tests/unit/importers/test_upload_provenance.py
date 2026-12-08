"""#4471 part 3: an upload's temp name must never become provenance.

The source name is provenance in an archival tool — a document recorded as
``fichero_upload_<random>.pdf`` has lost the fact connecting it to the
physical original, and nobody can cite a tempfile. ``original_filename``
rides INTO ``ingest_file`` (not a post-hoc rename): the display name is
right BEFORE page children are named, and the server temp path is never
recorded as source_path/source_folder.
"""

from pathlib import Path

from fichero_server.importers.ingest import IngestMode, ingest_file


def _upload_temp(tmp_path: Path, name: str = "fichero_upload_ab12cd.jpg") -> Path:
    temp = tmp_path / name
    temp.write_bytes(b"fake image bytes")
    return temp


def test_original_filename_is_the_document_name(tmp_path):
    doc = ingest_file(
        _upload_temp(tmp_path),
        mode=IngestMode.COPY,
        save=False,
        package_path=tmp_path / "Lib.fichero",
        extract_metadata=False,
        extract_text=False,
        original_filename="Diario 1893 - abril.jpg",
    )
    assert doc.name == "Diario 1893 - abril.jpg"
    assert "fichero_upload" not in doc.name


def test_temp_path_is_not_recorded_as_source(tmp_path):
    doc = ingest_file(
        _upload_temp(tmp_path),
        mode=IngestMode.COPY,
        save=False,
        package_path=tmp_path / "Lib.fichero",
        extract_metadata=False,
        extract_text=False,
        original_filename="Diario 1893 - abril.jpg",
    )
    assert doc.metadata.get("source_filename") == "Diario 1893 - abril.jpg"
    for key in ("source_path", "source_folder", "source_mtime"):
        assert key not in doc.metadata, (
            f"{key} would record the server temp dir — a lie about origin, "
            "not provenance"
        )


def test_path_based_ingest_keeps_real_source_path(tmp_path):
    """No original_filename (the path IS the source, e.g. folder ingest):
    behaviour unchanged — real path recorded, name from the file."""
    real = tmp_path / "Diario 1893 - mayo.jpg"
    real.write_bytes(b"fake image bytes")
    doc = ingest_file(
        real,
        mode=IngestMode.COPY,
        save=False,
        package_path=tmp_path / "Lib.fichero",
        extract_metadata=False,
        extract_text=False,
    )
    assert doc.name == "Diario 1893 - mayo.jpg"
    assert doc.metadata.get("source_path") == str(real)
    assert "source_filename" not in doc.metadata


def test_pdf_pages_inherit_the_real_name(tmp_path):
    """The live defect (#4465 round trip): pages listed as
    'fichero_upload_….pdf - Page N'. Pages are named from parent_doc.name
    during ingest, so the real name must be in place before they exist."""
    import shutil

    from tests.fixture_paths import sample_file

    temp = tmp_path / "fichero_upload_zz99.pdf"
    shutil.copyfile(sample_file("multipage.pdf"), temp)

    from fichero_server.db import Database

    lib = tmp_path / "Lib.fichero"
    lib.mkdir()
    db = Database(lib / "fichero.duckdb")
    try:
        doc = ingest_file(
            temp,
            mode=IngestMode.COPY,
            save=True,
            db=db,
            package_path=lib,
            extract_metadata=False,
            extract_text=True,
            auto_embed=False,
            original_filename="Marshall Diary 1893.pdf",
        )
        from fichero_server.models import Document

        pages = db.query(Document, parent_id=doc.id)
        assert pages, "fixture PDF should split into pages"
        for page in pages:
            assert page.name.startswith("Marshall Diary 1893.pdf - Page"), page.name
            assert "fichero_upload" not in page.name
    finally:
        db.close()


def test_upload_route_makes_its_page_through_the_one_file_body(client, db, monkeypatch):
    """`POST /api/documents/import-batch` calls `import_file_impl` on the staged bytes: the import-root check
    runs on the staged path and one audit row is written."""
    from fichero_server.api.routes.ingest import core
    from fichero_server.models import ActionAudit, Document

    import os
    import tempfile

    # The staged temp file is checked against the import roots; a test run's temp dir is not one by default.
    monkeypatch.setenv(
        "FICHERO_LIBRARY_ALLOWED_ROOTS",
        os.pathsep.join(p for p in (os.environ.get("FICHERO_LIBRARY_ALLOWED_ROOTS", ""), tempfile.gettempdir()) if p),
    )
    checked: list[str] = []
    real_check = core._validate_ingest_path
    monkeypatch.setattr(core, "_validate_ingest_path", lambda raw: (checked.append(raw), real_check(raw))[1])
    before = len(db.query(ActionAudit))

    r = client.post("/api/documents/import-batch", files=[("files", ("Diario 1893.txt", b"hello diary", "text/plain"))])

    assert r.status_code == 200, r.text
    [made] = r.json()["documents"]
    assert made["name"] == "Diario 1893.txt"
    assert len(checked) == 1 and "fichero_upload" in checked[0]
    assert db.get(Document, made["id"]) is not None
    assert len(db.query(ActionAudit)) == before + 1


def test_the_second_file_import_body_is_gone():
    from fichero_server.api.routes.document import documents

    assert not hasattr(documents, "import_uploaded_file_impl")


def test_the_one_file_upload_route_is_gone_from_the_contract(client):
    paths = client.get("/openapi.json").json()["paths"]

    assert "/api/documents/import" not in paths
    assert "/api/documents/import-batch" in paths
    assert client.post("/api/documents/import", files={"file": ("a.txt", b"x", "text/plain")}).status_code in (404, 405)
