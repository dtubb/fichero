"""MCP server environment and header values, held in memory only (#8070).

The database keeps a reference per name (`secret:<kind>:<name>`); the values arrive from the owning app at
connect, like provider keys (`security/provider_keys.py`), and live in this process only. An engine restart
loses them until the app supplies them again. Every value is treated as a secret: a name cannot be told
apart from its token by shape.

ponytail: module-level dicts, one engine process. A multi-worker engine would need each worker supplied.
"""

from __future__ import annotations

import json

REF_PREFIX = "secret:"

_VALUES: dict[tuple[str, str, str], str] = {}  # (server id, "env" | "headers", name) -> value; never persisted, never logged


def is_ref(value: str) -> bool:
    return value.startswith(REF_PREFIX)


def to_refs(server_id: str, kind: str, values: dict[str, str]) -> dict[str, str]:
    """Hold each real value in memory and return the references the database stores; a reference passes through."""
    refs = {}
    for name, value in values.items():
        if not is_ref(value) and (value or (server_id, kind, name) in _VALUES):  # "" for a name never supplied is only the name
            _VALUES[(server_id, kind, name)] = value
        refs[name] = f"{REF_PREFIX}{kind}:{name}"
    return refs


def resolve(server_id: str, kind: str, refs: dict[str, str]) -> dict[str, str]:
    """The values for the stored references. A name the app has not supplied comes back empty, so an update keeps it;
    a value stored before #8070 is returned as stored."""
    return {n: (_VALUES.get((server_id, kind, n), "") if is_ref(v) else v) for n, v in refs.items()}


def supply(server_id: str, env: dict[str, str], headers: dict[str, str]) -> None:
    to_refs(server_id, "env", env)
    to_refs(server_id, "headers", headers)


def forget(server_id: str) -> None:
    for key in [k for k in _VALUES if k[0] == server_id]:
        del _VALUES[key]


def legacy_values(conn) -> dict[str, dict[str, dict[str, str]]]:
    """Rows saved before #8070 still hold real values: server id -> {"env", "headers"}. Read-only; a row stays as it is
    until the app has taken its values and supplies them (`supply`), so no value is lost while the app half is not there."""
    found = {}
    for sid, env_json, headers_json in conn.execute("SELECT id, env, headers FROM mcp_servers").fetchall():
        env, headers = json.loads(env_json or "{}"), json.loads(headers_json or "{}")
        if not all(is_ref(v) for v in (*env.values(), *headers.values())):
            found[sid] = {"env": env, "headers": headers}
    return found


def legacy_values_locked(app_db) -> dict[str, dict[str, dict[str, str]]]:
    """`legacy_values` on the app database's one shared connection, read under its lock (#8569): a read outside it can
    pick up another request's result set."""
    with app_db._lock:
        return legacy_values(app_db.conn)
