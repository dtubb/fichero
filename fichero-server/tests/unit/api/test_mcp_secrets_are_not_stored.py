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
    assert app_db.get_mcp_server(server.id).headers == {}
    mcp_secrets.supply(server.id, {}, {"Authorization": TOKEN})
    assert app_db.get_mcp_server(server.id).headers == {"Authorization": TOKEN}


def test_migration_moves_an_existing_row_out_and_hands_it_over_once(app_db):
    app_db.conn.execute(
        "INSERT INTO mcp_servers (id, name, transport, env, headers) VALUES ('old', 'old', 'stdio', ?, ?)",
        [json.dumps({"API_KEY": TOKEN}), json.dumps({"Authorization": TOKEN})])
    mcp_secrets.move_out_of_rows(app_db.conn)
    assert TOKEN not in _all_text(app_db)
    assert "old" in app_db.get_setting("mcp_secrets_migrated") or "old" in app_db.conn.execute(
        "SELECT value FROM settings WHERE key = 'mcp_secrets_migrated'").fetchone()[0]
    assert mcp_secrets.take_migrated()["old"] == {"env": {"API_KEY": TOKEN}, "headers": {"Authorization": TOKEN}}
    assert mcp_secrets.take_migrated() == {}
