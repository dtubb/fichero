"""`recipes-run.scoped.*` (#8323) through the API: a project with Spanish and Latin recipes and a mixed folder; a page set by
hand; a language no recipe covers. Saving is one audited, undoable step."""

from __future__ import annotations

from fichero_server.models import DocType, Document, FileType

SPANISH = {"id": "es", "name": "Spanish", "scope": {"language": "Spanish", "script": "Latn"}, "recipe": {"steps": []}}
LATIN = {"id": "la", "name": "Latin", "scope": {"language": "Latin", "script": "Latn"}, "recipe": {"steps": []}}


def _page(db, name: str, language: str | None, script: str | None, parent=None) -> str:
    doc = Document(name=name, doc_type=DocType.file, file_type=FileType.image, path=f"/x/{name}", language=language,
                   script=script, parent_id=parent)
    db.save(doc)
    return doc.id


def _mixed_folder(db) -> dict[str, str]:
    folder = Document(name="mixed", doc_type=DocType.folder)
    db.save(folder)
    return {"es": _page(db, "es.png", "Spanish", "Latn", folder.id), "la": _page(db, "la.png", "Latin", "Latn", folder.id),
            "el": _page(db, "el.png", "Greek", "Grek", folder.id)}


def test_a_project_with_spanish_and_latin_recipes_splits_a_mixed_folder_and_lists_the_rest(client, db):
    ids = _mixed_folder(db)
    assert client.put("/api/recipes/project/scoped", json={"recipes": [SPANISH, LATIN]}).status_code == 200
    assert [r["id"] for r in client.get("/api/recipes/project/scoped").json()["recipes"]] == ["es", "la"]
    plan = client.get("/api/recipes/project/scoped/plan").json()
    by_id = {r["recipe_id"]: r for r in plan["recipes"]}
    assert by_id["es"]["page_ids"] == [ids["es"]] and by_id["la"]["page_ids"] == [ids["la"]]
    assert plan["no_recipe"]["page_ids"] == [ids["el"]] and plan["no_recipe"]["words"] == "no recipe for this language"
    assert plan["why"][ids["el"]] == "no recipe for this language (Greek)"
    assert plan["words"].startswith("3 pages: 1 to Spanish, 1 to Latin, 1 to the project's own recipe")


def test_a_page_set_by_hand_keeps_its_recipe_in_the_plan(client, db):
    ids = _mixed_folder(db)
    client.put("/api/recipes/project/scoped", json={"recipes": [SPANISH, LATIN], "pins": {ids["el"]: "la"}})
    plan = client.get("/api/recipes/project/scoped/plan").json()
    assert plan["no_recipe"]["pages"] == 0
    assert plan["why"][ids["el"]] == "Latin: set by hand"


def test_a_refused_save_changes_nothing_and_a_saved_one_is_audited_and_undone_in_one_step(client, db):
    bad = client.put("/api/recipes/project/scoped", json={"recipes": [SPANISH], "pins": {"p": "nope"}})
    assert bad.status_code == 422 and "does not have" in bad.json()["detail"]
    assert client.get("/api/recipes/project/scoped").json() == {"recipes": [], "pins": {}}
    assert client.put("/api/recipes/project/scoped", json={"recipes": [SPANISH]}).status_code == 200
    audit = client.get("/api/actions/audit").json()["items"][0]
    assert audit["action_name"] == "project.save_scoped_recipes"
    assert client.post(f"/api/actions/audit/{audit['id']}/undo").status_code == 200
    assert client.get("/api/recipes/project/scoped").json()["recipes"] == []
