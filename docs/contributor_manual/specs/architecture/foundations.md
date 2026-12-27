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
- `foundations.engine.search` [OK] — an empty query answers 200 with no results and a named query answers 200 (it asserts the status only; what the query returns is `foundations.engine.search-ranking`). Test: `fichero-server/tests/unit/api/test_basic_operations_audit_7209.py::test_search_with_an_empty_query_answers_with_no_results_and_a_named_query_answers`.
- `foundations.db.tree-sound` [OK] — after a run of create, rename, duplicate, copy, delete, put back, move, empty trash and import there is no orphan `parent_id`, no duplicate id and no parent cycle. Test: `fichero-server/tests/unit/api/test_basic_operations_audit_7209.py::test_a_run_of_the_write_operations_leaves_no_orphan_duplicate_id_or_cycle`.
- `foundations.db.wal-replay` [OK] — rows written before an unclean exit are present after the WAL replays, and an indexed lookup finds them (#5644). Test: `fichero-server/tests/unit/db/test_saved_is_found_after_a_crash.py::test_any_first_opener_rebuilds_after_a_crash` (index and scan agree after replay), `fichero-server/tests/unit/db/test_saved_is_found_after_a_crash.py::test_a_pages_segments_are_listed_after_the_engine_was_killed` (the rows are present).
- `foundations.engine.undo-copy-import` [PARTIAL] (#7209) — Undo of a copy (`POST /{id}/duplicate`) and of an import removes what they made; Empty Trash is final and offers no Undo (Decisions): Undo of it answers a named refusal and changes nothing. These are the last audit cells with no test; create, rename, duplicate, delete and move are held. Test (to write): `test_basic_operations_undo_gaps_7209.py`.
- `foundations.engine.search-ranking` [PARTIAL] (#7209) — search answers 200; the order of results is not asserted by the audit file. Test (to write): a named query returns the document whose name matches before one that does not, in `test_basic_operations_undo_gaps_7209.py`, and the named query returns `Findable` (the [OK] test above asserts the status only).
- `foundations.client.generated-call` [GAP] (#7209) — create, rename and open called through the generated Swift client reach the engine and read back the same row. Test (to write): a new test file in `fichero/fichero-api-client/Tests/FicheroAPIClientTests/` against a running test engine.
- `foundations.client.generated-call-rest` [GAP] (#7209) — every other operation in the audit table (duplicate, delete, put back, move, copy, empty trash, undo, search) is called through the generated Swift client and reads back what the engine holds. Test (to write): a second new test file in the same directory.
- `foundations.db.import-search-copy-rows` [GAP] (#7209) — the database cells the audit calls untested: an import writes its row under the parent, a search reads the row it indexed, and `document.copy_into_project` writes the copy's rows and leaves the source's alone, each asserted on the database, not through a route. Test (to write): `test_import_search_copy_rows_7209.py`.
- `foundations.db.nightly` [GAP] (#7209) — the engine suite, including the tree-sound test above, runs whole in the nightly gate (`scripts/gate verify-all`, whose engine leg is `run_leg "engine" cmd_engine`); no test proves that wiring. Test (to write): `test_foundations_run_in_the_nightly_gate_7209.py` reads `scripts/gate` (and whatever file schedules the nightly run; `scripts/nightly.sh` is a version-stamp script and is not read) and names the audit file.
- `foundations.db.integrity-in-nightly` [GAP] (#7209) — the database's integrity checks (orphans, ids, parent cycles; WAL replay stays held by its own test) run as one leg of the nightly, over the test-corpus library after the engine suite's writes, and fail it on a finding. The checks live in `integrity.py` in `db/`, moved from `_assert_tree_sound` in the audit test, which then calls it. Test (to write): `test_integrity_check_finds_a_planted_orphan_7209.py`.
- `foundations.app.rename-and-move-in-sidebar` [PARTIAL] (#7204, closed) — the sidebar store wakes the view on a rename or a move of a row held only in `childrenCache` (`fichero/Tests/Unit/general/Models/DocumentStoreSpliceTests.swift`, `renameOfAChildWakesTheSidebar`, `moveBetweenLoadedFoldersWakesTheSidebar`; Swift tests not run in this grooming, no Xcode run). A click-through of rename and drag in the sidebar is untested and needs a GUI runner (#8893).
- `foundations.loop.no-sync-action-on-the-loop` [GAP] (#6355) — a synchronous action (`registry.invoke`) never runs on the event loop. An `async def` with no `await` becomes a plain `def` under `@off_loop` (`off_loop.py` (in `core/`), which goes above a plain `def`; `@off_loop` over an `async def` returns an un-awaited coroutine and the action never runs); one with `await` or `async with` keeps `async def` and wraps only the invoke in `await asyncio.to_thread(...)`. The sites are those the guard lists (an AST count on 2026-12-27 found 232 to 278 depending on what counts as a caller, so the guard's baseline is the number, not this text). Test (to write): `test_a_slow_action_does_not_stall_health_6355.py` (a slow action running in a route leaves `/api/health` answering).
- `foundations.loop.guard` [GAP] (#6355) — `check_async_routes_do_not_invoke.py` fails a new `async def` that calls `registry.invoke` outside `@off_loop` or `asyncio.to_thread`, and fails `@off_loop` placed over an `async def`; the sites that exist when it lands are a baseline that only shrinks, generated by the guard itself. Test (to write): `check_async_routes_do_not_invoke.py --self-test` and `test_async_route_guard_6355.py` (plants a new async caller and an `@off_loop async def`).
- `foundations.library.close-caller-known` [GAP] (#8623) — which caller of `close_database` closes a library under a running workflow is named from a reproduction (two libraries in turn via `workflow run` on a scratch engine), not guessed: there is no idle or least-recently-used sweep in `manager.py` (in `db/`); the callers are `core.py` (in `api/routes/library/`) (init, `file_replaced`), `registry.py` (in `api/routes/library/`) (merge, release, remove, close), `adopt.py` (in `recipes/`), `samples.py` (in `recipes/`) (scratch libraries) and `close_all` at shutdown. Test (to write): `test_which_close_hits_a_running_job_8623.py` (reproduces the close with a fake long node and asserts the caller's name).
- `foundations.library.not-closed-under-a-job` [GAP] (#8623) — a library with a running or queued job or an open request is not closed by the callers the reproduction names: those that close on `file_replaced` at init, and remove or close, refuse with 409 while the use count (`library_hold.py` in `db/`, taken by jobs in `jobs.py` (in `execution/`) and by requests through one dependency in `api/`) is above zero, as release already refuses with `ReleaseRefused`, unless the person forces it. A forced close stops the jobs first, as today (#5503). Test (to write): `test_a_library_in_use_is_not_closed_8623.py`.
- `foundations.library.node-retries-once` [GAP] (#8623) — the retry unit is one document's write, not the node: a node whose connection died retries that write once on a fresh connection to the same library; the write is idempotent (delete by run and document key, then write, in one transaction), so a failure after the first of two commits leaves the same row count as a clean run, and the model is called once per document (its answer is held across the retry). In scope here: `extract-entities`; each other writing node is its own later step. Test (to write): `test_a_node_retries_once_on_a_closed_connection_8623.py`.
- `foundations.library.job-resumes-by-document` [GAP] (#8623) — a job that fails this way resumes by itself from its last finished document, and the per-document progress survives an engine restart. Today a resume by hand skips finished documents (#8623), and the checkpointer keeps `checkpoints` and `checkpoint_writes` tables (`checkpointer.py` (in `workflows/`)); the step first shows which of automatic resume and survival of a restart is missing, then builds that. Test (to write): `test_a_job_resumes_from_its_last_finished_document_8623.py`.

## Audit table

Run on `lane-foundations` (integration head `6a0a393d9c`), 2026-12-03. Engine and database cells were run. The app
(Swift) cells were **not run**: the worker has no Xcode build tool and no GUI, so those cells say what the tree holds
and what is known broken, never "works".

| Operation | Engine route | Database | Generated client | App action |
|---|---|---|---|---|
| create | tested, works | tested, works | untested | not run (unit tests exist) |
| rename | tested, works | tested, works | untested | sidebar wake-up held by unit tests (#7204, closed); click-through untested (#8893) |
| duplicate | tested, works | tested, works | untested | not run (unit tests exist) |
| delete / trash | tested, works (also `test_sidebar_delete_and_undo_end_to_end_6175`, `test_trash`) | tested, works | untested | not run |
| put back | tested, works | tested, works | untested | not run |
| move | tested, works | tested, works | untested | sidebar wake-up held by unit tests (#7204, closed; #6543); drag click-through untested (#8893) |
| copy | tested, works (`POST /{id}/duplicate` beside and inside a folder); `document.copy_into_project` is tested in `test_a_copy_leaves_the_source_alone_5906`, `test_pages_in_icloud_5669`, not in this file | untested here for `copy_into_project` | untested | not run |
| empty trash | tested, works | tested, works | untested | not run |
| import | tested, works | untested (read back through `GET /api/documents`, not the database) | untested | not run |
| open | tested, works | tested, works | untested | not run |
| undo | tested, works for create, rename, duplicate, delete and move; copy, empty trash and import have no Undo test | tested, works | untested | not run |
| search | tested (an empty query answers 200 with no results; a named query answers 200; ranking not asserted) | untested | untested | not run |
| select | no engine operation | n/a | n/a | not run (unit tests exist) |

Sidebar rename and move were #7204 (closed); the click-through is #8893. The generated-client
column is untested: the route set is held current by `check_openapi_route_set_current.py`, but no test calls an
operation through the generated Swift client. The app column needs the Swift unit tests run (Step 1.7) and a GUI runner for click-throughs (#8893). Both are now behaviours above and steps below.

## Test matrix

| Behavior ids | Test |
|---|---|
| `foundations.engine.*` | `test_basic_operations_audit_7209.py` (every test except the tree-sound one) |
| `foundations.db.tree-sound` | `test_basic_operations_audit_7209.py` (`test_a_run_of_the_write_operations_leaves_no_orphan_duplicate_id_or_cycle`) |
| `foundations.db.wal-replay` | `tests/unit/db/test_saved_is_found_after_a_crash.py` |
| `foundations.engine.undo-copy-import`, `foundations.engine.search-ranking` | `test_basic_operations_undo_gaps_7209.py` (in `fichero-server/tests/unit/api/`) (to write) |
| `foundations.loop.*` | `test_async_route_guard_6355.py` (in `fichero-server/tests/unit/scripts/`), `test_a_slow_action_does_not_stall_health_6355.py` (in `fichero-server/tests/unit/api/`) (to write) |
| `foundations.library.*` | `test_which_close_hits_a_running_job_8623.py` (in `fichero-server/tests/unit/db/`), `test_a_library_in_use_is_not_closed_8623.py` (in `fichero-server/tests/unit/db/`), `test_a_node_retries_once_on_a_closed_connection_8623.py` (in `fichero-server/tests/unit/workflows/`), `test_a_job_resumes_from_its_last_finished_document_8623.py` (in `fichero-server/tests/unit/workflows/`) (to write) |
| `foundations.db.nightly`, `foundations.db.integrity-in-nightly`, `foundations.db.import-search-copy-rows` | `test_foundations_run_in_the_nightly_gate_7209.py` (in `fichero-server/tests/unit/scripts/`), `test_integrity_check_finds_a_planted_orphan_7209.py` (in `fichero-server/tests/unit/db/`), `test_import_search_copy_rows_7209.py` (in `fichero-server/tests/unit/db/`) (to write) |

## Decisions

- 2026-12-27 manager (engineering): the milestone is `engine-foundations`; the spec keeps its file name. The three issues on the milestone (#7209 the audit, #6355 the loop, #8623 the library close) are the spec's parents of record and are attached under the spec-track issue; the steps below carry the work.
- 2026-12-27 manager (engineering): `foundations.loop.*` uses the existing `@off_loop` (`off_loop.py` (in `core/`), `asyncio.to_thread`, request context kept) rather than `run_in_threadpool`: same effect, already tested, and it keeps the route signature. A guard with a shrink-only baseline lands first (Step 1.1; the baseline is one JSON file per batch under `scripts/check_async_routes_do_not_invoke_baseline/`, so the batches share no file), then the sites go in batches by directory (Steps 2.1 to 2.5, 2.7 and 2.8), each emptying its own baseline file. The guard also fails `@off_loop` over an `async def`. Rule for every 2.x step: a function with no `await` becomes `@off_loop def`; one with `await` or `async with` wraps only the invoke in `await asyncio.to_thread(...)`.
- 2026-12-27 Fable review (engineering): confirmed in the code that `manager.py` (in `db/`) has no idle or least-recently-used sweep and `OpenGate` only caps concurrent opens; every close goes through `close_database` from the callers named in `foundations.library.close-caller-known`. The first draft's "idle sweep" is dropped; Step 1.6 reproduces #8623 and names the caller, and Step 1.2 refuses at the real callers with 409 while the hold count is above zero unless forced.
- 2026-12-27 Fable review (engineering): the retry unit of `foundations.library.node-retries-once` is one document's write, idempotent by run and document key, because a node makes model calls and several commits and a whole-node retry would write rows twice and pay for the model twice.
- 2026-12-27 Fable review (engineering): the 245 count is rejected as a number to build from: an AST walk on the grooming commit finds 232 async callers by one count and 278 by another. The guard writes the baseline and the steps say "every site the guard lists". `recipes.py` (in `api/routes/system/`) (13 sites, 8 with `await`) and `segments.py` (in `api/routes/document/`) (20 sites) each get a step.
- 2026-12-27 manager (engineering): Empty Trash is final (owner ruling 12-26, delete = Trash): the audit entry offers no Undo, and Undo of it answers a named refusal and changes nothing. Step 1.4 asserts that.
- 2026-12-27 Fable review (engineering): the generated-client Decision to test one chain is withdrawn, because #7209 acceptance 2 is "every untested cell gets a test". Step 1.5 holds create, rename and open, Step 1.8 the other operations, Step 1.9 the database cells for import, search and copy into a project, Step 1.7 runs the app unit tests behind the app column.
- 2026-12-27 manager (engineering): the generated-client route set stays held by `check_openapi_route_set_current.py`.

## Open questions

None for the owner. Engineering questions are decided under Decisions.

## Plan steps

Wave N is the Step N.x entries; wave N+1 starts when wave N has landed, and no step names a step of a later wave. Where two
steps in a wave name the same file, the later one says `After:`. Repo-root paths are written in full.

### Stage 1 — guards and held gaps

#### Step 1.1 — a guard that no new async route calls `registry.invoke` (#8836)
- Behaviours: `foundations.loop.guard`
- Tests: check_async_routes_do_not_invoke.py --self-test, test_async_route_guard_6355.py
- Files: `check_async_routes_do_not_invoke.py` (in `scripts/`) (new, AST walk of `fichero-server/src/fichero_server/`), `scripts/check_async_routes_do_not_invoke_baseline/` (new, one JSON file per batch: document, segments, system, recipes, kg, research, rest; written by the guard itself with `--write-baseline`, per file counts), `test_async_route_guard_6355.py` (in `fichero-server/tests/unit/scripts/`) (new), `scripts/gate` (the guard runs in the lint leg)
- Done when: test_async_route_guard_6355 plants an async caller and the guard names it, plants `@off_loop` over an `async def` and the guard fails it; a fixed-but-listed file fails until its baseline is lowered; the guard runs in the lint leg

#### Step 1.6 — find which caller closes a library under a running job (#8887)
- Behaviours: `foundations.library.close-caller-known`
- Tests: test_which_close_hits_a_running_job_8623.py
- Files: `test_which_close_hits_a_running_job_8623.py` (in `fichero-server/tests/unit/db/`) (new; a fake long node holds a scratch library, each caller of `close_database` named in the behaviour is driven in turn)
- Done when: test_which_close_hits_a_running_job_8623 asserts, per caller, whether the library closes under the running node today; the result is written into this spec's Decisions as the list Step 1.2 refuses at

#### Step 1.2 — a library in use is not closed under a job or request (#8838)
- Behaviours: `foundations.library.not-closed-under-a-job`
- Tests: test_a_library_in_use_is_not_closed_8623.py
- Files: `library_hold.py` (in `fichero-server/src/fichero_server/db/`) (new, the use count and a `hold(path)` context manager), `fichero-server/src/fichero_server/db/manager.py` (`close_database` takes a `force` flag; without it, a count above zero refuses), `fichero-server/src/fichero_server/api/routes/library/core.py` and `fichero-server/src/fichero_server/api/routes/library/registry.py` (the callers named by Step 1.6 answer 409 on a refusal, as release does with `ReleaseRefused`), `fichero-server/src/fichero_server/execution/jobs.py` (a job takes the hold), `deps.py` (in `fichero-server/src/fichero_server/api/`) (one request dependency takes the hold; named here, no other request path), `test_a_library_in_use_is_not_closed_8623.py` (in `fichero-server/tests/unit/db/`) (new)
- After: Step 1.6
- Done when: test_a_library_in_use_is_not_closed_8623 — a fake long node holds a library; `file_replaced` at init, remove and close each answer 409 and leave it open until the node ends; a forced close stops it, as before

#### Step 1.3 — the audit file runs in the nightly gate, proved by a test (#8839)
- Behaviours: `foundations.db.nightly`
- Tests: test_foundations_run_in_the_nightly_gate_7209.py
- Files: `test_foundations_run_in_the_nightly_gate_7209.py` (in `fichero-server/tests/unit/scripts/`) (new, reads `scripts/gate` only, plus the file that schedules the nightly run)
- Done when: test_foundations_run_in_the_nightly_gate_7209 — the verify-all legs include the engine unit suite that holds `test_basic_operations_audit_7209.py`, and removing it from the legs fails the test

#### Step 1.4 — Undo of copy and import, Empty Trash final, search order, tested (#8840)
- Behaviours: `foundations.engine.undo-copy-import`, `foundations.engine.search-ranking`
- Tests: test_basic_operations_undo_gaps_7209.py
- Files: `test_basic_operations_undo_gaps_7209.py` (in `fichero-server/tests/unit/api/`) (new, built on the helpers of `test_basic_operations_audit_7209.py`)
- Done when: test_basic_operations_undo_gaps_7209 — Undo of a copy removes it, Undo of an import removes the document, Undo after Empty Trash answers a named refusal and changes nothing, and a named query returns `Findable` with the matching name first

#### Step 1.9 — database cells for import, search and copy into a project (#8890)
- Behaviours: `foundations.db.import-search-copy-rows`
- Tests: test_import_search_copy_rows_7209.py
- Files: `test_import_search_copy_rows_7209.py` (in `fichero-server/tests/unit/db/`) (new, reads the database directly)
- Done when: test_import_search_copy_rows_7209 — an import's row is under its parent, a search reads the row it indexed, and `document.copy_into_project` writes the copy and leaves the source's rows alone

#### Step 1.5 — create, rename and open through the generated Swift client (#8842)
- Behaviours: `foundations.client.generated-call`
- Tests: fichero/fichero-api-client/Tests/FicheroAPIClientTests
- Files: `GeneratedClientCreateRenameOpenTests.swift` (in `fichero/fichero-api-client/Tests/FicheroAPIClientTests/`) (new)
- Done when: the new client test creates a document, renames it and opens it against a test engine, and reads back the new name

#### Step 1.8 — the rest of the audit operations through the generated Swift client (#8889)
- Behaviours: `foundations.client.generated-call-rest`
- Tests: fichero/fichero-api-client/Tests/FicheroAPIClientTests
- Files: `GeneratedClientOtherOperationsTests.swift` (in `fichero/fichero-api-client/Tests/FicheroAPIClientTests/`) (new, shares the engine helper of Step 1.5)
- After: Step 1.5
- Done when: the new client test calls duplicate, delete, put back, move, copy, empty trash, undo and search through the generated client and reads back what the engine holds for each

#### Step 1.7 — run the app unit tests behind the audit's app column (#8888)
- Behaviours: `foundations.app.rename-and-move-in-sidebar`
- Tests: fichero/Tests/Unit/general/Models/DocumentStoreSpliceTests.swift
- Files: `docs/contributor_manual/specs/architecture/foundations.md` (the audit table's app column, after a run of `DocumentStoreSpliceTests` and the other app unit tests for create, duplicate, delete and put back on a standard Xcode runner)
- Done when: the app column of the audit table names, per operation, the Swift test that ran and its result; the sidebar behaviour is tagged [OK] only if the run passed, with the test cited

### Stage 2 — the loop and the connection

Every batch step: the sites are the ones the guard lists under its paths; the rule is the Decisions rule (`@off_loop def` for no `await`; `asyncio.to_thread` around the invoke where there is `await`). Each empties its own file under `scripts/check_async_routes_do_not_invoke_baseline/`.

#### Step 2.1 — document routes off the loop (#8843)
- Behaviours: `foundations.loop.no-sync-action-on-the-loop`
- Tests: test_a_slow_action_does_not_stall_health_6355.py
- Files: `fichero-server/src/fichero_server/api/routes/document/` (every route calling `registry.invoke` except `segments.py`; `format_import.py` has an `await`), `scripts/check_async_routes_do_not_invoke_baseline/document.json`, `test_a_slow_action_does_not_stall_health_6355.py` (in `fichero-server/tests/unit/api/`) (new)
- After: Step 1.1
- Done when: test_a_slow_action_does_not_stall_health_6355 — `create_note`-style slow action leaves `/api/health` answering; the document baseline file is empty

#### Step 2.8 — segments.py routes off the loop (#8892)
- Behaviours: `foundations.loop.no-sync-action-on-the-loop`
- Tests: test_a_slow_action_does_not_stall_health_6355.py
- Files: `fichero-server/src/fichero_server/api/routes/document/segments.py` (20 sites), `scripts/check_async_routes_do_not_invoke_baseline/segments.json`
- After: Step 2.1
- Done when: the segments baseline file is empty and the slow-action test still passes

#### Step 2.2 — system and top-level routes off the loop (#8845)
- Behaviours: `foundations.loop.no-sync-action-on-the-loop`
- Tests: test_a_slow_action_does_not_stall_health_6355.py
- Files: `fichero-server/src/fichero_server/api/routes/system/` (except `recipes.py`; `activity.py` has an `await`), `fichero-server/src/fichero_server/api/routes/*.py` (top level), `scripts/check_async_routes_do_not_invoke_baseline/system.json`
- After: Step 2.1
- Done when: the system baseline file is empty and the slow-action test still passes

#### Step 2.7 — recipes.py routes off the loop (#8891)
- Behaviours: `foundations.loop.no-sync-action-on-the-loop`
- Tests: test_a_slow_action_does_not_stall_health_6355.py
- Files: `fichero-server/src/fichero_server/api/routes/system/recipes.py` (13 sites, 8 with `await`; `_use_unsure_correction` is a helper, not a route), `scripts/check_async_routes_do_not_invoke_baseline/recipes.json`
- After: Step 2.1
- Done when: the recipes baseline file is empty and the slow-action test still passes

#### Step 2.3 — kg and interpretation routes off the loop (#8846)
- Behaviours: `foundations.loop.no-sync-action-on-the-loop`
- Tests: test_a_slow_action_does_not_stall_health_6355.py
- Files: `fichero-server/src/fichero_server/api/routes/kg/` (`render.py`, `entity_curation.py`, `claim_search.py` have an `await`), `fichero-server/src/fichero_server/api/routes/interpretation/`, `scripts/check_async_routes_do_not_invoke_baseline/kg.json`
- After: Step 2.1
- Done when: the kg baseline file is empty and the slow-action test still passes

#### Step 2.4 — research, claim, entity and citation routes off the loop (#8847)
- Behaviours: `foundations.loop.no-sync-action-on-the-loop`
- Tests: test_a_slow_action_does_not_stall_health_6355.py
- Files: `fichero-server/src/fichero_server/api/routes/research/` (`tools.py` has an `await`), `fichero-server/src/fichero_server/api/routes/claim/`, `fichero-server/src/fichero_server/api/routes/entity/`, `fichero-server/src/fichero_server/api/routes/citation/` (`bibliography.py` has two), `scripts/check_async_routes_do_not_invoke_baseline/research.json`
- After: Step 2.1
- Done when: the research baseline file is empty and the slow-action test still passes

#### Step 2.5 — the remaining async callers off the loop (#8848)
- Behaviours: `foundations.loop.no-sync-action-on-the-loop`
- Tests: test_a_slow_action_does_not_stall_health_6355.py
- Files: `fichero-server/src/fichero_server/api/routes/ingest/`, `fichero-server/src/fichero_server/api/routes/search/`, `fichero-server/src/fichero_server/api/routes/workflow_execution/` (`threads.py` has three with `await`), `fichero-server/src/fichero_server/api/routes/library/`, `fichero-server/src/fichero_server/api/routes/mcp/`, `fichero-server/src/fichero_server/workflows/tools/organize_same_documents.py` (not a route), `fichero-server/src/fichero_server/checking/job.py` (`_check` is not a route; has an `await`), `scripts/check_async_routes_do_not_invoke_baseline/rest.json`
- After: Step 2.1
- Done when: the rest baseline file is empty, every baseline file is empty, and the guard fails any async caller

#### Step 2.6 — a node's document write retries once on a closed connection (#8850)
- Behaviours: `foundations.library.node-retries-once`
- Tests: test_a_node_retries_once_on_a_closed_connection_8623.py
- Files: `node_retry.py` (in `fichero-server/src/fichero_server/workflows/`) (new, the one retry around one document's idempotent write: delete by run and document key, then write, in one transaction), `fichero-server/src/fichero_server/core/duckdb_session.py` (name the closed-connection error), the `extract-entities` node's write path, `test_a_node_retries_once_on_a_closed_connection_8623.py` (in `fichero-server/tests/unit/workflows/`) (new)
- After: Step 1.2
- Done when: test_a_node_retries_once_on_a_closed_connection_8623 — a connection closed mid-way retries once on a fresh connection and succeeds; a second failure is reported; a failure after the first of two commits leaves the same row count as a clean run; the model is called once per document

### Stage 3 — resume and integrity

#### Step 3.1 — a job resumes from its last finished document (#8851)
- Behaviours: `foundations.library.job-resumes-by-document`
- Tests: test_a_job_resumes_from_its_last_finished_document_8623.py
- Files: `fichero-server/src/fichero_server/workflows/completion.py`, `fichero-server/src/fichero_server/workflows/checkpointer.py` (the `checkpoints` and `checkpoint_writes` tables hold the progress), `test_a_job_resumes_from_its_last_finished_document_8623.py` (in `fichero-server/tests/unit/workflows/`) (new)
- After: Step 2.6
- Done when: test_a_job_resumes_from_its_last_finished_document_8623 — a run killed after document 3 of 5 resumes by itself at document 4 after a restart, with 1 to 3 untouched

#### Step 3.2 — the integrity checks run in the nightly (#8853)
- Behaviours: `foundations.db.integrity-in-nightly`
- Tests: test_integrity_check_finds_a_planted_orphan_7209.py
- Files: `integrity.py` (in `fichero-server/src/fichero_server/db/`) (new; orphans, duplicate ids, parent cycles, moved from `_assert_tree_sound`), `fichero-server/tests/unit/api/test_basic_operations_audit_7209.py` (calls it), `scripts/gate` (one leg in verify-all, over the test-corpus library after the engine suite's writes), `test_integrity_check_finds_a_planted_orphan_7209.py` (in `fichero-server/tests/unit/db/`) (new)
- After: Step 1.3
- Done when: test_integrity_check_finds_a_planted_orphan_7209 — a planted orphan, a duplicate id and a cycle each fail the check; a clean library passes; the nightly gate lists the leg
