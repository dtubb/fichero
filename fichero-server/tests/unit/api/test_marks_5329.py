"""Marks before signs, and identifications as judgements (#5329; `undeciphered-scripts.md`, "Marks and identifications")."""

from __future__ import annotations

import pytest
from fastapi import HTTPException

import fichero_server.api.routes.document.sign_marks  # noqa: F401
from fichero_server.actions.registry import ActionContext, registry
from fichero_server.models.identifications import Mark
from tests.unit.api.test_declared_signs import mufi_page  # noqa: F401  (a fixture)

pytestmark = pytest.mark.source_model

CTX = ActionContext(actor="epigrapher", library_path=None, is_bootstrap=True)


def _record(db, segment_id, **extra):
    return registry.invoke(db, "mark.record", {"segment_id": segment_id, **extra}, CTX)


class TestAMarkBeforeASign:
    def test_a_mark_is_recorded_with_only_its_shape(self, db, mufi_page):
        doc, segment_id = mufi_page
        mark = db.get(Mark, _record(db, segment_id).result["mark_id"])
        assert (mark.segment_id, mark.created_by) == (segment_id, "epigrapher")

    def test_a_mark_needs_a_real_segment(self, db):
        with pytest.raises(HTTPException) as err:
            _record(db, "no-such-segment")
        assert err.value.status_code == 404

    def test_a_segment_is_one_mark(self, db, mufi_page):
        doc, segment_id = mufi_page
        _record(db, segment_id)
        with pytest.raises(HTTPException) as err:
            _record(db, segment_id)
        assert err.value.status_code == 409

    def test_an_unidentified_mark_is_counted_as_a_mark(self, client, db, mufi_page):
        doc, segment_id = mufi_page
        _record(db, segment_id)
        listed = client.get("/api/signs/marks").json()
        assert listed["total"] == 1 and listed["unidentified"] == 1
        assert listed["items"][0]["segment_id"] == segment_id


def _identify(db, mark_id, actor="epigrapher", **extra):
    ctx = ActionContext(actor=actor, library_path=None, is_bootstrap=True)
    return registry.invoke(db, "mark.identify", {"mark_id": mark_id, **extra}, ctx)


@pytest.fixture
def mark(db, mufi_page):
    doc, segment_id = mufi_page
    return _record(db, segment_id).result["mark_id"]


@pytest.fixture
def ahaw(db, mufi_page):
    from fichero_server.models.signs import SignList

    lst = SignList(name="Thompson", authority="Thompson 1962", key="t",
                   entries=[{"number": "561", "name": "ahaw", "code_point": None}], entry_count=1)
    db.save(lst)
    return lst.id


class TestAnIdentificationIsAJudgement:
    def test_it_carries_its_maker_certainty_list_and_note(self, db, mark, ahaw):
        from fichero_server.models.identifications import Identification

        got = _identify(db, mark, list_id=ahaw, list_number="561", certainty=0.7, note="the dotted form")
        ident = db.get(Identification, got.result["identification_id"])
        assert (ident.maker, ident.maker_kind, ident.value) == ("epigrapher", "person", "sign")
        assert (ident.list_id, ident.list_number, ident.certainty, ident.note) == (ahaw, "561", 0.7, "the dotted form")

    def test_a_sign_identification_names_a_sign(self, db, mark):
        with pytest.raises(HTTPException) as err:
            _identify(db, mark)
        assert err.value.status_code == 422

    def test_a_list_number_the_list_lacks_is_refused(self, db, mark, ahaw):
        with pytest.raises(HTTPException) as err:
            _identify(db, mark, list_id=ahaw, list_number="999")
        assert err.value.status_code == 422

    def test_a_second_identification_never_overwrites_the_first(self, db, mark, ahaw):
        from fichero_server.models.identifications import Identification

        first = _identify(db, mark, list_id=ahaw, list_number="561").result["identification_id"]
        _identify(db, mark, actor="other", value="unclear")
        kept = db.get(Identification, first)
        assert (kept.maker, kept.value, kept.list_number) == ("epigrapher", "sign", "561")
        assert len(db.all(Identification)) == 2


class TestRivalsCoexist:
    def test_a_mark_carries_a_person_and_a_model_side_by_side(self, client, db, mark, ahaw):
        _identify(db, mark, list_id=ahaw, list_number="561")
        model = ActionContext(actor="classifier-v1", library_path=None, is_bootstrap=True, via_mcp=True)
        registry.invoke(db, "mark.identify", {"mark_id": mark, "value": "damaged"}, model)
        got = client.get(f"/api/signs/marks/{mark}/identifications").json()
        assert [(i["maker"], i["maker_kind"], i["value"]) for i in got["items"]] == [
            ("epigrapher", "person", "sign"), ("classifier-v1", "model", "damaged")]


class TestUnclearIsAValue:
    def test_unclear_damaged_and_not_a_sign_need_no_sign_and_are_counted(self, client, db, mufi_page):
        from fichero_server.models import ContentRepresentation

        doc, _ = mufi_page
        segments = sorted({r.segment_id for r in db.all(ContentRepresentation) if r.document_id == doc.id})[:3]
        for segment_id, value in zip(segments, ["unclear", "damaged", "not-a-sign"]):
            _identify(db, _record(db, segment_id).result["mark_id"], value=value)
        counts = client.get("/api/signs/marks").json()["value_counts"]
        assert counts == {"unclear": 1, "damaged": 1, "not-a-sign": 1}

    def test_a_non_sign_value_with_a_sign_is_refused(self, db, mark, ahaw):
        with pytest.raises(HTTPException) as err:
            _identify(db, mark, value="unclear", list_id=ahaw, list_number="561")
        assert err.value.status_code == 422
