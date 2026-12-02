"""A segment read with the representations the caller names (#4762, #4763, #4766, #4767).

Spec: `docs/contributor_manual/specs/source/segment-representations.md`, sections A, C and D.
Behaviours `segment.read.list`, `segment.read.representations`, `segment.rep.honest-absence`,
`segment.access.consumer-chooses`, `segment.mcp.get`, `segment.cli.get`, `segment.test.cross-surface`.

WHY: an agent, an index and an exporter want different things of the same patch of a page. One
read (`GET /api/segments/{segment_id}?representations=...`) hands back the segment's place and only
what was asked for; the MCP tool and the command are generated from that route, so the three
surfaces cannot give different words or a different place for one segment. A representation
that cannot be given is listed as not available with the reason, and nothing stands in for it.
"""

from __future__ import annotations

import io
import json
from pathlib import Path

import httpx
import pytest
from typer.testing import CliRunner

import fichero_server.api.main  # noqa: F401  (registers every action)
from fichero_cli import FicheroClient
from fichero_cli import __main__ as cli
from fichero_mcp import openapi_tools_generated as generated
from fichero_mcp import server as mcp_server
from fichero_server.actions.registry import ActionContext, registry
from fichero_server.media.segment_pictures import SEGMENT_PICTURE_ROLE
from fichero_server.models import DocType, Document, FileType, Rendition, Status
from fichero_server.models.anchors import SourceAnchor
from fichero_server.models.knowledge import ProvenanceKind
from fichero_server.models.segments import Segment, SegmentPass, bbox_and_tile_from_anchor

pytestmark = pytest.mark.source_model

PAGE = 200
BLUE = (0, 0, 255)
AREA = [0.6, 0.7, 0.2, 0.1]


def _page(db, *, on_disk: bool = True) -> Document:
    """A white page with a blue block where the line is; with `on_disk` False the image is missing."""
    from PIL import Image

    path = Path(db.path.parent) / "page.png"
    if on_disk:
        image = Image.new("RGB", (PAGE, PAGE), (255, 255, 255))
        x, y, w, h = AREA
        image.paste(Image.new("RGB", (round(w * PAGE), round(h * PAGE)), BLUE), (round(x * PAGE), round(y * PAGE)))
        image.save(path)
    doc = Document(name="page.png", doc_type=DocType.file, file_type=FileType.image, path=str(path), status=Status.completed)
    db.save(doc)
    return doc


def _line(db, doc: Document, *, version: int = 3) -> Segment:
    anchor = SourceAnchor(document_id=doc.id, rect=list(AREA))
    x, y, w, h, tile = bbox_and_tile_from_anchor(anchor)
    db.save(SegmentPass(id=f"pass-{doc.id}", document_id=doc.id, name="lines", provenance_kind=ProvenanceKind.workflow))
    row = Segment(
        document_id=doc.id, pass_id=f"pass-{doc.id}", kind="line", anchor=anchor,
        bbox_x=x, bbox_y=y, bbox_w=w, bbox_h=h, tile=tile, doc_kind="page",
        provenance_kind=ProvenanceKind.workflow, version=version,
    )
    db.save(row)
    return row


def _read(db, segment: Segment, content: str, **extra) -> str:
    """A person's transcription of the line; the reading's id."""
    made = registry.invoke(
        db, "representation.create",
        {"document_id": segment.document_id, "segment_id": segment.id, "kind": "transcription", "content": content, **extra},
        ActionContext(actor="historian", library_path=None, is_bootstrap=True),
    )
    return made.result["id"]


def _get(client, segment_id: str, representations: str | None = None):
    params = {} if representations is None else {"representations": representations}
    return client.get(f"/api/segments/{segment_id}", params=params)


def _by_kind(payload: dict) -> dict[str, dict]:
    return {item["kind"]: item for item in payload["representations"]}


def test_a_pages_segments_are_listed_with_their_place_and_defaults(db, client):
    """`segment.read.list`: the page's segments, each with its anchor and the language and script set on it."""
    doc = _page(db)
    line = _line(db, doc)
    line.language, line.script = "es", "Latn"
    db.save(line)

    listed = client.get(f"/api/segments/document/{doc.id}")
    assert listed.status_code == 200, listed.text
    [item] = listed.json()["segments"]
    assert item["id"] == line.id and item["kind"] == "line"
    assert item["anchor"]["rect"] == AREA
    assert (item["language"], item["script"]) == ("es", "Latn")


def test_the_picture_and_the_text_come_back_with_version_and_maker(db, client):
    """`segment.read.representations`: kind, version and who made it, for the two cheap ones; the picture is cut on asking."""
    doc = _page(db)
    line = _line(db, doc, version=3)
    reading_id = _read(db, line, "en el nombre de dios", language="es", script="Latn")

    answered = _get(client, line.id, "image-crop,text")
    assert answered.status_code == 200, answered.text
    payload = answered.json()
    assert [item["kind"] for item in payload["representations"]] == ["image-crop", "text"]
    found = _by_kind(payload)

    text = found["text"]
    assert text["available"] is True and text["reason"] is None
    assert text["text"] == "en el nombre de dios" == payload["segment"]["text"]
    assert text["source_id"] == reading_id
    assert text["provenance_kind"] == "human" and text["produced_by"] == "historian"
    assert (text["language"], text["script"]) == ("es", "Latn")
    assert text["version"] == 1

    crop = found["image-crop"]
    assert crop["available"] is True and crop["media_type"] == "image/png"
    assert crop["version"] == 3  # the segment's version it was cut at
    assert crop["href"] == f"/api/segments/{line.id}/picture"
    [stored] = db.query(Rendition, document_id=doc.id, role=SEGMENT_PICTURE_ROLE)
    assert crop["source_id"] == stored.id
    from PIL import Image

    picture = Image.open(io.BytesIO(client.get(crop["href"]).content)).convert("RGB")
    assert picture.getpixel((picture.width // 2, picture.height // 2)) == BLUE


def test_a_later_reading_is_a_later_version_of_the_text(db, client):
    """`segment.read.representations`: a correction is version 2 of the text; the reading it corrects is still the line's version 1."""
    doc = _page(db)
    line = _line(db, doc)
    first = _read(db, line, "en el nonbre")
    second = _read(db, line, "en el nombre", corrects_representation_id=first)

    text = _by_kind(_get(client, line.id, "text").json())["text"]
    assert (text["text"], text["source_id"], text["version"]) == ("en el nombre", second, 2)


def test_only_what_was_asked_for_is_produced(db, client):
    """`segment.access.consumer-chooses`: asking for text cuts no picture, and asking for nothing lists nothing."""
    doc = _page(db)
    line = _line(db, doc)
    _read(db, line, "amen")

    assert _get(client, line.id).json()["representations"] == []
    assert [item["kind"] for item in _get(client, line.id, "text").json()["representations"]] == ["text"]
    assert db.query(Rendition, document_id=doc.id, role=SEGMENT_PICTURE_ROLE) == []
    # `image+text`, the spelling the spec uses, reaches the route as a space.
    assert [item["kind"] for item in _get(client, line.id, "image-crop text").json()["representations"]] == ["image-crop", "text"]


def test_the_picture_is_cut_off_the_event_loop(db, client, monkeypatch):
    """Cutting the picture decodes the whole page; on the event loop it would hold every other request meanwhile."""
    import asyncio

    from fichero_server.api.routes.document import segment_representations
    from fichero_server.media.segment_pictures import segment_picture

    on_loop: list[bool] = []

    def cut(db, segment_id):
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            on_loop.append(False)
        else:
            on_loop.append(True)
        return segment_picture(db, segment_id)

    monkeypatch.setattr(segment_representations, "segment_picture", cut)
    line = _line(db, _page(db))

    assert _by_kind(_get(client, line.id, "image-crop").json())["image-crop"]["available"] is True
    assert on_loop == [False]


def test_what_cannot_be_given_is_absent_with_its_reason(db, client):
    """`segment.rep.honest-absence`: no vector, no text and no picture are each said, never filled in."""
    doc = _page(db, on_disk=False)
    line = _line(db, doc)

    answered = _get(client, line.id, "image-crop,text,image-vector,text-vector,tokens")
    assert answered.status_code == 200, answered.text
    found = _by_kind(answered.json())
    assert set(found) == {"image-crop", "text", "image-vector", "text-vector", "tokens"}
    for kind, item in found.items():
        assert item["available"] is False, kind
        assert item["reason"], kind
        assert item["text"] is None and item["href"] is None and item["source_id"] is None and item["version"] is None, kind
    assert "transcription" in found["text"]["reason"]
    assert db.query(Rendition, document_id=doc.id, role=SEGMENT_PICTURE_ROLE) == []


def test_a_kind_nobody_knows_is_refused_naming_the_known_ones(db, client):
    doc = _page(db)
    line = _line(db, doc)

    refused = _get(client, line.id, "text,hologram")
    assert refused.status_code == 422
    assert "hologram" in refused.json()["detail"] and "image-crop" in refused.json()["detail"]


def test_the_route_the_mcp_tool_and_the_command_give_the_same_segment(db, client, monkeypatch):
    """`segment.test.cross-surface`, `segment.mcp.get`, `segment.cli.get`: one place and one text from all three."""
    doc = _page(db)
    line = _line(db, doc)
    _read(db, line, "en el nombre de dios")
    asked = "image-crop,text"
    by_route = _get(client, line.id, asked).json()
    assert len(by_route["representations"]) == 2

    def forward(request: httpx.Request) -> httpx.Response:
        answered = client.request(request.method, request.url.path, params=dict(request.url.params))
        return httpx.Response(answered.status_code, json=answered.json())

    def engine(**_kwargs) -> FicheroClient:
        return FicheroClient(base_url="http://test", library_path="/tmp/Lib.fichero", token="t", transport=httpx.MockTransport(forward))

    monkeypatch.setattr(mcp_server, "_client", engine)
    by_tool = generated.fichero_segments_get(segment_id=line.id, representations=asked)

    monkeypatch.setattr(cli, "FicheroClient", engine)
    ran = CliRunner().invoke(cli.app, ["--json", "segments", "get", line.id, "--representations", asked])
    assert ran.exit_code == 0, ran.output
    by_command = json.loads(ran.output)

    assert by_tool == by_route == by_command
    assert by_tool["segment"]["anchor"]["rect"] == AREA
    assert _by_kind(by_command)["text"]["text"] == "en el nombre de dios"
