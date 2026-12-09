"""`ChangeEvent.row_kind` names which of a domain's row kinds the ids belong to (#7235, #7236)."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from fichero_server.actions.registry import ChangeSpec, registry
from fichero_server.api import change_stream
from fichero_server.api.change_stream import ChangeEvent, emit_change
from fichero_server.api.routes.research import crud, notes


def _capture(monkeypatch) -> list[ChangeEvent]:
    captured: list[ChangeEvent] = []
    monkeypatch.setattr(
        change_stream._change_hub, "emit", lambda lib, event: captured.append(event) or 1
    )
    return captured


def _ctx() -> SimpleNamespace:
    return SimpleNamespace(
        library_path="/lib/A.fichero", actor="ui", origin_window=None, run_id=None, device=None
    )


def test_event_defaults_to_no_row_kind():
    assert ChangeEvent(type="claim.updated").row_kind is None


def test_emit_change_carries_row_kind(monkeypatch):
    captured = _capture(monkeypatch)
    emit_change("/lib/A.fichero", type="research.updated", research_ids=["p1"], row_kind="plan")
    assert captured[0].row_kind == "plan"
    assert captured[0].model_dump()["row_kind"] == "plan"


def test_registry_emit_passes_the_spec_row_kind(monkeypatch):
    captured = _capture(monkeypatch)
    spec = ChangeSpec(
        domains=["citation"],
        emit_type="citation.updated",
        citation_ids=["c1"],
        row_kind="citation",
    )
    registry._emit(_ctx(), spec)
    assert [e.row_kind for e in captured] == ["citation"]


@pytest.mark.parametrize("kind", ["project", "plan", "task", "step"])
def test_research_spec_emits_its_row_kind(monkeypatch, kind):
    captured = _capture(monkeypatch)
    spec = crud._research_spec(kind, "updated", "r1", mirrors_document=True)
    assert spec.row_kind == kind
    spec.emit_fn(_ctx(), spec)
    research = [e for e in captured if e.type == "research.updated"]
    assert [e.row_kind for e in research] == [kind]
    assert research[0].research_ids == ["r1"]


@pytest.mark.parametrize(
    ("verb", "kind"), [("created", "source"), ("updated", "note"), ("deleted", "checklist")]
)
def test_research_note_spec_emits_a_research_event_with_its_kind(monkeypatch, verb, kind):
    captured = _capture(monkeypatch)
    spec = notes._research_note_spec(kind, "n1", verb=verb)
    assert spec.emit_type == f"research.{verb}"
    spec.emit_fn(_ctx(), spec)
    assert [(e.type, e.row_kind, e.research_ids) for e in captured] == [
        (f"research.{verb}", kind, ["n1"])
    ]
