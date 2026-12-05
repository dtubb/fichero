"""#7224, #7118: a run over 3 files reads Run > Step > File with its own state and progress, at mid-step and at the end."""
from __future__ import annotations

from fichero_server.execution import jobs


def _run_of_three(db, states):
    jobs._ensure(db)
    run = jobs._insert(db, "workflow", "run-7224", None, "owner")
    step = jobs._insert(db, "workflow-step", "run-7224:read", None, "owner")
    jobs.set_parent(db, step, run)
    db.execute("UPDATE jobs SET state = ? WHERE id IN (?, ?)", ["running" if "running" in states else "done", run, step])
    for doc, state in zip(("doc-a", "doc-b", "doc-c"), states):
        db.execute(
            "INSERT INTO jobs (id, kind, subject, state, parent_id, created_at, started_by) "
            "VALUES (?, 'read-a-page', ?, ?, ?, now(), 'owner')",
            [f"leaf-{doc}", doc, state, step],
        )
    return run


def test_mid_step_run_and_step_count_one_of_three_and_the_file_states_show(db):
    tree = jobs.tree(db, _run_of_three(db, ["done", "running", "waiting"]))
    (step,) = tree["children"]
    assert (tree["done"], tree["total"]) == (1, 3)
    assert (step["done"], step["total"]) == (1, 3)
    assert [(f["subject"], f["state"], f["done"], f["total"]) for f in step["children"]] == [
        ("doc-a", "done", 1, 1), ("doc-b", "running", 0, 1), ("doc-c", "waiting", 0, 1)]
    assert tree["working_on"]


def test_finished_run_counts_three_of_three(db):
    tree = jobs.tree(db, _run_of_three(db, ["done", "done", "done"]))
    (step,) = tree["children"]
    assert (tree["done"], tree["total"], tree["failed"]) == (3, 3, 0)
    assert (step["done"], step["total"]) == (3, 3)
    assert all(f["state"] == "done" for f in step["children"])
