# Key Paths

Moved word for word from AGENTS.md (#8491).

| Path | What |
|---|---|
| `CONSTITUTION.md` | Product north star: what we're building, why, what it's not, hard constraints |
| `AGENTS.md` | This file — operational manual + hard rules |
| `docs/contributor_manual/architecture/` | Architecture docs |
| `docs/contributor_manual/architecture/vocabulary.md` | Shared backend/frontend terminology |
| `USER.md` | About the design lead — who they are, constraints |
| `STATE.md` | Local working notes (gitignored, not in the repo) — current branch, focus, next session |
| `MEMORY.md` | Local working notes (gitignored, not in the repo) — persistent lessons and decisions |
| `agents/skills/` | Session-start / manager / worker skills + shared principles |
| `fichero/fichero/` | Swift/SwiftUI frontend (Xcode project: `fichero/fichero.xcodeproj`) |
| `fichero/fichero-api-client/` | Generated Swift OpenAPI client package |
| `fichero-server/src/fichero_server/` | Python FastAPI backend (the server; was `fichero-engine/src/fichero/`, #4227) |
| `fichero-cli/src/fichero_cli/` | `fichero` command-line client (thin HTTP client of a running server) |
| `fichero-mcp/src/fichero_mcp/` | MCP server product (also shipped inside the app bundle) |
| `fichero-server/tests/` | The gated Python suite for all three products (`unit/`, `integration/`, `contracts/`, and `perf/` — gated separately via `scripts/verify_perf.sh`) |
| `fichero-cli/tests/`, `fichero-mcp/tests/` | Each product's own unit tests. Run directly (`pytest fichero-cli/tests`) — their conftest supplies the sibling `src/` paths. **Not yet in `verify_all`/`verify_python`, which name `fichero-server/tests/` explicitly** |
| `test-fixtures/` | Shared specimen files, resolved only via `tests/fixture_paths.py` / `TestFixtures.swift` |
| `docs/` | Published documentation — `docs/user_manual/` and `docs/contributor_manual/` (see Docs Placement above) |
| `agents/` | Harness: skills, prompts (the plan is the GitHub Project) |
| `scripts/` | Repo-wide gates and tooling (`check_*.py`, `verify_*.sh`) |
