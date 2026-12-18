"""`kg.teach.names-set-from-corrections` (#5536): one file of lines from the pages a person marked checked, with a
manifest; rejected names and refused spans absent, unanchored names counted, no document on both sides of the
split, a second build byte-identical."""
from __future__ import annotations

import json

from fichero_server.knowledge.page_checked import new_mark, put_mark
from fichero_server.knowledge.names_set import build_names_set, write_names_set
from fichero_server.models import DocType, Document, FileType, Status
from fichero_server.models.knowledge import (
    EntityCurationState, EntityType, KnowledgeEntity, SourceSupport,
)
from fichero_server.workflows.tools.extractors import MENTIONS_REFUSED

TEXT = "Pedro Ruiz vive en Quibdó. Ruiz firmó."


def _page(db, folder, name, *, marked=True, text=TEXT):
    doc = Document(name=name, doc_type=DocType.file, file_type=FileType.image, status=Status.completed,
                   parent_id=folder.id, page_content=text)
    db.save(doc)
    if marked:
        put_mark(db, doc, "names", new_mark(db, doc, "historian"))
    return doc


def _entity(db, name, kind, doc, spans, state=EntityCurationState.verified, refused=()):
    supports = [SourceSupport(source_document_id=doc.id, source_excerpt=name, source_char_start=s,
                              source_char_end=e) for s, e in spans] or [
        SourceSupport(source_document_id=doc.id, source_excerpt=name, mention_unanchored_reason="not written")]
    entity = KnowledgeEntity(canonical_name=name, entity_type=kind, curation_state=state, source_supports=supports,
                             source_document_ids=[doc.id],
                             metadata={MENTIONS_REFUSED: [{"document_id": doc.id, "char_start": s, "char_end": e}
                                                          for s, e in refused]})
    db.save(entity)
    return entity


def _folder(db, name):
    folder = Document(name=name, doc_type=DocType.folder)
    db.save(folder)
    return folder


def test_the_set_reads_spans_back_leaves_out_and_counts(db, tmp_path):
    a, b = _folder(db, "A"), _folder(db, "B")
    page_a, page_b = _page(db, a, "a1"), _page(db, b, "b1")
    unmarked = _page(db, a, "a2", marked=False)
    pedro = _entity(db, "Pedro Ruiz", EntityType.person, page_a, [(0, 10), (27, 31)])
    _entity(db, "Quibdó", EntityType.location, page_a, [(19, 25)])
    _entity(db, "Noise", EntityType.person, page_a, [(11, 15)], state=EntityCurationState.rejected)
    _entity(db, "Taken", EntityType.person, page_a, [(32, 37)], refused=[(32, 37)])
    _entity(db, "Antonio", EntityType.person, page_a, [])
    _entity(db, "Pedro Ruiz", EntityType.person, page_b, [(0, 10)])
    _entity(db, "Someone", EntityType.person, unmarked, [(0, 5)])

    lines, manifest = build_names_set(db)
    by_doc = {line["id"]: line for line in lines}
    line = by_doc[page_a.id]
    assert [TEXT[s:e] for s, e, _k, _id in line["spans"]] == ["Pedro Ruiz", "Quibdó", "Ruiz"]
    assert line["spans"][0] == [0, 10, "person", pedro.id]
    assert line["text"] == TEXT and line["text_class"] == "page_text"
    assert manifest["left_out"]["rejected_name"] == 1
    assert manifest["left_out"]["refused_span"] == 1
    assert manifest["left_out"]["unanchored"] == 1
    assert manifest["left_out"]["pages_not_marked"] == 1
    assert manifest["left_out"]["pages_not_marked_with_confirmed_names"] == 1
    assert manifest["per_kind"] == {"person": 3, "location": 1}
    # no document on both sides of the split
    splits = {}
    for row in lines:
        splits.setdefault(row["document"], set()).add(row["split"])
    assert all(len(v) == 1 for v in splits.values()) and len(lines) == 2
    assert {row["split"] for row in lines} == {"train", "held_out"}

    first = write_names_set(db, tmp_path / "one")
    second = write_names_set(db, tmp_path / "two")
    assert (tmp_path / "one" / "names.jsonl").read_bytes() == (tmp_path / "two" / "names.jsonl").read_bytes()
    assert json.loads((tmp_path / "one" / "manifest.json").read_text()) == manifest | {"set_sha256": first["set_sha256"]}
    assert first == second


def test_overlapping_spans_keep_the_longer(db):
    folder = _folder(db, "A")
    page = _page(db, folder, "a1")
    _entity(db, "Pedro Ruiz", EntityType.person, page, [(0, 10)])
    _entity(db, "Pedro", EntityType.person, page, [(0, 5)])
    lines, _ = build_names_set(db)
    assert [s[:3] for s in lines[0]["spans"]] == [[0, 10, "person"]]


def test_a_page_with_confirmed_names_and_no_mark_is_counted(db):
    folder = _folder(db, "A")
    page = _page(db, folder, "a1", marked=False)
    _entity(db, "Pedro Ruiz", EntityType.person, page, [(0, 10)])
    lines, manifest = build_names_set(db)
    assert lines == []
    assert manifest["left_out"]["pages_not_marked_with_confirmed_names"] == 1


def test_a_mark_made_against_other_text_is_left_out(db):
    folder = _folder(db, "A")
    page = _page(db, folder, "a1")
    page.page_content = TEXT + " más"
    db.save(page)
    lines, manifest = build_names_set(db)
    assert lines == [] and manifest["left_out"]["pages_text_changed_since_mark"] == 1
