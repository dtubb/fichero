# Foundations — the basic operations in every layer — Design Spec (#7209)

> Milestone: foundations
> Manual: TBD — no user-manual section: this spec holds the contract the source model builds on, and changes nothing a person sees.

> **Status: DRAFT.** Owner direction 2026-12-03 (#7209): before building upward from the source model, the layers below
> it must be sound. Tags: [OK] built and a test holds it · [PARTIAL] built, held only in part · [MISSING] not built.

## Intent

A basic operation (create, rename, duplicate, delete, put back, move, copy, import, open, undo, search, select) does
the same thing in every layer it passes through: the engine route, the database row, the generated client and the app
action. This spec is the audit of that, and the contract the source model builds on. The engine and database cells are
run by `fichero-server/tests/unit/api/test_foundation_basic_operations_7209.py` against a temp library, through the
routes the app sends (`POST /api/actions/invoke`, `POST /api/actions/audit/undo`, `POST /api/documents/{id}/restore`).

## Behaviors

- `foundations.engine.create` [OK] — `document.create` writes one row under its parent; Undo removes it. Test: `fichero-server/tests/unit/api/test_foundation_basic_operations_7209.py::test_create_makes_a_row_under_its_parent_and_undo_removes_it`.
- `foundations.engine.rename` [OK] — `document.update` with a name changes the name and nothing else (parent and order stay); Undo restores the old name. Test: `fichero-server/tests/unit/api/test_foundation_basic_operations_7209.py::test_rename_changes_the_name_only_and_undo_restores_it`.
- `foundations.engine.duplicate` [OK] — `document.duplicate` deep-copies beside the original and leaves the original's children alone; Undo removes the copy. Test: `fichero-server/tests/unit/api/test_foundation_basic_operations_7209.py::test_duplicate_deep_copies_beside_the_original_and_undo_removes_the_copy`.
- `foundations.engine.delete-and-put-back` [OK] — `document.delete` trashes the subtree; `POST /{id}/restore` and Undo each return all of it. Test: `fichero-server/tests/unit/api/test_foundation_basic_operations_7209.py::test_delete_trashes_the_subtree_put_back_and_undo_return_it`.
- `foundations.engine.move` [OK] — `document.move` changes the parent only; Undo returns it; a move into the item's own subtree is refused and changes nothing. Test: `fichero-server/tests/unit/api/test_foundation_basic_operations_7209.py::test_move_changes_the_parent_only_and_undo_returns_it`, `fichero-server/tests/unit/api/test_foundation_basic_operations_7209.py::test_move_into_its_own_subtree_is_refused_and_changes_nothing`.
- `foundations.engine.import` [OK] — `POST /api/documents/import` makes one document under the named parent. Test: `fichero-server/tests/unit/api/test_foundation_basic_operations_7209.py::test_import_of_a_file_makes_one_document_under_the_parent`.
- `foundations.engine.open` [OK] — a row and its children (in order) are read by id; a missing id answers 404. Test: `fichero-server/tests/unit/api/test_foundation_basic_operations_7209.py::test_open_reads_the_row_and_its_children_in_order`, `fichero-server/tests/unit/api/test_foundation_basic_operations_7209.py::test_open_a_missing_id_is_404`.
- `foundations.engine.search` [OK] — an empty query lists recent documents and a named query answers 200. Test: `fichero-server/tests/unit/api/test_foundation_basic_operations_7209.py::test_search_with_an_empty_query_lists_recent_and_a_named_query_answers`.
- `foundations.db.tree-sound` [OK] — after a run of every operation above there is no orphan `parent_id`, no duplicate id and no parent cycle. Test: `fichero-server/tests/unit/api/test_foundation_basic_operations_7209.py::test_a_run_of_every_basic_operation_leaves_no_orphan_duplicate_id_or_cycle`.
- `foundations.db.wal-replay` [OK] — rows written before an unclean exit are present after the WAL replays, and an indexed lookup finds them (#5644). Test: `fichero-server/tests/unit/api/test_foundation_basic_operations_7209.py::test_rows_written_before_an_unclean_exit_are_there_and_indexed_after_the_wal_replays`.
- `foundations.db.nightly` [OK] — the two lines above live in the engine suite, which the nightly gate (`scripts/gate verify-all`) runs whole. Test: `fichero-server/tests/unit/api/test_foundation_basic_operations_7209.py::test_a_run_of_every_basic_operation_leaves_no_orphan_duplicate_id_or_cycle`.
- `foundations.app.rename-and-move-in-sidebar` [MISSING] — rename and drag-to-move in the sidebar work (#7204, lane sidebar-move; its fixes are not repeated here).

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
| copy (`document.copy_into_project`) | tested elsewhere (`test_a_copy_leaves_the_source_alone_5906`, `test_pages_in_icloud_5669`), not in this file | untested here | untested | not run |
| import | tested, works | tested, works | untested | not run |
| open | tested, works | tested, works | untested | not run |
| undo | tested, works (each operation above) | tested, works | untested | not run |
| search | tested (answers 200 for an empty and a named query; ranking not asserted) | untested | untested | not run |
| select | no engine operation | n/a | n/a | not run (unit tests exist) |

Broken cells and where they are filed: sidebar rename and move are #7204 (not duplicated here). The generated-client
column is untested: the route set is held current by `check_openapi_route_set_current.py`, but no test calls an
operation through the generated Swift client. The app column needs a GUI runner (#7205). Both are left for the
manager to file as issues, because this worker cannot reach GitHub.

## Test matrix

| Behavior ids | Test |
|---|---|
| `foundations.engine.*` | `test_foundation_basic_operations_7209.py` (the first ten tests) |
| `foundations.db.tree-sound`, `foundations.db.wal-replay` | `test_foundation_basic_operations_7209.py` (the last two) |
