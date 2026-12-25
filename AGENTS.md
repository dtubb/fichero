# AGENTS.md: Operational Manual

Every coding agent (Codex, Claude Code, Claude-in-Xcode) reads this file; `CLAUDE.md` points here.
It is kept under 8,192 bytes (a test holds it). Everything else lives in
`docs/contributor_manual/agents/`, linked below. Product north star: `CONSTITUTION.md`.

## Hard rules

- Never weaken, skip or delete a test to get green. A test that cannot run must FAIL, not skip.
- Never raise a guard baseline or a ratchet to get green; baselines move only by a deliberate `--update-baseline` commit.
- Spec first, then the test (see it fail), then the code. Spec bullets carry an id and a tag `[OK]` `[PARTIAL]` `[GAP]` `[BROKEN]`.
- Commit subjects cite the issue: `fix(scope): ... (#N)`. `Fixes #N` in the body when the issue is finished.
- Exactly one trailer, last: `Written-By: <model> using <harness> using Fichero Builder`. No `Co-Authored-By`.
- Author is `Claude <noreply@anthropic.com>`. Write the message to a file and `git commit -F` (backticks in `-m` run in the shell).
- Commit, never stash. Never push `main`; workers never push at all.
- Fail loudly: no fallback chains, no silent defaults. A rename or move is atomic: every caller and every path-keyed guard (`scripts/check_*.py`) in the same commit.
- Never hand-edit generated files (`openapi.json`, the Swift API client, the capability reference): regenerate with the named tool.
- The repo is public: no personal names (use roles), no absolute home paths, no tokens.
- Real data (`~/Fichero`, `~/Fichero Projects`, app containers) is never touched; use a scratch copy under `~/Fichero Dev Test`.
- Search for an existing implementation before writing one; extend it, never add a second.
- Say DONE or WAITING as the brief says: `DONE <sha>` when every item is committed; `WAITING: <kind>: <one line>` (kinds: dependency, tool, brief, owner) when a person must answer; `BLOCKED: <lane or #issue>: <what is missing>` when another step has not landed.

## Key paths

| Path | What |
|---|---|
| `fichero-server/src/fichero_server/` | Python FastAPI engine (all logic) |
| `fichero-cli/src/`, `fichero-mcp/src/` | Thin clients of the engine |
| `fichero/fichero/` | SwiftUI app (a rendering layer) |
| `fichero-server/tests/unit/` | The gated Python suite |
| `scripts/check_*.py` | Guards; `scripts/verify_all.sh` is the gate |
| `docs/contributor_manual/specs/` | Specs; `docs/contributor_manual/agents/` the rest of this manual |

Set `PYTHONPATH=fichero-server/src` on every Python command (a worktree's venv points at the main checkout).

## Commands a worker runs

```bash
ruff check <changed files>
PYTHONPATH=fichero-server/src pytest <the one test file>
swiftlint lint <changed swift files>
builder-try --guards <check names>        # guards, on GitHub's runners
builder-try --tests <dir>                 # a test run wider than a few files
builder-try --compile                     # a Swift change builds
builder-try --swift-tests FicheroTests/Suite[/test]
bash scripts/lane_ready_check.sh --no-guards HEAD   # prints READY
```

Never run Xcode's command-line build yourself, a whole-tree `pytest fichero-server/tests` (it pulls in the ~70 min perf suite) or a bare `uvicorn`.

## Where the rest went

Each file is in `docs/contributor_manual/agents/`:

- [overview.md](docs/contributor_manual/agents/overview.md): roles (manager, worker)
- [master-order.md](docs/contributor_manual/agents/master-order.md): roadmap and build order
- [verification-and-tests.md](docs/contributor_manual/agents/verification-and-tests.md): who verifies what, engine start, tests, spec/milestone/manual binding
- [handoff.md](docs/contributor_manual/agents/handoff.md): state, machines, rules that outlive a session
- [worker-orchestration.md](docs/contributor_manual/agents/worker-orchestration.md): workers, spec-lead loop
- [git-practices.md](docs/contributor_manual/agents/git-practices.md): lanes, integration, manager loop
- [xcode.md](docs/contributor_manual/agents/xcode.md): Xcode notes
- [verify-all-and-gate.md](docs/contributor_manual/agents/verify-all-and-gate.md): `verify_all`, `gate part`, perf ratchet
- [releasing.md](docs/contributor_manual/agents/releasing.md): DMG, notarize, TestFlight
- [pydantic-openapi.md](docs/contributor_manual/agents/pydantic-openapi.md): schema discipline, timestamps
- [architecture.md](docs/contributor_manual/agents/architecture.md): two-stack rule, architecture, route tiers (**22 route groups are tier-gated**)
- [mcp-tools.md](docs/contributor_manual/agents/mcp-tools.md): MCP servers, `gh` over MCP
- [pitfalls.md](docs/contributor_manual/agents/pitfalls.md): common pitfalls
- [code-navigation.md](docs/contributor_manual/agents/code-navigation.md): jcodemunch routing
- [commits.md](docs/contributor_manual/agents/commits.md): commit format, attribution, issue hygiene
- [docs-placement.md](docs/contributor_manual/agents/docs-placement.md): the three manuals
- [file-placement.md](docs/contributor_manual/agents/file-placement.md): where files go
- [key-paths.md](docs/contributor_manual/agents/key-paths.md): the full path table
- [rules.md](docs/contributor_manual/agents/rules.md): the full "Rules I Don't Break" list
- [before-editing.md](docs/contributor_manual/agents/before-editing.md): reading before backend or client edits
