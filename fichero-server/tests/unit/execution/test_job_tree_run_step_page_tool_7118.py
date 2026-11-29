"""#7118: the job tree is Run → Step → File/page → Tool, each with a live state (`activity.run.tree-steps-pages-tools`)."""
from __future__ import annotations

import json

from fichero_server.execution import jobs


def _tree_with_a_working_page(db):
    jobs._ensure(db)
    run = jobs._insert(db, "workflow", "run-7118", None, "owner")
    step = jobs._insert(db, "workflow-step", "run-7118:read", None, "owner")
    jobs.set_parent(db, step, run)
    db.execute("UPDATE jobs SET state = 'running' WHERE id IN (?, ?)", [run, step])
    states = {"doc-a": "done", "doc-b": "running", "doc-c": "waiting", "doc-d": "failed"}
    for doc, state in states.items():
        detail = {}
        if doc == "doc-a":
            detail["usage"] = [
                {"provider": "openrouter", "model": "teacher-x", "input_tokens": 10, "output_tokens": 5, "tool": "Read Lines",
                 "model_origin": "teacher", "seconds": 1.5},
                {"provider": "mlx", "model": "tiny-read", "input_tokens": 3, "output_tokens": 2, "tool": "Read Lines",
                 "model_origin": "distilled", "error_rate": 0.031, "error_measure": "CER", "place": "this_mac"},
            ]
        db.execute(
            "INSERT INTO jobs (id, kind, subject, state, parent_id, created_at, started_by, reason, detail) "
            "VALUES (?, 'read-a-page', ?, ?, ?, now(), 'owner', ?, ?)",
            [f"leaf-{doc}", doc, state, step, "no key" if state == "failed" else None, json.dumps(detail)],
        )
    return run


def test_the_tree_has_run_step_page_and_each_pages_state(db):
    tree = jobs.tree(db, _tree_with_a_working_page(db))
    (step,) = tree["children"]
    assert step["kind"] == "workflow-step"
    pages = {p["subject"]: p for p in step["children"]}
    assert {k: v["state"] for k, v in pages.items()} == {
        "doc-a": "done", "doc-b": "running", "doc-c": "waiting", "doc-d": "failed"}
    assert pages["doc-d"]["reason"] == "no key"
    assert step["working_on"] and step["total"] == 4 and step["done"] == 1


def test_a_page_lists_its_tools_with_model_origin_and_measured_error(db):
    tree = jobs.tree(db, _tree_with_a_working_page(db))
    page = next(p for p in tree["children"][0]["children"] if p["subject"] == "doc-a")
    teacher, small = page["tools"]
    assert (teacher["tool"], teacher["model"], teacher["model_origin"], teacher["seconds"]) == (
        "Read Lines", "teacher-x", "teacher", 1.5)
    assert teacher["error_rate"] is None
    assert (small["model"], small["model_origin"], small["error_rate"], small["error_measure"]) == (
        "tiny-read", "distilled", 0.031, "CER")
    assert small["tokens"] == 5
    other = next(p for p in tree["children"][0]["children"] if p["subject"] == "doc-b")
    assert other["tools"] == []
