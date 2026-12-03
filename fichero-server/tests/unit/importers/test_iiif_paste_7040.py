"""A pasted IIIF link is unwrapped, its folder exists with progress before the job runs, and an unreadable source is
refused in words (#7040). A fake IIIF server answers; nothing is fetched live."""

from __future__ import annotations

import base64
import json
import urllib.parse

import pytest

from fichero_server.execution import jobs
from fichero_server.importers import iiif_source
from fichero_server.importers.iiif_import import unwrap_iiif_url
from fichero_server.media import iiif_engine, iiif_fetch
from fichero_server.models import Document
from tests.unit.importers.test_iiif_by_reference import HOST, FakeIIIFServer, _manifest3

MANIFEST = f"{HOST}/x/manifest"
QUOTED = urllib.parse.quote(MANIFEST, safe="")
STATE = {"type": "Annotation", "motivation": ["contentState"], "target": {"id": f"{MANIFEST}/canvas/1", "type": "Canvas",
         "partOf": [{"id": MANIFEST, "type": "Manifest"}]}}


@pytest.mark.parametrize("pasted", [
    f"https://viewer.example/view?manifest={QUOTED}",
    f"https://viewer.example/view#?manifest={QUOTED}",
    f"https://viewer.example/view?iiif-content={QUOTED}",
    f"https://viewer.example/view?iiif-content={urllib.parse.quote(json.dumps(STATE))}",
    "https://viewer.example/view?iiif-content=" + base64.urlsafe_b64encode(json.dumps(STATE).encode()).decode().rstrip("="),
    f"https://viewer.example/view?iiifManifestId={QUOTED}",
])
def test_a_viewer_link_unwraps_to_the_manifest_address(pasted):
    assert unwrap_iiif_url(pasted) == MANIFEST


def test_a_plain_address_is_unchanged():
    assert unwrap_iiif_url(f"  {MANIFEST} ") == MANIFEST


@pytest.fixture
def served(monkeypatch):
    manifest = _manifest3("x", 320)
    manifest["provider"] = [{"label": {"en": ["The Archive"]}}]
    server = FakeIIIFServer({manifest["id"]: manifest})
    monkeypatch.setattr(iiif_fetch, "urllib_get_once", server.get)
    monkeypatch.setattr(iiif_engine, "refusal", lambda url: "")
    return server


def test_a_wrapped_link_makes_the_folder_at_once_with_progress_and_clears_it_after(client, db, served, jobs_run_by_the_test):
    started = client.post("/api/iiif/import", json={"url": f"https://viewer.example/v?manifest={QUOTED}"})
    assert started.status_code == 200, started.text
    folder = iiif_source.bound_folder(db, MANIFEST)
    assert folder.name == "x"
    assert folder.metadata["iiif_importing_total"] == 320 and folder.metadata["iiif_importing_done"] == 0
    assert folder.metadata["iiif_provider"] == "The Archive"

    job = jobs.read_job(db, started.json()["job_id"])
    iiif_source.register_job_kinds()
    jobs.KINDS[iiif_source.IMPORT_KIND].run(db, job["subject"])
    folder = db.get(Document, folder.id)
    assert len(db.query(Document, parent_id=folder.id)) == 320
    assert not any(k in folder.metadata for k in iiif_source.PROGRESS_KEYS)


def test_a_failed_job_clears_the_progress(client, db, served, jobs_run_by_the_test, monkeypatch):
    started = client.post("/api/iiif/import", json={"url": MANIFEST})
    job = jobs.read_job(db, started.json()["job_id"])

    def boom(*a, **k):
        raise RuntimeError("server went away")

    monkeypatch.setattr(iiif_source, "import_source", boom)
    iiif_source.register_job_kinds()
    with pytest.raises(RuntimeError):
        jobs.KINDS[iiif_source.IMPORT_KIND].run(db, job["subject"])
    folder = iiif_source.bound_folder(db, MANIFEST)
    assert not any(k in folder.metadata for k in iiif_source.PROGRESS_KEYS)


@pytest.mark.parametrize("document, reason", [
    (None, "the server did not give it"),
    ("not json", "it is not JSON"),
    ({"type": "Canvas", "id": f"{HOST}/c"}, "not a IIIF manifest or collection"),
])
def test_an_unreadable_source_is_refused_naming_the_url_and_the_reason(client, served, monkeypatch, document, reason):
    url = f"{HOST}/bad"
    if document == "not json":
        monkeypatch.setattr(iiif_fetch, "urllib_get_once", lambda u, t: (200, {}, b"<html>"))
    elif document:
        served.documents[url] = document
    r = client.post("/api/iiif/import", json={"url": url})
    assert r.status_code == 422, r.text
    assert url in r.json()["detail"] and reason in r.json()["detail"]
