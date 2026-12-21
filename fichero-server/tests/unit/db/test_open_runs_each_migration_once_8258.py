"""#8258: opening a library through the manager runs the workflow, saved-search and provider-refs migrations once,
inside `Database.__init__`; the manager used to run all three a second time."""

from __future__ import annotations

import pytest

from fichero_server.db.migrations import schema


@pytest.mark.parametrize(
    "name", ["migrate_workflow_table", "migrate_saved_search_table", "migrate_provider_refs_table"]
)
def test_the_manager_open_runs_a_migration_once(tmp_path, monkeypatch, name):
    from fichero_server.db.manager import db_manager

    real = getattr(schema, name)
    calls: list[int] = []

    def counting(conn, failures=None):
        calls.append(1)
        return real(conn, failures)

    monkeypatch.setattr(schema, name, counting)
    db_manager.get_database(tmp_path / "lib.fichero", create=True)
    assert len(calls) == 1
