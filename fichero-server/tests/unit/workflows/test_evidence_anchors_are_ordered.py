"""`etp.statement.evidence-anchors-are-ordered` (#7939): a statement's evidence is an ordered list of anchors,
and so is each of its components; a component that runs over two lines has two anchors, in reading order.

Through the real paths: a page's lines imported from PAGE XML (`format.import`), its page reading tied to those
lines by the tie job (`POST /api/check/runs`, check `tie-text-to-lines`, Kraken faked at its seam as in
`tests/unit/check/test_tie_text_to_lines.py`), the statement written by the statements writer as Extract
Statements calls it (`_write_kg_rows` over the page's lines joined for reading, `svo_quality.join_page`), and
the claim read back through `GET /api/claims/{id}`.

What breaks without it: a seller's name broken over a line end is one pair of offsets across the break, on the
first line only, so the second half of the name is on no line and nothing says the buyer comes after him.
"""
from __future__ import annotations

import pytest
from PIL import Image

from fichero_server.actions.registry import ActionContext, registry
from fichero_server.knowledge.svo_quality import join_page
from fichero_server.models import Artifact, DocType, Document, FileType, Status
from fichero_server.models.knowledge import EntityType, KnowledgeClaim
from fichero_server.models.segments import SegmentPass
from fichero_server.workflows.tools.extractors import _write_kg_rows
from tests.unit.check.test_tie_text_to_lines import _lines, _run, _tied, reader  # noqa: F401  (fixture)
from tests.unit.training.test_kraken_training_set import TEACHER

BOOT = ActionContext(actor="historian", library_path=None, is_bootstrap=True)
LINES = (
    "Ante mí compareció Juan",
    "Pérez y vendió la casa a",
    "Pedro Gómez, vecino de Cali.",
)
SELLER, BUYER = "Juan Pérez", "Pedro Gómez"


def _page_xml(width: int, height: int) -> str:
    lines = []
    for i, text in enumerate(LINES):
        top = 20 + i * 60
        lines.append(
            f'<TextLine id="l{i}" custom="readingOrder {{index:{i};}}">'
            f'<Coords points="20,{top} 580,{top} 580,{top + 40} 20,{top + 40}"/>'
            f'<Baseline points="20,{top + 32} 580,{top + 32}"/>'
            f"<TextEquiv><Unicode>{text}</Unicode></TextEquiv></TextLine>"
        )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<PcGts xmlns="http://schema.primaresearch.org/PAGE/gts/pagecontent/2013-07-15">'
        "<Metadata><Creator>test</Creator><Created>2026-12-23T00:00:00</Created>"
        "<LastChange>2026-12-23T00:00:00</LastChange></Metadata>"
        f'<Page imageFilename="venta.jpg" imageWidth="{width}" imageHeight="{height}">'
        '<TextRegion id="r0" custom="readingOrder {index:0;}">'
        f'<Coords points="10,10 590,10 590,{height - 10} 10,{height - 10}"/>'
        + "".join(lines)
        + "</TextRegion></Page></PcGts>"
    )


@pytest.fixture
def page(db, tmp_path, jobs_run_by_the_test):
    """A page whose lines Kraken found, read whole by a model, the reading being the lines one after another."""
    folder = Document(name="Escrituras", doc_type=DocType.folder)
    db.save(folder)
    size = (600, 240)
    photo = tmp_path / "venta.jpg"
    Image.new("RGB", size, (220, 220, 210)).save(photo)
    doc = Document(name="venta.jpg", doc_type=DocType.file, file_type=FileType.image, path=str(photo),
                   parent_id=folder.id, status=Status.completed)
    db.save(doc)
    xml = tmp_path / "venta.xml"
    xml.write_text(_page_xml(*size), encoding="utf-8")
    registry.invoke(db, "format.import", {"document_id": doc.id, "path": str(xml)}, BOOT)
    (kraken,) = db.query(SegmentPass, document_id=doc.id)
    kraken.model = "kraken-blla"
    db.save(kraken)
    text = "\n".join(LINES)
    reading = Artifact(document_id=doc.id, artifact_type="transcription", content=text, model=TEACHER,
                       provider="openrouter")
    db.save(reading)
    return {"folder": folder, "doc": doc, "kraken": kraken, "text": text, "reading": reading}


def _ok(response):
    assert response.status_code == 200, response.text
    return response.json()


@pytest.mark.usefixtures("reader")
def test_a_name_broken_over_two_lines_is_two_anchors_listed_before_the_buyer(client, db, page):
    """etp.statement.evidence-anchors-are-ordered: "a seller's name broken over two lines is stored as two
    anchors whose slices, joined in order, are the name; the statement lists both, before the buyer's anchor
    that follows them"."""
    _job, status = _run(client, db, page)
    assert status["counts"]["tied"] == len(LINES)
    tied = dict((row.id, r) for row, r in _tied(db, page))
    line = [row.id for row in _lines(db, page["kraken"].id)]
    joined = join_page(page["text"])
    assert SELLER in joined.text  # the page's lines joined for reading carry the name whole

    _write_kg_rows(db, {"name": "people", "entity_type": EntityType.person}, [{
        "name": SELLER, "verb": "vendió", "object": f"la casa a {BUYER}",
        "source_text": f"{SELLER} y vendió la casa a {BUYER}"}], page["doc"].id,
        page_label="1", source_excerpt=joined.text[:500], provider="fixture", model="fixture-v1",
        grounding_text=joined.text, joined=joined)

    (row,) = [c for c in db.query(KnowledgeClaim, source_document_id=page["doc"].id)
              if c.subject_canonical == SELLER]
    claim = _ok(client.get(f"/api/claims/{row.id}"))

    def where(anchor):
        assert anchor["representation_id"] == tied[anchor["segment_id"]].id
        return line.index(anchor["segment_id"]), anchor["char_start"], anchor["char_end"]

    def said(anchor):
        return tied[anchor["segment_id"]].content[anchor["char_start"]:anchor["char_end"]]

    seller = claim["component_anchors"]["subject"]
    assert [where(a)[0] for a in seller] == [0, 1]  # one anchor per line, in reading order
    assert [said(a) for a in seller] == ["Juan", "Pérez"]
    assert " ".join(said(a) for a in seller) == SELLER
    buyer = claim["component_anchors"]["object"]
    assert [said(a) for a in buyer] == ["la casa a", BUYER]
    assert [said(a) for a in claim["component_anchors"]["verb"]] == ["vendió"]

    evidence = [where(a) for a in claim["evidence_anchors"]]
    assert evidence == sorted(evidence)  # by line in reading order, then by start
    assert len(evidence) == len(set(evidence))  # each place once
    buyer_at = evidence.index(where(buyer[-1]))
    assert evidence.index(where(seller[0])) < evidence.index(where(seller[1])) < buyer_at
    # The span that holds the whole clause is in the list too, one anchor on each line it covers.
    assert [said(a) for a in claim["evidence_anchors"] if where(a)[0] == 1][-1] == "la casa a"
    assert "Pérez y vendió la casa a" in [said(a) for a in claim["evidence_anchors"]]


def test_a_statement_on_a_page_with_no_lines_has_no_evidence_anchors(db, tmp_path):
    """A page with no lines (no segmentation, no PAGE file: its words only in a whole-page reading) has no line
    to put an anchor on: the list stays empty, never guessed."""
    photo = tmp_path / "venta.jpg"
    Image.new("RGB", (600, 240), (220, 220, 210)).save(photo)
    doc = Document(name="venta.jpg", doc_type=DocType.file, file_type=FileType.image, path=str(photo),
                   status=Status.completed)
    db.save(doc)
    text = "\n".join(LINES)
    db.save(Artifact(document_id=doc.id, artifact_type="transcription", content=text, model=TEACHER,
                     provider="openrouter"))
    assert list(db.query(SegmentPass, document_id=doc.id)) == []
    joined = join_page(text)
    _write_kg_rows(db, {"name": "people", "entity_type": EntityType.person}, [{
        "name": SELLER, "verb": "vendió", "object": f"la casa a {BUYER}",
        "source_text": f"{SELLER} y vendió la casa a {BUYER}"}], doc.id,
        page_label="1", source_excerpt=joined.text[:500], provider="fixture", model="fixture-v1",
        grounding_text=joined.text, joined=joined)
    (row,) = [c for c in db.query(KnowledgeClaim, source_document_id=doc.id)
              if c.subject_canonical == SELLER]
    assert row.source_char_start is not None
    assert row.evidence_anchors == [] and row.component_anchors == {}
