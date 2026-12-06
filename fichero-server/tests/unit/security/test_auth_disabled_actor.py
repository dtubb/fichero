"""With auth disabled (FICHERO_DISABLE_AUTH) a request-bound action still has an actor: the single-user owner (#3129)."""

from __future__ import annotations

from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from fichero_server.api import auth
from fichero_server.api.auth import request_actor


def _app(with_owner_middleware: bool) -> TestClient:
    app = FastAPI()
    if with_owner_middleware:
        auth.attach_auth_disabled_owner(app)

    @app.post("/who")
    def who(actor: str = Depends(request_actor)):
        return {"actor": actor}

    return TestClient(app)


def test_an_auth_disabled_app_records_the_owner(monkeypatch):
    owner = type("User", (), {"username": "owner", "id": "u1"})()
    monkeypatch.setattr(auth, "_resolve_single_user_owner", lambda: owner)

    response = _app(True).post("/who")

    assert response.status_code == 200, response.text
    assert response.json() == {"actor": "owner"}


def test_an_app_with_neither_auth_nor_the_owner_middleware_refuses(monkeypatch):
    response = _app(False).post("/who")

    assert response.status_code == 401, response.text


def test_the_engine_app_attaches_the_owner_middleware_when_auth_is_disabled():
    from fichero_server.api.main import app

    names = [getattr(m.kwargs.get("dispatch"), "__name__", "") for m in app.user_middleware]
    assert "_owner_when_auth_disabled" in names
