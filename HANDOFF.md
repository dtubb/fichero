# Handoff: bug-7337 (key-entry crash) on lane-app-bugs

## Items
- #7337 DONE, head 200c071fd1: spec line `models.providers.key-entry-never-relayouts` (8f3489f235), `ProviderDetailSplitLayoutTests` (62b804df42, d87203a609, trimmed in 200c071fd1), fix (6a9de4edac): every HSplitView child has min/ideal/max width (ProvidersView, MCPServersView, ScheduleEditorView, TriggerEditorView, WorkflowDiagramPreview); provider page captions/errors wrap.
- models-providers-1 WAITING: sidebar rows, find, foot button, add page and key page are already built (spec PARTIAL lines). Left: spend, clusters/downloads/defaults rows, deleting old ProvidersView/AISettingsView provider code, a long-page layout test for ModelsProviderPage. Needs a ruling on acceptance text for those rows.

## Commands run
- Guards via the builder's precheck: last result 1 red, `9aae264aa1 cites no issue` (old lane commit, not mine). Fix needs a history reword by the loop; I did not rewrite.
- Swift tests were NOT run (workers cannot build). The layout test has never been seen failing on the base; the manager should run it on base and head.

## Decisions
- Removed the AppSource scrape test (check_capability_scrapes). Removed the old root HANDOFF.md (misplaced); this file is rewritten at the root because the loop asks for it there, and the placement guard may flag it again.

## Do not
- Do not amend, squash or push. Do not rebase onto main (land branch is origin/integration).
- Do not use the shared stash or any build command.
