"""Re-centring through per-verb frames, with agreement from a held gender (#6844); the held gender (#6845).

spec: kg-paragraph-realisation (`kg.para.recentre-by-frame`, `kg.para.frame-needs-agreement`,
`kg.para.gender-is-evidence`)
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from fichero_server.knowledge import readable
from fichero_server.knowledge.readable import _page_gender, render_entry_with_mentions
from fichero_server.models.knowledge import KnowledgeClaim, KnowledgeEntity

DRAFT = Path(__file__).resolve().parents[4] / "docs/contributor_manual/specs/kg/kg-paragraph-frames-draft.json"
PAGE = "ent-ines"
FULL = "Inés Valcárcel Soto"


@pytest.fixture(autouse=True)
def _draft_frames(monkeypatch):
    """The drafted frames are not in the shipped tables (the owner has not reviewed them); these tests load them."""
    for language, frames in json.loads(DRAFT.read_text(encoding="utf-8")).items():
        monkeypatch.setitem(readable._TABLES, language, {**readable._TABLES[language], "frames": readable._check_frames(language, frames)})


def test_the_shipped_tables_hold_no_frames_until_the_owner_reviews_them(monkeypatch):
    monkeypatch.undo()
    assert all(not table["frames"] for table in readable._TABLES.values())


class _Db:
    def __init__(self, claims, metadata=None, name=FULL):
        self.claims = claims
        self.entity = KnowledgeEntity(id=PAGE, canonical_name=name, metadata=metadata or {})

    def get(self, model, key):
        return self.entity

    def query_json_list_intersects(self, model, field, values):
        return list(self.claims)

    def query(self, model, **kw):
        return []

    def query_in(self, model, column, values):
        return []

    def entity_ids_by_canonical_name(self, names):
        return {}


def _object_claim(cid, verb, obj, lang="es", subject="Pedro") -> KnowledgeClaim:
    return KnowledgeClaim(
        id=cid, text=f"{subject} {verb} {obj}", svo_subject=subject, svo_verb=verb, svo_object=obj,
        subject_entity_id="ent-pedro", entity_ids=[PAGE, "ent-pedro"], source_languages=[lang], source_document_id=cid)


def _render(claims, **kw):
    return render_entry_with_mentions(_Db(claims, **kw), PAGE)[0]


def _texts(claims, **kw):
    return [s["text"] for s in _render(claims, **kw)]


HELD_F = {"gender": {"value": "f", "basis": "set", "source": None}}


def test_an_object_statement_is_recentred_only_through_a_frame():
    claims = [
        _object_claim("c1", "nombró", f"a {FULL} albacea"),
        _object_claim("c2", "mencionó", f"a {FULL}"),
        _object_claim("c3", "nombró", f"junto a {FULL}"),
    ]
    sentences = _render(claims, metadata=HELD_F)
    assert [s["text"] for s in sentences] == [
        f"{FULL} fue nombrada albacea por Pedro.",
        f"Pedro mencionó a {FULL}.",
        f"Pedro nombró junto a {FULL}.",
    ]
    assert [s["revoiced"] for s in sentences] == [True, False, False]
    assert [c["revoiced"] for s in sentences for c in s["clauses"]] == [True, False, False]
    origins = [g["origin"] for g in sentences[0]["segments"]]
    assert "table:es:frame:nombro" in origins


def test_a_frame_without_a_slot_keeps_the_true_subject_when_text_follows_the_name():
    texts = _texts([_object_claim("c1", "bautizó", f"a {FULL} en Quito")], metadata=HELD_F)
    assert texts == [f"Pedro bautizó a {FULL} en Quito."]
    texts = _texts([_object_claim("c1", "bautizó", f"a {FULL}")], metadata=HELD_F)
    assert texts == [f"{FULL} fue bautizada por Pedro."]


def test_a_gendered_frame_waits_for_a_held_gender():
    claim = _object_claim("c1", "nombró", f"a {FULL} albacea")
    assert _texts([claim]) == [f"Pedro nombró a {FULL} albacea."]
    assert _texts([claim], metadata={"gender": {"value": "m", "basis": "set", "source": None}}) == [
        f"{FULL} fue nombrado albacea por Pedro."]
    # a frame with one form for all needs no gender
    english = _object_claim("c2", "appointed", "Ines Valcarcel executor", lang="en")
    assert _texts([english], name="Ines Valcarcel") == ["Ines Valcarcel was appointed executor by Pedro."]


def test_gender_from_a_name_never_reaches_a_frame():
    claim = _object_claim("c1", "nombró", "a María Soto")
    assert _texts([claim], name="María Soto") == ["Pedro nombró a María Soto."]
    unsourced = {"gender": {"value": "f", "basis": "read", "source": None}}
    assert _texts([claim], metadata=unsourced, name="María Soto") == ["Pedro nombró a María Soto."]
    guessed = {"gender": {"value": "f", "basis": "guessed", "source": None}}
    assert _texts([claim], metadata=guessed, name="María Soto") == ["Pedro nombró a María Soto."]
    read = {"gender": {"value": "f", "basis": "read", "source": "doc-1"}}
    assert _texts([claim], metadata=read, name="María Soto") == ["María Soto fue nombrada por Pedro."]


def test_a_recentred_sentence_follows_the_name_rules_on_the_route(client, db):
    with db.defer_embeddings():
        entity = KnowledgeEntity(canonical_name=FULL, metadata=HELD_F)
        db.save(entity)
        db.save(KnowledgeClaim(
            text=f"Pedro nombró a {FULL}", svo_subject="Pedro", svo_verb="nombró", svo_object=f"a {FULL}",
            subject_entity_id="ent-pedro", entity_ids=[entity.id], source_languages=["es"], source_document_id="doc-1"))
    body = client.get(f"/api/kg/entities/{entity.id}/readable").json()
    assert [s["text"] for s in body["sentences"]] == [f"{FULL} fue nombrada por Pedro."]
    assert body["sentences"][0]["revoiced"] is True


def _entity_with(name, gender=None):
    return KnowledgeEntity(canonical_name=name, metadata={"gender": gender} if gender else {})


def test_gender_is_never_guessed_from_a_name():
    assert _page_gender(_entity_with("María Soto")) is None
    assert _page_gender(_entity_with("Juan Pérez")) is None
    assert _page_gender(_entity_with("María Soto", {"value": "f", "basis": "guessed", "source": None})) is None
    assert _page_gender(_entity_with("María Soto", {"value": "f", "basis": "read", "source": None})) is None
    assert _page_gender(_entity_with("María Soto", {"value": "x", "basis": "set", "source": None})) is None
    assert _page_gender(None) is None


def test_a_set_gender_and_a_sourced_read_gender_are_held():
    assert _page_gender(_entity_with("María Soto", {"value": "f", "basis": "set", "source": None})) == "f"
    assert _page_gender(_entity_with("Juan Pérez", {"value": "m", "basis": "read", "source": "doc-1"})) == "m"
