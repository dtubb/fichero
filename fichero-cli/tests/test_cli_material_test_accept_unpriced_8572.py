"""`fichero recipes start-material-test --accept-unpriced <card>` sends the card ids the engine accepts through `cloud.accept_unpriced`
before the run (#8572): the flag is the app's yes, the same action."""
from __future__ import annotations

from typer.testing import CliRunner

from fichero_cli import __main__ as cli


class _Client:
    def __init__(self):
        self.sent = None

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def request(self, method, path, **kw):
        self.sent = (method, path, kw.get("json"))
        return {"job_id": "j"}


def test_the_flag_sends_the_accepted_card_ids_to_the_material_test_route(monkeypatch):
    client = _Client()
    monkeypatch.setattr(cli, "_client", lambda ctx: client)
    result = CliRunner().invoke(cli.app, ["recipes", "start-material-test", "--pages", "p1,p2", "--cap-usd", "1",
                                          "--accept-unpriced", "huggingface:org/model@added"])
    assert result.exit_code == 0, result.output
    method, path, body = client.sent
    assert (method, path) == ("POST", "/api/recipes/project/material-tests")
    assert body["accept_unpriced"] == ["huggingface:org/model@added"] and body["pages"] == ["p1", "p2"] and body["cap_usd"] == 1
