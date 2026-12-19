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
_MIGRATED: dict[str, dict[str, dict[str, str]]] = {}  # server id -> values moved out of the database, until the app takes them


def is_ref(value: str) -> bool:
    return value.startswith(REF_PREFIX)


def to_refs(server_id: str, kind: str, values: dict[str, str]) -> dict[str, str]:
    """Hold each real value in memory and return the references the database stores; a reference passes through."""
    refs = {}
    for name, value in values.items():
        if not is_ref(value):
            _VALUES[(server_id, kind, name)] = value
        refs[name] = f"{REF_PREFIX}{kind}:{name}"
    return refs


def resolve(server_id: str, kind: str, refs: dict[str, str]) -> dict[str, str]:
    """The values for the stored references; a name the app has not supplied is left out."""
    return {n: _VALUES[(server_id, kind, n)] for n in refs if (server_id, kind, n) in _VALUES}


def supply(server_id: str, env: dict[str, str], headers: dict[str, str]) -> None:
    to_refs(server_id, "env", env)
    to_refs(server_id, "headers", headers)


def forget(server_id: str) -> None:
    for key in [k for k in _VALUES if k[0] == server_id]:
        del _VALUES[key]
    _MIGRATED.pop(server_id, None)


def hold_migrated(server_id: str, env: dict[str, str], headers: dict[str, str]) -> None:
    """Values moved out of an existing row: kept in memory for this process and offered to the app once."""
    supply(server_id, env, headers)
    _MIGRATED[server_id] = {"env": dict(env), "headers": dict(headers)}


def take_migrated() -> dict[str, dict[str, dict[str, str]]]:
    taken = dict(_MIGRATED)
    _MIGRATED.clear()
    return taken


def move_out_of_rows(conn) -> None:
    """Rows saved before #8070 hold real values: move them to memory, leave references, note the names, checkpoint."""
    moved = []
    for sid, name, env_json, headers_json in conn.execute("SELECT id, name, env, headers FROM mcp_servers").fetchall():
        env, headers = json.loads(env_json or "{}"), json.loads(headers_json or "{}")
        if all(is_ref(v) for v in (*env.values(), *headers.values())):
            continue
        hold_migrated(sid, env, headers)
        conn.execute("UPDATE mcp_servers SET env = ?, headers = ? WHERE id = ?",
                     [json.dumps(to_refs(sid, "env", env)), json.dumps(to_refs(sid, "headers", headers)), sid])
        moved.append(name)
    if moved:  # names only; the values went to memory for the app to take
        conn.execute("INSERT INTO settings (key, value) VALUES ('mcp_secrets_migrated', ?) "
                     "ON CONFLICT (key) DO UPDATE SET value = excluded.value", ["moved out: " + ", ".join(moved)])
        conn.execute("CHECKPOINT")
