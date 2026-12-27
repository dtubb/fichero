"""Several attributed sign lists, imported from CSV (#5330; `undeciphered-scripts.md`).

`decipher.list.several`: a project holds its own sign list and imported ones, each attributed.
`decipher.list.import`: a published list imports from CSV.
"""

from __future__ import annotations

import pytest
from fastapi import HTTPException

import fichero_server.api.routes.document.sign_lists  # noqa: F401
import fichero_server.api.routes.document.signs  # noqa: F401
from fichero_server.actions.registry import ActionContext, registry
from fichero_server.models.signs import DeclaredSign, SignList

pytestmark = pytest.mark.source_model

CTX = ActionContext(actor="epigrapher", library_path=None, is_bootstrap=True)

MAYA = "number,name,code_point\n561,ahaw,U+F1AC\n24,ba,\n"
CUNEIFORM = "number,name\n1,a\n2,ab\n"


def _import(db, name, authority, csv, **extra):
    return registry.invoke(
        db, "sign.list.import", {"name": name, "authority": authority, "csv": csv, **extra}, CTX
    )


class TestImportingSignLists:
    def test_a_csv_list_is_kept_with_its_authority_and_maker(self, db):
        result = _import(db, "Thompson catalogue", "Thompson 1962", MAYA)
        lst = db.get(SignList, result.result["list_id"])
        assert lst.authority == "Thompson 1962"
        assert lst.created_by == "epigrapher"
        assert [e["number"] for e in lst.entries] == ["561", "24"]
        assert lst.entries[0]["code_point"] == "U+F1AC"
        assert lst.entries[1]["code_point"] is None

    def test_a_project_holds_several_lists_and_its_own_declared_signs_beside_them(self, db):
        _import(db, "Thompson catalogue", "Thompson 1962", MAYA)
        _import(db, "Borger list", "Borger 2004", CUNEIFORM)
        assert {s.authority for s in db.all(SignList)} == {"Thompson 1962", "Borger 2004"}
        # The project's own list is the declared signs; importing touches none of them.
        assert db.all(DeclaredSign) == []

    def test_a_list_with_no_number_column_is_refused_and_nothing_is_kept(self, db):
        with pytest.raises(HTTPException) as err:
            _import(db, "Bad", "X", "name\nahaw\n")
        assert err.value.status_code == 422
        assert db.all(SignList) == []

    def test_a_repeated_number_names_its_row(self, db):
        with pytest.raises(HTTPException) as err:
            _import(db, "Dup", "X", "number\n1\n2\n1\n")
        assert err.value.status_code == 422
        assert "row 4" in err.value.detail

    def test_a_malformed_code_point_names_its_row(self, db):
        with pytest.raises(HTTPException) as err:
            _import(db, "Bad cp", "X", "number,code_point\n1,F1AC\n")
        assert err.value.status_code == 422
        assert "row 2" in err.value.detail

    def test_the_same_authority_and_name_is_not_imported_twice(self, db):
        _import(db, "Thompson catalogue", "Thompson 1962", MAYA)
        with pytest.raises(HTTPException) as err:
            _import(db, "thompson catalogue", "thompson 1962", MAYA)
        assert err.value.status_code == 409
        assert len(db.all(SignList)) == 1


class TestSignListRoutes:
    def test_the_lists_are_listed_and_one_is_read_whole(self, client, db):
        first = _import(db, "Thompson catalogue", "Thompson 1962", MAYA).result["list_id"]
        _import(db, "Borger list", "Borger 2004", CUNEIFORM)
        listed = client.get("/api/signs/lists").json()["items"]
        assert [i["authority"] for i in listed] == ["Borger 2004", "Thompson 1962"]
        assert all("entries" not in i and i["entry_count"] for i in listed)
        whole = client.get(f"/api/signs/lists/{first}").json()
        assert len(whole["entries"]) == 2

    def test_the_lists_are_paged_with_a_total(self, client, db):
        for n in range(3):
            _import(db, f"List {n}", "Auth", CUNEIFORM)
        page = client.get("/api/signs/lists?limit=2&offset=1").json()
        assert page["total"] == 3
        assert [i["name"] for i in page["items"]] == ["List 1", "List 2"]
        assert all(i["entry_count"] == 2 for i in page["items"])

    def test_an_unknown_list_is_404(self, client):
        assert client.get("/api/signs/lists/nope").status_code == 404


class TestTakingAnImportBack:
    def test_an_import_is_undone_whole_redone_and_frees_its_key(self, db):
        from fichero_server.actions.undo import undo_set

        done = _import(db, "Thompson catalogue", "Thompson 1962", MAYA)
        assert len(db.all(SignList)) == 1

        undone = undo_set(db, [done.audit_id], CTX)
        assert db.all(SignList) == []
        assert undone.changed_domains == ["sign"]

        redone = undo_set(db, undone.audit_ids, CTX)
        assert [lst.authority for lst in db.all(SignList)] == ["Thompson 1962"]
        assert len(redone.audit_ids) == 1

        undo_set(db, redone.audit_ids, CTX)
        assert db.all(SignList) == []
        _import(db, "Thompson catalogue", "Thompson 1962", MAYA)  # the key is free again
        assert len(db.all(SignList)) == 1
