"""A list route given repeated `ids` returns exactly those rows; an empty list matches nothing (#7235, #7236). `ChangeEvent.row_kind` names which of a domain's row kinds the ids belong to."""

from __future__ import annotations

import asyncio
import inspect
from types import SimpleNamespace

import pytest

from fichero_server.actions.registry import ChangeSpec, registry
from fichero_server.api import change_stream
from fichero_server.api.change_stream import ChangeEvent, emit_change
from fichero_server.api.routes.citation.citations import inbound, outbound
from fichero_server.api.routes.claim.claims import list_claims_impl
from fichero_server.api.routes.interpretation.hermeneutics import list_interpretations
from fichero_server.api.routes.research import crud, notes
from fichero_server.api.routes.research.crud import (
    list_plans,
    list_project_tasks,
    list_tasks,
)
from fichero_server.api.routes.research.notes import (
    list_checklists,
    list_notes,
    list_search_sources,
)
from fichero_server.models import Document, DocType
from fichero_server.models.hermeneutics import Interpretation, InterpretiveActType
from fichero_server.models.knowledge import DocumentCitation, KnowledgeClaim
from fichero_server.models.research import (
    ResearchChecklist,
    ResearchNote,
    ResearchPlan,
    ResearchTask,
    SearchSource,
    SearchSourceType,
)


def _call(fn, **kwargs):
    result = fn(**kwargs)
    return asyncio.run(result) if inspect.isawaitable(result) else result


def _ids(result) -> set[str]:
    items = result if isinstance(result, list) else result.items
    return {r.id for r in items}


def _check(call, rows):
    """`call(ids)` lists the scope; `rows` are the scope's saved rows."""
    first, second = rows[0].id, rows[1].id
    assert _ids(call(None)) == {r.id for r in rows}
    assert _ids(call([first])) == {first}
    assert _ids(call([first, second])) == {first, second}
    assert _ids(call([])) == set()
    assert _ids(call(["no-such-id"])) == set()
    return True


def _save(db, *rows):
    for r in rows:
        db.save(r)
    return list(rows)


def test_claims_ids(db):
    doc = Document(name="src", path="/tmp/src.pdf", doc_type=DocType.file)
    db.save(doc)
    rows = _save(
        db, *[KnowledgeClaim(text=f"t{i}", source_document_id=doc.id) for i in range(3)]
    )
    assert _check(lambda ids: list_claims_impl(db, ids=ids), rows)


def test_plans_and_tasks_ids(db):
    plans = _save(
        db, *[ResearchPlan(project_id="p", name=f"plan{i}") for i in range(3)]
    )
    assert _check(lambda ids: _call(list_plans, project_id="p", ids=ids, db=db), plans)
    tasks = _save(
        db, *[ResearchTask(plan_id=plans[0].id, name=f"task{i}") for i in range(3)]
    )
    assert _check(
        lambda ids: _call(list_tasks, plan_id=plans[0].id, ids=ids, db=db), tasks
    )
    assert _check(
        lambda ids: _call(list_project_tasks, project_id="p", ids=ids, db=db), tasks
    )


def test_notes_sources_checklists_ids(db):
    notes = _save(
        db, *[ResearchNote(project_id="p", content=f"n{i}") for i in range(3)]
    )
    assert _check(
        lambda ids: _call(list_notes, project_id="p", task_id=None, ids=ids, db=db),
        notes,
    )
    sources = _save(
        db,
        *[
            SearchSource(
                project_id="p", source_type=SearchSourceType.url, label=f"s{i}"
            )
            for i in range(3)
        ],
    )
    assert _check(
        lambda ids: _call(list_search_sources, project_id="p", ids=ids, db=db), sources
    )
    checklists = _save(
        db, *[ResearchChecklist(project_id="p", title=f"c{i}") for i in range(3)]
    )
    assert _check(
        lambda ids: _call(list_checklists, project_id="p", ids=ids, db=db), checklists
    )


def test_citations_inbound_outbound_ids(db):
    out = _save(
        db,
        *[
            DocumentCitation(
                source_document_id="a",
                target_document_id=f"t{i}",
                target_citation_text="x",
            )
            for i in range(3)
        ],
    )
    assert _check(lambda ids: _call(outbound, document_id="a", ids=ids, db=db), out)
    inc = _save(
        db,
        *[
            DocumentCitation(
                source_document_id=f"s{i}",
                target_document_id="z",
                target_citation_text="x",
            )
            for i in range(3)
        ],
    )
    assert _check(lambda ids: _call(inbound, document_id="z", ids=ids, db=db), inc)


def test_interpretations_ids(db):
    rows = _save(
        db,
        *[
            Interpretation(
                framework_id="f",
                interpretation_text=f"i{i}",
                act=list(InterpretiveActType)[0],
            )
            for i in range(3)
        ],
    )
    assert _check(
        lambda ids: _call(
            list_interpretations,
            framework_id=None,
            claim_id=None,
            document_id=None,
            act=None,
            ids=ids,
            db=db,
        ),
        rows,
    )


def _capture(monkeypatch) -> list[ChangeEvent]:
    captured: list[ChangeEvent] = []
    monkeypatch.setattr(
        change_stream._change_hub,
        "emit",
        lambda lib, event: captured.append(event) or 1,
    )
    return captured


def _ctx() -> SimpleNamespace:
    return SimpleNamespace(
        library_path="/lib/A.fichero",
        actor="ui",
        origin_window=None,
        run_id=None,
        device=None,
    )


def test_event_defaults_to_no_row_kind():
    assert ChangeEvent(type="claim.updated").row_kind is None


def test_emit_change_carries_row_kind(monkeypatch):
    captured = _capture(monkeypatch)
    emit_change(
        "/lib/A.fichero", type="research.updated", research_ids=["p1"], row_kind="plan"
    )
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
    ("verb", "kind"),
    [("created", "source"), ("updated", "note"), ("deleted", "checklist")],
)
def test_research_note_spec_emits_a_research_event_with_its_kind(
    monkeypatch, verb, kind
):
    captured = _capture(monkeypatch)
    spec = notes._research_note_spec(kind, "n1", verb=verb)
    assert spec.emit_type == f"research.{verb}"
    spec.emit_fn(_ctx(), spec)
    assert [(e.type, e.row_kind, e.research_ids) for e in captured] == [
        (f"research.{verb}", kind, ["n1"])
    ]
