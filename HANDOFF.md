# Handoff: step 1.6 (#6552, #7254)

Branch lane-undo-trash-rollback. Step 1.5 (#7253) is WAITING (no commits; see earlier message). Nothing can be compiled here; the train builds Swift.

## Done (one commit, Swift only, uncompiled)
- Engine needed no change: `canvas.layout.save` is already `undoable` with inverse `canvas.layout.restore`; `AuditedAction`/`UndoableChange.invoke` already run it (Sort uses it).
- `CanvasLayoutStore`: new `actions: ActionsService?` (LibraryManager passes `actionsService`), `saveLayout(folderId:items:step:)` (optimistic publish, `UndoableChange.invoke`, rollback, skipped-count error), `CanvasLayoutStep` (+ `moveName(cards:)`).
- `CanvasLayoutPersisting` gets the `step:` requirement with a default forwarding to the plain save (existing test fakes still compile).
- `CanvasInteractionController`: `windowSteps`, `persistSingleRow(stepName:)`; endDrag/flushActiveDrag name "Move" only when the card ended elsewhere; `moveItem` "Move"; `resizeItem` "Resize". `registerMoveUndo` / `registerResizeUndo` and their call sites (2D, 3D, Resize) deleted; both scene views read `@Environment(WindowSteps.self)` and set `controller.windowSteps`; `saveGroupMove` saves with a step ("Move 3 Cards").
- `CanvasSelectionVisualGuardTests.resizeIsUndoable` rewritten.

## Not done
1. App test that a drag registers ONE window step with the right name (add a spy store in CanvasInteractionControllerTests recording `step`; also a `CanvasLayoutStore` test with a fake `ActionsService` if one exists).
2. Spec: `undo.one-path.no-local-closures` and `library.canvas.a-move-is-one-undo` Built notes in docs/contributor_manual/specs/safety/undo-trash-rollback.md (separate commit, trailer `Behaviour:`); state only what the code does.
3. WorkflowCanvasView / WorkflowEditor (`WorkflowUndoProxy`, `registerUndo`, `editorUndoProxy`): the canvas edits the in-memory `editingWorkflow`, autosaved after 300 ms through `saveWorkflow()`. Engine actions `workflow.update` / `workflow.patch` exist; check whether the save route's answer names an audit row, then register it with `UndoableChange.register` and delete `WorkflowUndoProxy`. If the save is not audited per edit, list that route here and say DONE with that residue (manager's instruction). `WorkflowCanvasUndoBoundaryTests` asserts the UndoManager wiring and must change with it.
4. Arrange-board saves (`arrangeBoard`, 2D line ~651, 3D ~450) still use the plain PUT: no step; out of this brief.
5. Commit with `Part of #6552`/`Part of #7254` then `Fixes` on the last; trailer `Written-By: Claude Sonnet 5.5 using Claude Code using Fichero Builder`, no Co-Authored-By. Rebase onto origin/<land branch> before DONE.

## Notes
- Hook refuses `cd` into /Volumes/... paths now; use /Users/Shared/fichero-worker/wt-undo-trash-rollback.
