# Undo, the Trash and snapshots — Design Spec (#5242, #5243, #5246, #5658)

> Milestone: undo-trash-rollback
> Manual: docs/user-guide.md
> Status: APPROVED - 2026-12-06, reviewed by Fable, approved by the manager on the owner's delegation

The one spec for taking things back. It replaces seven files (see Prior art). Tags: [OK] built and tested ·
[PARTIAL] part built · [BROKEN] built and wrong · [MISSING] not built, still wanted.

## Intent (the design)

A researcher can take back a mistake at three sizes, and there is one way to do each.

1. **Undo** takes back my last step in this window. Every change to a project is a recorded action (the audited
   action layer, `harness/audited-action-layer.md`), and ⌘Z asks the engine to reverse the rows the step wrote. The
   engine refuses, in a sentence, when someone has changed the same thing since. This works and stays as it is; what
   is left is two older paths that do the same job beside it, and a few tests.
2. **The Trash** holds what I deleted. It is a folder in the sidebar, one per project, not a mode: it opens like any
   folder and adds two commands, Put Back and Empty Trash…. Empty Trash is the one step that cannot be undone, so it
   asks first and takes a snapshot first.
3. **Snapshots** are the safety against a bad edit or an AI run that went wrong: a copy of the project's database
   taken once a day and before any destructive step, listed in Settings, and restored whole. One model and one name.
   There are no per-item versions outside segments and no separate take-back for a run: Undo covers the step, a
   snapshot covers the day.

Where it lives. Engine: `fichero-server/src/fichero_server/api/routes/system/actions_registry.py` (the undo routes),
`fichero-server/src/fichero_server/actions/undo.py`, `fichero-server/src/fichero_server/api/routes/document/trash.py`,
`fichero-server/src/fichero_server/knowledge/trash_visibility.py`,
`fichero-server/src/fichero_server/db/storage_snapshots.py` and
`fichero-server/src/fichero_server/api/routes/system/storage.py`. App: `fichero/fichero/Models/UndoableChange.swift`,
`fichero/fichero/Models/ActionUndo.swift`, `fichero/fichero/Models/TrashStore.swift`,
`fichero/fichero/Views/Sidebar/Trash/SidebarTrashNode.swift`, `fichero/fichero/Models/BackupStore.swift` and
`fichero/fichero/Views/Settings/Snapshots/SnapshotsView.swift`.

Rules that hold everywhere and need no behaviour of their own: nothing empties the Trash by itself; a settings
switch is not an undo step; a restore is the library owner's alone; a project is repaired through the running app,
never by hand on its files.

## Prior art / best practices (don't invent from scratch)

- **The Mac.** Undo per window with a named Edit menu item (`UndoManager`); the Finder's Trash as a folder with Put
  Back and Empty Trash; Time Machine's dated snapshots restored whole. The app copies all three and invents nothing.
- **The audited action layer** (`harness/audited-action-layer.md`) owns the record, its chain and every action's
  inverse. This spec only says how a person reaches the inverse.
- **Segment versions** (`source/source-model.md`): a segment keeps its versions and can be restored to one. That is
  built, used and stays there. It is the only per-item history.
- **Moving between projects** (`source/moving-between-projects.md`) owns a move's Trash entry and its undo.
- **The old documents this spec replaces**, removed in the same commit: the six slice files beside this one in
  `safety/` (undo, trash, safety-net, the-record, run-take-back, versions-and-restore), the `ui/` spec named
  undo-everywhere, and the nine-stage draft that stood in this file (owner ruling of 2026-12-01, question 31: the
  safety specs fold into one current spec).

### What this review removed, and why

The seven files held 160 behaviours; about 115 were designs no code or test ever named. The grounding rule is that
what was never built and is not wanted is deleted, not carried.

- **Versions of every kind of thing** (`safety.history.*`, #5244): never built. Segments keep theirs (above). A
  snapshot is the way back for everything else.
- **Take back a run** (`safety.run.*`, #5245): never built. A run's wrong output is deleted like anything else, or
  the day's snapshot is restored.
- **The record as its own surface** (`safety.record.*`, #5247): the chain and its checks are the audited action
  layer's; a history list in the app was never built and is not planned here.
- **The safety net's design** (`safety.net.*`, #5246): replaced by the `safety.snapshot.*` behaviours below,
  written from the code. Library updates in two phases, data repairs as runs, an orphan list and a knowledge-graph
  reset were never built.
- **A Trash for every kind** (statements, entities, notes, runs, #2077): never built. Those deletes are recorded
  actions and Undo takes them back. The Trash holds library items: documents, folders and pages.
- **Accounts in undo** (mine only, the owner reverses anyone, viewers have no stack): a window's stack already holds
  only the steps made in it. The rest belongs to sharing.
- **Undo on iPhone and iPad**: left to the touch work (tier 7); no behaviour here.
- **Extras on built behaviours**: a history offer in a refusal, an index for the later-step check, a refused redo
  keeping its place, a note per file in Empty Trash's record, counts of pages apart from documents.

## What the person sees

- **Undo.** Edit › Undo and Redo, titled with the step ("Undo Move 3 Items"). Where: every project window.
  Empty: with no step, the item is disabled. Loading: while a change is on its way to the engine both items are
  disabled. Error: a refusal shows the engine's sentence on the window and changes nothing.
- **The Trash.** Where: the Trash row at the end of each project's section in the sidebar; it opens in the Library
  pane like any folder. Empty: "The Trash is empty" and Empty Trash… disabled. Loading: the folder view's own
  progress. Error: the folder view's own error line, with the engine's sentence.
- **Snapshots.** Where: Settings › Snapshots, for the open project. Empty: "No snapshots yet" with Take Snapshot.
  Loading: "Loading snapshots…". Error: "Couldn't load snapshots" with the engine's sentence. Restore asks first.
- **Acceptance.** Delete three pages, press ⌘Z and they are back; delete them again, open the Trash, see them in
  the same list as any folder, Put Back, and they are in their old folder; a snapshot dated today is in Settings
  without anyone having asked for it, and restoring yesterday's returns the project to yesterday.

## Behaviors

### Undo

- `undo.window` [OK] — ⌘Z in a window reverses that window's last step and only that window's; the Edit menu reads the key window's `WindowSteps` and nothing else outside typing and the image editor. Tests: `fichero/Tests/Unit/general/App/UndoRoutingPolicyTests.swift`, `fichero/Tests/Unit/general/Models/UndoableChangeTests.swift`.
- `undo.window.own-stack` [OK] — the window's stack is apart from typing: while a text field has focus ⌘Z is that field's own typing undo and never reaches a project step. Test: `fichero/Tests/Unit/general/App/WindowStepsTypingTests.swift`.
- `undo.window.in-flight` [OK] — while a change this window started waits for the engine, Undo and Redo are disabled, so a quick ⌘Z never takes back the step before it. Test: `fichero/Tests/Unit/general/Models/UndoableChangeTests.swift`.
- `undo.edit-menu.never-navigates` [OK] — going Back is not an undo; ⌘Z never changes what is shown. Test: `fichero/Tests/Unit/general/App/UndoRoutingPolicyTests.swift`.
- `undo.edit-menu` [OK] (#7260) — ⌘Z goes to exactly one place, in this order, and the item's title says which: a focused text field, the image editor's uncommitted steps, the key window's stack, or nothing (disabled). Built and tested (`fichero/Tests/Unit/general/App/UndoRoutingPolicyTests.swift`) except the image editor's Redo, which does nothing. Built: the image editor's Redo puts back the step ⌘Z dropped, and the menu item reads "Redo Edit" (`fichero/Tests/Unit/general/App/UndoRoutingPolicyTests.swift::testRedoRoutesInTheOrderTypingImageEditorWindowNothing`).
- `undo.naming.counts` [OK] — a step is named in a person's words and counts what it covers ("Undo Delete Note", "Undo Move 12 Pages"), never an action id. Test: `fichero/Tests/Unit/general/Models/UndoableChangeTests.swift`.
- `undo.batches` [OK] — a change to several things at once is one step, held as every row it wrote. Test: `fichero/Tests/Unit/general/Models/UndoableChangeTests.swift`.
- `undo.batches.whole` [OK] — a batch is reversed as one set by one engine call, all or none. Tests: `fichero/Tests/Unit/general/Models/ActionUndoTests.swift`, `fichero-server/tests/unit/api/test_action_undo.py`.
- `undo.typing.commit-is-one-step` [OK] — rows the engine answers again for the same edit are the step already on top, not a second step. Test: `fichero/Tests/Unit/general/Models/UndoableChangeTests.swift`.
- `undo.redo` [OK] — ⇧⌘Z reverses the rows the undo wrote, and undo, redo, undo walks the chain a row at a time. Test: `fichero/Tests/Unit/general/Models/ActionUndoTests.swift`.
- `undo.redo.new-step-clears` [OK] — a new step in a window ends that window's Redo. Test: `fichero/Tests/Unit/general/Models/UndoableChangeTests.swift`.
- `undo.redo.before-the-answer` [OK] — a redo pressed before the engine has answered the undo does nothing; it never guesses a row. Test: `fichero/Tests/Unit/general/Models/UndoableChangeTests.swift`.
- `undo.refusal` [OK] — a refused undo shows the engine's sentence; a "changed since" refusal leaves the step where it was, "already taken back" and "no longer in the history" drop it. Tests: `fichero/Tests/Unit/general/Models/UndoableChangeTests.swift`, `fichero-server/tests/unit/api/test_action_undo.py`.
- `undo.engine-restart` [OK] — after the engine restarts ⌘Z still reverses the window's steps: the rows are in the project's database and the step finds the live service when taken back. Test: `fichero/Tests/Unit/general/Models/UndoableChangeTests.swift`.
- `undo.steps-end` [PARTIAL] (#7256) — a window's steps end with the window, the project (closed) and the signed-in person; built and tested (`fichero/Tests/Unit/general/Models/UndoableChangeTests.swift`). Built: a restore from a snapshot ends them too: `BackupStore.restore` calls `WindowSteps.endSteps(forProject:)` with the restored project's path, and a refused restore leaves them (`fichero/Tests/Unit/general/Models/BackupStoreTests.swift`; written without a build, not yet run). Test (to run): Step 3.6 runs it on a build and records the result.
- `undo.settings-are-not-undone` [OK] — a settings switch is not put on the undo stack; switching it back is its undo, and the guard lists such routes as not undoable by design. Test: `fichero-server/tests/unit/scripts/test_check_undo_coverage.py`. Built note (#8071): the matrix and undo guards also scan `fichero/fichero-core/Sources`.
- `undo.one-path` [PARTIAL] (#5109) — every change a person starts registers ⌘Z through one helper (`UndoableChange`), and nothing else registers project steps. The helper is built; the guard that should hold the line (`scripts/check_undo_coverage.py`) measures routes with a comment near them, an axis the helper does not have. Built: the guard also fails on a Swift file other than `ActionUndo.swift` that files a step on an UndoManager itself (`local_undo_closures`; one known, the workflow canvas, #7254), tested in `fichero-server/tests/unit/scripts/test_check_undo_coverage.py`. Built: the guard also fails on a Swift file that invokes an audited action (`invokeAction`, or the generated method under it) and names neither `UndoableChange` nor `AuditedAction.run` (`action_calls_outside_the_helper`; four known, each with its reason: the App Intents, the AppleScript command, the image editor's Enhance and the training start), tested in the same file. The unit is the file: a call beside a registered one in the same file passes, and a service method that wraps another audited operation is not followed to its callers. Test (to write): the route-axis baseline falls as `harness/audited-action-layer.md` Step 1.7 lands (Step 2.4). Not built: the route axis is still there, 550 known gaps of 559 changing operations; `harness/audited-action-layer.md` builds its Step 1.7 (#7231) on that baseline.
- `undo.one-path.every-answer-names-its-row` [OK] (#7259) — every changing answer names the audit rows it wrote, in the `X-Fichero-Audit-Ids` header. The engine does (`fichero-server/tests/unit/api/test_answers_name_their_audit_rows.py`); the contract declares the header on only some operations, so the generated client cannot read it on the rest. Built: `answered_rows.declare_headers` declares `X-Fichero-Audit-Ids` and `X-Fichero-Audit-Ids-Omitted` on every 2xx answer of every changing operation, and the contract copies are regenerated (`fichero-server/tests/unit/api/test_answers_name_their_audit_rows.py::test_the_contract_declares_both_headers_on_every_changing_operation`).
- `undo.one-path.no-local-closures` [BROKEN] (#7254, #6552, Step 4.1) — no view registers an undo that writes through anything but the engine's undo route. Two still do: the canvas's card moves (`CanvasInteractionController+Undo.swift`, which ⌘Z never reaches) and the workflow canvas (`WorkflowCanvasView.swift`, which writes the whole earlier workflow back). Both move to the helper and the closures are deleted. Built: a card move, a group move and a resize save the layout through `CanvasLayoutStore.saveLayout(folderId:items:step:)`, which registers one window step named Move, Move N Cards or Resize on the engine's `canvas.layout.restore` inverse; `registerMoveUndo` and `registerResizeUndo` are deleted. Not built: the workflow canvas still registers `WorkflowUndoProxy` closures, because its save (`PUT /api/workflows/{id}`) writes no audit row; only the engine's `workflow.update` action does. Tests: `fichero/Tests/Unit/general/Views/Library/CanvasInteractionControllerTests.swift::dragIsOneMoveStep`, `::resizeIsOneStep`; `fichero-server/tests/unit/models/test_canvas_layout.py::test_canvas_layout_save_undo_restores_previous_rows`. Test (to write): `fichero/Tests/Unit/general/Models/WorkflowCanvasUndoBoundaryTests.swift` gains a case that a workflow edit is one window step taken back by the engine's undo route, and `check_undo_coverage` no longer lists the workflow canvas.
- `undo.one-path.workflow-save-is-audited` [GAP] (Step 3.1) — saving a workflow from the app writes an audit row (the `workflow.update` action) and names it in `X-Fichero-Audit-Ids`, so the engine's undo can reverse it. Today `PUT /api/workflows/{id}` writes none. Test (to write): test_workflow_save_is_audited.
- `undo.one-path.one-engine-door` [OK] (#7255) — the engine has one undo, `POST /api/actions/audit/undo`. Two older doors do the same job: `POST /api/kg/mutations/{id}/undo` (the mutation log; no caller but one MCP tool) and `POST /api/images/batch-apply/{batch_id}/undo`. The first is deleted; the second becomes the set undo over the rows the batch wrote. Built: both routes and the KG mutation MCP tool are deleted; `POST /api/images/batch-apply` names the rows it wrote in `X-Fichero-Audit-Ids` and the set undo takes them back; the cleanup sheet's Undo All sends each page's newest live `image.set_operations` row to `POST /api/actions/audit/undo`. Tests: `fichero-server/tests/unit/kg/test_mutations.py::test_the_mutation_log_has_no_undo_route`, `fichero-server/tests/unit/api/test_batch_image_apply.py::test_batch_crop_creates_one_child_per_image_and_undo_restores_all`, `fichero-server/tests/unit/api/test_image_batch_prepare.py::test_undo_on_the_batch_removes_every_step_it_added_and_only_those`.
- `safety.undo.a-set-is-undone-whole` [OK] — the engine reverses a set of rows in one request: newest first, one transaction, all or none; the answer names the rows the reversal wrote, and reversing those is the redo. Test: `fichero-server/tests/unit/api/test_action_undo.py`.
- `safety.undo.refuses-when-changed` [OK] — a step is reversed only while it is the newest live step on everything it touched; otherwise nothing is changed and the refusal says what changed. Test: `fichero-server/tests/unit/api/test_action_undo.py`.
- `safety.undo.version-is-the-second-lock` [OK] — where a thing carries a version (segments), a version that has moved refuses the reversal as "changed since". Test: `fichero-server/tests/unit/api/test_action_undo.py`.
- `safety.undo.refusal-loses-nothing` [OK] — a refused undo leaves the step unmarked; 404 and 409 answer a sentence, a reason and the row. Test: `fichero-server/tests/unit/api/test_action_undo.py`.
- `safety.undo.marked-inside-the-transaction` [OK] (#7258) — reversing a step and marking it reversed are one transaction (`fichero-server/tests/unit/api/test_action_undo.py`). Not pinned: two requests for one step at the same moment, where exactly one must succeed; the row is read before the write gate is taken. Built: of two requests for one step at the same moment exactly one succeeds and the other is refused `already-undone` (`fichero-server/tests/unit/api/test_action_undo.py::TestTwoUndosOfOneStep`).
- `safety.undo.agents-and-runs-are-not-in-my-stack` [OK] (#7258) — a step made by a run or an AI agent is never offered by my ⌘Z. It holds because only calls a person starts register on a window (`UndoableChange.swift`); no test says so. Built: `fichero/Tests/Unit/general/Models/UndoableChangeTests.swift` (`aChangeWithoutAWindowIsNotInAnyStack`) pins it; written, not yet run.
- `undo.command-line-and-agents` [OK] — the command line and the agent tools take a step back through the same engine route, named `undo` and `undo-set` on both. Test: `fichero-cli/tests/test_undo_command_names_5663.py`.

### The Trash

- `safety.trash.one-per-project` [OK] — every project has its own Trash, holding only that project's deleted items. Tests: `fichero-server/tests/unit/api/test_trash.py`, `fichero/Tests/Unit/general/Models/TrashStoreTests.swift`.
- `safety.trash.a-place-in-the-sidebar` [OK] — the Trash is a row named Trash at the end of each project's section of the sidebar, and its icon shows whether it is empty. Test: `fichero/Tests/Unit/general/Models/TrashStoreTests.swift`.
- `safety.trash.is-a-folder-in-the-sidebar` [OK] — the Trash row has a chevron on the leading edge like every folder while it holds something, and opens onto its top-level items (owner rulings of 2026-11-04 and 2026-11-11). Test: `fichero/Tests/Unit/general/Views/Sidebar/SidebarTrashNodeTests.swift`.
- `safety.trash.drop-to-trash` [OK] — dropping library items on a project's Trash row sends them there as one undoable step, the same action the Delete key sends. Test: `fichero/Tests/Unit/general/Views/Sidebar/SidebarDeleteTests.swift`.
- `safety.trash.one-delete-path` [OK] — the sidebar, the Library pane and Shortcuts send one `document.delete`; the unrecorded deletes are gone. Tests: `fichero-server/tests/unit/test_one_delete_path_to_the_trash_5243.py`, `fichero/Tests/Unit/general/Views/Sidebar/SidebarDeleteTests.swift`.
- `safety.trash.no-hard-delete-by-folder` [OK] — deleting a folder of workflows, searches or conversations deletes each through its own recorded action, so each has an undo. Test: `fichero-server/tests/unit/api/test_folder_delete_is_a_recorded_step_5243.py`.
- `safety.trash.listed-like-a-folder` [OK] (#7252) — the engine lists a Trash's top-level items in the shape the folder listing uses, with where from, when deleted, by whom and why, so one list view can show it. Today `GET /api/documents/trash` answers a shape of its own. Still wanted because the folder view cannot open the Trash without it. Built: `GET /api/documents/trash` answers `DocumentListResponse`'s envelope (`items`, `count`, `withheld`, plus `total`) whose rows are Documents carrying `deleted_at`, `deleted_by`, `from_where` and `why` (and `item_count`, the reason fields). `TrashStore` still reads it through its own entry type until Step 1.5. Test: `fichero-server/tests/unit/api/test_trash.py::TestTheListingIsTheFolderListingsShape`.
- `safety.trash.opens-like-any-folder` [PARTIAL] (#7253) — the Trash opens exactly like any folder: the same list, columns, selection, Reader and Inspector, read-only, plus Put Back and Empty Trash…. Today selecting it shows a custom pane (`TrashPane`, routed from `ContentView+Navigation.swift`) and the Preview has a second branch of its own. Both are deleted for the folder view; `TrashStore` stays the one store. Built: selecting a project's Trash shows the Library pane's folder list fed with `TrashStore.documents` (`ContentView.selectedDocuments`, which the Inspector reads too); while a Trash is open the pane is read-only (its context menu offers Put Back and Empty Trash… only; delete, rename, New Folder, Import and drops are refused), and a bar above the list carries Put Back, Empty Trash… and the engine's sentence; `TrashPane.swift` and its row type are deleted and `TrashStore` stays the one store. Tests: `fichero/Tests/Unit/general/Models/TrashStoreTests.swift` (`theListingFeedsTheFolderViewsDocuments`, `aTrashSelectionListsTheTrashsDocuments`, `putBackFollowsTheFinderRule`, `putBackFromTheTargetCallsTheStore`, `emptyTrashFromTheFolderViewAsksFirst`); written without a build, not yet run. Not built: the Reader on a Trash item was not checked; no test drives the pane's read-only gates (Test to write, Step 3.4); a search for a second Trash branch in the Preview (`git grep -n 'trashLibraryId\|\.trash\b'` under `fichero/fichero/Views/Preview`) finds none, so nothing there was deleted.
- `safety.trash.lists-what-and-why` [PARTIAL] (#7253) — the Trash lists each top-level deleted item once (a folder once, with its count), with when, by whom, where it was and why (deleted, or moved to another project). The engine answers all of it (`fichero-server/tests/unit/api/test_trash.py`); the list shows no columns for them. Test (to write): `fichero/Tests/Unit/general/Models/TrashStoreTests.swift` pins the four columns' values from the listing (Step 3.2).
- `safety.trash.delete-one-for-good` [PARTIAL] (#7253) — one item in the Trash can be deleted for good, from its context menu only, by Delete Immediately…, after the same question Empty Trash asks and the same snapshot first (owner ruling of 2026-12-06). Built in the custom pane, worded "Delete Permanently"; Step 3.3 carries it to the folder view's context menu under the new words. Test (to write): `fichero/Tests/Unit/general/Models/TrashStoreTests.swift` asserts the question, the snapshot-first call and the item's removal for Delete Immediately….
- `safety.trash.put-back` [PARTIAL] (#7257) — Put Back returns a thing to where it came from, with what was deleted with it, as one recorded step; when its old folder is in the Trash or gone it goes to Sources and the notice says so. The engine does this (`fichero-server/tests/unit/api/test_trash.py`); the window makes one call per item and registers no step, so ⌘Z does not take a Put Back back, and nothing can be dragged out of the Trash. Built: the window's Put Back of a selection is one named step on the window's stack, so ⌘Z takes it back (`fichero/Tests/Unit/general/Models/TrashStoreTests.swift`; written, not yet run). Built: `document.restore` takes `to_folder_id` with `doc_id` and puts the item in that folder, refusing a target that is missing, not a folder, in the Trash or inside the item (`fichero-server/tests/unit/api/test_trash.py::TestPutBack`, run); a drop of the Trash's items on a sidebar folder calls `TrashStore.putBack(_:into:steps:)`, the same one step (`putBackOntoAFolderIsTheSameStepWithThatFolder`, `onlyThisTrashsItemsAreDraggedOut`; written without a build, not yet run). Not built: no click-around test drives the drag. Test (to write): TrashUITests (Step 3.5).
- `safety.trash.every-read-leaves-it-out` [PARTIAL] (#5406) — a thing in the Trash appears in no list, count, search, graph or export. One seam hides it (`trash_visibility.py`) and a guardrail refuses a new read without it (`fichero-server/tests/unit/scripts/test_check_trash_seam_reads_5406.py`); 26 older reads are still listed in `scripts/check_trash_seam_reads_known_gaps.json`. Built: the artifact type list and the per-document artifact list leave a trashed document's artifacts out (`fichero-server/tests/unit/api/test_trash_hides_artifacts_5406.py::test_the_type_list_and_a_documents_artifact_list_leave_a_trashed_documents_artifacts_out`); the file now lists 23. Built: the graph metrics, the statements and the entities by language, and the similar statements leave out what rests only on the Trash; PageRank, communities, clustering, structural similarity and the graph's merge candidates are pinned against a trashed page and leave its entities out, because they rank the Trash-aware full graph (`fichero-server/tests/unit/api/test_trash_hides_library_wide_knowledge_reads_5406.py`); the guard cannot see that, so the five stay in the file, which now lists 19. Built: the alias map, the entity digest, the search metrics and an entity's inspector leave out what rests only on the Trash (same test file); the file now lists 15. Built: two reads that walk every document leave a trashed one out, the source list and the explained keyword search (`fichero-server/tests/unit/api/test_trash_hides_whole_library_document_walks_5406.py`). Built: a live folder's item columns leave out the rows of a page in the Trash under it (same test file); an item that is itself in the Trash keeps its own tree. Not built: 15 reads stay in the known list, in four slices (Steps 2.1, 3.7, 3.8, 3.9); Step 4.2 empties it. Test (to write): the known-gaps file is `{}` and `fichero-server/tests/unit/scripts/test_check_trash_seam_reads_5406.py` still passes.
- `safety.trash.dependants-go-with-their-source` [PARTIAL] (#5406) — while a document is in the Trash its statements, search entries, segments, artifacts, annotations and notes are hidden, not deleted; a statement resting on another source too stays. Built for the lists (`fichero-server/tests/unit/api/test_trash_hides_artifacts_5406.py`); the reads of one trashed document's artifacts still answer. Test (to write): test_trash_hides_document_inspector_reads_5406 (Step 2.1).
- `safety.trash.reads.segments-and-geo` [GAP] (Step 3.7) — a trashed document's segments list, statements by segment and geo list leave out its rows (`document/segments.py::list_document_segments`, `document/segment_readings.py::segment_statements`, `document/documents.py::list_document_geo`). Test (to write): test_trash_hides_segment_and_geo_reads_5406.
- `safety.trash.reads.status-and-integrity` [GAP] (Step 3.8) — the conversion status and the data integrity check leave out a trashed document's rows (`system/conversion.py::conversion_status`, `system/migrations.py::data_integrity_check`). Test (to write): test_trash_hides_status_reads_5406.
- `safety.trash.reads.ranking-is-pinned` [GAP] (Step 3.9) — the guard accepts a read that ranks the Trash-aware full graph when a test pins it, so the five graph reads (`pagerank`, `communities`, `clustering`, `similar`, `graph_candidates`) leave the known list. Test (to write): `fichero-server/tests/unit/scripts/test_check_trash_seam_reads_5406.py` gains the pinned-read case.
- `safety.trash.empty-says-what-will-go` [OK] — Empty Trash first says what will go, in numbers: items, notes, stored files and their size. Tests: `fichero/Tests/Unit/general/Models/TrashStoreTests.swift`, `fichero-server/tests/unit/api/test_empty_trash_removes_only_its_own_files_5243.py`.
- `safety.trash.empty-names-moved-items` [OK] — when the Trash holds items a move sent there, the question names them and says emptying makes those moves permanent; `GET /api/documents/trash/empty` answers it and changes nothing. Tests: `fichero-server/tests/unit/api/test_trash.py`, `fichero/Tests/Unit/general/Models/TrashStoreTests.swift`.
- `safety.trash.empty-is-one-step` [OK] — Empty Trash is one recorded action over everything in the Trash, snapshot first, refused if the snapshot cannot be made (`POST /api/documents/trash/empty`). Test: `fichero-server/tests/unit/api/test_trash.py`.
- `safety.trash.empty-removes-everything-and-only-that` [OK] — emptying removes the rows, what rests only on them and the trashed documents' own stored files; never a linked original, never a file a live document shares. Test: `fichero-server/tests/unit/api/test_empty_trash_removes_only_its_own_files_5243.py`.
- `safety.trash.who-may-empty` [OK] — whoever could delete a thing may put it back; only the library's owner empties the Trash when accounts are on. Test: `fichero-server/tests/unit/security/test_only_the_owner_empties_the_trash_5243.py`.
- `safety.trash.command-line-and-agents` [OK] — listing the Trash, Put Back and Empty Trash are generated for the command line and the agent tools from the same routes. Test: `fichero-cli/tests/test_cli_dispatch.py`.

### Snapshots

- `safety.snapshot.holds-the-database` [OK] — a snapshot is a copy of the project's database and its search vectors, with the project's own models; the page images and originals are not in it. Tests: `fichero-server/tests/unit/db/test_storage_snapshots.py`, `fichero-server/tests/unit/db/test_snapshot_keeps_project_models.py`. The scheduler's registry read reuses the one open connection (`engine.idle-no-repeat-migrations`, #8468); a missing library is skipped without being opened (#8413). Built (#8291): the snapshot poll default is 300 s and reads the registry through the one open connection; test `fichero-server/tests/unit/db/test_storage_snapshots.py::test_scheduled_ticks_read_the_registry_through_the_managers_instance`.
- `safety.snapshot.taken-while-open` [OK] — a snapshot is taken while the project is open and in use. Test: `fichero-server/tests/unit/db/test_snapshot_while_library_is_open.py`.
- `safety.snapshot.keeps-the-newest` [OK] — the newest ten are kept and older ones removed; a pinned snapshot is never removed. Ten is fixed: there is no setting for it (owner ruling of 2026-12-06). Test: `fichero-server/tests/unit/db/test_storage_snapshots.py`.
- `safety.snapshot.before-a-destructive-step` [OK] (#5858) — Empty Trash and a permanent delete take a snapshot first and are refused when none can be made. A permanent delete answers 503 "no snapshot could be taken" when a write is open, because the copy's checkpoint meets the transaction; the test is marked a known failure (`fichero-server/tests/unit/api/test_routes_documents.py`). Built: f3e804792d dropped that mark, and a permanent delete with a write open answers 204 (`fichero-server/tests/unit/api/test_routes_documents.py::TestRestoreAndPurgeDocument::test_purge_hard_deletes_document_and_kg_rows`); Empty Trash takes one snapshot first and does nothing without one (`fichero-server/tests/unit/api/test_trash.py::test_empty_is_one_recorded_step_after_one_snapshot`, `::test_no_snapshot_no_empty`); a snapshot that cannot be taken refuses the step (`fichero-server/tests/unit/db/test_snapshot_while_library_is_open.py::test_it_raises_when_no_snapshot_can_be_taken`).
- `safety.snapshot.daily` [OK] (#7250) — every open project gets one snapshot a day without anyone asking; a day with no change takes none. The loop exists (`run_due_scheduled_snapshots`, `periodic_snapshot_loop`) and has never run: a project's interval defaults to 0 and no route, window, command or tool sets it. This is why snapshots looked as if they were never hooked up. Built: the interval now defaults to 86400 seconds, a stored interval of 0 or less counts as daily, every known project is covered, and a project is skipped when its database file was not written after its latest snapshot (a write within 60 seconds after it is not counted, because the snapshot's own checkpoint touches the file). Test: `fichero-server/tests/unit/db/test_storage_snapshots.py`.
- `safety.snapshot.one-name` [OK] (#7251) — the word is snapshot, everywhere. The Settings tab is named Snapshots and its sentences say backup ("Restore this backup?", "No backups yet"); it does not say why a snapshot was taken or when the next daily one is due. Built: the Settings › Snapshots sentences say snapshot; each row says Daily, Before a destructive step or By hand, from the snapshot's reason text; the head says when the next daily one is due (a day after the newest snapshot). Test: `fichero/Tests/Unit/general/Models/BackupStoreTests.swift`.
- `safety.snapshot.listed-and-restored-in-settings` [OK] — Settings › Snapshots lists the open project's snapshots and takes, pins, deletes and restores one, asking before a restore. The engine's restore is the owner's alone, is recorded before and after, and stops running jobs first. Tests: `fichero/Tests/Unit/general/Models/BackupStoreTests.swift`, `fichero-server/tests/unit/db/test_storage_snapshots.py`.
- `safety.net.restore-stops-the-workers-first` [OK] — before a restore every running job is stopped, and the note says how many. Test: `fichero-server/tests/unit/execution/test_stop_everything_before_a_restore_5246.py`.
- `safety.snapshot.restore-can-be-taken-back` [OK] (#7256) — a restore first takes a snapshot of now, so going back is one more restore. Today it moves the current files aside as `.pre-restore-<time>`, which nothing lists, restores or removes: a second keep-a-copy mechanism beside snapshots. It is deleted. Built: `restore_snapshot` takes a snapshot with reason "before restoring" first and returns its id as `before_restore_snapshot_id`; the `.pre-restore` set-aside is gone (the current files are held under temporary names only during the swap, to undo a failed one, and deleted after). Tested in `fichero-server/tests/unit/db/test_storage_snapshots.py`.

## Build order

What is broken comes first, and each of those steps keeps one path and deletes the other. No step adds a second way
to do something that exists.

Steps other tier 1 specs own, left out here: the record's chain and each action's inverse
(`harness/audited-action-layer.md`); a move's Trash entry and its undo (`source/moving-between-projects.md`, #5657);
segment versions (`source/source-model.md`); the sidebar delete that also removed the parent folder (`ui/sidebar-crud.md`,
#6175); a page trashed while a run reads it (`ui/activity-pane.md`, #6232).

### Stage 1 — Fix what is broken

#### Step 1.1 — A destructive step gets its snapshot while a write is open (#5858)
- Behaviours: `safety.snapshot.before-a-destructive-step`
- Tests: fichero-server/tests/unit/api/test_routes_documents.py, fichero-server/tests/unit/db/test_a_snapshot_waits_for_a_write.py
- Size: S

#### Step 1.2 — The daily snapshot runs (#7250)
- Behaviours: `safety.snapshot.daily`
- Tests: fichero-server/tests/unit/db/test_storage_snapshots.py
- Depends on: 1.1
- Size: M

#### Step 1.3 — Settings says snapshot, and shows the daily ones (#7251)
- Behaviours: `safety.snapshot.one-name`
- Tests: fichero/Tests/Unit/general/Models/BackupStoreTests.swift
- Depends on: 1.2
- Size: S

#### Step 1.4 — The engine lists the Trash in the folder listing's shape (#7252)
- Behaviours: `safety.trash.listed-like-a-folder`
- Tests: fichero-server/tests/unit/api/test_trash.py
- Size: M

#### Step 1.5 — The Trash opens like any folder; the custom pane is deleted (#7253)
- Behaviours: `safety.trash.listed-like-a-folder`
- Tests: fichero/Tests/Unit/general/Models/TrashStoreTests.swift, fichero/Tests/Unit/general/Views/Sidebar/SidebarTrashNodeTests.swift
- Note: built and landed; the three behaviours it left half built are Steps 3.2, 3.3 and 3.4.
- Depends on: 1.4
- Size: M

#### Step 1.6 — One undo path in the windows: the canvas and the workflow canvas (#7254)
- Behaviours: `undo.batches`
- Tests: fichero/Tests/Unit/general/Models/UndoableChangeTests.swift, fichero/Tests/Unit/general/Models/WorkflowCanvasUndoBoundaryTests.swift
- Note: the canvas card moves landed; the workflow canvas is Steps 3.1 and 4.1.
- Size: M

#### Step 1.7 — One undo door in the engine (#7255)
- Behaviours: `undo.one-path.one-engine-door`
- Tests: fichero-server/tests/unit/api/test_action_undo.py, fichero-mcp/tests/test_mcp_generated.py
- Size: M

#### Step 1.8 — A restore takes a snapshot of now; the set-aside copy is deleted (#7256)
- Behaviours: `safety.snapshot.restore-can-be-taken-back`
- Tests: fichero-server/tests/unit/db/test_storage_snapshots.py, fichero/Tests/Unit/general/Models/UndoableChangeTests.swift
- Depends on: 1.1
- Size: M

### Stage 2 — Finish what is half built

#### Step 2.1 — Every read leaves the Trash out (#5406)
- Behaviours: `safety.trash.dependants-go-with-their-source`
- Files: fichero-server/src/fichero_server/api/routes/document/inspector.py, fichero-server/src/fichero_server/api/routes/system/views.py, scripts/check_trash_seam_reads_known_gaps.json
- Tests: test_trash_hides_document_inspector_reads_5406, fichero-server/tests/unit/scripts/test_check_trash_seam_reads_5406.py
- Done when: test_trash_hides_document_inspector_reads_5406.py passes and the five inspector.py and views.py entries are out of the known list
- Size: S

#### Step 2.2 — Put Back of a selection is one step (#7257)
- Behaviours: `safety.trash.empty-is-one-step`
- Tests: fichero/Tests/Unit/general/Models/TrashStoreTests.swift
- Depends on: 1.5
- Note: the one-step Put Back landed; the drag's click-around test is Step 3.5.
- Size: S

#### Step 2.3 — Undo's two unpinned rules get their tests (#7258)
- Behaviours: `safety.undo.marked-inside-the-transaction`, `safety.undo.agents-and-runs-are-not-in-my-stack`
- Tests: fichero-server/tests/unit/api/test_action_undo.py, fichero/Tests/Unit/general/Models/UndoableChangeTests.swift
- Size: S

#### Step 2.4 — The undo guard measures the helper (#5109)
- Behaviours: `undo.one-path`
- Files: scripts/check_undo_coverage.py, scripts/check_undo_coverage_known_gaps.json
- After: audited-action-layer Step 1.7 (#7231)
- Tests: fichero-server/tests/unit/scripts/test_check_undo_coverage.py
- Done when: the route-axis baseline is below its 550 known gaps by what #7231 lands, and the guard's own tests pass
- Depends on: 1.6
- Size: S

#### Step 2.5 — Every changing answer names its rows in the contract (#7259)
- Behaviours: `undo.one-path.every-answer-names-its-row`
- Tests: fichero-server/tests/unit/api/test_answers_name_their_audit_rows.py
- Size: M

#### Step 2.6 — The image editor has Redo (#7260)
- Behaviours: `undo.edit-menu`
- Tests: fichero/Tests/Unit/general/App/UndoRoutingPolicyTests.swift
- Size: S

### Stage 3 — Finish what is half built, in small parallel steps

Wave 3 steps touch different files and run side by side; wave 4 steps wait on a wave 3 step.

#### Step 3.1 — Saving a workflow writes an audit row
- Behaviours: `undo.one-path.workflow-save-is-audited`
- Files: fichero-server/src/fichero_server/api/routes/workflow/workflows.py
- Tests: test_workflow_save_is_audited
- Done when: test_workflow_save_is_audited.py passes and undoing the answer's audit rows restores the earlier workflow
- Size: S

#### Step 3.2 — The Trash list shows when, by whom, where from and why
- Behaviours: `safety.trash.lists-what-and-why`
- Files: fichero/fichero/Views/Library/LibraryView+ContentBranches.swift, fichero/fichero/Models/TrashStore.swift
- Tests: fichero/Tests/Unit/general/Models/TrashStoreTests.swift
- Done when: TrashStoreTests pins the four columns' values from a listing
- Size: S

#### Step 3.3 — Delete Immediately… in the folder view's context menu
- Behaviours: `safety.trash.delete-one-for-good`
- Files: fichero/fichero/App/Menus/FocusedCommands/FocusedCommandButtons+Trash.swift
- Tests: fichero/Tests/Unit/general/Models/TrashStoreTests.swift
- Done when: TrashStoreTests asserts the question, the snapshot-first call and the removal, and the menu reads Delete Immediately…
- Size: S

#### Step 3.4 — The Trash folder view is read-only, and its Reader opens
- Behaviours: `safety.trash.opens-like-any-folder`
- Files: LibraryTrashReadOnlyTests
- Tests: LibraryTrashReadOnlyTests
- Done when: the test drives delete, rename, New Folder, Import and drop on an open Trash and each is refused, and a Trash item opens in the Reader
- Size: S

#### Step 3.5 — Click-around: drag from the Trash to a folder
- Behaviours: `safety.trash.put-back`
- Files: TrashUITests
- Tests: TrashUITests
- Done when: TrashUITests deletes a page, opens the Trash, drags it onto a folder and finds it there
- Size: S

#### Step 3.6 — Run the Swift tests written without a build
- Behaviours: `undo.steps-end`
- Files: fichero/Tests/Unit/general/Models/BackupStoreTests.swift, fichero/Tests/Unit/general/Models/UndoableChangeTests.swift
- Tests: fichero/Tests/Unit/general/Models/BackupStoreTests.swift, fichero/Tests/Unit/general/Models/UndoableChangeTests.swift, fichero/Tests/Unit/general/Models/TrashStoreTests.swift
- Done when: BackupStoreTests, UndoableChangeTests and TrashStoreTests pass on a build; failures are fixed in the same step
- Size: S

#### Step 3.7 — Segment and geo reads leave out a trashed document
- Behaviours: `safety.trash.reads.segments-and-geo`
- Files: fichero-server/src/fichero_server/api/routes/document/segments.py, fichero-server/src/fichero_server/api/routes/document/segment_readings.py, fichero-server/src/fichero_server/api/routes/document/documents.py
- Tests: test_trash_hides_segment_and_geo_reads_5406
- Done when: the test passes and the three entries are out of the known list
- Size: S

#### Step 3.8 — Status and integrity reads leave out a trashed document
- Behaviours: `safety.trash.reads.status-and-integrity`
- Files: fichero-server/src/fichero_server/api/routes/system/conversion.py, fichero-server/src/fichero_server/api/routes/system/migrations.py
- Tests: test_trash_hides_status_reads_5406
- Done when: the test passes and the two entries are out of the known list
- Size: S

#### Step 3.9 — The guard accepts a pinned ranking read
- Behaviours: `safety.trash.reads.ranking-is-pinned`
- Files: scripts/check_trash_seam_reads.py
- Tests: fichero-server/tests/unit/scripts/test_check_trash_seam_reads_5406.py
- Done when: the guard test passes with the pinned-read case and the five graph entries are out of the known list
- Size: S

### Stage 4 — Close the loops

#### Step 4.1 — The workflow canvas registers its step through the helper
- Behaviours: `undo.one-path.no-local-closures`
- Files: fichero/fichero/Views/Workflow/Canvas/WorkflowCanvasView.swift, fichero/fichero/Views/Workflow/Editor/WorkflowEditor.swift
- After: Step 3.1
- Tests: fichero/Tests/Unit/general/Models/WorkflowCanvasUndoBoundaryTests.swift
- Done when: WorkflowUndoProxy is deleted, a workflow edit is one window step the engine's undo reverses, and check_undo_coverage lists no local closure
- Size: M

#### Step 4.2 — The Trash read guard has no known gaps
- Behaviours: `safety.trash.every-read-leaves-it-out`
- Files: scripts/check_trash_seam_reads_known_gaps.json
- After: Step 2.1, Step 3.7, Step 3.8, Step 3.9
- Tests: fichero-server/tests/unit/scripts/test_check_trash_seam_reads_5406.py
- Done when: the known-gaps file is empty and the guard passes
- Size: S

## Test matrix

| Leg | This surface? | Pins | File |
|-----|---------------|------|------|
| Pure rule (Swift) | y | the window's stack, routing, names, refusals; the Trash store; the snapshot store | `fichero/Tests/Unit/general/Models/UndoableChangeTests.swift`, `fichero/Tests/Unit/general/App/UndoRoutingPolicyTests.swift`, `fichero/Tests/Unit/general/Models/TrashStoreTests.swift`, `fichero/Tests/Unit/general/Models/BackupStoreTests.swift` |
| Availability (Swift) | y | the Trash row and its drop in every project's section | `fichero/Tests/Unit/general/Views/Sidebar/SidebarTrashNodeTests.swift`, `fichero/Tests/Unit/general/Views/Sidebar/SidebarDeleteTests.swift` |
| Backend (pytest) | y | the set undo and its refusals; the Trash routes; snapshots, retention, restore | `fichero-server/tests/unit/api/test_action_undo.py`, `fichero-server/tests/unit/api/test_trash.py`, `fichero-server/tests/unit/db/test_storage_snapshots.py` |
| MCP | y | the generated tools; the mutation-log undo tool leaves with Step 1.7 | `fichero-mcp/tests/test_mcp_generated.py` |
| CLI | y | the undo command names its step; the Trash commands dispatch | `fichero-cli/tests/test_undo_command_names_5663.py`, `fichero-cli/tests/test_cli_dispatch.py` |
| Click-around (XCUITest, Mac) | y, with Step 1.5 | delete, ⌘Z, open the Trash as a folder, Put Back | `fichero/Tests/UI/mac` |
| iPhone (iOS) | n | tier 7 touch work | - |
| iPad | n | tier 7 touch work | - |
| Load (#4634) | y, with Step 1.2 | a daily snapshot of a large project does not hold a write for more than the wait | `fichero-server/tests/unit/db/test_a_snapshot_waits_for_a_write.py` |

## Documentation matrix

| Audience | Doc leg | This feature? | Lives in |
|----------|---------|---------------|----------|
| User | user manual | y | `docs/user-guide.md`, "Undo and the Trash"; a paragraph on snapshots joins it with Step 1.3 |
| Contributor | developer docs | y | this spec |
| AI / agent | MCP tool description | y | generated from the routes |
| Scripter | CLI `--help` | y | generated from the routes |
| Reference | capability reference | y | generated |

## Accessibility identifiers

The Trash keeps the sidebar row's and the folder view's identifiers; Step 1.5 adds none of its own beyond the two
commands (`trash.put-back`, `trash.empty`) and the context menu's `trash.delete-immediately`. Settings › Snapshots keeps its row and button identifiers; Step 1.3
changes words only.

## Decisions

- 2026-12-01 owner: The tier 1 engine milestones are approved in intent: observable-data-layer, audited-action-layer, engine-startup-lifecycle, importer, undo-trash-rollback. undo-trash-rollback folds the safety specs into one current spec. (moved from the master plan of 2026-11-28, §0.1 (Q31), #8514)
- 2026-12-27 manager: the route axis of `check_undo_coverage` (550 known gaps) belongs to `harness/audited-action-layer.md` Step 1.7 (#7231); Step 2.4 waits on it and does not rebuild it here.
- 2026-12-27 manager: the 15 Trash-read gaps are four small slices by file, each with its own behaviour, so workers run them in parallel; Step 4.2 empties the known list last.
- 2026-12-27 manager: Swift tests written without a build do not make a behaviour [OK]; `undo.steps-end` and `safety.trash.put-back` stay [PARTIAL] until Step 3.6 runs them on a build.

## Open questions for the creative director

None open.

Answered and folded into the behaviours above (owner, 2026-12-06): one item in the Trash can be deleted for good, from
the context menu only, as Delete Immediately…, with Empty Trash's question and snapshot (`safety.trash.delete-one-for-good`,
Step 1.5); the newest ten snapshots are kept and there is no setting (`safety.snapshot.keeps-the-newest`).
