# Handoff: audited-action-layer, generation 4 -> 5

## State
- Branch lane-audited-action-layer, head 5586ee6959 (test(actions): drop moves are audited and undoable; artifact.move is not built yet, #3707) before this commit.
- Generation 4 started no step: the brief again named no step text (a headless worker cannot ask for it). It printed `WAITING` once.
- Two uncommitted, UNRUN edits sit in the worktree, not in this commit. They look like the start of #3707 (the last commit says artifact.move is not built yet):
  - `fichero-server/src/fichero_server/api/routes/document/artifacts.py` (+35): adds `ArtifactMoveActionParams` and an `@action("artifact.move", ...)` (`_action_move_artifact`), undoable via `_invert_artifact_to_restore`. Sets `artifact.document_id`, saves, ChangeSpec with both documents. Not verified: whether `_invert_artifact_to_restore` restores `document_id`, and whether the action registry and the CLI/MCP mutating-operation guard (commit 010afc6642) need the new action listed.
  - `fichero-server/tests/unit/api/test_action_layer_batch3.py` (1 line): `Annotation(document_id=a.id, kind="highlight")` in the annotation.relink drop-move test. Unknown whether `kind` is required by the model.
- Scratch notes `/Users/Shared/fichero-worker/audited-action-layer/mine.md` are from step 1.2 (#7228) and old. Their open item is a ruling that retired MutationLog tests may be deleted.

## Next
1. If the brief carries step text, follow it. If it is #3707, run `test_action_layer_batch3.py` (class TestDropMovesAreAuditedAndUndoable) alone in the foreground, confirm the artifact.move case failed before the artifact.py edit, then make it pass, and commit the two edits as separate commits (action, then test).
2. If there is still no step text, write `WAITING: no step text` and stop; do not guess.
3. Rebase onto the land branch the brief names before any DONE.

## Do not
Push, stash, run the Xcode build, delete tests without a ruling, hand-edit generated files, commit the two edits above without running their tests.
