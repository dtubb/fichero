# Handoff: bug-7337 and models-providers-1 on lane-app-bugs

## Items
- #7337 done. Fix 9043110-era commits: every HSplitView child has min/ideal/max width (ProvidersView, MCPServersView, ScheduleEditorView, TriggerEditorView, WorkflowDiagramPreview); provider captions/errors wrap. Spec line `models.providers.key-entry-never-relayouts` (Spec-change trailer on its Test clause edit).
- Reviewer finding 1 fixed (f442da745e): `ProvidersView(selected:)` init; `ProviderDetailSplitLayoutTests` drives the real ProvidersView. Never seen failing on the base (workers cannot build): the manager should run it on base and head.
- #6588 partial: long-page layout test of `ModelsProviderPage` added (1115dca908), spec updated (883233f4f2).

## Left (WAITING on acceptance text for new sidebar rows)
- Spend on the provider page; sidebar rows for defaults, downloads, clusters; deleting old ProvidersView/AISettingsView provider code; `settingsHasOnlyTheLink` test.
- No test covers the frame changes in MCPServersView, ScheduleEditorView, TriggerEditorView, WorkflowDiagramPreview.

## Commands run
- Guards via precheck: last red was root HANDOFF.md placement; this file is requested by the loop and may be flagged again, remove it in a final commit if so.
- Swift tests: none run.

## Do not
- Do not amend, squash or push; do not rebase onto main (land branch is origin/integration).
- Rebase with `-i` needs GIT_SEQUENCE_EDITOR; plain `rebase -f` ignores it.
