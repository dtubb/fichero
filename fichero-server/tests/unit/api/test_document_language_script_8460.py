"""docs.set-language-script (#8460): a document's language (BCP 47) and script (ISO 15924) are settable
per document and in bulk, from the API, and the recipe resolver reads a document's own tag first.

Before this, the only route to a document's language was the action `document.set_language`, which takes
a name and no script, and `PUT /api/documents/{id}` took neither (`--metadata` replaced the whole metadata
object and never reached the two columns).
"""

from __future__ import annotations

import pytest

from fichero_server.llm.language_policy import SOURCE_USER, is_user_set, parse_policy, resolve_language
from fichero_server.models import Document


@pytest.fixture
def folder(db):
    row = Document(name="Diaries")
    db.save(row)
    return row


def _page(db, name, parent=None):
    row = Document(name=name, parent_id=parent.id if parent else None)
    db.save(row)
    return row


def _patch(client, body):
    return client.patch("/api/documents/language-script", json=body)


def test_patch_sets_language_and_script_on_one_document(client, db):
    page = _page(db, "Diary page 1")

    r = _patch(client, {"document_ids": [page.id], "language": "it", "script": "Latn"})

    assert r.status_code == 200, r.text
    stored = db.get(Document, page.id)
    assert stored.language == "Italian"
    assert stored.script == "Latn"
    assert stored.script_meta["source"] == SOURCE_USER
    assert is_user_set(stored)
    assert r.json()["document_ids"] == [page.id]


def test_patch_on_a_folder_reaches_every_document_inside_it(client, db, folder):
    inside = _page(db, "Letter 1", parent=folder)
    outside = _page(db, "Loose page")

    r = _patch(client, {"folder_id": folder.id, "script": "Arab"})

    assert r.status_code == 200, r.text
    assert db.get(Document, inside.id).script == "Arab"
    assert db.get(Document, outside.id).script is None


def test_patch_with_a_name_prefix_changes_only_the_matching_documents(client, db):
    match = _page(db, "Istmina 1880 - page 1")
    other = _page(db, "Quibdo 1880 - page 1")

    r = _patch(client, {"name_prefix": "Istmina", "language": "es", "script": "Latn"})

    assert r.status_code == 200, r.text
    assert r.json()["document_ids"] == [match.id]
    assert db.get(Document, match.id).language == "Spanish"
    assert db.get(Document, other.id).language is None


def test_patch_refuses_an_unknown_language_and_writes_nothing(client, db):
    page = _page(db, "Diary page 2")

    r = _patch(client, {"document_ids": [page.id], "language": "zz-not-a-language"})

    assert r.status_code == 422
    assert db.get(Document, page.id).language is None


def test_patch_refuses_a_script_that_is_not_iso_15924(client, db):
    page = _page(db, "Diary page 3")

    r = _patch(client, {"document_ids": [page.id], "script": "Lat1"})

    assert r.status_code == 422
    assert db.get(Document, page.id).script is None


def test_patch_with_no_selector_is_refused(client, db):
    _page(db, "Diary page 4")

    r = _patch(client, {"language": "it"})

    assert r.status_code == 422


def test_patch_with_nothing_to_set_is_refused(client, db):
    page = _page(db, "Diary page 5")

    r = _patch(client, {"document_ids": [page.id]})

    assert r.status_code == 422


def test_a_recipe_step_resolves_the_document_tag_over_the_project_language(client, db):
    """`document tags override the project's languages`: the project says Spanish, the page is tagged Italian."""
    page = _page(db, "Diary page 6")
    assert _patch(client, {"document_ids": [page.id], "language": "it"}).status_code == 200

    stored = db.get(Document, page.id)
    resolved = resolve_language(
        document=stored, project_language="Spanish", policy=parse_policy("many:Spanish,Italian"), detect=False,
    )

    assert resolved.language == "Italian"
    assert resolved.source == SOURCE_USER


def test_patch_answers_the_audit_row_and_undoing_it_puts_the_old_values_back(client, db):
    page = _page(db, "Diary page 9")
    page.language = "Spanish"
    page.script = "Latn"
    db.save(page)

    r = _patch(client, {"document_ids": [page.id], "language": "it", "script": "Grek"})

    assert r.status_code == 200, r.text
    audit_id = r.json()["audit_id"]
    assert audit_id
    undone = client.post(f"/api/actions/audit/{audit_id}/undo")
    assert undone.status_code == 200, undone.text
    stored = db.get(Document, page.id)
    assert (stored.language, stored.script) == ("Spanish", "Latn")
