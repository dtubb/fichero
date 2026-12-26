"""`fichero recipes allow-cloud` asks first; `--yes` skips the question for a script (#8472).

WHY: turning cloud on from the CLI changed the project with no question, so a script could not tell a person was
choosing it.
"""

from __future__ import annotations

import pytest
from typer.testing import CliRunner

from fichero_cli import __main__ as cli
from fichero_cli import recipe_start


class _Client:
    def __init__(self, plan=None):
        self.plan = plan or {"runs": [], "workflows": [], "skipped": [], "refusals": []}
        self.posted = []

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def request(self, method, path, **kw):
        if method == "GET":
            return self.plan
        body = kw.get("json")
        self.posted.append((path, body))
        return {"allowed": (body or {}).get("allowed", True)}


@pytest.fixture
def client(monkeypatch):
    fake = _Client()
    monkeypatch.setattr(cli, "_client", lambda ctx: fake)
    return fake


def _interactive(monkeypatch, answer):
    monkeypatch.setattr(recipe_start, "_interactive", lambda: True)
    monkeypatch.setattr(recipe_start.typer, "confirm", lambda *a, **k: answer)


# --- allow-cloud asks first ---------------------------------------------------------------------------------------

def test_turning_cloud_on_without_yes_in_a_script_changes_nothing(client, monkeypatch):
    monkeypatch.setattr(recipe_start, "_interactive", lambda: False)
    result = CliRunner().invoke(cli.app, ["recipes", "allow-cloud"])
    assert result.exit_code == 1, result.output
    assert "--yes" in result.output
    assert client.posted == []


def test_turning_cloud_on_with_yes_skips_the_question(client, monkeypatch):
    monkeypatch.setattr(recipe_start, "_interactive", lambda: False)
    result = CliRunner().invoke(cli.app, ["recipes", "allow-cloud", "--yes"])
    assert result.exit_code == 0, result.output
    assert client.posted == [("/api/recipes/project/allow-cloud", None)]  # no body: the engine's default is allowed


def test_a_person_who_says_no_leaves_cloud_off(client, monkeypatch):
    _interactive(monkeypatch, answer=False)
    result = CliRunner().invoke(cli.app, ["recipes", "allow-cloud"])
    assert result.exit_code == 1, result.output
    assert "stays off" in result.output
    assert client.posted == []


def test_a_person_who_says_yes_turns_cloud_on(client, monkeypatch):
    _interactive(monkeypatch, answer=True)
    result = CliRunner().invoke(cli.app, ["recipes", "allow-cloud"])
    assert result.exit_code == 0, result.output
    assert client.posted == [("/api/recipes/project/allow-cloud", None)]


def test_turning_cloud_off_asks_nothing(client, monkeypatch):
    monkeypatch.setattr(recipe_start, "_interactive", lambda: False)
    result = CliRunner().invoke(cli.app, ["recipes", "allow-cloud", "--no-allowed"])
    assert result.exit_code == 0, result.output
    assert client.posted == [("/api/recipes/project/allow-cloud", {"allowed": False})]
