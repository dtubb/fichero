"""`kg.lang.translation-is-a-field-on-the-statement` (#7162).

A statement holds a list `translations` of translation records, at most one per target; a name
form holds the same list. A statement saved with a translation returns it from the claim routes
with every field of the record; a second write for the same target replaces the entry and keeps
the old one in the audit.
"""

from __future__ import annotations

import pytest
from pydantic import TypeAdapter, ValidationError

from fichero_server.models import ActionAudit
from fichero_server.models.knowledge import EntityName, KnowledgeEntity
from tests.unit.spacy_caches import _no_spacy_pipeline_carried_between_tests  # noqa: F401

RECORD = {
    "target": "translation:en",
    "subject": "Pedro de Arboleda",
    "verb": "sold",
    "object": "the house on Calle Real",
    "text": "Pedro de Arboleda sold the house on Calle Real",
    "producer": {
        "kind": "model",
        "tool": "text_translate",
        "model": "qwen3-4b",
        "prompt_version": "v1",
        "step": "translate-statements",
        "run": "run-1",
    },
    "made_at": "2026-12-21T10:00:00Z",
    "of": "sha256:abc",
    "state": "machine",
    "corrected_by": None,
    "corrected_at": None,
    "was": None,
}


def _create(client, **extra):
    body = {
        "text": "Pedro de Arboleda vendió la casa de la Calle Real",
        "subject_canonical": "Pedro de Arboleda",
        "predicate_verb": "vendió",
        "object_phrase": "la casa de la Calle Real",
        **extra,
    }
    made = client.post("/api/claims", json=body)
    assert made.status_code == 200, made.text
    return made.json()["id"]


def _same_record(got: dict, sent: dict) -> None:
    for key, value in sent.items():
        if key == "made_at":
            assert got[key].replace("+00:00", "Z") == value
        else:
            assert got[key] == value, key


def test_a_saved_translation_comes_back_with_every_field(client):
    claim_id = _create(client, translations=[RECORD])

    got = client.get(f"/api/claims/{claim_id}").json()["translations"]

    assert len(got) == 1
    _same_record(got[0], RECORD)


def test_a_second_write_for_the_same_target_replaces_it_and_the_audit_keeps_the_old(client, db):
    other = {**RECORD, "target": "translation:fr", "text": "Pedro de Arboleda a vendu la maison"}
    claim_id = _create(client, translations=[RECORD, other])
    corrected = {
        **RECORD,
        "text": "Pedro de Arboleda sold the houses on Calle Real",
        "object": "the houses on Calle Real",
        "state": "corrected",
        "corrected_by": "the maintainer",
        "corrected_at": "2026-12-21T11:00:00Z",
        "was": RECORD["text"],
    }

    patched = client.patch(f"/api/claims/{claim_id}", json={"translations": [corrected]})
    assert patched.status_code == 200, patched.text

    got = client.get(f"/api/claims/{claim_id}").json()["translations"]
    by_target = {entry["target"]: entry for entry in got}
    assert sorted(by_target) == ["translation:en", "translation:fr"]
    # corrected_by / corrected_at are the server's (test_a_client_sent_corrected_by_is_ignored).
    _same_record(by_target["translation:en"], {k: v for k, v in corrected.items() if k not in ("corrected_by", "corrected_at")})
    assert by_target["translation:en"]["corrected_by"] and by_target["translation:en"]["corrected_at"]
    _same_record(by_target["translation:fr"], other)

    audits = [
        a for a in db.all(ActionAudit)
        if a.action_name == "claim.patch" and claim_id in (a.target_ids or [])
    ]
    assert len(audits) == 1
    old = {entry["target"]: entry for entry in audits[0].before["translations"]}
    assert old["translation:en"]["text"] == RECORD["text"]


@pytest.mark.parametrize("route", ["post", "patch"])
def test_two_entries_for_one_target_in_one_write_are_refused(client, route):
    twice = [RECORD, {**RECORD, "text": "another"}]
    if route == "post":
        response = client.post(
            "/api/claims", json={"text": "Pedro vendió la casa", "translations": twice}
        )
    else:
        claim_id = _create(client)
        response = client.patch(f"/api/claims/{claim_id}", json={"translations": twice})
    assert response.status_code == 422


def test_a_name_form_holds_the_same_list(db):
    name = EntityName(text="Pedro de Arboleda", language="es", translations=[RECORD])
    entity = KnowledgeEntity(canonical_name="Pedro de Arboleda", names=[name])
    db.save(entity)

    loaded = db.get(KnowledgeEntity, entity.id).names[0].translations
    assert loaded[0].target == "translation:en"
    assert loaded[0].producer.tool == "text_translate"

    with pytest.raises(ValidationError):
        EntityName(text="Pedro", translations=[RECORD, RECORD])


def _entries(count: int) -> list[dict]:
    return [{**RECORD, "target": f"translation:x-{n}"} for n in range(count)]


def _adapter():
    from fichero_server.models.statement_translation import StatementTranslations

    return TypeAdapter(StatementTranslations)


def test_the_list_and_its_strings_are_bounded():
    """A client cannot store an unbounded list or unbounded strings on a claim (#7162 review)."""
    from fichero_server.models.statement_translation import MAX_TRANSLATIONS

    assert len(_adapter().validate_python(_entries(MAX_TRANSLATIONS))) == MAX_TRANSLATIONS
    with pytest.raises(ValidationError):
        _adapter().validate_python(_entries(MAX_TRANSLATIONS + 1))
    for bad in ({"target": "translation:" + "x" * 200}, {"target": "Spanish please"}, {"text": "x" * 100_001}):
        with pytest.raises(ValidationError):
            _adapter().validate_python([{**RECORD, **bad}])
    assert _adapter().validate_python([{**RECORD, "target": "modernised"}])[0].target == "modernised"


def test_a_merge_past_the_cap_is_refused():
    """The patch route merges by target; the merged list keeps the cap, or the claim would not load again."""
    from fichero_server.models.statement_translation import (
        MAX_TRANSLATIONS,
        merge_translations,
    )

    current = _adapter().validate_python(_entries(MAX_TRANSLATIONS))
    replaced = merge_translations(current, _adapter().validate_python([{**RECORD, "target": "translation:x-0"}]))
    assert len(replaced) == MAX_TRANSLATIONS
    with pytest.raises(ValueError):
        merge_translations(current, _adapter().validate_python([RECORD]))


def test_a_null_translations_patch_is_refused(client):
    claim_id = _create(client)
    assert client.patch(f"/api/claims/{claim_id}", json={"translations": None}).status_code == 422


def test_a_client_sent_corrected_by_is_ignored(client):
    """`corrected_by` and `corrected_at` are the server's: a client names no one (#7162 review)."""
    forged = {**RECORD, "state": "corrected", "corrected_by": "Someone Else", "corrected_at": "2001-01-01T00:00:00Z"}
    claim_id = _create(client, translations=[forged, {**RECORD, "target": "modernised", "corrected_by": "X"}])

    got = {t["target"]: t for t in client.get(f"/api/claims/{claim_id}").json()["translations"]}

    assert got["translation:en"]["corrected_by"] not in (None, "Someone Else")
    assert got["translation:en"]["corrected_at"] != "2001-01-01T00:00:00Z"
    assert got["modernised"]["corrected_by"] is None

    patched = client.patch(f"/api/claims/{claim_id}", json={"translations": [forged]})
    assert patched.status_code == 200, patched.text
    again = {t["target"]: t for t in patched.json()["translations"]}["translation:en"]
    assert again["corrected_by"] != "Someone Else"
    assert again["corrected_at"] != "2001-01-01T00:00:00Z"
