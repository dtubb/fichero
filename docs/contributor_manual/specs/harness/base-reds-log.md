# Base reds log

> Milestone: harness
> Manual: contributor-facing.

Swift tests kept out of every train as known base reds, and the commit that turned each one green on integration. A row
names the fix commit and what in it the test checks; a test still red names what it waits on.

The plan for the list itself (one list of known reds, a fix step for each entry, a cap and an end) is in
`builder-throughput.md`, Phase 1; the tip-watch drill of its Phase 2 is recorded here when it is run.

## 2026-12-08: the six old Swift reds (red on integration since 2026-11-27)

- `RegionNamingAndEntryTests.bothRoutesShareOnePromote`: fixed by `763113fe63` (2026-11-28). The test read
  `promoteMarquees(` out of `ZoomableImagePreviewMac+Regions.swift`; the one-type-per-file split (#6420) moved the promote
  body to `ZoomableImagePreview+RegionPromotion.swift`, and that commit points the test there. The current source holds
  every string the test checks (`func promoteMarquees(` once, in the promotion file; the arm call and
  `New Region from Selection…` in the regions file).
- `CloudRefusedBodyTests.anObjectDetailCarriesTheMessageAndTheTypedRefusal`: fixed by `01b558cd7a` (2026-12-02). The
  fixture sent `"kind": "cap"`, which is not in `CloudRefusal.kind`'s closed enum, so `CloudRefusedBody` decoded the whole
  detail as nil; that commit sends `cap-project`, which the enum in `openapi.json` holds.
- `ModelsWindowLayoutTests.inspectorLines`: fixed by `d191fa21a9` (2026-12-02). `ModelsWindowModel.inspectorLines` gained
  the Runs on and Cost lines (#6588, `ea351ee6ae`); that commit makes the test's label list the nine lines the function
  returns.
- `SetupFourStepsTests.continueSavesAndStartSavesFirst`: fixed by `b3ae980750` (2026-12-02). A kept save now reads the
  setup back (#6744), a GET after each PUT; that commit makes the test's request sequence include that GET.
- `StatusIslandMessageBudgetTests.declaredWidthMatchesTheDerivation`: fixed by `f38ea3cd97` (2026-12-02). The island's
  truncation became `.truncationMode(.middle)` (#6743); that commit makes the test check that string in
  `StatusIslandToolbarItem.swift`, which also still declares `maxWidth: StatusIslandMessage.declaredMaxWidth` at 260.
- `LogExportTests.testTheExportedFileHoldsALineTheAppJustLogged`: a runner case, no code change. Neither `LogExport.swift`
  nor the test changed since 2026-10-25, and the test passed on the iMac gate since then. The gate's internal disk was
  100% full on 2026-12-10/11, so the unified log store could not be opened (`log show`: Could not open local log store)
  and `OSLogStore.getEntries` threw `nilError`. The disk now has 5.5 GB free. The test's assertion is unchanged. If the
  next gate run is still red, the cause is something else and this entry is wrong. The second failure of the 2026-12-11
  00:30 run (5210 tests, 2 failures) is not named here: the newest gate xcresult is not readable by a worker.

## 2026-12-09: the Activity one-window red (red on integration 2026-12-07 until 13:07)

- `ActivityWindowSelectionStateTests.testActivityIsOneWindowThePanePlusTheInspector`: fixed by `4b96d402cc`, on
  integration from the train merge `701fbda4d3` (2026-12-07 13:07). `835a7e8233` (2026-12-06) made the Models & Cluster
  scene remove its commands, so 11 of the 14 scenes carry `.commandsRemoved()` and 3 replace `.newItem`; the test still
  asked for `sceneCount - 4` and 4. Those are the two failures in the 2026-12-07 11:52 train base fixture
  (`fichero-builder/tests/fixtures/swift-test-20261207-115231-imac.log`). That commit makes the test ask for
  `sceneCount - 3` and 3. The test's assertions, run with `swift` against the source on integration `e13325be5c`, record
  no failure; against `a5710d2c06` (the 11:52 base) they record those two.

## 2026-12-30: the expired entries of #8354 (over 72 h on the list with no fix step)

Read at integration `7439b583b2`. No Swift run of these cases could be had: the swift-tests try of the 27 suites on
`253d20369` answered `not run: no finished swift.yml run within 1500 s`, so every Swift row below is a reading of the
source, not a run. A worker script compared each source-reading test's `contains`, count and order checks with the
files the test reads; a row says which checks it did not cover.

- Still red, real: `ToolbarDuplicateRegistrationGuardTests.testOnlyContentViewRegistersToolbarSearchable`.
  `Views/RecipesWindow/RecipesSidebarView.swift` (`94a69e2016`, #7705) has one live `.searchable(`, and the guard's
  allowlist does not name that file. The spec asks for that search (`recipes-window.sidebar.five-sections-and-search`,
  `ui/recipes-window.md`, the Sidebar row: "Search, then five sections"). Waits on the owner: allowlist the Recipes
  window's own search, as `3ea5a6a593` did for the Models window, or move the search.
- Gone from the tree: `SidebarWorkspaceNodeTests.testResearchProjectListViewHasNoWorkspaceUI`. `032cae1a09` (#6952)
  deleted the Research list and this test with it; `git grep` finds no such function.
- Fixed earlier, by the commits this log names above: `RegionNamingAndEntryTests.bothRoutesShareOnePromote`,
  `CloudRefusedBodyTests.anObjectDetailCarriesTheMessageAndTheTypedRefusal`, `ModelsWindowLayoutTests.inspectorLines`,
  `SetupFourStepsTests.continueSavesAndStartSavesFirst`, `StatusIslandMessageBudgetTests.declaredWidthMatchesTheDerivation`,
  `LogExportTests.testTheExportedFileHoldsALineTheAppJustLogged` (a runner case),
  `ActivityWindowSelectionStateTests.testActivityIsOneWindowThePanePlusTheInspector`.
- Fixed earlier by `1c64a3bc7f` and `46a69fe0a8` (#8144): `DocumentTitleTests.noSurfaceLeaksARawDocumentName` (the
  sweep, ported, flags nothing in 2032 files), `NoEngineCallBeforeReadyTests.testTheRunWorkflowMenuAsksForWorkflowsOnceAfterALaunchThatDidNot`,
  `UsersStoreSpliceTests.inviteSplice`, `StoreMutatorSpliceTests.actionCreateAndDeleteSplice`,
  `SidebarDropFeedbackTests.copyPathUsesAuditedAction`; by `2d1db83564` (#8144):
  `ChatWithDocsRoutingTests.testChatWithCurrentScopeIsANodeCommandOnEveryPlatform`.
- Every check holds against the source: the 21 `DocumentStoreAndSidebarTypesTests` cases on the list (their runner note:
  red on the test account that could not read the tree, #6600), `DocumentScopeGuardTests.testNoDocumentSurfaceReachesForGlobalLibrary`
  (316 files, no reach), `ClaimSourceLandingTests.knowledgeSurfaceRevealNeverWritesSidebarModeOrSelection`,
  `DropLogVisibilityTests.testEverySidebarDropSurfaceReportsRefusals` (11, 2, 3, 9),
  `PaneMenuEntriesShapeTests.testPlusAndRightClickShareTheEntries`, `PreviewSelectionDefaultsTests.transientStorageMissRetries`,
  `LoadingToolbarPresenceTests.loadingFramesKeepAnInertReaderToolbar`, `SiblingSwipeGestureGuardTests.axisReadLate`,
  `SidebarModeRestoreTests.allCasesCountIsSix` (five cases), and the three other `SidebarWorkspaceNodeTests` cases.
- Not readable from the source, a run decides: `ArtifactStoreTests.testAnUpdatedEventSplicesTheNamedRowFromOneByIdsFetch`
  and `KGStoreMutatorSpliceTests.testAssociateAppendsTheReturnedCitationWithoutRefetching` (stubbed engine; last test
  change `5f5b58f322` and `34bee9677e`, 2026-12-13), `SidebarSelectionPerfTests.testSelectionFlipRelayoutOver204Rows`
  (a timing).
- The three pytest entries pass at `7439b583b2`, each run alone:
  `fichero-server/tests/perf/test_vector_index_when_large.py::test_the_index_is_built_in_the_background_past_the_real_threshold`,
  `fichero-server/tests/unit/api/test_a_word_left_out_of_its_line_is_retired.py::test_redo_retires_the_word_again`,
  `fichero-server/tests/unit/api/test_activity_models_6588.py::test_this_macs_load_is_capped_at_all_cores_and_fichero_share_is_measured`.

## 2026-12-14: the 74 Swift reds of swift-1214 (one runner cause first, then what is left)

Read from the builder's list and the entries above; no Swift run was had (a worker may not run Xcode's tools), so this is
the rule for the step, not a result.

- The 74 are not 74 bugs. The failure lines the list did read name one cause: `Error Domain=NSCocoaErrorDomain Code=257
  ... couldn't be opened because you don't have permission to view it` on `SidebarView+SelectionHandling.swift`. The
  21 `DocumentStoreAndSidebarTypesTests` cases and the `SidebarWorkspaceNodeTests`, `ToolbarDuplicateRegistrationGuardTests`,
  `ClaimSourceLandingTests` and `PaneMenuEntriesShapeTests` cases read app source files; the 2026-12-30 entry above
  already found every check in them holds against the source, and the 2026-12-04 runner note in
  `SidebarWorkspaceNodeTests` says they went red when the tests moved to a test account that could not read the tree.
  `LogExportTests` (in 18 failure lists) fails for the second runner cause above: a full disk, so the unified log store
  cannot be opened. A case listed with "(no failure line read)" is a case whose batch died before it printed one.
- So the first move of the step is the runner, not the tests: the account that runs the Swift tests must read the
  worktree's `fichero/` tree and have free disk. A red whose failure line is a read error (`Code=257` or `Code=260`)
  or `Could not open local log store` is a runner red; it is fixed at the runner, and its test and code stay as they are.
- What remains after the runner is fixed is judged case by case, each by its own failure line, one cause per commit:
  `ToolbarDuplicateRegistrationGuardTests.testOnlyContentViewRegistersToolbarSearchable` (real, owner's question above),
  `ArtifactStoreTests` and `KGStoreMutatorSpliceTests` (stubbed engine, a run decides), `SidebarWorkspaceNodeTests.testResearchProjectListViewHasNoWorkspaceUI`
  (gone from the tree, so it leaves the list), the already-fixed entries above (they leave the list when they pass in a run on
  the land branch).

Behaviours (the builder's list is builder state; these lines bind the fix step):

- `local.reds.runner-red-is-fixed-at-the-runner` [GAP] (#7762, swift-1214) — a listed Swift case whose failure line is a file
  read refused (`Code=257`, `Code=260`) or an unreadable log store is a runner red: the step names the account and the
  disk, fixes them, and makes no commit to the test or the code it reads. Test: owed, in the builder's train tests (a
  base run whose only reds carry such a line files a runner alert, not a fix step on a lane).
- `local.reds.one-cause-before-many-cases` [GAP] (#7762, swift-1214) — when more than 10 entries share a suite batch or one
  failure line, the brief is one step for that cause, not one per case; per-case steps are filed for what is still red
  after the cause is fixed. Test: owed, in the builder's train tests.
- `local.reds.swift-step-without-xcode-waits-on-the-runner` [GAP] (#7762, swift-1214) — a worker that cannot read a Swift
  failure (Xcode's tools are the manager's) ends `WAITING: tool:` only once, with its `builder-try --swift-tests` verdict
  shown; it does not ask the owner. The manager's run supplies the failure lines. Test: owed, in the builder's brief tests.

An entry leaves the list when its case passes in a run on the land branch (`local.reds.listed-cases-still-run` in
`builder-throughput.md`); the list is builder state, not a file in the tree, so no commit here removes one.
