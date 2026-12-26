"""MCP env and header values are never stored in app.duckdb or logged (#8070)."""

import json
import logging

from fichero_server.models import MCPServer
from fichero_server.security import mcp_secrets

TOKEN = "tok-8070-should-never-be-stored"


def _all_text(app_db) -> str:
    """Every text cell of every table, as one string."""
    out = []
    for (table,) in app_db.conn.execute("SELECT table_name FROM information_schema.tables WHERE table_schema = 'main'").fetchall():
        out.extend(str(c) for row in app_db.conn.execute(f'SELECT * FROM "{table}"').fetchall() for c in row)
    return "\n".join(out)


def test_a_saved_token_is_in_no_row_and_no_log(app_db, caplog):
    caplog.set_level(logging.DEBUG)
    server = MCPServer(name="s", transport="http", url="http://x", headers={"Authorization": f"Bearer {TOKEN}"}, env={"API_KEY": TOKEN})
    app_db.save_mcp_server(server)
    assert TOKEN not in _all_text(app_db)
    assert TOKEN not in caplog.text
    got = app_db.get_mcp_server(server.id)  # the process still has the values the app supplied
    assert got.headers == {"Authorization": f"Bearer {TOKEN}"} and got.env == {"API_KEY": TOKEN}


def test_supplied_values_come_back_after_the_row_loses_them(app_db):
    server = MCPServer(name="s", transport="http", url="http://x", headers={"Authorization": TOKEN})
    app_db.save_mcp_server(server)
    mcp_secrets.forget(server.id)  # an engine restart
    assert app_db.get_mcp_server(server.id).headers == {"Authorization": ""}
    mcp_secrets.supply(server.id, {}, {"Authorization": TOKEN})
    assert app_db.get_mcp_server(server.id).headers == {"Authorization": TOKEN}


def _legacy_row(app_db):
    app_db.conn.execute(
        "INSERT INTO mcp_servers (id, name, transport, env, headers) VALUES ('old', 'old', 'stdio', ?, ?)",
        [json.dumps({"API_KEY": TOKEN}), json.dumps({"Authorization": TOKEN})])


def test_an_old_row_keeps_its_values_until_the_app_supplies_them(app_db, monkeypatch):
    _legacy_row(app_db)
    assert mcp_secrets.legacy_values(app_db.conn)["old"] == {"env": {"API_KEY": TOKEN}, "headers": {"Authorization": TOKEN}}
    assert TOKEN in _all_text(app_db)  # nothing is lost while the app half is absent
    assert app_db.get_mcp_server("old").env == {"API_KEY": TOKEN}


def test_supplying_an_old_rows_values_moves_them_out(app_db, monkeypatch):
    import asyncio
    from types import SimpleNamespace

    from fichero_server.api.routes.mcp import servers

    async def no_resync():
        return None

    monkeypatch.setattr(servers, "get_app_db", lambda: app_db)
    monkeypatch.setattr(servers, "get_mcp_manager", lambda: SimpleNamespace(add_server=lambda config: None))
    monkeypatch.setattr(servers, "_server_to_config", lambda server: None)
    monkeypatch.setattr(servers, "_resync_registry", no_resync)
    _legacy_row(app_db)
    request = servers.MCPSecretsRequest(env={"API_KEY": TOKEN}, headers={"Authorization": TOKEN})
    asyncio.run(servers.supply_mcp_server_secrets("old", request, None))
    assert TOKEN not in _all_text(app_db)
    assert "old" in app_db.get_setting("mcp_secrets_moved_out")
    assert mcp_secrets.legacy_values(app_db.conn) == {}
    assert app_db.get_mcp_server("old").env == {"API_KEY": TOKEN}


def test_an_update_after_a_restart_keeps_the_names_the_app_has_not_supplied_yet(app_db):
    server = MCPServer(name="s", transport="http", url="http://x", headers={"Authorization": TOKEN, "X-Other": "v"})
    app_db.save_mcp_server(server)
    mcp_secrets.forget(server.id)  # an engine restart
    again = app_db.get_mcp_server(server.id)
    again.description = "edited"
    app_db.save_mcp_server(again)
    assert set(json.loads(app_db.conn.execute("SELECT headers FROM mcp_servers").fetchone()[0])) == {"Authorization", "X-Other"}


def test_take_migrated_returns_only_the_legacy_row_through_the_route(client, app_db):
    """#8569: the route reads through `get_app_db().conn`; it answers 200 with exactly the row still holding values."""
    _legacy_row(app_db)
    app_db.conn.execute(
        "INSERT INTO mcp_servers (id, name, transport, env, headers) VALUES ('moved', 'moved', 'stdio', ?, ?)",
        [json.dumps({"API_KEY": "secret:env:API_KEY"}), json.dumps({"Authorization": "secret:headers:Authorization"})])
    response = client.post("/api/mcp-servers/secrets/take-migrated")
    assert response.status_code == 200, response.text
    assert response.json() == {"servers": {"old": {"env": {"API_KEY": TOKEN}, "headers": {"Authorization": TOKEN}}}}


def test_take_migrated_reads_the_shared_connection_under_the_app_db_lock(client, app_db):
    """#8569: the app database has one connection for every request thread; a read outside its lock can pick up another
    request's result set ("too many values to unpack"). The route's read must run while the lock is held."""
    import threading

    _legacy_row(app_db)
    unlocked = []

    class Watching:
        def __init__(self, conn):
            self._conn = conn

        def execute(self, *args, **kwargs):
            if app_db._lock._owner != threading.get_ident():
                unlocked.append(args[0])
            return self._conn.execute(*args, **kwargs)

        def __getattr__(self, name):
            return getattr(self._conn, name)

    real = app_db.conn
    app_db.conn = Watching(real)
    try:
        response = client.post("/api/mcp-servers/secrets/take-migrated")
    finally:
        app_db.conn = real
    assert response.status_code == 200, response.text
    assert unlocked == []
