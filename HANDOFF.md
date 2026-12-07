# Handoff: lane-observable-data-layer, steps 1.1 (#7232) and 1.2 (#3186)

Head 965e3abcd3 before this file. Nothing Swift has been compiled or run (workers cannot build).

## Commits since the first DONE
- a5967dcc21, 8514d355c2: spec fixes (segment-editor-crud.md Was note; observable.one-refresh-route Built note).
- 0bcf8115df, a8cc12c1e3, 2869943492, da1992ddba: the #3186 step re-applied from stack/observable-data-layer/1.2 (branch deleted).
- 23696d0088: ObserverChains (generic, Equatable, onChange(old,new)); used by ReadingOrderStore.follow and DocumentKGWebPaneCoordinatorMacOS.followSegmentStore.
- cb78585510: ClaimStore keeps one grouped read per ClaimGraphKey(documentId, includeChildren) in ClaimGraphs; patches every held graph; prune no longer re-fetches.
- A revert-style commit: SegmentEditRunner keeps its unused documentId parameter (dropping it was 16 files and broke the 40-file diff bound; the diff is 35 files).
- b24c87a75b: one type per file (ClaimGraphKey/ClaimGraph/ClaimGraphs in Models/Claims); ClaimStore under 400 lines.
- 965e3abcd3: ObserverChains.swift in Views/Shell (a one-file folder fails check_folder_organization; Views/Components was at its baseline).

## Open
- Reviewer finding not done: drop the unused documentId from SegmentEditRunner.run/runAnswering and its callers (also unused in SegmentMover.run and SegmentDeleter.run). Needs its own step because of the 40-file bound.
- Guards run locally after the last fix: check_folder_organization and check_swift_one_type_per_file (green). Not re-run: swiftlint ratchet, ruff, full precheck. check_swift_one_type_per_file reports 2 baselined files improved; their KNOWN_VIOLATIONS entries could be lowered.
- The ladder's Swift unit rungs decide ObserverChainsTests, ClaimStoreGraphTests, KnowledgeGraphInspectorSectionTests.

## Do not
- Do not cherry-pick the old range 6247784c849c..stack/...: it drags in about 90 unrelated commits.
- Do not add a folder holding one Swift file. Do not amend or squash; only add commits.
- The hook refuses writes outside the worktree and /Users/Shared/fichero-worker/observable-data-layer; write commit messages there, not in /tmp.
