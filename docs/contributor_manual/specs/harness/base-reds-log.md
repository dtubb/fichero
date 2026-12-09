# Base reds log

> Milestone: harness
> Manual: contributor-facing.

Swift tests kept out of every train as known base reds, and the commit that turned each one green on integration. A row
names the fix commit and what in it the test checks; a test still red names what it waits on.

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
- `LogExportTests.testTheExportedFileHoldsALineTheAppJustLogged`: still red (it is the one failing case in the 2026-12-06
  train fixture, `fichero-builder/tests/test_speed_tests.py`). Neither `LogExport.swift` nor the test changed since
  2026-10-25. A probe making the same calls as `LogExport.write`, run as the headless worker user, gets `nilError` from
  `OSLogStore(scope: .currentProcessIdentifier).getEntries`, with or without a position and after a 2-second wait. Waits
  on the train's failure line: a thrown `nilError` (the runner has no login session; where the test runs is a decision) or
  the `XCTAssertTrue` failing (the line was not in the store yet).
