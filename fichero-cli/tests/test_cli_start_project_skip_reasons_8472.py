"""`fichero recipes start-project` prints each skipped step with its reason, not only 'every step is skipped (see why)' (#8472).

WHY: the plan's `skipped` list holds each step's `why` and `fix`; the human output showed the refusal and never the list,
so a scripted run could not tell why nothing ran.
"""

from __future__ import annotations

from typer.testing import CliRunner

from fichero_cli import __main__ as cli

PLAN = {
    "runs": [],
    "workflows": [],
    "skipped": [
        {"step": "find-names-tag-words", "why": "its model is not on this Mac", "fix": "fichero recipes set-up"},
        {"step": "leave-out", "why": "no model is chosen for it", "fix": None},
    ],
    "refusals": ["nothing in this recipe can run yet: every step is skipped (see why)"],
}


class _Client:
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def request(self, method, path, **kw):
        return PLAN


def test_each_skipped_step_prints_its_reason(monkeypatch):
    monkeypatch.setattr(cli, "_client", lambda ctx: _Client())
    result = CliRunner().invoke(cli.app, ["recipes", "start-project"])
    assert result.exit_code == 0, result.output
    assert "find-names-tag-words: its model is not on this Mac" in result.output
    assert "leave-out: no model is chosen for it" in result.output
    assert "fichero recipes set-up" in result.output
