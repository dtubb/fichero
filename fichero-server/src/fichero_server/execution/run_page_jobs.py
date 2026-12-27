"""The page jobs of many runs in one read (`activity.list-under-a-second`, #8457)."""
from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from fichero_server.db import Database


def page_jobs_of_runs(db: "Database", thread_ids: list[str], limit: int = 200) -> dict[str, list[tuple[str, str | None]]]:
    """Each run's page jobs (kind, detail), its own rows and its steps' rows (`<run>:<step>`), at most `limit` a run, in ONE
    committed read. One LIMITed branch per run, joined with UNION ALL and tagged with the run's position, so a row belongs to
    the branch that read it and the run ids are only ever compared as text (`starts_with`, never LIKE: `_` and `%` in a
    client-chosen thread id are not wildcards)."""
    out: dict[str, list[tuple[str, str | None]]] = {t: [] for t in thread_ids}
    if not thread_ids:
        return out
    branches = [
        f"SELECT * FROM (SELECT {position} AS run, kind, detail FROM jobs "
        f"WHERE parent_id = ? OR starts_with(parent_id, ?) LIMIT {int(limit)})"
        for position in range(len(thread_ids))
    ]
    params = [value for t in thread_ids for value in (t, t + ":")]
    for position, kind, detail in db.execute_fetchall(" UNION ALL ".join(branches), params, committed=True):
        out[thread_ids[position]].append((kind, detail))
    return out
