"""Per-step recorder for a recipe run: every step the runner starts on a batch is measured by `perf_ratchet.step_metrics`.

It wraps the real `fichero_server.recipes.runner._run_card`, so a run through the public routes records one row per
step and batch with the same code a user's run takes. Install it with `record_steps(monkeypatch)`; the rows are the
returned list, in the order the steps ran."""
from __future__ import annotations

import perf_ratchet

ROW_KEYS = ("step", "job", "state", "wall_s", "cpu_s", "peak_rss_mb", "sql", "cloud_calls", "input_tokens", "output_tokens")


def record_steps(monkeypatch, db) -> list[dict]:
    from fichero_server.recipes import runner

    rows: list[dict] = []
    real = runner._run_card

    def measured(db_, card, documents, kinds, job_id, scratch, started_by, adopt=None):
        with perf_ratchet.step_metrics(db) as m:
            result = real(db_, card, documents, kinds, job_id, scratch, started_by, adopt)
        rows.append({"step": ",".join(card["steps"]), "job": card.get("job"), "state": result[1], **m.as_row()})
        return result

    monkeypatch.setattr(runner, "_run_card", measured)
    return rows
