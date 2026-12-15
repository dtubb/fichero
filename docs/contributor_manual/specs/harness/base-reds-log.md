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
