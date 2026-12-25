# Source Model — The Segments bar and what the Preview shows: the UX session of 2026-11-10 — Design Spec (#6523)

> Milestone: source-model
> Manual: TBD — the user manual's "Editing the lines" section must explain the Segments bar's buttons and why one is grey, the View menu's Show Bounding Box and Show Withdrawn Readings, and the Preview's path.
>
> Design-led (Testing Constitution). The creative director owns this intent; tests enforce it; code makes them pass.
> **Status: DRAFT — written 2026-12-01 by the spec audit of the source-model milestone's open issues, from the issues the owner's UX window session of 2026-11-10 filed (#6509 to #6523). Awaiting approval before tests or code.**
> A companion to `segment-editor-crud.md` (DRAFT, 686 lines) and `panes.md`, which it does not change. It holds only the behaviours of that session that no spec line named; the ones a line already names are listed under "Already named elsewhere" and are not repeated here.
> Tags: **[OK]** built and tested · **[PARTIAL]** part built, or built and its test never run · **[GAP]** not built.

## Intent

In the Preview's Segments mode a person sees every verb of the Segments bar at once and can tell which apply to the selection. What the Preview draws (boxes, withdrawn readings, the path to what is shown) is switched from one place and is the same on an image page and a PDF page. A selection made in one surface is the same selection in the others at every level of the ladder, words and characters included. The surface is the Preview's tool row (`PreviewWorkModeTools`), the View menu's pane section (`ViewMenuPaneSections.swift`) and the shared selection (`BoxKey`, `sharedRegionSelection`).

## Prior art / best practices

- Apple's Human Interface Guidelines for toolbars: a toolbar item that cannot act on the current selection is dimmed, not removed, so the bar does not move under the pointer. Menus follow the app's own item table (`segment-editor-crud.md`, `source.editor.crud-one-action-each-every-door`), where a verb that cannot apply is absent. The bar is the one exception, stated in #6511.
- Preview.app and PDFKit: one set of display switches for an image and a PDF page.
- eScriptorium's segmentation panel: the tools for regions, lines, cut and merge stay visible while editing.

Reused, not rebuilt: the item table and its actions (`segment.split`, `segment.update`), the overlay switches (`source.editor.switches-hide-their-own-layer`, `segment-editor.md`), the Reader's versions tree (`source.editor.reader-line-discloses-its-versions`), the path (`SegmentCrumbs`).

## Already named elsewhere (no new line here)

| Issue | The line that names it | Note |
|---|---|---|
| #6519 kind icons in the Segments grid, Inspector rows and Reader | `source.editor.kind-has-its-own-icon` (`segment-editor-crud.md`, Step 1.25) | that line names its test `SegmentKindIconTests.swift` as unwritten; the test on disk is `SegmentKindSymbolTests`, never run |
| #6513 Paint tool | `source.editor.paint-fits-a-shape` (`segment-editor-crud.md`, Step 1.11) | engine fit first, then the brush, as the issue orders it |
| #6512 a segment's name | `source.metadata.a-segment-has-a-name` (`segment-metadata.md`) | Rename on the bar waits for it |
| #6523 Show Bounding Box, kind icons, top path, region hue hash | `source.editor.switches-hide-their-own-layer` (`segment-editor.md`); `source.editor.kind-has-its-own-icon`, `source.editor.top-path-names-the-selection`, `source.editor.colour-by-region-shade-within-it` (`segment-editor-crud.md`) | the rest of #6523 is the Behaviors below |

## Behaviors

- `source.bar.every-verb-shown-grey-when-it-cannot-apply` — **[PARTIAL]** (#6511, #6523) app. In Segments mode the bar shows Region, Polygon, Line, Join, Delete, Split, Edit Points and Rename at all times, in that order. A button whose verb cannot apply to the selection is grey and does nothing, and its help says what it needs ("Select two lines to join"). This bar is the one place where a verb that cannot apply stays visible; the Edit › Segments submenu and the context menus keep the item table's rule and leave it out. Built: Region, Polygon, Line, Join and Delete as buttons (#6511 says so; this audit did not read the grey state in the code). Not built: Split (`source.editor.split-has-a-door`), Edit Points (`source.editor.split-and-edit-points-are-audited`) and Rename (`source.metadata.a-segment-has-a-name`) as buttons. *Test:* `fichero/Tests/Unit/general/Models/PreviewWorkModeToolsTests.swift` (on disk, never run; it pins the tool list of each mode), extended so the bar's list is the eight verbs in order and each is enabled exactly when its item-table rule allows it.
- `source.bar.new-buttons-and-switches-have-unique-shortcuts` — **[GAP]** (#6514) app. Show Withdrawn Readings and the bar's Split, Edit Points and Rename each have a keyboard shortcut, shown in the menu and in the button's help, and none is used by another command. The chords are the owner's to choose ("For the owner", line 3). *Test:* `MenuShortcutUniquenessTests` extended with the four commands (to write). Not built: no chord was added. Both chords of pick (a) in "For the owner", line 3, are held by another command, ⌥⌘S by the markup row's Star (`PreviewMarkupToolsRow`) and ⌥⌘E by Show or Hide Zoom Controls (`PreviewHeadControls`); Split Line at Point has ⇧⌘K in Edit › Segments (`SegmentMenuCommands`). The line waits for two free chords to be named.
- `source.display.bounding-box-switch-works-on-a-pdf-page` — **[PARTIAL]** (#6520, #6523) app. Show Bounding Box in the Preview's What to show menu is offered on a PDF page as on an image page, and off draws no segment rectangle there either (the rule of `source.editor.switches-hide-their-own-layer`). Today the switch is on the image Preview only. *Test:* `OverlaySwitchesTests` extended with a PDF page: the switch is listed for a PDF page, and off, the overlay draws no rectangle. **Built** (Swift written, not compiled or run on the machine that wrote it): the PDF page keeps its own pane switch, hands it to the What to show menu, and off draws no box that has no shape of its own, by the image's rule (`DocumentOverlay.drawsRectangle(hasShapes:showsBoundingBoxes:)`; `fichero/Tests/Unit/general/Views/Preview/OverlaySwitchesTests.swift`, `boundingBoxSwitchOnAPDFPage`). The sentence "Today the switch is on the image Preview only" describes the code before this. Not built: a test that the menu lists the switch for a PDF page.
- `source.display.withdrawn-readings-are-shown-on-request` — **[PARTIAL]** (#6523) app. View › Show Withdrawn Readings is off when the app is first opened and is kept as an app setting. Off, a withdrawn reading is listed nowhere. On, the Reader's versions tree lists it struck through under the reading it came from, and a reading whose parent is withdrawn is listed at the top level, never dropped. Built: `ShowWithdrawnReadingsToggle` and `ReadingTree.build(_:retracted:showsWithdrawn:)`; `ReadingTree.build` also lists one machine reading once when the same kind, text, model, provider, pass and level appear twice on a line (#8320, the oldest stays; a reading with no producer model is never merged). Not built: the same switch in the Inspector's Text section. *Test:* `fichero/Tests/Unit/general/Models/ReadingTreeTests.swift`, `derivedAndCorrectedNest`, `orphanIsRoot`, `withdrawnReadingsAreKeptApart`, `duplicateMachineReadingsCollapse`, `differentMachineReadingsStayApart` (written in #8320; the Swift run is pending on the try, not yet run).
- `source.display.the-pair-reads-alike` — **[GAP]** (#6522) app. Mark as Text and Not Part of the Text are one pair: in every menu that offers either, both are listed, next to each other, in the same order, with the one that already holds ticked, and the Inspector's switch uses the same words. The words themselves are question 6 of `segment-metadata.md` ("For the owner", line 4); the toggle is `source.metadata.part-of-the-text-is-shown-and-toggled`. *Test:* `SegmentPartOfTextMenuTests.swift` (to write): the two items are adjacent and in one order in the Edit › Segments submenu and each context menu, and their titles are the Inspector's.
- `source.select.one-selection-at-every-level` — **[PARTIAL]** (#6516) app. A selection of words or characters made in the Order list, the Inspector, the Reader, the Preview or the Segments pane is the same set in the other four, as it is for lines and regions (`source.editor.order-list-selection-shows-everywhere`). Two segments with the same box and the same text stay two: the key is the segment's id. Built: `BoxKey` keyed by id. Written, never run: a word and a character selected in one list of the page's boxes and read in a list with another order, other levels left out, or a moved box, and twins with the same box and text staying two (`aWordOrCharacterIsTheSameInAnotherList`, `twinsStayTwo`); the five surfaces read the one shared selection (`RegionSelection.resolvedIndices`), so the cases are on it. Not built or tested: each of the five surfaces driven on its own. *Test:* `fichero/Tests/Unit/general/Models/BoxKeyIdentityTests.swift` (on disk, never run), extended with one word and one character selected in each of the five surfaces.
- `source.display.preview-path-ends-with-the-artefact` — **[PARTIAL]** (#6510) app. The Preview's path reads Page › Region › Rendition › Artefact when the pane was opened on a run's artefact, and ends at Rendition when it was not. Clicking a part selects it, as the other parts do. Built: Page › Region › Rendition. Not built: the artefact part; where the Preview pane holds the artefact it was opened on is not yet read from the code, and is the first thing the step reads. *Test:* `SegmentCrumbsTests` extended (to write): a pane opened on an artefact ends its path with the artefact's name, a pane opened on the page does not.

## What the person sees

- **Where it opens.** The Preview pane on a page with segments: the three-way mode control set to Segments shows the bar (`source.editor.preview-has-three-modes`). The switches are in the Preview's What to show menu and in View › the pane's section. The path is the row at the top of the Preview pane.
- **Empty.** A page with no segments shows the bar with Region, Polygon and Line enabled and the other five grey. A line with no withdrawn reading shows no struck-through row, switch on or off. A pane with no artefact has no fourth part in its path.
- **Loading.** While the page's segments are read, the bar's buttons are all grey and the path shows the page only; nothing is drawn that a later answer would move.
- **Error.** A verb the engine refuses (a stale version, a split that leaves an empty part) leaves the page as it was and says the engine's reason in an alert on the window, as every segment action does (`source.inspector.action-failure-is-shown`).
- **Acceptance.** On an image page and on a PDF page of the same document: the bar shows eight buttons; with one line selected Join is grey and its help says why; Show Bounding Box off removes the rectangles on both pages; Show Withdrawn Readings on lists a withdrawn reading struck through in the Reader; a word selected in the Reader is the word selected in the Preview and the Inspector.

## Build order

### Stage 1 — the session's display and bar changes

#### Step 1.1 — what the Preview shows: the PDF page, withdrawn readings, one selection at every level, the artefact in the path (#6520, #6516, #6510, #6519)
- Behaviours: `source.display.bounding-box-switch-works-on-a-pdf-page`, `source.display.withdrawn-readings-are-shown-on-request`, `source.select.one-selection-at-every-level`, `source.display.preview-path-ends-with-the-artefact`
- Tests: fichero/Tests/Unit/general/Models/ReadingTreeTests.swift, fichero/Tests/Unit/general/Models/BoxKeyIdentityTests.swift, OverlaySwitchesTests (extended), SegmentCrumbsTests (extended)
- Size: M

No engine change. The step first runs the session's six tests that were written and never run (`ReadingTreeTests`, `PreviewWorkModeToolsTests`, `OrderListReparentDropTests`, `SegmentKindSymbolTests`, `BoxKeyIdentityTests`, `RegionColoursTests`) and reports each result; #6519's icons are checked against `source.editor.kind-has-its-own-icon`.

#### Step 1.2 — the Segments bar: eight buttons, grey when they cannot apply; the pair; the shortcuts (#6511, #6522, #6514, #6513)
- Behaviours: `source.bar.every-verb-shown-grey-when-it-cannot-apply`, `source.display.the-pair-reads-alike`, `source.bar.new-buttons-and-switches-have-unique-shortcuts`
- Tests: fichero/Tests/Unit/general/Models/PreviewWorkModeToolsTests.swift, fichero/Tests/Unit/general/Views/Shell/MenuShortcutUniquenessTests.swift, SegmentPartOfTextMenuTests.swift (to write)
- Depends on: 1.1
- Size: M

Split and Edit Points as buttons need `segment-editor-crud.md` Steps 1.6 and 1.25; Rename needs the engine's segment name (#6512). Until each lands its button is shown grey. The shortcuts and the pair's words wait for the owner's answers below.

## Decisions

- 2026-12-01 owner: q.43 #6518: where is a region's hue stored? Answer: Per region. (moved from the questions list, #8514)
- 2026-12-01 owner: q.44 #6509: which rendition do regions map onto? Answer: The selected rendition. (moved from the questions list, #8514)
- 2026-12-01 owner: q.45 #6514: the keys for Split and Edit Points? Answer: Split ⌥⌘S, Edit Points ⌥⌘E. (moved from the questions list, #8514)
- 2026-12-01 owner: q.46 #6522: the wording for whether a region is part of the text? Answer: "Part of the Text". (moved from the questions list, #8514)

## Test matrix

| Leg | This surface? | Pins | File |
|-----|---------------|------|------|
| Pure rule (Swift) | y | the bar's list and enabled rule; the versions tree; the selection key | `fichero/Tests/Unit/general/Models/` |
| Availability (Swift) | y | the switches and the pair are in the menus | `fichero/Tests/Unit/general/Views/Shell/` |
| Backend (pytest) | n | no engine change | — |
| MCP | n | — | — |
| CLI | n | — | — |
| Click-around (XCUITest, Mac) | y | the Acceptance line above, on an image page and a PDF page | `fichero/Tests/UI/` (to write) |
| iPhone (iOS) | n | the bar is Mac only today | — |
| iPad | n | — | — |
| Load (#4634) | n | — | — |

## For the owner

Each line: the question, the options, the pick.

1. **#6518, two regions can share a hue.** `source.editor.colour-by-region-shade-within-it` (Decisions, item 6 of `segment-editor-crud.md`) hashes the region's id into 12 slots, and says two regions on a page "rarely" share a hue; with five regions on a page two share one more often than not. Options: (a) keep the hash and widen the palette; (b) hash, then take the next free slot on the page; (c) give a region its hue when it is made and store it in the colour field #5200 adds. Pick: (c), since it is the only one where no two regions on a page share a hue and a delete recolours nothing; it changes Decision 6, so it needs the owner's word.
2. **Ruled** (manager 2026-11-30; the owner may change it): (c). **#6509, regions drawn on another rendition.** The issue asks for Segments mode to flip to the rendition the regions were drawn on and for Read mode to say "Regions are on Crop · Show". `prep.preview-draws-segments-on-the-selected-rendition` (#6420, `image-preparation.md`) already says the Preview draws the segments on whichever rendition is selected, mapped through the engine's `frame_bbox`; that also answers the issue's question (the engine records the transform, in `frame_map`). The two disagree. Options: (a) #6420's mapping is the rule and #6509 closes into it; (b) #6509's flip and note are the rule; (c) mapping where the engine can follow the rendition, the note only where it cannot (`followed` false). Pick: (c).
3. **Ruled** (manager 2026-11-30; the owner may change it): (a). **#6514, the shortcuts.** Show Withdrawn Readings, Split, Edit Points and Rename need chords. Options: (a) Split ⌥⌘S (already proposed in `segment-editor-crud.md` Step 1.6), Rename Return in the lists and no global chord, Edit Points ⌥⌘E, Show Withdrawn Readings none; (b) a chord for each. Pick: (a), each run through `MenuShortcutUniquenessTests` before it is kept.
4. **Answered** (`segment-metadata.md` question 6, ruled manager 2026-11-30: "Part of the Text" everywhere), which is the pick here. **#6522, the words of the pair.** `segment-metadata.md` question 6 lists three wordings in use ("Page furniture", "Not Part of the Text", "Mark as Text"). Options: (a) Part of the Text / Not Part of the Text, as two ticked items; (b) one switch, "Part of the Text"; (c) keep Mark as Text / Not Part of the Text. Pick: (a) in menus and (b) in the Inspector, the same four words in both.
5. **#6523, "lens menu".** The issue lists the lens menu among the session's changes and no issue or spec line says what changed. Options: (a) the owner or the session's notes say what it was, and it gets a line here; (b) it is the pane title menu of `source.editor.pane-title-says-what-is-showing` and needs no line. Pick: (a); no line was written from a guess.
