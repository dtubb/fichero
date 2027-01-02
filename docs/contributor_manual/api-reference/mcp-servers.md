(AI generated. Not reviewed.)

# MCP server secrets

The values of a server's env and headers are kept in the app's Keychain, not in the engine's database (#8070). Both
routes are in `api/routes/mcp/servers.py` and are for the owner (or the bootstrap token) only.

- `POST /api/mcp-servers/secrets/take-migrated` — the values of rows saved before #8070, for the app to keep in the
  Keychain. Read-only: a row keeps its values until the app supplies them.
- `PUT /api/mcp-servers/{server_id}/secrets` — the app supplies a server's `env` and `headers` values at connect. They
  are held in memory, like provider keys. An unknown server is a 404. For a row that still held its values, the row now
  keeps references only, a note names the server, and the file is checkpointed. Answers the server.
