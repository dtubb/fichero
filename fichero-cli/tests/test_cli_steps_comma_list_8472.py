"""`fichero recipes start-project --steps a,b` runs two steps, and an unknown step name is refused with the valid names (#8472).

WHY: `--steps a,b` was taken as one step named 'a,b'; the flag had to be repeated, while other commands accept commas.
"""

from __future__ import annotations

from typer.testing import CliRunner

from fichero_cli import __main__ as cli

RECIPE = {"steps": [{"id": "find-names-tag-words"}, {"id": "leave-out"}, {"id": "read-lines"}]}
PLAN = {"runs": [], "workflows": [], "skipped": [], "refusals": []}


class _Client:
    def __init__(self):
        self.sent = None

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def request(self, method, path, **kw):
        if method == "GET":
            return RECIPE
        self.sent = kw.get("json")
        return PLAN


def _run(monkeypatch, *args):
    client = _Client()
    monkeypatch.setattr(cli, "_client", lambda ctx: client)
    result = CliRunner().invoke(cli.app, ["recipes", "start-project", *args])
    return result, client


def test_a_comma_list_of_steps_is_split_into_steps(monkeypatch):
    result, client = _run(monkeypatch, "--steps", "find-names-tag-words,leave-out")
    assert result.exit_code == 0, result.output
    assert client.sent["steps"] == ["find-names-tag-words", "leave-out"]


def test_an_unknown_step_name_is_refused_and_the_valid_names_listed(monkeypatch):
    result, client = _run(monkeypatch, "--steps", "find-names-tag-word")
    assert result.exit_code != 0
    assert client.sent is None, "nothing is started for an unknown step"
    assert "find-names-tag-word" in result.output
    assert "find-names-tag-words, leave-out, read-lines" in result.output
