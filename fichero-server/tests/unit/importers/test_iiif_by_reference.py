"""A IIIF archive imported by reference (#5398 slice 2): documents that point at their Image API
services, no image downloaded.

The target is archives like the British Library's Endangered Archives Programme: millions of images
on someone else's server. Here a fake IIIF server answers manifests and collections, and counts every
request, so the tests can say exactly what crossed the network.
"""
from __future__ import annotations

import json

import pytest

from fichero_server.importers.iiif_import import import_iiif_url, parse_iiif_url
from fichero_server.media.iiif_fetch import PoliteFetcher
from fichero_server.models import Document
from tests.unit.importers.test_iiif_import import _TestClientAdapter

HOST = "https://iiif.archive.example"


def _manifest3(name: str, canvases: int) -> dict:
    return {
        "@context": "http://iiif.io/api/presentation/3/context.json", "id": f"{HOST}/{name}/manifest", "type": "Manifest",
        "label": {"en": [name]}, "rights": "http://creativecommons.org/licenses/by-nc/4.0/",
        "requiredStatement": {"label": {"en": ["Attribution"]}, "value": {"en": ["Endangered Archives Programme"]}},
        "metadata": [{"label": {"en": ["Reference"]}, "value": {"en": [f"EAP000/{name}"]}}],
        "items": [{
            "id": f"{HOST}/{name}/canvas/{i}", "type": "Canvas", "label": {"none": [f"f. {i}"]},
            "width": 4000, "height": 6000,
            "items": [{"type": "AnnotationPage", "items": [{
                "type": "Annotation", "motivation": "painting",
                "body": {"id": f"{HOST}/img/{name}/{i}/full/max/0/default.jpg", "type": "Image", "format": "image/jpeg",
                         "width": 4000, "height": 6000,
                         "service": [{"id": f"{HOST}/img/{name}/{i}", "type": "ImageService3", "profile": "level1"}]},
            }]}],
        } for i in range(1, canvases + 1)],
    }


class FakeIIIFServer:
    def __init__(self, documents: dict[str, dict]) -> None:
        self.documents = documents
        self.requests: list[str] = []

    def get(self, url, timeout):
        self.requests.append(url)
        doc = self.documents.get(url)
        return (200, {}, json.dumps(doc).encode()) if doc else (404, {}, b"")


def test_a_thousand_canvas_manifest_becomes_a_thousand_pages_by_reference():
    """WHY: each page must keep what reading and viewing need (its canvas, its Image API service, the
    canvas's full size) and the manifest's metadata and rights, while nothing but the manifest is fetched."""
    manifest = _manifest3("vol1", 1000)
    server = FakeIIIFServer({manifest["id"]: manifest})
    parsed = parse_iiif_url(manifest["id"], fetcher=PoliteFetcher(get=server.get))

    pages = parsed.nodes[1:]
    assert len(pages) == 1000 and server.requests == [manifest["id"]]
    meta = pages[41]["metadata"]
    assert meta["iiif_id"] == f"{HOST}/vol1/canvas/42" and meta["iiif_service"] == f"{HOST}/img/vol1/42"
    assert (meta["width"], meta["height"]) == (4000, 6000) and meta["by_reference"] is True
    assert "iiif_rights" not in meta and "iiif_manifest_metadata" not in meta, "stored once, on the manifest's folder"
    folder = parsed.nodes[0]["metadata"]
    assert folder["iiif_rights"]["rights"].endswith("by-nc/4.0/")
    assert folder["iiif_rights"]["required_statement"]["value"] == "Endangered Archives Programme"
    assert folder["iiif_manifest_metadata"] == {"Reference": "EAP000/vol1"}
    assert pages[41]["images"][0]["source_path"] is None, "nothing local: the page is read by reference"


def test_a_collection_of_collections_is_followed_and_a_sample_stops_early():
    """WHY: an archive is a collection of collections of manifests; proving a recipe on a sample first
    means stopping after a few manifests, and saying so."""
    manifests = [_manifest3(f"vol{i}", 3) for i in range(1, 6)]
    inner = {"id": f"{HOST}/c/inner", "type": "Collection", "items": [{"id": m["id"], "type": "Manifest"} for m in manifests[2:]]}
    root = {"id": f"{HOST}/c/root", "type": "Collection", "label": {"en": ["EAP000"]},
            "items": [{"id": m["id"], "type": "Manifest"} for m in manifests[:2]] + [{"id": inner["id"], "type": "Collection"}]}
    server = FakeIIIFServer({root["id"]: root, inner["id"]: inner, **{m["id"]: m for m in manifests}})

    whole = parse_iiif_url(root["id"], fetcher=PoliteFetcher(get=server.get))
    assert whole.manifests_seen == 5 and len([n for n in whole.nodes if n["node_type"] == "page"]) == 15
    sample = parse_iiif_url(root["id"], fetcher=PoliteFetcher(get=server.get), max_manifests=2)
    assert sample.manifests_seen == 2 and any("sample" in w for w in sample.warnings)


def test_presentation_2_manifests_are_read_too():
    """WHY: many archives still serve Presentation 2 (sequences, canvases, images, resource, service)."""
    v2 = {"@id": f"{HOST}/v2/manifest", "@type": "sc:Manifest", "label": "Old volume", "license": "http://rightsstatements.org/vocab/InC/1.0/",
          "attribution": "Some Library", "sequences": [{"canvases": [{
              "@id": f"{HOST}/v2/canvas/1", "@type": "sc:Canvas", "label": "1", "width": 3000, "height": 4000,
              "images": [{"resource": {"@id": f"{HOST}/v2/img/1/full/full/0/default.jpg", "service": {
                  "@id": f"{HOST}/v2/img/1", "profile": "http://iiif.io/api/image/2/level1.json"}}}]}]}]}
    server = FakeIIIFServer({v2["@id"]: v2})
    parsed_v2 = parse_iiif_url(v2["@id"], fetcher=PoliteFetcher(get=server.get))
    (page,) = parsed_v2.nodes[1:]
    assert page["metadata"]["iiif_service"] == f"{HOST}/v2/img/1"
    assert parsed_v2.nodes[0]["metadata"]["iiif_rights"] == {"rights": "http://rightsstatements.org/vocab/InC/1.0/", "attribution": "Some Library"}


def test_importing_by_reference_creates_image_pages_and_fetches_no_image(client, db, tmp_path):
    """WHY: a million canvases imported with a preview each would be a million requests to an archive's
    server before anyone looks at a page. Import fetches the manifests only; documents are image pages
    that carry their service, and have no file here."""
    manifest = _manifest3("vol1", 20)
    server = FakeIIIFServer({manifest["id"]: manifest})
    summary = import_iiif_url(_TestClientAdapter(client), manifest["id"], str(tmp_path / "Lib.fichero"),
                              fetcher=PoliteFetcher(get=server.get))

    assert summary.pages_seen == 20 and server.requests == [manifest["id"]]
    pages = [d for d in db.query(Document) if (d.metadata or {}).get("iiif_type") == "Canvas"]
    assert len(pages) == 20 and all(not p.path for p in pages)
    assert {p.metadata["iiif_service"] for p in pages} == {f"{HOST}/img/vol1/{i}" for i in range(1, 21)}


def test_a_page_is_fetched_once_at_display_size_when_it_is_viewed(tmp_path, monkeypatch):
    """WHY: viewing a page imported by reference needs one page-sized image, fetched on demand and
    kept; the second look must not ask the archive again."""
    from io import BytesIO

    from PIL import Image

    from fichero_server.db import storage
    from fichero_server.media import iiif_engine
    from fichero_server.media.iiif_fetch import PoliteFetcher

    buf = BytesIO()
    Image.new("RGB", (800, 1200), (230, 225, 210)).save(buf, format="JPEG")
    asked: list[str] = []
    monkeypatch.setattr(iiif_engine, "_FETCHER", PoliteFetcher(get=lambda url, t: asked.append(url) or (200, {}, buf.getvalue())))
    doc = Document(name="f. 1", metadata={"iiif_service": f"{HOST}/img/vol1/1", "iiif_type": "Canvas"})
    package = tmp_path / "Lib.fichero"

    thumb = storage.ensure_thumbnail(doc, package_path=package)
    again = storage.iiif_page_image(doc, package)
    assert thumb is not None and thumb.exists() and again.exists()
    assert asked == [f"{HOST}/img/vol1/1/full/!{max(storage.settings.display_size)},{max(storage.settings.display_size)}/0/default.jpg"]


def test_a_page_that_came_in_by_reference_exports_pointing_at_its_original(client, db, tmp_path):
    """`iiif.export.points-at-original`: a page that came in by reference exports pointing at its
    original image service; nothing is re-hosted. WHY: the archive owns its images and its rights;
    a manifest Fichero exports for an EAP page must send viewers to the archive, at the canvas's
    true size, with the service exactly as the archive described it (its type and profile are the
    archive's to state, not Fichero's to guess)."""
    manifest = _manifest3("vol2", 2)
    server = FakeIIIFServer({manifest["id"]: manifest})
    import_iiif_url(_TestClientAdapter(client), manifest["id"], str(tmp_path / "Lib.fichero"),
                    fetcher=PoliteFetcher(get=server.get))
    page = next(d for d in db.query(Document) if (d.metadata or {}).get("iiif_id") == f"{HOST}/vol2/canvas/1")

    r = client.get(f"/api/iiif/iiif/manifest/{page.id}")
    assert r.status_code == 200, r.text
    canvas = r.json()["items"][0]
    body = canvas["items"][0]["items"][0]["body"]
    assert (canvas["width"], canvas["height"]) == (4000, 6000)
    assert body["id"] == f"{HOST}/img/vol2/1/full/max/0/default.jpg"
    assert body["service"] == [{"id": f"{HOST}/img/vol2/1", "type": "ImageService3", "profile": "level1"}]
    assert r.json()["rights"].endswith("by-nc/4.0/")  # the archive's terms travel too
    assert r.json()["requiredStatement"]["value"] == {"none": ["Endangered Archives Programme"]}


def test_a_manifest_exported_and_imported_again_lands_on_the_same_pages(client, db, tmp_path):
    """`iiif.round-trip`: a manifest exported by Fichero and imported again, into the original library,
    lands on the same canvases with no duplicate pages. WHY: archives move between tools by manifest;
    re-importing one's own export must not double an archive of a million pages."""
    manifest = _manifest3("vol3", 3)
    server = FakeIIIFServer({manifest["id"]: manifest})
    import_iiif_url(_TestClientAdapter(client), manifest["id"], str(tmp_path / "Lib.fichero"),
                    fetcher=PoliteFetcher(get=server.get))
    pages = lambda: [d for d in db.query(Document)  # noqa: E731
                     if (d.metadata or {}).get("iiif_type") == "Canvas" and d.deleted_at is None]
    before = sorted(p.metadata["iiif_id"] for p in pages())
    page = next(p for p in pages() if p.metadata["iiif_id"] == f"{HOST}/vol3/canvas/2")

    exported = client.get(f"/api/iiif/iiif/manifest/{page.id}").json()
    exported["id"] = f"{HOST}/fichero-export/manifest"
    server.documents[exported["id"]] = exported
    import_iiif_url(_TestClientAdapter(client), exported["id"], str(tmp_path / "Lib.fichero"),
                    fetcher=PoliteFetcher(get=server.get))

    assert sorted(p.metadata["iiif_id"] for p in pages()) == before  # the same canvases, none doubled


def test_a_collection_imports_as_a_folder_of_folders_with_manifest_facts_stored_once(client, db):
    """`iiif.import.collection-is-a-tree`, `iiif.import.metadata-once`: 3 manifests make 3 sub-folders, and the
    manifests' facts are 3 rows, on the folders, never on a page."""
    from fichero_server.importers import iiif_source
    from fichero_server.models import DocType

    manifests = [_manifest3(f"vol{i}", 4) for i in range(1, 4)]
    root = {"id": f"{HOST}/c/root", "type": "Collection", "label": {"en": ["EAP000"]},
            "items": [{"id": m["id"], "type": "Manifest"} for m in manifests]}
    server = FakeIIIFServer({root["id"]: root, **{m["id"]: m for m in manifests}})

    done = iiif_source.import_source(db, root["id"], fetcher=PoliteFetcher(get=server.get, sleep=lambda s: None))

    top = db.query(Document, parent_id=done["folder_id"])
    assert len(top) == 3 and all(d.doc_type == DocType.folder for d in top), "one folder per manifest, no flat pages"
    for sub in top:
        assert len(db.query(Document, parent_id=sub.id)) == 4 and sub.metadata["iiif_source"] == sub.metadata["iiif_id"]
    pages = [d for d in db.query(Document) if (d.metadata or {}).get("iiif_type") == "Canvas"]
    assert len(pages) == 12 and not any("iiif_manifest_metadata" in p.metadata or "iiif_rights" in p.metadata for p in pages)
    assert len([d for d in db.query(Document) if "iiif_manifest_metadata" in (d.metadata or {})]) == len(manifests) == 3

    again = iiif_source.import_source(db, root["id"], fetcher=PoliteFetcher(get=server.get, sleep=lambda s: None))
    assert again["added"] == 0 and len(db.query(Document, parent_id=done["folder_id"])) == 3

    # a plain manifest's folder is the root: its pairs are stored there
    solo = _manifest3("solo", 1)
    server.documents[solo["id"]] = solo
    one = iiif_source.import_source(db, solo["id"], fetcher=PoliteFetcher(get=server.get, sleep=lambda s: None))
    assert db.get(Document, one["folder_id"]).metadata["iiif_manifest_metadata"] == {"Reference": "EAP000/solo"}


def test_refreshing_an_old_flat_folder_leaves_it_flat(db):
    """An import made before folders-per-manifest keeps its pages in one folder; a refresh adds there, no sub-folder."""
    from fichero_server.importers import iiif_source
    from fichero_server.models import DocType

    manifests = [_manifest3(f"vol{i}", 2) for i in (1, 2)]
    root = {"id": f"{HOST}/c/old", "type": "Collection", "items": [{"id": m["id"], "type": "Manifest"} for m in manifests]}
    server = FakeIIIFServer({root["id"]: root, **{m["id"]: m for m in manifests}})
    old = Document(name="Old", doc_type=DocType.folder, metadata={"iiif_source": root["id"]})
    db.save(old)
    db.save(Document(name="f. 1", parent_id=old.id, metadata={"iiif_id": f"{HOST}/vol1/canvas/1", "iiif_type": "Canvas"}))

    iiif_source.import_source(db, root["id"], fetcher=PoliteFetcher(get=server.get, sleep=lambda s: None))

    kids = db.query(Document, parent_id=old.id)
    assert len(kids) == 4 and not any(k.doc_type == DocType.folder for k in kids)


def _jpeg_bytes() -> bytes:
    from io import BytesIO

    from PIL import Image

    buf = BytesIO()
    Image.new("RGB", (800, 1200), (230, 225, 210)).save(buf, format="JPEG")
    return buf.getvalue()


def test_a_by_reference_page_is_served_by_the_image_routes_through_the_paced_fetcher(client, db, tmp_path, monkeypatch):
    """#8570: `get-document-image` (and the IIIF image the viewer asks for) answered 404 for a page with no
    file. The page's image is fetched on demand, at the size asked, through the one paced fetcher."""
    from fichero_server.media import iiif_engine

    manifest = _manifest3("vol3", 2)
    server = FakeIIIFServer({manifest["id"]: manifest})
    import_iiif_url(_TestClientAdapter(client), manifest["id"], str(tmp_path / "Lib.fichero"), fetcher=PoliteFetcher(get=server.get))
    page = next(d for d in db.query(Document) if (d.metadata or {}).get("iiif_id") == f"{HOST}/vol3/canvas/1")
    asked: list[str] = []
    monkeypatch.setattr(iiif_engine, "_FETCHER", PoliteFetcher(get=lambda url, t: asked.append(url) or (200, {}, _jpeg_bytes()),
                                                               sleep=lambda s: None))

    direct = client.get(f"/api/iiif/iiif/image/{page.id}")
    info = client.get(f"/api/iiif/iiif/{page.id}/info.json")
    assert direct.status_code == 200, direct.text
    assert direct.headers["content-type"] == "image/jpeg"
    assert info.status_code == 200, info.text
    assert len(asked) == 1 and asked[0].startswith(f"{HOST}/img/vol3/1/full/!")  # fetched once, kept


@pytest.mark.asyncio
async def test_the_event_loop_stays_responsive_while_a_slow_iiif_fetch_is_in_flight(client, db, tmp_path, monkeypatch):
    """WHY: the image, info, lines and manifest routes are async; the paced, retrying fetch of a by-reference page is
    blocking. Run on the loop it stalls the whole engine (the same class as the engine freezes), so it runs in a thread."""
    import asyncio
    import time

    from fichero_server.api.routes.ingest import iiif as iiif_routes
    from fichero_server.media import iiif_engine

    manifest = _manifest3("vol4", 1)
    server = FakeIIIFServer({manifest["id"]: manifest})
    import_iiif_url(_TestClientAdapter(client), manifest["id"], str(tmp_path / "Lib.fichero"), fetcher=PoliteFetcher(get=server.get))
    page = next(d for d in db.query(Document) if (d.metadata or {}).get("iiif_id") == f"{HOST}/vol4/canvas/1")
    info = b'{"width": 800, "height": 1200, "profile": ["http://iiif.io/api/image/2/level1.json"]}'

    def slow(url, timeout):
        time.sleep(0.6)  # the archive is slow; a blocking fetch holds whoever called it for this long
        return 200, {}, info if url.endswith("/info.json") else _jpeg_bytes()

    monkeypatch.setattr(iiif_engine, "_FETCHER", PoliteFetcher(get=slow, sleep=lambda s: None, min_gap=0.0))
    gaps: list[float] = []

    async def heartbeat():
        last = time.monotonic()
        while True:
            await asyncio.sleep(0.01)
            now = time.monotonic()
            gaps.append(now - last)
            last = now

    beat = asyncio.create_task(heartbeat())
    await asyncio.sleep(0.05)
    try:
        response = await iiif_routes.get_document_image(page.id, width=None, height=None, db=db)
    finally:
        await asyncio.sleep(0.03)  # one more tick, so a stall the fetch caused is recorded before the heartbeat stops
        beat.cancel()
    assert response.status_code == 200
    assert len(gaps) > 5 and max(gaps) < 0.25, f"the loop was blocked for {max(gaps):.2f} s"
