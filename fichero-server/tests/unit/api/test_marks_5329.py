"""Marks before signs, and identifications as judgements (#5329; `undeciphered-scripts.md`, "Marks and identifications")."""

from __future__ import annotations

import pytest
from fastapi import HTTPException

import fichero_server.api.routes.document.sign_marks  # noqa: F401
from fichero_server.actions.registry import ActionContext, registry
from fichero_server.models.identifications import Mark
from tests.unit.api import test_declared_signs

pytestmark = pytest.mark.source_model

mufi_page = test_declared_signs.mufi_page  # the page fixture, shared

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


def _model_identify(db, mark_id, **extra):
    ctx = ActionContext(actor="classifier-v1", library_path=None, is_bootstrap=True, via_mcp=True)
    return registry.invoke(db, "mark.identify", {"mark_id": mark_id, **extra}, ctx)


def _counting(client, mark_id):
    return client.get(f"/api/signs/marks/{mark_id}/counting").json()["identification"]


class TestTheCountingRule:
    def test_a_machine_proposal_never_counts_until_a_person_accepts_it(self, client, db, mark):
        proposal = _model_identify(db, mark, value="damaged").result["identification_id"]
        assert _counting(client, mark) is None
        assert client.get("/api/signs/marks").json()["unidentified"] == 1
        registry.invoke(db, "mark.identification.accept", {"identification_id": proposal}, CTX)
        assert _counting(client, mark)["id"] == proposal
        assert client.get("/api/signs/marks").json()["value_counts"] == {"damaged": 1}

    def test_a_model_cannot_accept_a_proposal(self, db, mark):
        proposal = _model_identify(db, mark, value="damaged").result["identification_id"]
        model = ActionContext(actor="classifier-v1", library_path=None, is_bootstrap=True, via_mcp=True)
        with pytest.raises(HTTPException) as err:
            registry.invoke(db, "mark.identification.accept", {"identification_id": proposal}, model)
        assert err.value.status_code == 403

    def test_the_default_rule_counts_the_latest_person(self, client, db, mark):
        _identify(db, mark, value="unclear")
        second = _identify(db, mark, actor="b", value="damaged").result["identification_id"]
        assert _counting(client, mark)["id"] == second

    def test_the_project_can_count_one_makers_identification(self, client, db, mark):
        first = _identify(db, mark, value="unclear").result["identification_id"]
        _identify(db, mark, actor="b", value="damaged")
        registry.invoke(db, "mark.rule.set", {"mode": "maker", "maker": "epigrapher"}, CTX)
        assert _counting(client, mark)["id"] == first

    def test_a_maker_rule_names_its_maker(self, db):
        with pytest.raises(HTTPException) as err:
            registry.invoke(db, "mark.rule.set", {"mode": "maker"}, CTX)
        assert err.value.status_code == 422


class TestALinesTextIsDerived:
    """`decipher.text.derived-from-identifications`: the text is worked out on every read."""

    @pytest.fixture
    def line(self, db, mufi_page):
        from fichero_server.models.segments import Segment

        _, segment_id = mufi_page
        base = db.get(Segment, segment_id)
        parent = base.model_copy(update={"id": "line-1", "parent_segment_id": None, "kind": "line"})
        db.save(parent)
        marks = []
        for n, x in enumerate([0.5, 0.1, 0.3]):  # saved out of order: the text follows the page
            seg = base.model_copy(update={"id": f"m{n}", "parent_segment_id": "line-1", "bbox_x": x})
            db.save(seg)
            marks.append(_record(db, seg.id).result["mark_id"])
        return "line-1", marks  # marks[1] is leftmost, then marks[2], then marks[0]

    def _text(self, client, line_id):
        return client.get(f"/api/signs/marks/lines/{line_id}/text").json()["text"]

    def test_the_text_is_its_counting_identifications_left_to_right(self, client, db, line, mufi_page):
        _, segment_id = mufi_page
        line_id, marks = line
        sign = registry.invoke(db, "sign.declare", {
            "name": "abbr", "picture_segment_id": segment_id, "code_point": "U+F1AC"}, CTX).result["sign_id"]
        _identify(db, marks[1], value="sign", sign_id=sign)
        _identify(db, marks[2], value="unclear")
        _identify(db, marks[0], value="not-a-sign")
        # The sign (U+F1AC), then the unclear mark; the not-a-sign mark adds nothing.
        assert self._text(client, line_id) == "\uf1ac?"

    def test_a_changed_identification_changes_the_text(self, client, db, line):
        line_id, marks = line
        _identify(db, marks[1], value="unclear")
        assert self._text(client, line_id) == "?"
        _identify(db, marks[1], actor="b", value="damaged")
        assert self._text(client, line_id) != "?"

    def test_an_unaccepted_proposal_adds_nothing(self, client, db, line):
        line_id, marks = line
        _model_identify(db, marks[1], value="unclear")
        assert self._text(client, line_id) == ""


class TestAnnotationCampaigns:
    """`decipher.campaign.blind`, `.agreement`, `.adjudication`. The lead is the campaign's creator (CTX)."""

    @pytest.fixture(autouse=True)
    def _actor_override_is_undone(self, client):
        from fichero_server.api.auth import request_actor

        yield
        client.app.dependency_overrides.pop(request_actor, None)

    @pytest.fixture
    def marks(self, db, mufi_page):
        from fichero_server.models import ContentRepresentation

        doc, _ = mufi_page
        segments = sorted({r.segment_id for r in db.all(ContentRepresentation) if r.document_id == doc.id})[:2]
        return doc, [_record(db, s).result["mark_id"] for s in segments]

    def _campaign(self, db, doc, blind=True):
        return registry.invoke(db, "campaign.annotation.create", {
            "name": "first pass", "guideline": "v1", "blind": blind,
            "assignments": {"ann1": [doc.id], "ann2": [doc.id]}}, CTX).result["campaign_id"]

    def _as(self, client, actor):
        from fichero_server.api.auth import request_actor

        client.app.dependency_overrides[request_actor] = lambda: actor
        return client

    def _seen(self, client, actor, mark_id):
        got = self._as(client, actor).get(f"/api/signs/marks/{mark_id}/identifications").json()["items"]
        return sorted(i["maker"] for i in got)

    def _both_identify(self, db, mark_id, second="damaged"):
        _identify(db, mark_id, actor="ann1", value="unclear")
        _identify(db, mark_id, actor="ann2", value=second)

    def test_a_blind_campaign_withholds_others_identifications(self, client, db, marks):
        doc, (m1, _) = marks
        self._campaign(db, doc)
        self._both_identify(db, m1)
        assert self._seen(client, "ann1", m1) == ["ann1"]
        assert self._seen(client, "epigrapher", m1) == ["ann1", "ann2"], "the lead sees both"

    def test_the_counting_read_is_blind_too(self, client, db, marks):
        doc, (m1, _) = marks
        self._campaign(db, doc)
        self._both_identify(db, m1)
        got = self._as(client, "ann1").get(f"/api/signs/marks/{m1}/counting").json()["identification"]
        assert got["maker"] == "ann1"

    def test_finishing_ones_pages_lifts_the_veil_and_closing_lifts_it_for_all(self, client, db, marks):
        doc, (m1, _) = marks
        cid = self._campaign(db, doc)
        self._both_identify(db, m1)
        registry.invoke(db, "campaign.annotation.finish", {"campaign_id": cid},
                        ActionContext(actor="ann1", library_path=None, is_bootstrap=True))
        assert self._seen(client, "ann1", m1) == ["ann1", "ann2"]
        assert self._seen(client, "ann2", m1) == ["ann2"]
        registry.invoke(db, "campaign.annotation.close", {"campaign_id": cid}, CTX)
        assert self._seen(client, "ann2", m1) == ["ann1", "ann2"]

    def test_a_campaign_that_is_not_blind_withholds_nothing(self, client, db, marks):
        doc, (m1, _) = marks
        self._campaign(db, doc, blind=False)
        self._both_identify(db, m1)
        assert self._seen(client, "ann1", m1) == ["ann1", "ann2"]

    def test_only_an_assigned_annotator_finishes(self, db, marks):
        doc, _ = marks
        cid = self._campaign(db, doc)
        with pytest.raises(HTTPException) as err:
            registry.invoke(db, "campaign.annotation.finish", {"campaign_id": cid}, CTX)
        assert err.value.status_code == 403

    def test_agreement_is_per_sign_annotator_and_page_and_lists_the_most_disputed(self, client, db, marks):
        doc, (m1, m2) = marks
        cid = self._campaign(db, doc)
        _identify(db, m1, actor="ann1", value="unclear")
        _identify(db, m1, actor="ann2", value="unclear")
        self._both_identify(db, m2)
        got = self._as(client, "epigrapher").get(f"/api/signs/campaigns/{cid}/agreement").json()
        assert got["pages"][doc.id] == {"compared": 2, "agreed": 1}
        assert got["annotators"]["ann1"] == {"compared": 2, "agreed": 1}
        assert {s["sign"] for s in got["most_disputed"]} == {"unclear", "damaged"}
        assert got["most_disputed"][0]["disputed"] == 1

    def test_agreement_is_the_leads_to_read(self, client, db, marks):
        doc, _ = marks
        cid = self._campaign(db, doc)
        assert self._as(client, "ann1").get(f"/api/signs/campaigns/{cid}/agreement").status_code == 403

    def test_the_lead_adjudicates_and_the_decision_is_an_identification_with_its_maker(self, client, db, marks):
        doc, (_, m2) = marks
        cid = self._campaign(db, doc)
        self._both_identify(db, m2)
        decided = registry.invoke(db, "campaign.annotation.adjudicate",
                                  {"campaign_id": cid, "mark_id": m2, "value": "damaged"}, CTX)
        got = self._as(client, "epigrapher").get(f"/api/signs/marks/{m2}/identifications").json()["items"]
        assert [(i["maker"], i["campaign_id"]) for i in got][-1] == ("epigrapher", cid)
        assert got[-1]["id"] == decided.result["identification_id"]
        assert self._as(client, "epigrapher").get(f"/api/signs/marks/{m2}/counting").json()["identification"]["maker"] == "epigrapher"

    def test_an_annotator_cannot_adjudicate(self, db, marks):
        doc, (_, m2) = marks
        cid = self._campaign(db, doc)
        with pytest.raises(HTTPException) as err:
            registry.invoke(db, "campaign.annotation.adjudicate", {"campaign_id": cid, "mark_id": m2, "value": "unclear"},
                            ActionContext(actor="ann1", library_path=None, is_bootstrap=True))
        assert err.value.status_code == 403
