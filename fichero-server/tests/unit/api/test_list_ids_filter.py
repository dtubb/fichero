"""A list route given repeated `ids` returns exactly those rows; an empty list matches nothing (#7235, #7236)."""

from __future__ import annotations

import asyncio
import inspect

from fichero_server.api.routes.citation.citations import inbound, outbound
from fichero_server.api.routes.claim.claims import list_claims_impl
from fichero_server.api.routes.interpretation.hermeneutics import list_interpretations
from fichero_server.api.routes.research.crud import list_plans, list_project_tasks, list_tasks
from fichero_server.api.routes.research.notes import list_checklists, list_notes, list_search_sources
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
    rows = _save(db, *[KnowledgeClaim(text=f"t{i}", source_document_id=doc.id) for i in range(3)])
    assert _check(lambda ids: list_claims_impl(db, ids=ids), rows)


def test_plans_and_tasks_ids(db):
    plans = _save(db, *[ResearchPlan(project_id="p", name=f"plan{i}") for i in range(3)])
    assert _check(lambda ids: _call(list_plans, project_id="p", ids=ids, db=db), plans)
    tasks = _save(db, *[ResearchTask(plan_id=plans[0].id, name=f"task{i}") for i in range(3)])
    assert _check(lambda ids: _call(list_tasks, plan_id=plans[0].id, ids=ids, db=db), tasks)
    assert _check(lambda ids: _call(list_project_tasks, project_id="p", ids=ids, db=db), tasks)


def test_notes_sources_checklists_ids(db):
    notes = _save(db, *[ResearchNote(project_id="p", content=f"n{i}") for i in range(3)])
    assert _check(lambda ids: _call(list_notes, project_id="p", task_id=None, ids=ids, db=db), notes)
    sources = _save(
        db, *[SearchSource(project_id="p", source_type=SearchSourceType.url, label=f"s{i}") for i in range(3)]
    )
    assert _check(lambda ids: _call(list_search_sources, project_id="p", ids=ids, db=db), sources)
    checklists = _save(db, *[ResearchChecklist(project_id="p", title=f"c{i}") for i in range(3)])
    assert _check(lambda ids: _call(list_checklists, project_id="p", ids=ids, db=db), checklists)


def test_citations_inbound_outbound_ids(db):
    out = _save(db, *[DocumentCitation(source_document_id="a", target_document_id=f"t{i}", target_citation_text="x") for i in range(3)])
    assert _check(lambda ids: _call(outbound, document_id="a", ids=ids, db=db), out)
    inc = _save(db, *[DocumentCitation(source_document_id=f"s{i}", target_document_id="z", target_citation_text="x") for i in range(3)])
    assert _check(lambda ids: _call(inbound, document_id="z", ids=ids, db=db), inc)


def test_interpretations_ids(db):
    rows = _save(
        db,
        *[
            Interpretation(framework_id="f", interpretation_text=f"i{i}", act=list(InterpretiveActType)[0])
            for i in range(3)
        ],
    )
    assert _check(
        lambda ids: _call(
            list_interpretations, framework_id=None, claim_id=None, document_id=None, act=None, ids=ids, db=db
        ),
        rows,
    )
