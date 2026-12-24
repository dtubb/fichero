"""`etp.statement.page-only-claims-migrate` (#7939): a stored claim that names only a page is migrated by searching
its quotation, or its subject's surface form where it has none, in the page's current text, under the rules of
`etp.statement.quotation-is-checked-exactly`. A unique exact match becomes an anchor on its line; anything else is
kept as ambiguous (every candidate kept) or unplaced, with the page reference unchanged. No claim is written or
deleted, and a second run changes nothing.

Through the real paths: the page's lines imported from PAGE XML (`format.import`, each line carrying its own
reading), the page's text made current from them (`page_text_cache.ensure_current`), and the migration run
through `POST /api/migrations/run`.

What breaks without it: a claim stored before anchors existed points at a page and no words on it, so the
Reader cannot show where it is said and the graph's mentions index rests on nothing.
"""
from __future__ import annotations

import pytest
from PIL import Image

from fichero_server.actions import page_text_cache
from fichero_server.actions.registry import ActionContext, registry
from fichero_server.api.routes.document.segment_readings import readings_of_segment
from fichero_server.models import DocType, Document, FileType, Status
from fichero_server.models.knowledge import KnowledgeClaim
from fichero_server.models.segments import Segment

BOOT = ActionContext(actor="historian", library_path=None, is_bootstrap=True)
LINES = (
    "Juan Pérez vendió el molino",
    "a Ana Ruiz. Ana Ruiz pagó",
    "diez ducados.",
)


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
        "<Metadata><Creator>test</Creator><Created>2026-12-24T00:00:00</Created>"
        "<LastChange>2026-12-24T00:00:00</LastChange></Metadata>"
        f'<Page imageFilename="molino.jpg" imageWidth="{width}" imageHeight="{height}">'
        '<TextRegion id="r0" custom="readingOrder {index:0;}">'
        f'<Coords points="10,10 590,10 590,{height - 10} 10,{height - 10}"/>'
        + "".join(lines)
        + "</TextRegion></Page></PcGts>"
    )


@pytest.fixture
def page(db, tmp_path):
    """A page whose lines a PAGE file gave with their words, and three claims stored before anchors existed:
    each names the page and no segment, reading or offsets."""
    size = (600, 240)
    photo = tmp_path / "molino.jpg"
    Image.new("RGB", size, (220, 220, 210)).save(photo)
    doc = Document(name="molino.jpg", doc_type=DocType.file, file_type=FileType.image, path=str(photo),
                   status=Status.completed)
    db.save(doc)
    xml = tmp_path / "molino.xml"
    xml.write_text(_page_xml(*size), encoding="utf-8")
    registry.invoke(db, "format.import", {"document_id": doc.id, "path": str(xml)}, BOOT)
    page_text_cache.ensure_current(db, [doc.id], even_if_stamped=True)
    doc = db.get(Document, doc.id)
    for line in LINES:
        assert line in (doc.page_content or "")

    def old_claim(text: str, **fields) -> KnowledgeClaim:
        claim = KnowledgeClaim(text=text, source_document_id=doc.id, source_page_label="Page 1", **fields)
        db.save(claim)
        return claim

    claims = {
        "unique": old_claim("Juan Pérez sold the mill", subject_canonical="Juan Pérez",
                            metadata={"source_text": "vendió el molino"}),
        "repeated": old_claim("Ana Ruiz paid ten ducats", subject_canonical="Ana Ruiz"),
        "absent": old_claim("The sluice wedged", subject_canonical="the sluice",
                            metadata={"source_text": "the sluice wedged shut overnight"}),
    }
    return {"doc": doc, "claims": claims}


def _migrate(client) -> dict:
    response = client.post("/api/migrations/run", json={"command": "anchor_page_only_claims"})
    assert response.status_code == 200, response.text
    return response.json()


def _stored(db) -> dict[str, dict]:
    return {c.id: c.model_dump(mode="json") for c in db.all(KnowledgeClaim)}


def test_three_page_only_claims_give_one_exact_one_ambiguous_one_unplaced_and_a_second_run_changes_nothing(
        client, db, page):
    """etp.statement.page-only-claims-migrate: "on a fixture library of three page-only claims, one unique, one
    repeated and one absent, migration gives one exact anchor, one ambiguous and one unplaced, and a second run
    changes nothing"."""
    doc, claims = page["doc"], page["claims"]
    before_ids = set(_stored(db))

    first = _migrate(client)
    assert first["status"] == "completed"
    assert first["migrated"] == 3

    after = _stored(db)
    assert set(after) == before_ids  # no claim written, none deleted
    text = doc.page_content

    unique = db.get(KnowledgeClaim, claims["unique"].id)
    assert unique.metadata["anchor_state"] == "exact"
    assert text[unique.source_char_start:unique.source_char_end] == "vendió el molino"
    anchor = unique.source_anchor
    assert anchor is not None and anchor.document_id == doc.id
    assert db.get(Segment, anchor.segment_id).kind == "line"
    (reading,) = [r for r in readings_of_segment(db, anchor.segment_id) if r.id == anchor.representation_id]
    assert reading.content == LINES[0]  # the anchor names the line's own reading
    assert reading.content[anchor.char_start:anchor.char_end] == "vendió el molino"
    assert [(a.segment_id, a.char_start, a.char_end) for a in unique.evidence_anchors] == [
        (anchor.segment_id, anchor.char_start, anchor.char_end)]

    repeated = db.get(KnowledgeClaim, claims["repeated"].id)
    assert repeated.metadata["anchor_state"] == "ambiguous"
    assert repeated.source_char_start is None and repeated.source_anchor is None
    assert [text[s:e] for s, e in repeated.metadata["anchor_candidates"]] == ["Ana Ruiz", "Ana Ruiz"]

    absent = db.get(KnowledgeClaim, claims["absent"].id)
    assert absent.metadata["anchor_state"] == "unplaced"
    assert absent.source_char_start is None and absent.source_anchor is None
    assert absent.metadata["source_text"] == "the sluice wedged shut overnight"  # the quotation is kept

    for claim in (unique, repeated, absent):  # the page reference is unchanged
        assert (claim.source_document_id, claim.source_page_label) == (doc.id, "Page 1")

    second = _migrate(client)
    assert second["migrated"] == 0
    assert _stored(db) == after


def test_a_dry_run_counts_the_claims_and_changes_none(client, db, page):
    before = _stored(db)
    response = client.post("/api/migrations/run", json={"command": "anchor_page_only_claims", "dry_run": True})
    assert response.status_code == 200, response.text
    assert response.json()["migrated"] == 3
    assert _stored(db) == before
