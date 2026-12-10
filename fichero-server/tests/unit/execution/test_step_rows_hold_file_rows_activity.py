"""Activity Run > Step > File: every step of a run lists one row per page it ran on, a failed page its own reason."""

from __future__ import annotations

from fichero_server.execution import jobs

DOCS = ("doc-a", "doc-b", "doc-c")


def _run(db, per_step):
    jobs._ensure(db)
    run = jobs._insert(db, "workflow", "run-files", None, "owner")
    for name, states in per_step.items():
        step = jobs._insert(db, "workflow-step", f"run-files:{name}", None, "owner")
        jobs.set_parent(db, step, run)
        db.execute("UPDATE jobs SET state = 'running' WHERE id = ?", [step])
        for doc, (state, reason) in zip(DOCS, states):
            db.execute(
                "INSERT INTO jobs (id, kind, subject, state, reason, parent_id, created_at, started_by) "
                "VALUES (?, 'read-a-page', ?, ?, ?, ?, now(), 'owner')",
                [f"{name}-{doc}", doc, state, reason, step],
            )
    return run


def test_two_steps_over_three_pages_give_two_step_rows_of_three_file_rows(db):
    tree = jobs.tree(
        db,
        _run(
            db,
            {
                "read": [("done", None), ("done", None), ("failed", "Page unreadable")],
                "review": [("done", None), ("running", None), ("waiting", None)],
            },
        ),
    )
    read, review = tree["children"]
    assert [(f["subject"], f["state"]) for f in read["children"]] == [
        ("doc-a", "done"),
        ("doc-b", "done"),
        ("doc-c", "failed"),
    ]
    assert [(f["subject"], f["state"]) for f in review["children"]] == [
        ("doc-a", "done"),
        ("doc-b", "running"),
        ("doc-c", "waiting"),
    ]
    assert (read["done"], read["total"]) == (2, 3)
    failed = read["children"][2]
    assert failed["reason"] == "Page unreadable"
    for file_row in read["children"] + review["children"]:
        assert {"state", "seconds", "cost_usd", "model", "reason", "id"} <= set(
            file_row
        )


def test_the_source_step_with_no_page_under_it_is_named_for_what_it_does(db):
    run = _run(db, {"read": [("done", None)] * 3})
    source = jobs._insert(db, "workflow-step", "run-files:files", None, "owner")
    jobs.set_parent(db, source, run)
    db.execute('UPDATE jobs SET detail = \'{"name": "Files"}\' WHERE id = ?', [source])
    names = [c["display_name"] for c in jobs.tree(db, run)["children"]]
    assert "Files" not in names and "Choose files" in names
