"""The project's training tree, in one read (`training-window.tree.one-read`, #7712): the recipe's steps in run order and
each saved workflow that stands alone, every row carrying its state and its contract; a row that cannot be trained
carries its reason. Bounded and paged.

A row's state is worked out here, never in the app (`training-window.tree.row-state-is-the-engines`), from the step's
minimum and the editors' corrected examples only (`training.editor_truth`). The states this read gives are
`enough`, `below-minimum` (with the count and what is needed) and `cannot-be-trained`; `up-to-date`, `candidate-ready`
and `running` need the loop answer of a step (`distill.loop.one-answer-per-step`), which is not built.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

PAGE = 100
#: The minimum of editors' answers a kind of step trains from, in the kind's own unit (`bakeoff.MIN_LINES` lines on
#: `MIN_PAGES` pages for a reader, pages for regions).
UNIT = {"read-a-line": "lines", "find-regions": "pages"}


def _contract(job: str) -> dict[str, Any]:
    from fichero_server.recipes.jobs import DISTIL, get_job, student_contract

    distil, student, known = DISTIL.get(job), student_contract(job), get_job(job)
    contract: dict[str, Any] = {"truth": None, "measure": None, "method": None, "available": False, "missing": []}
    if known is not None:
        contract["compare"] = known.compare
    if student is not None:
        contract.update(truth=student.truth, measure=student.metric, method=student.method, available=student.available,
                        missing=[{"piece": p, "why": w} for p, w in student.missing])
    elif distil is not None and distil.student:
        contract.update(truth=distil.teacher, measure=distil.measure, method=distil.trainer, available=True)
    return contract


def _why_not(job: str) -> str:
    from fichero_server.recipes.jobs import DISTIL, student_contract

    student, distil = student_contract(job), DISTIL.get(job)
    if student is not None and student.missing:
        return "; ".join(f"{piece}: {why}" for piece, why in student.missing)
    return distil.why if distil is not None and distil.why else "no trainer for this step is built in Fichero"


def row_state(job: str, truth: dict[str, Any]) -> dict[str, Any]:
    """The one state of a step: from the kind's minimum and the editors' counted answers."""
    from fichero_server.recipes.bakeoff import MIN_PAGES, readiness
    from fichero_server.recipes.train_offers import WAYS

    if job not in WAYS or not _contract(job)["available"]:
        return {"code": "cannot-be-trained", "text": _why_not(job), "reason": _why_not(job)}
    if job == "find-regions":
        have = _region_pages(truth)
        more = max(0, MIN_PAGES - have)
        ready = {"ready": not more, "pages": have, "more_pages": more,
                 "sentence": None if not more else f"Needs a person's regions on at least {MIN_PAGES} pages; "
                                                  f"this project has them on {have}."}
    else:
        ready = readiness(truth["pages"], 0)
    if ready["ready"]:
        return {"code": "enough", "text": "Enough to train", **ready}
    return {"code": "below-minimum", "text": ready["sentence"], **ready}


def _region_pages(truth: dict[str, Any]) -> int:
    return truth.get("region_pages", 0)


def _region_pages_by_editors(db: Any, editors: Any) -> int:
    from fichero_server.models.segments import Segment
    from fichero_server.training.yolo_set import REGION_KINDS

    return len({s.document_id for s in db.query_fields(Segment, ("document_id", "kind", "created_by"), provenance_kind="human",
                                                     deleted_at=None)
                if s.kind in REGION_KINDS and (editors is None or s.created_by is None or s.created_by in editors)})


def _row(order: int, step: dict[str, Any], recipe_id: str, truth: dict[str, Any]) -> dict[str, Any]:
    from fichero_server.recipes.jobs import get_job

    job = step.get("job") or ""
    known = get_job(job)
    state = row_state(job, truth)
    return {"kind": "step", "recipe": recipe_id, "id": step.get("id", job), "job": job, "order": order,
            "name": known.name if known else job, "unit": UNIT.get(job), "state": state, "contract": _contract(job),
            "reason": state["reason"] if state["code"] == "cannot-be-trained" else None}


def _lone_workflows(db: Any) -> list[dict[str, Any]]:
    from fichero_server.models import Workflow

    rows = [w for w in db.query(Workflow) if not getattr(w, "is_system", False) and not getattr(w, "is_template", False)]
    why = "a workflow that is not a step of a recipe has no step contract, so nothing trains for it"
    return [{"kind": "workflow", "recipe": None, "id": w.id, "job": None, "order": i, "name": w.name, "unit": None,
             "state": {"code": "cannot-be-trained", "text": why, "reason": why}, "contract": _contract(""), "reason": why}
            for i, w in enumerate(sorted(rows, key=lambda w: (w.sort_order, w.name)))]


def training_tree(db: Any, library: Path, *, offset: int = 0, limit: int = PAGE) -> dict[str, Any]:
    """One page of the tree: the project's recipe steps in run order, then the workflows that stand alone."""
    from fichero_server.recipes.project import read_project_setup
    from fichero_server.training.editor_truth import editors_ground_truth, editors_of

    editors = editors_of(library)
    truth = editors_ground_truth(db, library)
    truth["region_pages"] = _region_pages_by_editors(db, editors)
    recipe = read_project_setup(library).get("recipe") or {}
    steps = recipe.get("steps") or []
    recipe_id = recipe.get("id") or recipe.get("name") or "project"
    rows = [_row(i, step, recipe_id, truth) for i, step in enumerate(steps)] + _lone_workflows(db)
    limit = max(1, min(limit, PAGE))
    return {"rows": rows[offset:offset + limit], "total": len(rows), "offset": offset, "limit": limit,
            "next_offset": offset + limit if offset + limit < len(rows) else None,
            "truth": {"editors_only": True, "pages": len(truth["pages"]), "lines": sum(p["lines"] for p in truth["pages"]),
                      "others": truth["others"]}}
