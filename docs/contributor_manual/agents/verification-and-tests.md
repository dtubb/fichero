# Who Verifies What

Moved word for word from AGENTS.md (#8491).

- **Worker**: lints and tests **only its own diff**, then commits. Backend: `ruff check` + `pytest` on the area you touched. Swift: `swiftlint`. A worker does not compile the whole app or run the full suite.
- **Manager / integrator**: owns the Xcode build, the full `FicheroTests` run, and the cross-stack gate before anything merges (one Xcode, the backend on :8765).

Activate the virtualenv first (`source .venv/bin/activate`, see `CONTRIBUTING.md`), then
call the tools on `PATH`. Run everything from the repo root of the tree you are editing.

```bash
# Backend — PYTHONPATH=fichero-server/src on every Python command. The CLI and
# MCP products live in sibling trees (#4227); tests reach them via the conftest
# sys.path seam, but lint them explicitly:
PYTHONPATH=fichero-server/src:fichero-cli/src:fichero-mcp/src ruff check fichero-server/src/ fichero-cli/src/ fichero-mcp/src/
PYTHONPATH=fichero-server/src pytest fichero-server/tests/unit/
# Engine for the Dev Local scheme (Debug config never spawns one). UDS only;
# the default socket IS the container path the scheme dials (#4222), so no env
# var is needed. Check `pgrep -fl "Fichero Server"` first: an engine already on
# that socket is a Dev Embedded app's own — quit that app.
FICHERO_BASE_PATH="$HOME/Fichero Dev Test/state" ./fichero-server/scripts/start_fichero_server.sh --uds
# CLI / MCP need the HTTPS engine instead (app quit, or a scratch library):
FICHERO_BASE_PATH="$HOME/Fichero Dev Test/state" bash fichero-server/scripts/start_fichero_server.sh   # HTTPS :8765; app pins it fail-closed — never bare uvicorn/HTTP, #2538
# Both launchers REFUSE to start without FICHERO_BASE_PATH set to a scratch folder (never ~/Fichero, ~/Fichero Projects,
# the app's state dir or an app container, #5924). Only the owner, on purpose, by hand: FICHERO_ALLOW_REAL_STATE=1
# ./fichero-server/scripts/start_fichero_server.sh --uds  (no script or agent ever sets it). It lifts only the
# unset-base and default-state-dir refusals: ~/Fichero*, ~/Fichero Projects and the app containers stay refused.

# Swift — lint your diff; the manager runs the build + test (prefer the Xcode MCP)
swiftlint lint fichero/fichero/
```

**`Fichero (Dev Embedded)` is the RUN scheme** (design lead, 2026-08-04); **`Fichero
(Dev Local)` is the TEST scheme.** Dev Embedded's config is `Dev Embedded`, not
`Debug` — `DEBUG` is undefined, so `EngineConfig.engineProvisioningStrategy()`
resolves to `.releaseEmbedded` and **the app spawns and owns the bundled engine**
on the same UDS socket a hand-started `start_fichero_server.sh` uses
(`EngineConfig.udsSocketPath`) — stop any hand-started engine first, or you get
two engines on one socket. The embedded engine is also UDS-only (no TCP, no TLS),
so **the CLI and MCP server cannot reach it**; to exercise CLI/MCP, run a
`start_fichero_server.sh` engine (HTTPS `:8765`) instead — app quit, or against a
scratch library (two engines must never open the same DuckDB).

Dev Local's config IS `Debug`, resolving to `.debugExternal`: it never spawns
and *requires* a developer-run engine (not bundled in Debug, #3042) — the
opposite requirement of Dev Embedded. Swift optimization is `-Onone` in both;
they differ in who owns the engine, not in speed.

**Which tests the gates actually run — and what they deliberately skip.** Every
gate (`verify_python.sh`, `verify_all.sh --standard`, `build-and-validate.sh`)
covers `fichero-server/tests/unit/` plus, in `verify_all`, `tests/contracts/`.
**`fichero-server/tests/perf/` is run by NOTHING automatically** — run it on
purpose via `scripts/verify_perf.sh` (~50 min).

Do NOT reach for the whole-tree `pytest fichero-server/tests` form: it silently
pulls in the perf suite and takes ~70 minutes (two perf tests alone were 73% of
a measured 4219s full run, #4039) — they're SLOW, not hung, and print nothing
under `-q` for ~25 min each; `verify_perf.sh` streams progress instead.

A perf run and an Xcode build together can push this machine past the load
where the OS starts killing processes — check `pgrep -f xcodebuild` before
starting either the perf suite or a whole-tree pytest run.

**Working in a git worktree?** A worktree has no `.venv` of its own. Activate the one from
your main checkout, but keep `PYTHONPATH=fichero-server/src` **relative to the worktree**
— the venv is an editable install pointing at the main checkout, so without it you lint
and test the *other* tree and get a green run that means nothing. Never write an absolute
path like `~/code/fichero/.venv` into a doc or a script; it is only true on one machine.

- **Backend API changed?** `start_fichero_server.sh` **auto-syncs the OpenAPI client on startup** (default;
  `--no-sync`/`--fast` skip it), so a normal server restart regenerates the committed client for you
  — then commit the regen. Run `./fichero-server/scripts/sync_openapi_schema.sh` directly only when
  you changed the API but aren't restarting the server. (Skipping the sync → the Swift build breaks
  against a stale client.)
- **Ship tests with the change.** Every SwiftUI fix or feature lands with new/updated unit tests in the same commit; write the failing test first for a bug. Test the logic (state, predicates, builders, ID parsing) rather than the rendered pixels, and eyeball pixels by running the built app.
- **Risky diff?** Anything touching auth, file I/O, network, secrets, or keychain → run `/security-review`.

**Testing manual: `docs/contributor_manual/TESTING.md`.** Short version:
`fichero/Tests/Unit/general/` mirrors `fichero/fichero/` — a new test goes in
the matching folder (plus `Transport/`/`Contract/` buckets); shared specimen
files live in `test-fixtures/files/`, resolved ONLY via `tests/fixture_paths.py`
/ `TestFixtures.swift`; seeded libraries come only from `seed_test_library.py`;
the coverage ratchet (`scripts/check_coverage_ratchet.py` + `coverage-baseline.json`)
fails any run whose coverage drops — baselines move only by deliberate
`--update-baseline` commits.

**Design-led surfaces carry ONE name across FOUR places** (guardrails enforce, all in the gate
on the Macs; there is no GitHub CI): a spec `docs/contributor_manual/specs/<name>.md`, a GitHub milestone named `<name>`
(its description points back at the spec), a **user-manual section** that tells a USER about the
surface, and a test tag of the same area name **front and back** — Swift `@Tag` in
`fichero/Tests/Unit/general/TestTags.swift`, pytest marker in `fichero-server/pyproject.toml`.
`scripts/check_specs_have_tests.py` binds spec↔test; `scripts/check_spec_milestones.py` binds
spec↔milestone; `scripts/check_spec_manual_refs.py` binds spec↔manual.

Approving a spec means: flip `Status: APPROVED`, declare `Milestone: <name>` (a name on the target list,
`docs/contributor_manual/specs/milestones.txt`) and `Phase: <1-7>`, declare `Manual: <path>` (not TBD), and cite the
spec from ≥1 test. A spec carries no Build order: the order of work is the milestone's issue order in the GitHub
Project. See `docs/contributor_manual/TEST-TEMPLATE.md` and `specs/_TEMPLATE.md`, the one spec template.

**No orphans, both directions** (creative-director, 2026-09-17). The three checks above only look
OUTWARD from a spec; they cannot see a milestone with no design behind it, or a shipped surface the
manual never mentions. Run `python scripts/audit_spec_milestone_manual.py` for the bidirectional
coverage table (milestone→spec→manual, and spec→milestone/manual). Rules of thumb:
- A **surface** milestone (something a user sees: a view, a pane, an editor) MUST earn a spec and a
  manual section. Work with neither is work nobody designed and nobody was told about.
- A **workstream** bucket (Bugs, Docs, Performance, Ratchets, Hygiene, Testing) is a lane, not a
  design — it does not need a spec. Do not manufacture ceremony for these.
- `Manual: TBD — <what the section must explain>` is the sanctioned way to record a known gap on a
  DRAFT: visible and filed, never silent. TBD blocks APPROVED.
