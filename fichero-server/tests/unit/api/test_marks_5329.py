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
