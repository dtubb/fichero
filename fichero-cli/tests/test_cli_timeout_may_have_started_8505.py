"""A POST that times out says the engine may have accepted it and is not sent again (`source.project.start-is-idempotent`, #8505)."""
import httpx
import pytest

from fichero_cli.client import FicheroClient, FicheroError


def _client(calls):
    def handler(request):
        calls.append(request.method)
        raise httpx.ReadTimeout("timed out", request=request)

    return FicheroClient(base_url="http://engine.test", token="t", transport=httpx.MockTransport(handler))


def test_a_timed_out_start_is_sent_once_and_says_it_may_have_been_accepted():
    calls = []
    with _client(calls) as client, pytest.raises(FicheroError) as err:
        client.request("POST", "/api/recipes/project/start", json={})
    assert calls == ["POST"]
    assert "may have accepted it" in str(err.value) and "timed out" in str(err.value)


def test_a_timed_out_get_keeps_its_plain_message():
    calls = []
    with _client(calls) as client, pytest.raises(FicheroError) as err:
        client.request("GET", "/api/recipes/project/start")
    assert "may have accepted" not in str(err.value)
