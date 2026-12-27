# Foundations — the basic operations in every layer — Design Spec (#7209)

> Milestone: engine-foundations
> Manual: TBD — no user-manual section: this spec holds the contract the source model builds on, and changes nothing a person sees.

> Spec track: #8832. Plan steps at the end.
>
> **Status: DRAFT.** Owner direction 2026-12-03 (#7209): before building upward from the source model, the layers below
> it must be sound. Tags: [OK] built and a test holds it · [PARTIAL] built, held only in part · [GAP] not built.

## Intent

A basic operation (create, rename, duplicate, delete, put back, move, copy, import, open, undo, search, select) does
the same thing in every layer it passes through: the engine route, the database row, the generated client and the app
action. This spec is the audit of that, and the contract the source model builds on. The engine and database cells are
run by `fichero-server/tests/unit/api/test_basic_operations_audit_7209.py` against a temp library, through the
routes the app sends (`POST /api/actions/invoke`, `POST /api/actions/audit/undo`, `POST /api/documents/{id}/restore`).

## Behaviors

- `foundations.engine.create` [OK] — `document.create` writes one row under its parent; Undo removes it. Test: `fichero-server/tests/unit/api/test_basic_operations_audit_7209.py::test_create_makes_a_row_under_its_parent_and_undo_removes_it`.
- `foundations.engine.rename` [OK] — `document.update` with a name changes the name and nothing else (parent and order stay); Undo restores the old name. Test: `fichero-server/tests/unit/api/test_basic_operations_audit_7209.py::test_rename_changes_the_name_only_and_undo_restores_it`.
- `foundations.engine.duplicate` [OK] — `document.duplicate` deep-copies beside the original and leaves the original's children alone; Undo removes the copy. Test: `fichero-server/tests/unit/api/test_basic_operations_audit_7209.py::test_duplicate_deep_copies_beside_the_original_and_undo_removes_the_copy`.
- `foundations.engine.delete-and-put-back` [OK] — `document.delete` trashes the subtree; `POST /{id}/restore` and Undo each return all of it. Test: `fichero-server/tests/unit/api/test_basic_operations_audit_7209.py::test_delete_trashes_the_subtree_put_back_and_undo_return_it`.
- `foundations.engine.move` [OK] — `document.move` changes the parent only; Undo returns it; a move into the item's own subtree is refused with 400 and changes nothing. Test: `fichero-server/tests/unit/api/test_basic_operations_audit_7209.py::test_move_changes_the_parent_only_and_undo_returns_it`, `fichero-server/tests/unit/api/test_basic_operations_audit_7209.py::test_move_into_its_own_subtree_is_refused_and_changes_nothing`.
- `foundations.engine.copy` [OK] — `POST /{id}/duplicate` makes a second document beside the original, or inside the folder named by `parent_id`. Test: `fichero-server/tests/unit/api/test_basic_operations_audit_7209.py::test_copy_makes_a_second_document_beside_or_inside`.
- `foundations.engine.empty-trash` [OK] — `POST /trash/empty` removes what is in Trash and keeps the rest. Test: `fichero-server/tests/unit/api/test_basic_operations_audit_7209.py::test_empty_trash_removes_what_is_in_it_and_keeps_the_rest`.
- `foundations.engine.import` [OK] — `POST /api/documents/import-batch` makes a document under the named parent. Test: `fichero-server/tests/unit/api/test_basic_operations_audit_7209.py::test_import_file_makes_a_document_under_the_parent`.
- `foundations.engine.open` [OK] — a row and its children (in order) are read by id; a missing id answers 404. Test: `fichero-server/tests/unit/api/test_basic_operations_audit_7209.py::test_open_reads_the_row_and_its_children_in_order`, `fichero-server/tests/unit/api/test_basic_operations_audit_7209.py::test_open_a_missing_id_is_404`.
- `foundations.engine.search` [OK] — an empty query answers 200 with no results and a named query answers 200. Test: `fichero-server/tests/unit/api/test_basic_operations_audit_7209.py::test_search_with_an_empty_query_answers_with_no_results_and_a_named_query_answers`.
- `foundations.db.tree-sound` [OK] — after a run of create, rename, duplicate, copy, delete, put back, move, empty trash and import there is no orphan `parent_id`, no duplicate id and no parent cycle. Test: `fichero-server/tests/unit/api/test_basic_operations_audit_7209.py::test_a_run_of_the_write_operations_leaves_no_orphan_duplicate_id_or_cycle`.
- `foundations.db.wal-replay` [OK] — rows written before an unclean exit are present after the WAL replays, and an indexed lookup finds them (#5644). Test: `fichero-server/tests/unit/db/test_saved_is_found_after_a_crash.py::test_any_first_opener_rebuilds_after_a_crash`.
- `foundations.engine.undo-copy-import` [PARTIAL] (#7209) — Undo of a copy (`POST /{id}/duplicate`), of Empty Trash and of an import is the last audit cell with no test; create, rename, duplicate, delete and move are held. Test (to write): `test_basic_operations_undo_gaps_7209.py`.
- `foundations.engine.search-ranking` [PARTIAL] (#7209) — search answers 200; the order of results is not asserted by the audit file. Test (to write): a named query returns the document whose name matches before one that does not, in the same file as the other gap tests.
- `foundations.client.generated-call` [GAP] (#7209) — one operation (create, rename and open) called through the generated Swift client reaches the engine and reads back the same row. Test (to write): a test in the FicheroAPIClientTests tests against a running test engine.
- `foundations.db.nightly` [GAP] (#7209) — the engine suite, including the tree-sound test above, runs whole in the nightly gate (`scripts/gate verify-all`); no test proves that wiring. Test (to write): `test_foundations_run_in_the_nightly_gate_7209.py` reads the gate legs and names the audit file.
- `foundations.db.integrity-in-nightly` [GAP] (#7209) — the database's integrity checks (orphans, ids, parent cycles, WAL replay) run as one leg of the nightly and fail it on a finding. Test (to write): `test_integrity_check_finds_a_planted_orphan_7209.py`.
- `foundations.app.rename-and-move-in-sidebar` [PARTIAL] (#7204, closed) — the sidebar store wakes the view on a rename or a move of a row held only in `childrenCache` (`fichero/Tests/Unit/general/Models/DocumentStoreSpliceTests.swift`, `renameOfAChildWakesTheSidebar`, `moveBetweenLoadedFoldersWakesTheSidebar`; Swift tests not run in this grooming, no Xcode run). A click-through of rename and drag in the sidebar is untested (GUI runner, #7205).
- `foundations.loop.no-sync-action-on-the-loop` [GAP] (#6355) — a synchronous action (`registry.invoke`) never runs on the event loop: an `async def` route that calls it runs it in a thread (`core/off_loop.py`, `@off_loop`) or is a plain `def`. Counted 2026-12-27: 245 `async def` functions under `fichero_server/` call `registry.invoke` directly (80 in `api/routes/document`, 57 in `api/routes/system` and the top of `api/routes`, 39 in `kg` and `interpretation`, 50 in `research`, `claim`, `entity` and `citation`, the rest elsewhere). Test (to write): `test_a_slow_action_does_not_stall_health_6355.py` (a slow action running in a route leaves `/api/health` answering).
- `foundations.loop.guard` [GAP] (#6355) — a check fails a new `async def` that calls `registry.invoke` outside `@off_loop`; today's 245 are a baseline that only shrinks. Test (to write): `check_async_routes_do_not_invoke.py --self-test` and a unit test that plants a new async caller.
- `foundations.library.not-closed-under-a-job` [GAP] (#8623) — a library with a running or queued job or an open request is never closed by the idle sweep or by another library opening: the close path waits on a use count that every job and request takes and releases. An explicit close by the person still stops the jobs first, as today (`db/manager.py`, `close_database`). Test (to write): `test_a_library_in_use_is_not_closed_8623.py`.
- `foundations.library.node-retries-once` [GAP] (#8623) — a node whose connection died retries once on a fresh connection to the same library; a write in flight is committed or rolled back and redone, never half-written. Test (to write): `test_a_node_retries_once_on_a_closed_connection_8623.py`.
- `foundations.library.job-resumes-by-document` [GAP] (#8623) — a job that fails this way resumes from its last finished document, and the per-document progress survives an engine restart. Test (to write): `test_a_job_resumes_from_its_last_finished_document_8623.py`.

## Audit table

Run on `lane-foundations` (integration head `6a0a393d9c`), 2026-12-03. Engine and database cells were run. The app
(Swift) cells were **not run**: the worker has no Xcode build tool and no GUI, so those cells say what the tree holds
and what is known broken, never "works".

| Operation | Engine route | Database | Generated client | App action |
|---|---|---|---|---|
| create | tested, works | tested, works | untested | not run (unit tests exist) |
| rename | tested, works | tested, works | untested | **broken in the sidebar** (#7204) |
| duplicate | tested, works | tested, works | untested | not run (unit tests exist) |
| delete / trash | tested, works (also `test_sidebar_delete_and_undo_end_to_end_6175`, `test_trash`) | tested, works | untested | not run |
| put back | tested, works | tested, works | untested | not run |
| move | tested, works | tested, works | untested | **broken in the sidebar** (drag, #7204 / #6543) |
| copy | tested, works (`POST /{id}/duplicate` beside and inside a folder); `document.copy_into_project` is tested in `test_a_copy_leaves_the_source_alone_5906`, `test_pages_in_icloud_5669`, not in this file | untested here for `copy_into_project` | untested | not run |
| empty trash | tested, works | tested, works | untested | not run |
| import | tested, works | untested (read back through `GET /api/documents`, not the database) | untested | not run |
| open | tested, works | tested, works | untested | not run |
| undo | tested, works for create, rename, duplicate, delete and move; copy, empty trash and import have no Undo test | tested, works | untested | not run |
| search | tested (an empty query answers 200 with no results; a named query answers 200; ranking not asserted) | untested | untested | not run |
| select | no engine operation | n/a | n/a | not run (unit tests exist) |

Broken cells and where they are filed: sidebar rename and move are #7204 (not duplicated here). The generated-client
column is untested: the route set is held current by `check_openapi_route_set_current.py`, but no test calls an
operation through the generated Swift client. The app column needs a GUI runner (#7205). Both are now behaviours above and steps below.

## Test matrix

| Behavior ids | Test |
|---|---|
| `foundations.engine.*` | `test_basic_operations_audit_7209.py` (every test except the tree-sound one) |
| `foundations.db.tree-sound` | `test_basic_operations_audit_7209.py` (`test_a_run_of_the_write_operations_leaves_no_orphan_duplicate_id_or_cycle`) |
| `foundations.db.wal-replay` | `tests/unit/db/test_saved_is_found_after_a_crash.py` |

## Decisions

- 2026-12-27 manager (engineering): the milestone is `engine-foundations`; the spec keeps its file name. The three issues on the milestone (#7209 the audit, #6355 the loop, #8623 the library close) are the spec's parents of record and are attached under the spec-track issue; the steps below carry the work.
- 2026-12-27 manager (engineering): `foundations.loop.*` uses the existing `@off_loop` (`core/off_loop.py`, `asyncio.to_thread`, request context kept) rather than `run_in_threadpool`: same effect, already tested, and it keeps the route signature. A guard with a shrink-only baseline lands first (Step 1.1), then the 245 sites go in five batches by directory (Steps 2.1 to 2.5), each lowering the baseline.
- 2026-12-27 manager (engineering): the use count for `foundations.library.not-closed-under-a-job` guards only the idle sweep and the open-another-library path. `close_database` called by the person (delete, move, merge a library) keeps stopping jobs first (#5503); it does not wait.
- 2026-12-27 manager (engineering): the generated-client cell is tested with one operation chain (create, rename, open), not every route; the route set stays held by `check_openapi_route_set_current.py`.

## Open questions

None for the owner. Engineering questions are decided under Decisions.

## Plan steps

Wave N is the Step N.x entries; wave N+1 starts when wave N has landed, and no step names a step of a later wave. Where two
steps in a wave name the same file, the later one says `After:`. Server paths are under `fichero-server/`.

### Stage 1 — guards and held gaps

#### Step 1.1 — a guard that no new async route calls `registry.invoke` (#8836)
- Behaviours: `foundations.loop.guard`
- Tests: check_async_routes_do_not_invoke.py --self-test
- Files: `check_async_routes_do_not_invoke.py` (new, AST walk of `fichero-server/src/fichero_server`), `scripts/check_async_routes_do_not_invoke_baseline.json` (new, per file counts, today 245), `test_async_route_guard_6355.py` (new)
- Done when: test_async_route_guard_6355 plants an async caller and the guard names it; a fixed-but-listed file fails until the baseline is lowered; the guard runs in the lint leg

#### Step 1.2 — a library in use is not closed by the idle sweep (#8838)
- Behaviours: `foundations.library.not-closed-under-a-job`
- Tests: test_a_library_in_use_is_not_closed_8623.py
- Files: `library_hold.py` (new, the use count and a `hold(path)` context manager), `src/fichero_server/db/manager.py` (idle and open-another paths check the count), `src/fichero_server/execution/jobs.py` (a job takes the hold), `test_a_library_in_use_is_not_closed_8623.py` (new)
- Done when: test_a_library_in_use_is_not_closed_8623 — a fake long node holds a library, an idle sweep and a second library opening leave it open until the node ends; a person's explicit close still stops it

#### Step 1.3 — the audit file runs in the nightly gate, proved by a test (#8839)
- Behaviours: `foundations.db.nightly`
- Tests: test_foundations_run_in_the_nightly_gate_7209.py
- Files: `test_foundations_run_in_the_nightly_gate_7209.py` (new, reads `scripts/gate` and `scripts/nightly.sh`)
- Done when: test_foundations_run_in_the_nightly_gate_7209 — the verify-all legs include the engine unit suite that holds `test_basic_operations_audit_7209.py`, and removing it from the legs fails the test

#### Step 1.4 — Undo of copy, Empty Trash and import, and search order, tested (#8840)
- Behaviours: `foundations.engine.undo-copy-import`, `foundations.engine.search-ranking`
- Tests: test_basic_operations_undo_gaps_7209.py
- Files: `test_basic_operations_undo_gaps_7209.py` (new, built on the helpers of `test_basic_operations_audit_7209.py`)
- Done when: test_basic_operations_undo_gaps_7209 — Undo of a copy removes it, Undo of an import removes the document, Empty Trash has its Undo outcome stated and asserted, and a named query lists the matching name first

#### Step 1.5 — one operation chain through the generated Swift client (#8842)
- Behaviours: `foundations.client.generated-call`
- Tests: fichero/fichero-api-client/Tests/FicheroAPIClientTests
- Files: `fichero/fichero-api-client/Tests/FicheroAPIClientTests/` (a new test file for the create, rename, open chain)
- Done when: the new client test creates a document, renames it and opens it against a test engine, and reads back the new name

### Stage 2 — the loop and the connection

#### Step 2.1 — document routes off the loop, 80 sites (#8843)
- Behaviours: `foundations.loop.no-sync-action-on-the-loop`
- Tests: test_a_slow_action_does_not_stall_health_6355.py
- Files: `src/fichero_server/api/routes/document/` (every route calling `registry.invoke`), `scripts/check_async_routes_do_not_invoke_baseline.json`, `test_a_slow_action_does_not_stall_health_6355.py` (new)
- After: Step 1.1
- Done when: test_a_slow_action_does_not_stall_health_6355 — `create_note`-style slow action leaves `/api/health` answering; the guard baseline for this directory is 0

#### Step 2.2 — system and top-level routes off the loop, 57 sites (#8845)
- Behaviours: `foundations.loop.no-sync-action-on-the-loop`
- Tests: test_a_slow_action_does_not_stall_health_6355.py
- Files: `src/fichero_server/api/routes/system/`, `src/fichero_server/api/routes/*.py` (top level), `scripts/check_async_routes_do_not_invoke_baseline.json`
- After: Step 2.1
- Done when: the guard baseline for these paths is 0 and the slow-action test still passes

#### Step 2.3 — kg and interpretation routes off the loop, 39 sites (#8846)
- Behaviours: `foundations.loop.no-sync-action-on-the-loop`
- Tests: test_a_slow_action_does_not_stall_health_6355.py
- Files: `src/fichero_server/api/routes/kg/`, `src/fichero_server/api/routes/interpretation/`, `scripts/check_async_routes_do_not_invoke_baseline.json`
- After: Step 2.2
- Done when: the guard baseline for these directories is 0 and the slow-action test still passes

#### Step 2.4 — research, claim, entity and citation routes off the loop, 50 sites (#8847)
- Behaviours: `foundations.loop.no-sync-action-on-the-loop`
- Tests: test_a_slow_action_does_not_stall_health_6355.py
- Files: `src/fichero_server/api/routes/research/`, `src/fichero_server/api/routes/claim/`, `src/fichero_server/api/routes/entity/`, `src/fichero_server/api/routes/citation/`, `scripts/check_async_routes_do_not_invoke_baseline.json`
- After: Step 2.3
- Done when: the guard baseline for these directories is 0 and the slow-action test still passes

#### Step 2.5 — the remaining async callers off the loop, 19 sites (#8848)
- Behaviours: `foundations.loop.no-sync-action-on-the-loop`
- Tests: test_a_slow_action_does_not_stall_health_6355.py
- Files: `src/fichero_server/api/routes/ingest/`, `src/fichero_server/api/routes/search/`, `src/fichero_server/api/routes/workflow_execution/`, `src/fichero_server/api/routes/library/`, `src/fichero_server/api/routes/mcp/`, `src/fichero_server/workflows/tools/`, `src/fichero_server/checking/`, `scripts/check_async_routes_do_not_invoke_baseline.json`
- After: Step 2.4
- Done when: the guard baseline is an empty list and the guard fails any async caller

#### Step 2.6 — a node retries once on a closed connection (#8850)
- Behaviours: `foundations.library.node-retries-once`
- Tests: test_a_node_retries_once_on_a_closed_connection_8623.py
- Files: `node_retry.py` (new, the one retry), `src/fichero_server/core/duckdb_session.py` (name the closed-connection error), `test_a_node_retries_once_on_a_closed_connection_8623.py` (new)
- After: Step 1.2
- Done when: test_a_node_retries_once_on_a_closed_connection_8623 — a node whose connection is closed mid-way retries once on a fresh connection and succeeds; a second failure is reported, and no half-written row remains

### Stage 3 — resume and integrity

#### Step 3.1 — a job resumes from its last finished document (#8851)
- Behaviours: `foundations.library.job-resumes-by-document`
- Tests: test_a_job_resumes_from_its_last_finished_document_8623.py
- Files: `src/fichero_server/workflows/completion.py`, `src/fichero_server/workflows/checkpointer.py`, `test_a_job_resumes_from_its_last_finished_document_8623.py` (new)
- After: Step 2.6
- Done when: test_a_job_resumes_from_its_last_finished_document_8623 — a run killed after document 3 of 5 resumes at document 4 after a restart, with 1 to 3 untouched

#### Step 3.2 — the integrity checks run in the nightly (#8853)
- Behaviours: `foundations.db.integrity-in-nightly`
- Tests: test_integrity_check_finds_a_planted_orphan_7209.py
- Files: `integrity.py` (new, orphans, duplicate ids, parent cycles, WAL replay), `scripts/gate` (one leg in verify-all), `test_integrity_check_finds_a_planted_orphan_7209.py` (new)
- After: Step 1.3
- Done when: test_integrity_check_finds_a_planted_orphan_7209 — a planted orphan, a duplicate id and a cycle each fail the check; a clean library passes; the nightly gate lists the leg
