# Source Model — The segment editor: CRUD on every surface, no mode gate, nothing lost — Design Spec (#6413, #6412)

> Milestone: segment-editor
> Manual: the user manual's "Editing the lines" section (tracked by `segment-editor.md`) gains the Edit › Segments ▸ submenu, the context menus and the shortcuts once built.
>
> Design-led (Testing Constitution). The creative director owns this intent; tests enforce it; code makes them pass.
> **Status: DRAFT — written 2026-11-08 by the spec writer from the owner's dev-build findings (#6413), the marquee grain finding (#6412) and the manager's rulings of 2026-11-08; the manager reads the steps before approval.** A companion to `segment-editor.md` (APPROVED 2026-10-26), which it does not change: it adds behaviours for what the owner found missing and cuts them into steps. The review that produced it is `agent-work/status/briefs/segment-editor-review-2026-11-08.md`.
> The focused-pane behaviour (#6476) lives in `source/panes.md` as `source.panes.focused-pane-is-plain`; Step 1.25 here no longer lists it.

### Layout and Reading: the model, the screens, the owner's questions, issues to file (2026-11-28, #6670)

Written 2026-11-28 from the owner's ruling of that day, for the `source.editor.shown.*` lines above. Read on disk with
`git grep` and the files named; no code index was reachable. The head's content controls and the always-shown
renditions and readings menus are on the owner's polish branch and not on this tree; the lines above say which tree
each fact is from. Nothing here is built.

**The model.** A page has layouts and readings.

| Thing | What it is | In the engine today |
|---|---|---|
| Layout | geometry: regions, lines, baselines and their order, from a segmentation run, an import or a person | a `SegmentPass` and its segments |
| Line reading | text on one layout's lines | the readings on that pass's segments from one artifact, run or person; no row of its own |
| Page reading | text with no geometry: a model's page transcription, a translation | a `transcription` or `translation` artifact, or the page's own content |
| Rendition | an image of the page; a layout is measured on one | a `Rendition` row |
| Promoted (the best) | the default for everyone, read by exports and the next steps | the working pass (`pass.choose_working`); per line, the reading that counts; nothing for a page's reading as a whole |
| Shown | what one window draws for one page | `SegmentStore.pickedPassByDocument`: a pass id per page for the whole library; no shown reading |

Three facts about an entry are kept apart and all three show: **when** it was made (the list's order), whether the
**last step run** made it (Latest), and whether it is the page's **best** (bold; what is promoted).

**What this changes in earlier text.** The view choosers review of 2026-11-28 gave the reading no chooser (its
section 3.3: the reading shown is always the one that counts) and proposed the choosers in the bottom bar (its
question 1). The owner's ruling of the same day gives the reading a menu and puts both menus in the Source head. The
`panes.choosers.*` lines are not reworded here; question 10 below asks which stands where.

**What the person sees.**

- **Where it opens.** The Source head, after the page count: the renditions menu where the page has more than the
  original, then Layout ▾, then Reading ▾. The Segments view's list heading and Metadata, and the Reader's head,
  name the same shown reading and layout.
- **Empty.** A page with no layout shows "No Layout Yet" and one with no reading "No Reading Yet", greyed, each with
  a tooltip saying what the thing is and which step makes one. "On these lines" with no entry reads "No reading on
  these lines yet".
- **Loading.** While the listing loads the two titles show the last names known for the page, else "Layout" and
  "Reading", and the menus open with "Loading…"; the page keeps drawing what it drew.
- **Error.** When the listing cannot be read the menus say "Layouts and readings unavailable" with the engine's
  words in the tooltip, and the page shows what is promoted. A refusal from Promote… or Align to Layout… is shown
  as the engine worded it, and nothing on screen changes.
- **Acceptance.** With Kraken's reading promoted, picking Claude's reading in the Source head changes the words in
  the Source text, the Segments rows and the Reader, each of the three places says "Claude transcription · not
  promoted" and "Promoted: Kraken lines", and Promote… then ⌘Z leaves the page as it was.

```
Source head      ‹ ›  9/110   [Enhanced ▾] [Kraken lines ▾] [Claude transcription ▾]            [▣ ▾]

Layout ▾                                        Reading ▾
  PAGE XML import                                 On these lines
    Import · page_0009.xml · Nov 28, 09:20        ✓ Claude transcription          Latest
  ✓ Kraken lines (bold)                               Read · claude · cloud · Nov 28, 09:05
    Find Lines · blla · this Mac · Nov 28, 09:00    Kraken read (bold)
  ─────────────                                       Read · kraken · this Mac · Nov 28, 09:01
  Promote…                                        Page text
                                                    Gemini page transcription
                                                      Transcribe · gemini · cloud · Nov 27, 16:40
                                                  ─────────────
                                                  Align to Layout…
                                                  Promote…

Segments heading   Reading: Claude transcription · not promoted     Promoted: Kraken read   [Promote…]
```

**Questions for the owner.** Each has a recommendation; the lines above are written to the recommendation and
change with the answer.

1. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: yes, one thing. **Is "best" the same thing as "promoted"?** The ruling speaks of the page's chosen default (best, bold) and of
   promoting. *Recommended: yes, one thing.* The bold entry is the promoted one, Promote… is the only way to move
   it, and the engine's `is_best` is that one fact. Two marks that differ (a best that is not what exports read)
   would be a third state to explain.
2. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: in the app, per window and page. **Where is the shown choice kept?** *Recommended: in the app, per window and page,* lasting while the window is
   open and saved with a workspace; the engine keeps only what is promoted and takes the shown pair as parameters
   on each read. The other way, the engine keeping a shown choice per page, makes two windows and two people follow
   each other, which is today's fault.
3. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation. **What does a line show when the shown reading has no text for it?** *Recommended: no text, with a faint "not
   in this reading" mark.* Showing the promoted text there would mix two readings on one page with no way to tell
   them apart.
4. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: they stay. **Do renditions stay a third choice, or fold into Layout?** *Recommended: they stay,* shown only where a page has
   more than the original, and the interim always-shown menu goes. One image carries many layouts, and the lines
   are drawn on whichever image is shown, so folding would list every layout once per image.
5. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation. **Do the Reader and Segments carry the two menus, or only the label?** *Recommended: the Reader's head mounts the
   same two menus* (it has the Pass menu today) *and the Segments view names the shown pair in its heading with
   Promote…,* gaining the menus only if question 10 moves them to the bottom bar.
6. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation. **Picking another layout: what happens to the reading shown?** *Recommended: the page shows that layout's best
   reading, else its newest, and the Reading title changes with it.* A line reading belongs to one layout and
   cannot be drawn on another without Align to Layout….
7. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: yes, the last step run or import. **Does an import count for Latest?** The ruling says the last step run. *Recommended: yes, the last step run or
   import,* so a file imported after the last run is not at the top without the tag.
8. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: the refusal is kept, never a partial fit. **Align to Layout… when the counts differ.** Today the alignment needs the same number of lines of text as lines
   on the page and declines otherwise. *Recommended: keep the refusal, in words with both counts, and never a
   partial fit;* and the aligned reading is never promoted by the alignment.
9. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation. **What does Promote… mean for a page reading?** No action promotes a page's reading as a whole today.
   *Recommended: a page has one promoted layout and one promoted reading, and the reading may be a page reading;*
   exports and the next steps then read the page text, and the lines keep their own readings unpromoted. Promoting a
   line reading requires its layout to be the promoted one.
10. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: the Source head, as ruled 2026-11-28; one component whichever bar holds it. **Head or bottom bar?** *Recommended: the Source head now, as ruled 2026-11-28;* if the view choosers review's
    question 1 is answered for the bottom bar, the same one component moves there and no second one is made.

**Issues to file.** The worker holds no tracker access; the pipeline files one issue per build-order step (1.33 to
1.40). Beyond those:

| # | Title | Kind | Behaviour or note |
|---|---|---|---|
| 1 | Layout ▾ and Reading ▾ replace the Pass menu; one shown reading per page per window (umbrella) | feature | every `source.editor.shown.*` line; milestone `segment-editor`; blocked on questions 1, 2 and 9 |
| 2 | Picking a reading changes the segments drawn and not the text shown | bug | `source.editor.shown.one-shown-layout-and-reading-per-page-per-window`; the owner's report of 2026-11-28 on #6670 |
| 3 | No surface says which reading, layout, rendition or flow is shown, or what is promoted | bug | `source.editor.shown.every-surface-says-what-is-shown-and-promoted` |
| 4 | The picked pass is one value for the whole library, so a second window follows it | bug | `source.editor.shown.one-shown-layout-and-reading-per-page-per-window`; the view choosers review, 2.3 |
| 5 | Engine: no route lists a page's layouts and readings, and a line reading has no identity | engine | `source.editor.shown.layouts-and-readings-are-listed` |
| 6 | Engine: the page text and segments routes cannot answer with a named reading | engine | `source.editor.shown.reads-take-the-shown-reading` |
| 7 | Engine: no action promotes one reading for a whole page | engine | `source.editor.shown.best-is-set-as-one-action`; question 9 |
| 8 | Engine: the transcript alignment is a route with no undo that picks the transcript itself, and no screen calls it | engine, app | `source.editor.shown.page-reading-aligns-onto-a-layout` |
| 9 | The Pass menu titles an entry by maker and date, not by its artifact | bug | `source.editor.shown.layout-and-reading-menus` |
| 10 | The always-shown renditions menu is empty on most pages | app | `source.editor.shown.renditions-stay-their-own-menu-shown-where-there-is-a-choice`; question 4 |
| 11 | A page reading has nowhere to be read in the Source view | app | `source.editor.shown.page-text-has-a-panel` |
| 12 | The user manual has no section on renditions, layouts and readings | docs | `source.editor.shown.manual-says-layouts-readings-renditions` |
| 13 | Comment on the view choosers umbrella: the reading now has a chooser, and it is in the head | note | question 10; `panes.choosers.chips-in-the-bottom-bar` |

### Engine facts not yet shown (audit 2026-11-11, #6551)

- `source.editor.facts-say-where-they-come-from` — **[GAP]** (#6551, #4938; Code: `Segment.language_meta`, `script_meta` and `direction_meta` carry source, status and level, and the cascade names the segment that answered (`LanguageResolution.segment_id`, 1911fa5d6); the list row only dims an inherited value) every place that shows a segment's language, script or direction says where it came from in words on hover ("set by a person on region 2", "detected from the letters", "from the page"), from the engine's own record, never re-derived in the app. *Test:* `SegmentFactSourcesTests.swift` (not yet written).
- `source.reading.doubted-letters-are-tinted` — **[GAP]** (#6551, #5707; Code: a reading's `char_confidences` is kept and never read by the app) the Reader and the Inspector tint the letters of a reading its reader doubted (below its confidence floor), so a person sees where to look; a reading with no per-letter confidence draws plain. *Test:* `ReadingLetterConfidenceTests.swift` (not yet written).
- `source.reading.why-it-counts-is-its-record` — **[GAP]** (#6551; Code: `counting_basis` and `read_by` reach the app only as `ShownReadingLabel`'s one line) a reading's Inspector box shows its record: who or what read it (`read_by`), why it counts or does not (`counting_basis`), and the run that made it, linked to Activity. *Test:* `InspectorReadingRecordTests.swift` (not yet written).
- `source.pass.list-shows-ground-truth-rank-and-original` — **[GAP]** (#6551, #4947; Code: `PUT /api/passes/{id}/ground-truth` has no caller in the app) the page's Making section lists every pass with its rank in the working-pass ranking, whether it is ground truth (a switch, the audited call), and its original file when it has one. *Test:* `InspectorMakingPassesTests.swift` (not yet written).
- `source.reading.chains-and-runs-are-links` — **[GAP]** (#6551, #6492; Code: a reading's `derived_from` and `corrects` ids and its run id are not shown) a reading says what it was derived from and what it corrects, each a link to that reading, and its run id opens the run in Activity. *Test:* `InspectorReadingChainTests.swift` (not yet written).
- `source.segment.alto-line-types-are-shown` — **[GAP]** (#6551; Code: an ALTO line's type survives only as `foreign["alto:tags"]`) an imported line type (heading, margin, interlinear) is the segment's type, shown as its row icon and exported back. *Test:* `test_alto_line_types_round_trip.py` (not yet written).
- `source.segment.history-says-it-was-merged-or-split` — **[GAP]** (#6551; Code: merged and split segments forward their old ids; History lists versions only) the segment's History says when it was made by joining or splitting others, naming them, and a reference to an old id says where it went. *Test:* `SegmentForwardingHistoryTests.swift` (not yet written).
- `source.segment.carried-facts-say-where-from` — **[GAP]** (#6551, #5165; Code: accepting a match carries readings and marks across; the segment does not show what came from where) a reading or mark carried from a matched segment says so on the segment, naming the match. *Test:* `CarriedFactsTests.swift` (not yet written).
- `source.reading.shows-its-own-language-and-script` — **[GAP]** (#5158, #6551; from the UX-wiring audit of 2026-09-27. Code: `InspectorText.Reading` in `fichero/fichero/Models/InspectorText.swift` has no language or script field) a reading whose own language or script differs from its segment's (a transliteration of a Latin-script line into Arabic script) says so in the Inspector's Text section, from the engine's answer for that reading (`source.lang.reading-overrides` in `languages-scripts-signs.md`). *Test:* not yet written.
- `source.lang.project-script-is-declared-on-a-screen` — **[GAP]** (#5158; from the UX-wiring audit of 2026-09-27. Code: `git grep -n -E 'LibraryScript|library_script' -- fichero/fichero` finds nothing; the engine's declaration is reached from MCP and the command line only) a person declares a script no registry has (its code, a name and an encoding) from a screen, as one audited action, and may then set it on a segment (`source.lang.project-declared` in `languages-scripts-signs.md`). Where the screen lives is not designed. *Test:* not yet written.
- `source.editor.layout-order-is-plainly-labelled` — **[GAP]** (#6482) the order's name ("Layout Order") is a visible heading with its picker, not a small subtitle menu, in the Reader's Segments view and the Inspector's Order tab, at the top like the renditions and ALWAYS there: with no named order it still reads "Layout Order" and its menu offers Create Named Order (the footer sentence and button are gone; what a layout order is lives in the tooltip, never in the menu); in Segments mode the Order list and the Reader's lines are both visible together. *Test:* the heading is present when there is one order and when there are several (`ReadingOrderHeadingTests.swift`, not yet written).
- `source.editor.empty-order-fills-the-pane` — **[GAP]** (#6482) with no reading order or no segments, the "No Reading Order" state is centred in the pane's full height, the same height as a list with rows, so the pane does not jump when the first segment arrives. *Test:* not run: a UI check of the pane's frame with zero and with some rows.
- `source.editor.segment-verbs-are-the-same-everywhere` — **[GAP]** (#6476; owner 2026-11-10) the same segment verbs are offered on a segment in the Order list, the Reader's lines, the document Inspector and the Preview, by every route: a context menu, drag and drop, the keyboard and the menu bar (Edit › Segments), from ONE table (`LineVerbsTarget`), so no surface has a verb another lacks. The verbs: **Set Kind / Direction / Mark as Text or Furniture** (the attribute menu, `segment.update_many`), **Move Into Region ▸** (a submenu of the page's regions; the drag onto a region row does the same; `segment.reparent`), **Lift Out of Region** (to the page), Merge (two or more lines; `segment.merge`), Split (`segment.split`), Delete, Correct This Line / Rename, Show in Preview, Move Up/Down/Start/End. A verb that cannot apply to the selection is absent, not greyed (the menu shows only what can be done). *Test:* the verb table per surface and selection is one pure value (`SegmentVerbsTableTests.swift`, not yet written); the same verb set from the menu, the keyboard and a drop is asserted by name.
  *Built (2026-11-28, the owner: no Convert to Region on a segment's right-click):* the Segments pane's Strip and
  Grid pictures mount the one `SegmentVerbMenu` for their segment's page (Convert to Line / Region, Join, Move Into,
  the region verbs), as the Order list and the Reader's lines do; before, they offered only Open and Run Step. Test:
  `fichero/Tests/Unit/general/Views/Preview/SegmentVerbMenuTests.swift::pictureMenuMountsTheVerbs`.
- `source.editor.order-list-drags-out-and-into-a-workflow` — **[GAP]** (#6476; owner 2026-11-09: drag to the Desktop; run a workflow on a segment or a collection) rows are draggable: a drag to the Desktop or another app gives the selection's text (a line) or a text file of the region's lines in order; a drag onto a workflow (or its Run on Selection item) runs it on those segments, the same scope rule as `source.editor.run-the-next-step-on-the-selection`; a drag inside the list is still a reorder. *Test:* `OrderListDragTests.swift` (not yet written; the payload per selection, the workflow scope).
- `source.editor.order-list-drag-reorders-and-reparents` — **[PARTIAL]** (#6577, #6476; owner 2026-11-13: dragging a line into another region stopped working, a regression of the drop built 2026-11-10, to be restored with its test run against the real drop; owner 2026-11-09: "drag and drop a line to put it into a region". Code: `ReadingOrderList`'s `onMove` reorders the top level only; the nested rows (`SegmentOutlineRow`) take no drop; `segment.update` re-parents, `source.editor.regions-nest`, Step 1.12) in the nested Order list a row drags within its level (reorder, as today) and onto a region row or between a region's lines (re-parent: the line becomes that region's, placed where it dropped); a drop that cannot hold the dragged kind (a region into a line, a line onto itself) shows no drop target; one audited action (the re-parent and the place together) and one ⌘Z; the Segments list and the Preview follow. BUILT 2026-11-10 (owner confirmed a multi-line drop into Region 3 and from the segment list to the Inspector): the drop onto a region row, the whole row lit like the sidebar, through `OrderDrop.accepted` and `segment.reparent` (engine, audited, one undo; reading-order entries are not touched, so a reorder inside the list is still `reading_order.place`); what is still a GAP is the drop BETWEEN a region's lines (placing it) and a drop on the Reader. The Reader shows only lines and no region rows (`ReaderLinesView`), so there is nothing to drop onto there: its line menu carries the same verbs instead (`source.editor.segment-verbs-are-the-same-everywhere`: Move Into Region ▸, Lift Out, Join, the attribute menu, from `SegmentVerbMenu`). *Test:* `OrderListReparentDropTests.swift` (written, passes; the drop target as a pure function of the dragged kind, the row and the position; the refusal cases). *Fix 2026-11-17 (#6577), not yet seen in the running app:* the break was 4c2fafd6a (2026-11-11, #6476), which moved the row's drag from `.draggable` to `itemProvider` so a click on a row's words selects it; the List's `ForEach` also carried `.onMove`, and with the List owning the drag it took every in-list drag as an insertion between rows, so a drop ON a region row never reached `movable`'s `.dropDestination`. The `.onMove` is gone: a drop on a region row moves the lines in, a drop on another row takes its place (`reordered`), and ⌥⌘↑/↓ still move by key. No unit test can pin SwiftUI's drag routing; to check by hand: drag a line onto a region row (it lights, the line moves in, one ⌘Z), onto a line row (it takes that place), and click a row's words (it selects).
- `source.editor.order-list-indents-with-tab` — **[PARTIAL]** (#6476, built 2026-11-11, not yet seen in the running app; owner 2026-11-11 work order: "Tab/Shift-Tab indent/outdent") in the nested Order list (the Segments pane), Tab puts the selected rows into the row just above the first of them at its own level when that row can hold them (a line into the region above it: `OrderDrop.accepted`), and Shift-Tab takes them out of their parent into the parent's own parent (a line out of its region to the page); each is the one audited reparent, one ⌘Z, the same as a drop on a region (`SegmentMover.run`). Where there is nowhere to go the key is not taken, so Tab still moves the focus; with the filter on it does nothing. *Test:* `OrderListIndentTests.swift`.
- `source.editor.double-click-a-line-edits-it-in-the-inspector` — **[GAP]** (#6476; owner 2026-11-11 work order: "double-click a line in the Inspector list or the Reader opens it for editing in the Inspector". Code: a double-click on an Order-list row reveals it (`ReadingOrderList.reveal` → `WindowState.revealSegments`); from the Inspector's own Order section the Inspector holds where it was (`LineRevealTests.aRevealFromTheInspectorsOrderTabLeavesTheInspectorWhereItWas`, ruled 2026-10-04), so this changes that ruling for the double-click only; Return renames in place) a double-click on a line in any Order list (the Inspector's Order section, the Segments pane) or in the Reader's Lines view selects the line for the window (`WindowState.pickInReader`), reveals it in a focused Preview, shows its Segment pane in the Inspector, and opens its counting reading in the Inspector's editor (Edit…), the caret at the end; Esc leaves the editor, ⌘Return saves. A single click keeps today's behaviour. Design: a token request on `WindowState` (segment id + count) that `SegmentInspectorView` takes once the line's readings have loaded. *Test:* `LineRevealTests` (not yet written: a double-click asks the edit; the Inspector opens Edit… on the counting reading).
- `source.editor.correct-this-line-shows-the-ink` — **[GAP]** (#6476; owner 2026-11-09: "it opens an alert; the alert should show the source image and let us zoom in". Code: `CorrectThisLineModifier` asked in a text-only alert; the line's picture is `SegmentPictureService.picture` (the Reader's row fetches it)) Correct This Line (the Reader's rows, the Preview's popover, the menu items) asks in a sheet that shows the line's picture above the words: zoomed by the pinch, the zoom buttons and ⌘+ / ⌘-, between the line's own size and six times it, scrolled when larger than the sheet; Return saves, Esc cancels. The Order list corrects in place (Return) and needs no sheet. *Test:* `CorrectLineZoomTests` (the zoom clamp), the existing `CorrectLineTests`.
- `source.editor.preview-shades-the-order` — **[GAP]** (#6476; owner 2026-11-09: "isn't the preview supposed to show our reading order with subtle variations in colour?". Checked 2026-11-09: it does, by design: `RegionColours.tones` (spec `colour.reading-order-gradient`) draws each region in its hue and its lines from the lightest to full strength (light to dark, owner 2026-11-10) down to 0.7 along the order, the Preview, the Segments list's swatches and the Reader's rules all read it. The gap: it takes an optional `readingOrder` and NO caller passes one (`SegmentDisplay.swift:167`, `ReaderRegionRules.swift:20`, `ReadingOrderList.swift`, `SegmentsPaneView.swift:54` all call `tones(of:)`), so the shade follows the boxes' own `boxIndex` order, not the order the person chose in the picker, and does not change when they pick another or reorder) the shown order's sequence (the Order list's `store.shown` entries, flattened by level) is passed as `readingOrder` to every `tones` call, so choosing a named order or moving a row re-shades the Preview and the lists; with no order chosen it stays as written. *Test:* `RegionColoursTests` (the existing gradient tests, plus a case that a given order changes the strengths), `PreviewShadesTheOrderTests.swift` (the plumbing, not yet written).
- `source.editor.rotate-a-segment-as-one-action` — **[GAP]** (#6494; owner 2026-11-10: sideways text) Rotate Right, Rotate Left, Rotate 180 and Set Angle… on a selected region or line (Edit › Segments ▸, the context menus, the Preview tool bar) write the anchor's existing `rotation` (degrees clockwise, `SourceAnchor.rotation`, engine `fichero-server/src/fichero_server/models/anchors.py`; the app already decodes it in `SourceAnchorValue` and ignores it) through ONE `segment.update` with `expected_version`, so one audit row and one ⌘Z per action, several selected segments one batch (`segment.update_many`), never a new action. Rotation turns the READING of the box, not its pixels: `rect`/`polygon` do not change. Offered only where it applies (a verb that cannot apply is absent).
- `source.editor.rotated-segment-reads-upright` — **[GAP]** (#6494) a rotated segment is shown the right way up wherever its picture is cut: the Reader's line row, Correct This Line and the compare rows crop the box and turn the crop by `rotation` so the writing is horizontal; the reader model is given the same upright crop (one shared crop function, no second path).
- `source.editor.preview-draws-the-rotated-box` — **[GAP]** (#6494) the Preview draws a rotated segment's box with a small arrow on its top edge showing which way is up; Set Angle shows the angle live while dragging, Escape cancels, release saves.
## Build order

Written 2026-11-08 for #6413 and #6412 after the Fable review (`agent-work/status/briefs/segment-editor-review-2026-11-08.md`). For lane-ie, in order. The manager reads the steps before approval.

### Stage 1 — CRUD on every surface, no mode gate, nothing lost

Order and cross-spec dependencies (Fable review 2026-11-08, fixes 6 and 13): 1.1 first; then 1.2 (the gate); then `source/image-preparation.md` Steps 1.4 and 1.5 (one box mapping in one place), which 1.1's marquees, 1.4's new shapes, 1.11's Paint stroke and 1.14's overlays all draw through; then 1.3, 1.5, 1.6. 1.8 rides on `ui/menus-and-commands.md` Step 1.1 (the selection-scoped start). 1.14's Flip is `source/models-chains-and-projects.md` Step 3.1 (`CompareViewModel` has Side by Side, Overlay and Wipe today; Flip is that step's). Engine-first steps run in parallel with the Swift ones: 1.12's kind table, 1.13's words, 1.11's fit. RISKY BLIND IN SWIFT, needing the Air launch check or the owner's eyes before they are called done: 1.7's chrome move, 1.9 and 1.10's ⌫ and ⌘A routing in the Reader, 1.12's drag re-parent, 1.14's draggable overlays, Paint's stroke-to-rendition-frame mapping.

#### Step 1.1 — N marquees, one audit row, one undo; Delete deletes the segment (#6412, #6419)
- Behaviours: `source.editor.n-marquees-one-audit-one-undo`, `source.editor.delete-deletes-the-segment`
- Tests: fichero/Tests/Unit/general/Models/RegionSelectionTests.swift, test_n_marquees_one_audit_row_6412.py (not yet written), test_preview_delete_deletes_the_segment_6419.py (not yet written), PreviewSegmentCrudTests.swift (not yet written)
- Size: S

The regions route already lands segments (`segment.convert_and_edit`); this step changes the grain: ▶ over N marquees sends ONE create batch through the existing segment path (`segment.create_many`, chosen in words over a list-taking regions route), the batch placing its rows in the as-written order as a single create does, and the Preview re-reads the store once. Red test first: on base, N adds give N audit rows. Unverified and NOT claimed: loss on a page whose shown pass has a result artifact; reproduce on a scratch library before saying so. Delete (#6419, lane-ie): the Preview's ⌫ and Delete on an artifact page go through `SegmentDeleter`, not `deleteRegions`; red test first. The Reader's Lines mode is already right; its other surfaces take the same door in Step 1.9.

- test (to write): `test_preview_delete_deletes_the_segment_6419.py` in fichero-server/tests/unit/api/ (two regions deleted from an artifact page are gone as segments, one audit row, one undo restores both)

- test (to write): `test_n_marquees_one_audit_row_6412.py` in fichero-server/tests/unit/api/ (three regions in one batch: three segment rows, one audit row, one undo removes three; a single region unchanged)

#### Step 1.2 — the gate goes; Edit › Segments ▸ and the same doors on every surface (#6413)
- Behaviours: `source.editor.no-mode-gate-selection-is-the-edit-state`, `source.editor.edit-segments-submenu-and-doors`, `source.editor.crud-one-action-each-every-door`, `source.editor.right-click-selects-first-double-click-edits`
- Tests: fichero/Tests/Unit/general/Views/Shell/MenuShortcutUniquenessTests.swift, fichero/Tests/Unit/general/App/PageMenuTests.swift, fichero/Tests/Unit/general/Models/RegionSelectionTests.swift, SegmentVerbsNeedNoModeTests.swift (not yet written), SegmentDoorsAgreeTests.swift (not yet written), PDFSegmentDoorsTests.swift (not yet written)
- Depends on: 1.1
- Size: M

Swift only. Order: the guards at the sites named on the bullet go (the Fable review counts eleven `isEditingSegments` reads in `ZoomableImagePreviewMac+Regions.swift` alone; every one), the menu's reason loses its mode clause; nudge after the gate is tested; Edit Segments becomes the Edit Shape tool-bar state; right-click selects first and double-click opens the edit, the popover becoming the edit's text field; `SegmentMenuContent` moves under Edit › Segments ▸ and is rendered by the four context menus with the table's icons and the proposed shortcuts, the uniqueness test run before any chord is kept.

- test (to write): `SegmentVerbsNeedNoModeTests.swift` in fichero/Tests/Unit/general/App/ (enabled state and reason from the selection count alone; Edit Shape is a tool, not a precondition)
- test (to write): `SegmentDoorsAgreeTests.swift` in fichero/Tests/Unit/general/App/ (one item table rendered by the submenu and every context menu; icons and shortcuts equal; no chord repeats another in the app)
- test (to write): `PDFSegmentDoorsTests.swift` in fichero/Tests/Unit/general/Views/Preview/ (the PDF page renders the same table on a box; New Region, Split, Join and Delete reach the same calls; nudge works with no gate)

#### Step 1.3 — Select All Segments, then one Delete, from the Inspector and the Segments pane; the Reader's half follows in 1.9 and 1.10 (#6413)
- Behaviours: `source.editor.select-all-then-one-delete`
- Tests: fichero/Tests/Unit/general/Models/RegionSelectionSelectAllTests.swift, fichero/Tests/Unit/general/Models/RegionSelectionTests.swift, SelectAllThenDeleteTests.swift (not yet written)
- Depends on: 1.2
- Size: S

Swift only: Select All Segments over the shared `RegionSelection` from the Inspector and the Segments pane here; the Reader's half (⌘A selecting lines, ⌫ routing) lands with Steps 1.9 and 1.10, not with this step alone; Delete through `SegmentDeleter` as today, with the count on the item.

- test (to write): `SelectAllThenDeleteTests.swift` in fichero/Tests/Unit/general/Models/ (all the page's segments selected from the Inspector; one delete plan with every id; one audit id; the refusal in words)

#### Step 1.4 — New Region, New Line, Edit Shape, and seeing them saved (#6413, #6181, #6183)
- Behaviours: `source.editor.add-region-and-line-from-anywhere`, `source.editor.preview-crud`, `source.editor.make-new-in-the-preview`
- Tests: fichero/Tests/Unit/general/Models/RegionSelectionTests.swift, PreviewMakeNewSegmentTests.swift (not yet written), PreviewSegmentCrudTests.swift (not yet written)
- Depends on: 1.1, 1.2
- Size: M

Also needs `source/image-preparation.md` Step 1.5 (the one mapping) for a shape drawn on a rendition. Swift on the engine's existing actions: New Region and New Line as items and from the Inspector, the drawn shape through the same create, the handles under Edit Shape, the saved state read from the store.

- test (to write): `PreviewMakeNewSegmentTests.swift` and `PreviewSegmentCrudTests.swift` in fichero/Tests/Unit/general/Views/Source/ (the create call built from a menu press and from a drawn shape; the new segment selected; the store re-read; one undo)

#### Step 1.5 — the hierarchy in the Inspector and the Segments pane: up to the page, down to the children, selectable, with the verbs (#6413, #6415)
- Behaviours: `source.editor.hierarchy-selectable-with-verbs`, `source.editor.inspector-lists-each-segment-once`, `source.editor.colour-by-region-shade-within-it`, `source.editor.hover-and-selection-keep-the-region-colour`
- Tests: fichero/Tests/Unit/general/Models/InspectorPathTests.swift, fichero/Tests/Unit/general/Models/RegionSelectionTests.swift, fichero/Tests/Unit/general/Models/ReadingOrderStoreTests.swift, fichero/Tests/Unit/general/Models/RegionColoursTests.swift, fichero/Tests/Unit/general/Models/BoxColourThroughTheStoreTests.swift, InspectorHierarchyTests.swift (not yet written)
- Depends on: 1.2
- Size: M

Swift on the Segments store: the "Where it sits" section from `InspectorPath` and the children list, rows selectable into the shared selection, the item table on each row; Up in the Segments pane. First, the small fix (lane-ie): the second `ReadingOrderList` under the hierarchy and the Order mode's duplicate nesting go, the reorder verbs move onto the tree's rows, each segment listed once; reproduce in the app which of the two sources the owner saw before removing both. With #6419 (lane-ie): `RegionColours.tones` hashes the hue by the region's id and kind and ramps the shade within each region along the page order; the legend's words. The page row's Ignore is `models-chains-and-projects.md` Step 3.5's verb.

- test (to write): `InspectorHierarchyTests.swift` in fichero/Tests/Unit/general/Views/Inspector/ (the rows for a word, a line, a region and the page; a click's selection; the parent's children lit; the item table present on every row)

#### Step 1.6 — Split: the tool, the item, the chord; unsplit as its undo (#6413)
- Behaviours: `source.editor.split-has-a-door`
- Tests: fichero/Tests/Unit/general/Models/RegionSelectionTests.swift, fichero/Tests/Unit/general/Views/Shell/MenuShortcutUniquenessTests.swift, SplitDoorTests.swift (not yet written)
- Depends on: 1.2
- Size: S

Engine none (`segment.split`, `segment.unsplit` exist). Swift: the Split tool on the Editing bar cutting at the click, Split… in the item table with `scissors`, ⌥⌘S run through the uniqueness test before it is kept.

- test (to write): `SplitDoorTests.swift` in fichero/Tests/Unit/general/Views/Source/ (the cut point to the split params for a line and a region; the item in the submenu and the four context menus; the chord unique)

#### Step 1.7 — two bars: the Reader bar and the Editing bar; Edit Segments becomes Edit Shape (#6413)
- Behaviours: `source.editor.two-bars-reader-and-editing`
- Tests: fichero/Tests/Unit/general/Views/Shell/MenuShortcutUniquenessTests.swift, TwoBarsTests.swift (not yet written)
- Depends on: 1.2, 1.6
- Size: M

Swift only, moving the existing controls: the head controls and the Reader toolbar's navigation, zoom and Display menu become the Reader bar; the image tools, Edit Shape with its kind, Split and the markup row become the Editing bar with its show rule; the two Edit Segments toggles go.

- test (to write): `TwoBarsTests.swift` in fichero/Tests/Unit/general/Views/Shell/ (every control's bar as a table; the Editing bar's show rule; no Edit Segments control; the accessibility names)

#### Step 1.8 — run the next step on this selection: the item, the chord, the same scope rule (#6413)
- Behaviours: `source.editor.run-the-next-step-on-this-selection`
- Tests: fichero/Tests/Unit/general/App/PageMenuTests.swift, fichero/Tests/Unit/general/App/MenuTerminologyBoundaryTests.swift, fichero/Tests/Unit/general/Views/Shell/MenuShortcutUniquenessTests.swift, RunNextStepItemTests.swift (not yet written)
- Depends on: 1.2
- Size: M

Depends across specs on `ui/menus-and-commands.md` Step 1.1 (the selection-scoped start, #6411), which lands first: the step name from the page's steps-done, the label from kind and count, Run Again ▸ from `redo_steps`, the item in Edit › Segments ▸, Project › Read › Reading ▸ and the context menus, ⌥⌘⏎ through the uniqueness test. Engine: the selection-scoped start takes the step to run, as the folder's redo already does.

- test (to write): `RunNextStepItemTests.swift` in fichero/Tests/Unit/general/App/ (the next step from steps-done; the label per kind and count; the three disabled reasons; the scope and step passed to the start)

#### Step 1.9 — the Reader's line rows and text use the one item table, no second verb set (#6413)
- Behaviours: `source.editor.reader-uses-the-one-item-table`
- Tests: fichero/Tests/Unit/general/Models/RegionSelectionTests.swift, fichero/Tests/Unit/general/App/PageMenuTests.swift, fichero/Tests/Unit/general/Views/Shell/MenuShortcutUniquenessTests.swift, ReaderUsesTheOneItemTableTests.swift (not yet written)
- Depends on: 1.2, 1.5, 1.6
- Size: M

Swift only, on the one table of Step 1.2: `ReaderLineRow`'s context menu and the focused Reader selection render `SegmentMenuContent`, with Correct This Line… and Create Named Order as its last rows; `LineVerbsTarget` adapts the Reader's selection (rows, a region header, the lines a text run touches) onto the table's target; New Line, Join, Split, Edit Shape and the hierarchy header as the bullet says; ⌫ routing kept. Nothing new in the engine.

- test (to write): `ReaderUsesTheOneItemTableTests.swift` in fichero/Tests/Unit/general/Views/Reader/ (the item list on a row equals the table plus two; a text run maps to its lines; the header row's target is the region; ⌫ routes to rows only with no focused field)

#### Step 1.10 — Select All means the focused pane's things, never the sidebar's; a sidebar selection never spans libraries (#6413)
- Behaviours: `ui.select-all.focused-pane-and-its-meaning`, `sidebar.selection-never-spans-libraries`
- Tests: fichero/Tests/Unit/general/App/SelectAllRoutingPolicyTests.swift, fichero/Tests/Unit/general/App/MenuShortcutBoundaryTests.swift, fichero/Tests/Unit/general/Views/Library/SelectAllVisibleSurfaceTests.swift, SidebarSelectionOneLibraryTests.swift (not yet written)
- Depends on: 1.9
- Size: S

Swift only: the per-pane meaning as a table on `SelectAllRoutingPolicy`, the Reader's route onto the shared selection, the sidebar's refusal kept and tested again; the one-library rule on the sidebar's selection set over `CrossLibraryRoute`.

- test (to write): `SidebarSelectionOneLibraryTests.swift` in fichero/Tests/Unit/general/Views/Sidebar/ (⌘-click into another library replaces; a range stops at the library; the sidebar refuses ⌘A with and without a rename field)

#### Step 1.11 — labelled shape tools on the Editing bar, and Paint that fits a line or a region to the ink (#6413)
- Behaviours: `source.editor.labelled-shape-tools`, `source.editor.paint-fits-a-shape`
- Tests: fichero/Tests/Unit/general/Models/ShapeDrawingEscapeTests.swift, fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift, test_paint_fits_a_shape.py (not yet written), LabelledShapeToolsTests.swift (not yet written), PaintToolTests.swift (not yet written)
- Depends on: 1.4, 1.7
- Size: M

The design look is section 7 of `agent-work/status/briefs/segment-editor-review-2026-11-08.md`; the owner reads it before this step is approved. Also needs `source/image-preparation.md` Step 1.5: a stroke painted on a rendition is mapped to the photograph's frame before the fit. Engine first: the fit as the pure runner function of the `refine-shapes` job kind, red then green on synthetic ink, then the `stroke` anchor kind on `segment.create` resolved by it at create time (no new field, no new route). Swift: the labelled tools replace the kind menu on the Editing bar, keys and cursor, the remembered tool; the Paint stroke, its width, the create call, the handles after.

- test (to write): `test_paint_fits_a_shape.py` in fichero-server/tests/unit/recipes/ (the five synthetic cases through the `refine-shapes` runner function; a `segment.create` with a `stroke` anchor stores the fitted outline and baseline as one audited row)
- test (to write): `LabelledShapeToolsTests.swift` and `PaintToolTests.swift` in fichero/Tests/Unit/general/Views/Preview/ (the tool table and keys; the remembered kind; the stroke's call and width keys; handles shown after a fit)

#### Step 1.12 — regions nest; a drawn segment takes the smallest containing region; re-parent by drag; deleting a parent asks (#6413)
- Behaviours: `source.editor.regions-nest`, `source.editor.deleting-a-parent-asks`
- Tests: fichero/Tests/Unit/general/Models/InspectorPathTests.swift, fichero/Tests/Unit/general/Models/RegionSelectionTests.swift, test_regions_nest_6413.py (not yet written), test_deleting_a_parent_asks_6413.py (not yet written), HierarchyDragTests.swift (not yet written), DeleteParentChoiceTests.swift (not yet written)
- Depends on: 1.5
- Size: M

Engine first: the parent-kind table and the cycle check on `segment.update`, the smallest-containing-region default on create, the two delete ways as one audited batch each. Swift: the drag in Step 1.5's hierarchy, the parent set on a drawn or painted shape, the delete question. The hierarchy up to the page and down to the children is Step 1.5.

- test (to write): `test_regions_nest_6413.py` and `test_deleting_a_parent_asks_6413.py` in fichero-server/tests/unit/api/ (the kind table; the cycle refusal; the containing-region default; delete with children and lift as one undo each)
- test (to write): `HierarchyDragTests.swift` and `DeleteParentChoiceTests.swift` in fichero/Tests/Unit/general/Views/Inspector/ (the drag's update call and refusals on the row; the question's three ways and when it is not asked)

#### Step 1.13 — reading orders say where they came from; the page order is chosen and badged, and feeds the Reader, export and next steps (#6421)
- Behaviours: `source.editor.orders.say-where-they-came-from`, `source.editor.orders.the-page-order-is-chosen-and-badged`, `source.editor.orders.a-secondary-order-can-be-deleted`
- Tests: fichero-server/tests/unit/api/test_reading_orders.py, fichero/Tests/Unit/general/Models/ReadingOrderStoreTests.swift, test_orders_say_where_from_6421.py (not yet written), test_page_order_feeds_reader_export_next_steps_6421.py (not yet written)
- Depends on: 1.2
- Size: M

For lane-onboard after #5727. Engine first: the words on `ReadingOrderRead` from its pass's step, model and run; the page-order field and its choice as one audited action (the working pass's as-written by default); the rule that Reader, export, neighbours and next steps read the page order, checked against `page_export.py`, `segment_readings.py`, `compare_readings.py` and the recipe runner. Swift: the words and the badges on the picker and the list head; Delete Order on the picker, the row and its context menu with the sentence. Engine: the two refusals on `reading_order.delete`. No new route.

- test (to write): `test_orders_say_where_from_6421.py` and `test_page_order_feeds_reader_export_next_steps_6421.py` in fichero-server/tests/unit/api/ (the words per provenance; the choice as one undo; every reader of the order reads the page order)

#### Step 1.14 — orders seen on the page three ways, combined, and edited on the overlay (#6421)
- Behaviours: `source.editor.orders.seen-on-the-page-three-ways`, `source.editor.orders.combined-and-edited-on-the-page`, `source.editor.orders.a-flow-is-made-and-followed-across-pages`
- Tests: fichero-server/tests/unit/api/test_reading_orders.py, fichero/Tests/Unit/general/Models/CompareViewTests.swift, test_combine_orders_6421.py (not yet written), OrdersSeenOnThePageTests.swift (not yet written), OrderOverlayEditTests.swift (not yet written)
- Depends on: 1.5, 1.13
- Size: M

Also needs `source/models-chains-and-projects.md` Step 3.1 (the Flip mode) and `source/image-preparation.md` Step 1.5 (the mapped boxes). Engine: Combine Orders as one `reading_order.create` with its entries by the interleave or take-then rule. Swift: the numbered overlay on the mapped boxes (`prep.preview-draws-segments-on-the-selected-rendition`), the two-sided Compare component with orders as its sides in Side by Side, Overlay, Wipe and Flip, the overlay edits through the existing `reading_order.place` and `.renumber` and the one item table's segment verbs.

- test (to write): `test_combine_orders_6421.py` in fichero-server/tests/unit/api/ (interleave and take-then; sources untouched; one undo)
- test (to write): `OrdersSeenOnThePageTests.swift` and `OrderOverlayEditTests.swift` in fichero/Tests/Unit/general/Views/Preview/ (the numbered overlay; the three modes and the flip with two orders; a dragged number's place call; a renumber)

#### Step 1.15 — select takes you there: one reveal from every surface, every pane scrolls its row, Back and Forward on the window's history (#6413)
- Behaviours: `source.editor.select-takes-you-there-and-back`
- Tests: fichero/Tests/Unit/general/Models/ContentViewRestoredSelectionTests.swift, fichero/Tests/Unit/general/Models/RegionSelectionTests.swift, RevealAndBackTests.swift (not yet written)
- Depends on: 1.5, 1.9
- Size: S

Swift only: the Segments pane's and the Inspector rows' single click call `WindowState.revealSegments`; each pane scrolls its row on `revealCount`; a reveal pushes an entry on the window's existing navigation history with the view state and selection before it; Back and Forward are the existing items. No new engine call.

- test (to write): `RevealAndBackTests.swift` in fichero/Tests/Unit/general/Models/ (the one reveal from each surface; the scroll per pane; the history entry; Back and Forward restore state and selection)

#### Step 1.16 — Group / Make New From Selection and Ungroup: one audit set of existing actions, undone whole (#6413)
- Behaviours: `source.editor.group-makes-a-parent-from-the-selection`
- Tests: fichero/Tests/Unit/general/Models/RegionSelectionTests.swift, fichero/Tests/Unit/general/Views/Shell/MenuShortcutUniquenessTests.swift, test_group_is_one_audit_set_6413.py (not yet written), GroupUngroupTests.swift (not yet written)
- Depends on: 1.12
- Size: M

Engine: `segment.update_many` takes `parent_segment_id` with the kind and cycle checks of Step 1.12 (no new action); the set undo already exists. Swift: the two items in the one table with icons and proposed chords, the two calls held as one ⌘Z step through the set undo, the hull from the selection's shapes.

- test (to write): `test_group_is_one_audit_set_6413.py` in fichero-server/tests/unit/api/ (create + update_many undone whole; update_many's parent checks; Ungroup's lift + delete)
- test (to write): `GroupUngroupTests.swift` in fichero/Tests/Unit/general/Views/Inspector/ (the enabled rule; the calls; the set as one undo step)

#### Step 1.17 — reading levels: the Levels section, the working text the person can change, levels side by side and switched, the step line (#6429)
- Behaviours: `source.editor.levels-section-and-working-text`, `source.editor.levels-shown-side-by-side-and-switched`, `source.editor.step-line-reads-and-writes-a-level`
- Tests: fichero-server/tests/unit/api/test_reading_levels.py, fichero-server/tests/unit/api/test_compare_readers_5900.py, fichero/Tests/Unit/general/Models/CompareViewTests.swift, fichero/Tests/Unit/general/Views/Shell/MenuShortcutUniquenessTests.swift, InspectorLevelsTests.swift (not yet written), ShownLevelTests.swift (not yet written), StepLineLevelsTests.swift (not yet written), test_working_text_is_read_by_later_steps_6429.py (not yet written), test_step_line_reads_and_writes_6429.py (not yet written)
- Depends on: 1.5, 1.14
- Size: L

The look is `agent-work/status/briefs/readings-levels-look-2026-11-08.md` with the owner's two answers. Engine first: the working-text setting (page over project, default as_written) as one audited field read by the later steps and the page's constructed text; the compare answer's `levels` sides (the one contract addition); the step line's words from the job table and settings. Swift: the Levels section's rows, badges and verbs on the existing readings list and editor; the shared `shownLevel`, the Reader bar menu and the chords through the uniqueness test; Compare with levels as sides; Make <level>… through the selection-scoped Normalise start.

- test (to write): `InspectorLevelsTests.swift` and `ShownLevelTests.swift` in fichero/Tests/Unit/general/Views/Inspector/ (the rows and badges from a readings list; the verbs' calls; the shared level state and its fallback mark)
- test (to write): `test_working_text_is_read_by_later_steps_6429.py` and `test_step_line_reads_and_writes_6429.py` in fichero-server/tests/unit/api/ (the default and the page's choice; a Names run reading the chosen level; the step line per job and setting; the compare sides by level)

#### Step 1.18 — the agreement heat map: legend and non-colour cue, one map on the Preview and the Reader, choose a reading from the popover, levels as sides (#6438)
- Behaviours: `source.disagree.heat-map-legend-and-cue`, `source.disagree.one-map-on-preview-and-reader`, `source.disagree.choose-a-reading-from-the-popover`, `source.disagree.levels-as-sides`, `source.disagree.popover-lists-every-reader-and-the-lines-other-readings`, `source.disagree.agreement-is-character-similarity-defined-once-and-never-accuracy`
- Tests: fichero/Tests/Unit/general/Models/ReadingDisagreementTests.swift, fichero/Tests/Unit/general/Models/DisagreementWiringTests.swift, fichero/Tests/Unit/general/Models/CompareViewTests.swift, fichero-server/tests/unit/api/test_where_the_readers_disagree_5665.py, fichero-server/tests/unit/api/test_correct_a_line.py, DisagreementLegendTests.swift (not yet written), AgreementLayerSharedStateTests.swift (not yet written), DisagreementPopoverVerbsTests.swift (not yet written), CompareLevelsTintTests.swift (not yet written)
- Depends on: 1.4, 1.17
- Size: M

The behaviours live in `readings-and-apparatus.md` (APPROVED, no Build order of its own), under "Where the readers disagree"; this step is their home, as 1.17 is for the levels. Owner 2026-11-08: NOT in the dev build. No engine change: the map is `GET /api/documents/{page_id}/disagreement` as built (`source.disagree.route`), the pick is the existing correction (`representation.create`) or the existing choice route, and the level sides ride Step 1.17's compare selector. Swift only: the legend and cue on `DisagreementTint`'s three states, the Preview overlay over the word-box layer from the one store, the window's Agreement flag with its three doors, the popover's two verbs, and the tint over the compare rows.

- test (to write): `test_disagreement_lists_absent_readers_6451.py` in fichero-server/tests/unit/api/ (red first: the absent list per line with its why, N from the line, agreement unchanged) and `DisagreementPopoverEveryReaderTests.swift` in fichero/Tests/Unit/general/Models/ (the rows from the two answers, one verb Make This Count); amended 2026-11-08 21:25 for #6451: the popover's rows come from the disagreement answer (compared readers and the absent list) and the segment's readings list (the other readings), engine first with the failing test; and (manager 21:35) agreement defined once as 1 − d / L per reader, the line's mean, the page's length-weighted mean, the word share kept beneath, the definition one tap away, the CER against a corrected text beside it where one exists, never accuracy (`test_agreement_is_defined_once_6451.py`, `AgreementDefinitionTests.swift`, both to write)
- test (to write): `DisagreementLegendTests.swift`, `AgreementLayerSharedStateTests.swift` and `DisagreementPopoverVerbsTests.swift` in fichero/Tests/Unit/general/Models/ (the legend's words and the cue per tint; one flag three doors, both surfaces and the selection shared; the text composed for Use This Word and the one call per verb)
- test (to write): `CompareLevelsTintTests.swift` in fichero/Tests/Unit/general/Models/ (the tint and cue from compare rows with level sides; two sides never red)

#### Step 1.19 — Mark Unclear, Lost and Supplied on a stretch from the Reader, one existing action with a span, drawn everywhere, ⇧⌘U through the uniqueness test (#6451)
- Behaviours: `source.editor.mark-a-stretch-unclear-from-the-reader`
- Tests: fichero-server/tests/unit/api/test_editorial_facts.py, fichero/Tests/Unit/general/Views/Shell/MenuShortcutUniquenessTests.swift, ReaderMarkUnclearTests.swift (not yet written), test_editorial_record_a_stretch_6451.py (not yet written)
- Depends on: 1.4, 1.17
- Size: S

Owner 2026-11-08 21:25: improve the spec, then update the code. Engine first: a span inside the reading accepted and out of range refused in words, withdraw as the undo (the action exists; the test pins the span). Swift: the selection to code points per line through the line map, one request per line in one audit set, the Edit › Mark ▸ row in the command table (Step 2.1 of `ui/menus-and-commands.md`), ⇧⌘U through `MenuShortcutUniquenessTests`, the signs drawn in the Lines row and the Preview's inline text as the Inspector draws them. Review note 2026-11-08 23:15: the mark's `representation_id` is the reading SHOWN where the selection was made (the shown level's counting reading, `shownLevel`), as facts are per reading; the Inspector's Certainty and Damage section lists facts per reading with the level named. Not in the dev build.

- test (to write): `ReaderMarkUnclearTests.swift` in fichero/Tests/Unit/general/Models/ (the selection to code points, one request per line, the three kinds' spans, the chord)
- test (to write): `test_editorial_record_a_stretch_6451.py` in fichero-server/tests/unit/api/ (a span inside the reading; out of range refused; withdraw undoes)

#### Step 1.20 — the shown reading is the counting one and says so: the rule stated from the code, one label and switcher on every line, the live link from the Reader to the source pane (#6451)
- Behaviours: `source.editor.the-shown-reading-is-the-counting-one-and-says-so`, `source.editor.live-link-from-the-reader-to-the-source-pane`, `source.editor.live-link-carries-a-set-of-lines`
- Tests: fichero-server/tests/unit/models/test_counting_and_working_pass.py, fichero-server/tests/unit/api/test_reading_levels.py, fichero/Tests/Unit/general/Models/DisagreementWiringTests.swift, ShownReadingLabelTests.swift (not yet written), test_shown_text_is_the_counting_answer_6451.py (not yet written), ReaderToSourceLiveLinkTests.swift (not yet written)
- Depends on: 1.17, 1.18
- Size: M

Owner 2026-11-08 21:25 and the manager's addition 21:30. Engine first: the segment list's text is the counting answer under the stated rule, and carries the basis and the maker so the label needs no second request (`counting_readings` already works it out; the list row gains `counting_basis`, `counting_level` and `read_by`, the one contract addition, named here); the none-counts case names the newest person's reading for the label. Swift: ONE row model for the label, the switcher, the Inspector's Text section, the Levels section and the popover; the label and switcher on the Preview's inline text, the Lines row, the Content lens and the compare and disagreement line heads; the lenses that do not post on `.readerTextSelection` post, the disagreement store's selected word becomes the focused selection; the Preview pins the label at the lit line. None counts: the newest person's reading labelled "N readings, none chosen" (owner 2026-11-08 21:50, DECIDED). Not in the dev build.

- test (to write): `ShownReadingLabelTests.swift` and `ReaderToSourceLiveLinkTests.swift` in fichero/Tests/Unit/general/Models/ (the label per basis, the switcher's rows and pick, each lens publishing on the two seams, the label following)
- test (to write): `test_shown_text_is_the_counting_answer_6451.py` in fichero-server/tests/unit/api/ (the list's text per rule, the basis and maker on the row, none counts)

#### Step 1.21 — the pane title says what is showing when there is room; the Content view shows its tie to the lines and a click lights the line (#6458)
- Behaviours: `source.editor.pane-title-says-what-is-showing`, `source.editor.content-shows-its-tie-to-the-lines`, `source.editor.page-level-reading-of-any-level-is-tied-automatically-then-by-hand`, `source.editor.a-reading-records-who-made-it`
- Tests: fichero-server/tests/unit/check/test_tie_text_to_lines.py, fichero/Tests/Unit/general/Models/DisagreementWiringTests.swift, PaneTitleSaysWhatIsShowingTests.swift (written, not run), ContentTieMarksTests.swift (not yet written), test_any_page_level_reading_is_tied_6458.py (not yet written), TieToLinesVerbsTests.swift (not yet written), test_a_reading_records_who_made_it_6458.py (not yet written)
- Depends on: 1.20, 3.7 of source/models-chains-and-projects.md
- Size: M

Owner 2026-11-08 22:05, 21:46 and 22:15, spec first then code. Engine first for the two tie bullets: `after_page_reading` for every kind and level, the region unit for a translation, the row fields on every writer, the set undo (red tests first). Swift for the rest: the title's three forms from the row model Step 1.20 builds and the shared `shownLevel`, through the pane head's existing `ViewThatFits`; the margin marks from the Content view's spans and the tie figures the Inspector's glyph already reads (Step 3.7), the Untied block and the head line reused, the click on the two seams of #6455. Defaults taken without a question: glyphs only in the margin, no line numbers; marks at every width. Not in the dev build.

- test (to write): `PaneTitleSaysWhatIsShowingTests.swift` and `ContentTieMarksTests.swift` in fichero/Tests/Unit/general/Models/ (the three title forms and the summary rule; the glyph per span, the page-only state, the click publishing, the level rules)

#### Step 1.22 — run a workflow on a piece of content and on the latest, the step reading the chosen content, the page's content listed newest first in the pane (#6460, #6461)
- Behaviours: `source.editor.run-a-workflow-on-content-and-on-the-latest`, `source.editor.content-listed-newest-first-in-the-pane`
- Tests: fichero-server/tests/unit/api/test_reading_levels.py, fichero/Tests/Unit/general/App/RunAndChatMenuTests.swift, test_workflow_runs_on_a_reading_6460.py (not yet written), test_content_listed_newest_first_6460.py (not yet written), RunWorkflowOnContentMenuTests.swift (not yet written), ContentVersionsStripTests.swift (not yet written)
- Depends on: 1.20, 1.21
- Size: M

Owner 2026-11-08 22:25 and 22:36, spec first then code. Engine first: `SelectionKind.readings` (the one contract addition) resolved and said, the latest resolved at run time and recorded by id, a step reading its input reading's text and writing its output derived from it with the model and step on the row, the two lists ordered newest first (red tests first). Swift: the one Run Workflow ▸ component on the reading in its three homes and the command-table row (Step 2.1 of `ui/menus-and-commands.md`), the one row model behind the Content tab and the Versions strip. Defaults noted (strip collapsed, one row per run, relative time). Not in the dev build.

- test (to write): `test_workflow_runs_on_a_reading_6460.py` and `test_content_listed_newest_first_6460.py` in fichero-server/tests/unit/api/ (the readings target, the latest, the input and the derived output; the orders)
- test (to write): `RunWorkflowOnContentMenuTests.swift` and `ContentVersionsStripTests.swift` in fichero/Tests/Unit/general/Models/ (the three homes, the scope sentence; the strip and the list)

#### Step 1.23 — compare 2 to 4 readings in Reader › Content with the line's picture per row, edit any of them in line through the one editor (#6462)
- Behaviours: `source.editor.compare-two-to-four-readings-with-the-line-picture-and-edit-in-line`
- Tests: fichero/Tests/Unit/general/Models/CompareViewTests.swift, fichero-server/tests/unit/api/test_compare_readers_5900.py, CompareInLineEditTests.swift
- Depends on: 1.17, 1.18, 1.20, 1.22
- Size: M

Owner 2026-11-08 22:40, spec first then code (the Compare area, lane-onboard). Swift only: the compare answer already carries the picture and every reading's id; `ReaderLineRow` is the editor; the lens title's Compare ▸ picks from the newest-first list; the live link's two seams. No engine change. Not in the dev build.

- test: `CompareInLineEditTests.swift` in fichero/Tests/Unit/general/Models/ (the 2 to 4 rule, the picture per row, the one save path with derived_from and level, the post on the seams)

#### Step 1.24 — parallel text: source levels line by line beside prose translations, each clause aligned to its line range, both sides and the Preview lit together (#6463)
- Behaviours: `source.editor.parallel-text-view`, `source.editor.translation-aligned-by-clause-to-line-ranges`, `source.editor.parallel-text-lights-both-sides-and-the-preview`
- Tests: fichero/Tests/Unit/general/Models/CompareViewTests.swift, fichero/Tests/Unit/general/Views/Preview/ReaderPreviewLinkingTests.swift, fichero-server/tests/unit/check/test_tie_text_to_lines.py, ParallelTextViewTests.swift (not yet written), test_translation_aligned_by_clause_6463.py (not yet written), ParallelTextLiveLinkTests.swift (not yet written)
- Depends on: 1.17, 1.21, 1.22, 1.23
- Size: L

Owner 2026-11-08 22:45, the flagship example; spec first then code. Engine first: the `reading_alignments` rows (the one new store, minimal) and their read route, the clause split from the NLP pass, the alignment run through the tie job's chooser with the "translation clause" threshold row, the region fallback, the set undo, re-align on edit, the rows after a segment change (red tests first on the Ann sample page). Swift: Parallel Text as a Compare mode with prose columns, the column heads from the one row model, the in-line editor reused, the two seams for both directions. Export is a hook only, specified in `export/open-standards-profile.md`. Defaults taken without a question: clauses at the NLP pass's sentence and clause boundaries; one to three translation columns; the region as the fallback anchor. Not in the dev build.

- test (to write): `test_translation_aligned_by_clause_6463.py` in fichero-server/tests/unit/check/ (the spans, the ranges and scores, the fallback, the set undo, re-align, a split)
- test (to write): `ParallelTextViewTests.swift` and `ParallelTextLiveLinkTests.swift` in fichero/Tests/Unit/general/Models/ (the sides and labels, the rule of three; clause to lines and back, the union)

#### Step 1.25 — the Order list edits like Finder: rename, move, menus, drag, selection that follows (#6476)
- Behaviours: `source.editor.order-list-edits-like-finder`, `source.editor.order-list-selection-shows-everywhere`, `source.editor.order-list-moves-with-command-arrows`, `source.editor.order-list-context-menu-and-menu-commands`, `source.editor.order-list-drags-out-and-into-a-workflow`, `source.editor.order-list-drag-reorders-and-reparents`, `source.editor.correct-this-line-shows-the-ink`, `source.editor.preview-shades-the-order`, `source.editor.preview-has-three-modes`, `source.editor.layout-order-is-plainly-labelled`, `source.editor.empty-order-fills-the-pane`, `source.editor.toolbar-follows-the-mode`, `source.editor.split-and-edit-points-are-audited`, `source.editor.renditions-sit-with-the-flip-arrows`, `source.editor.display-menu-has-order-switches`, `source.editor.selection-is-shared-without-a-preview`, `source.editor.top-path-names-the-selection`, `source.editor.segment-verbs-are-the-same-everywhere`, `source.editor.reader-shows-versions-of-a-segment-on-request`, `source.editor.reader-line-discloses-its-versions`, `source.editor.kind-has-its-own-icon`
- Tests: fichero/Tests/Unit/general/Models/ReadingOrderMoveTests.swift, OrderRenameTests.swift, OrderListSelectionTests.swift, OrderListMoveKeysTests.swift, OrderListMenuTests.swift, OrderListDragTests.swift, PreviewShadesTheOrderTests.swift (not yet written), test_segment_name_6476.py (not yet written)
- Depends on: 1.5, 1.9, 1.15
- Size: L

Owner 2026-11-09, in order, each its own commit and test: (a) Return renames, double-click reveals, a click selects only (line text through `CorrectLine`; the region name needs the engine's optional segment name, one red test first); (b) ⌘↑/⌘↓ move; (c) the context menu from the one item table, then the menu-bar commands; (d) selection both ways with the Segments list and the Preview; (e) drag out and drag onto a workflow; (f) check the Preview's order shading. Pure functions (the edit state, the move target, the payload) carry the tests; what only the window can show is marked "not run" for the owner's check in Xcode.

#### Step 1.26 — rotation of sideways text: rotate a region or line as one audited action, read and drawn upright (#6494)
- Behaviours: `source.editor.rotate-a-segment-as-one-action`, `source.editor.rotated-segment-reads-upright`, `source.editor.preview-draws-the-rotated-box`
- Tests: SegmentRotationTests.swift (not yet written), UprightCropTests.swift (not yet written), test_segment_rotation_6494.py (not yet written)
- Depends on: 1.2, 1.9
- Size: M

Engine first: confirm `segment.update` / `update_many` accept an anchor whose only change is `rotation` (normalised to 0 ≤ r < 360), one audit row, undo by `restore_version`; one red test. App: `SegmentRotation` (pure: right/left/180/set, normalise), the four items in the one `SegmentVerbMenu`, then the shared upright crop used by `ReaderLinesView`, `CorrectLine` and the compare rows, last the Preview box and arrow. Each its own commit. Test list for the owner after each commit: (1) rotate a line right, one ⌘Z undoes it; (2) three lines selected, one rotate, one ⌘Z; (3) the Reader row shows the writing upright; (4) the Preview box shows the up arrow.

#### Step 1.27 — one segment row in every lens: picture, hierarchy, every reading indented and editable (#6492)
- Behaviours: `source.editor.segment-row-is-the-same-in-every-lens`, `source.editor.segment-row-carries-the-shown-reading-facts`, `source.editor.segments-list-starts-at-the-page-with-its-orders`
- Tests: SegmentRowModelTests.swift (not yet written), fichero/Tests/Unit/general/Views/Reader/ReaderLinesTests.swift
- Depends on: 1.20, 1.23
- Size: M

One `SegmentRowModel` in Models (picture, shown reading, `ReadingTree`), drawn by the Reader's Lines and Content views, the Segments pane's List, Strip and Grid, the Inspector's children and the Order list; each change updates its one row. Each surface its own commit, each seen in the running app.

#### Step 1.28 — the segment's facts as icons, inherited values saying where they came from (#6482)
- Behaviours: `source.editor.segment-row-shows-its-facts-as-icons`
- Tests: fichero/Tests/Unit/general/Models/SegmentsFilterTests.swift
- Depends on: 1.27
- Size: M

The icons from the page's one facts answer on the row of 1.27; inherited values dimmed, their source in the tooltip. The parent-segment walk is the engine's `source.lang.cascade-walks-the-parent-segments` (#4938); until it lands the icons show the levels the engine already reports.

#### Step 1.29 — the Segments pane filters: a bar at the bottom, the same rule in every lens (#6476)
- Behaviours: `source.editor.segments-list-has-a-filter-bar`
- Tests: fichero/Tests/Unit/general/Models/SegmentsFilterTests.swift
- Depends on: 1.27
- Size: M

One pure `SegmentsFilter` (query and facets in, the matching ids and their ancestors out), then the bar under the list, then the strip and grid. The row facts it filters on are `SegmentRowFacts` (1.28).

#### Step 1.30 — the Inspector's segment pane in groups: picture first, empty groups hidden, one Add menu (#6413)
- Behaviours: `source.editor.inspector-segment-pane-is-laid-out-in-groups`
- Tests: InspectorSegmentLayoutTests.swift (not yet written)
- Depends on: 1.28
- Size: M

A pure `InspectorSegmentLayout` decides which groups show and in what order; the view draws them in the grouped form style. `SegmentInspectorView` is over its line cap, so the groups move out to their own files as they are touched.

#### Step 1.31 — the segments stay true: list, Order tab and drawing refresh on the page's event; a drawn region is always made; the drag into a region restored (#6574, #6580, #6577)
- Behaviours: `source.editor.segments-follow-the-page-change-event`, `source.editor.drawing-a-region-always-makes-it`
- Tests: SegmentsFollowThePageTests.swift (not yet written), test_a_runs_pass_raises_the_page_event.py (not yet written), RegionDrawTests.swift (not yet written)
- Depends on: 1.25
- Size: M

Bug fixes first (owner 2026-11-13): the drag-into-a-region regression (#6577, `source.editor.order-list-drag-reorders-and-reparents`, which stays in Step 1.25) is found by running the existing `OrderListReparentDropTests.swift` against the real drop; then the event refresh, then the draw.

#### Step 1.32 — one order control on every surface, one default, near-duplicates folded, titles with source and date (#6576, #6421)
- Behaviours: `source.editor.orders.one-control-on-every-surface`, `source.editor.orders.one-default-not-near-duplicates`
- Tests: OrderControlEverywhereTests.swift (not yet written), test_orders_same_as.py (not yet written), ReadingOrderPickerDefaultTests.swift (not yet written)
- Depends on: 1.13, 1.31
- Size: M

Engine first (`same_as` on the list answer; the title with source and date on `ReadingOrderRead`), then the picker on the Source bar, the Segments head and the Reader's bar. The combine of two or more orders, named and chosen, is Step 1.14 as re-scoped 2026-11-13; `ui/panes-workspaces.md`'s build order (Stage 3) orders it after this step.

#### Step 1.33 — the engine lists a page's layouts and readings, newest first, with Latest and best (#6670)
- Behaviours: `source.editor.shown.layouts-and-readings-are-listed`, `source.editor.shown.latest-and-best-are-marked`
- Tests: test_page_layouts_and_readings.py (not yet written)
- Depends on: 1.32
- Size: M

Engine only. The route and its answer model; a line reading's stable id; `is_latest` from the page's last step run;
`is_best` for the layout from the working pass; the reading's `is_best` and its test case come with Step 1.35. Regenerate the
OpenAPI client with the project's generator; no hand edit.

#### Step 1.34 — the read routes answer with the shown reading; an unknown one is refused (#6670)
- Behaviours: `source.editor.shown.reads-take-the-shown-reading`
- Tests: test_reads_take_the_shown_reading.py (not yet written)
- Depends on: 1.33
- Size: M

Engine only. `layout` and `reading` on the segments answer, `reading` on the page's text route, both on the Reader's
page view route; the 404 and the 409 in words; no write of any kind. List every reader of `_with_texts` and the text
route's shared cache first and run their tests. Regenerate the OpenAPI client.

#### Step 1.35 — set the best reading, and align a page reading onto a layout, each one undoable action (#6670)
- Behaviours: `source.editor.shown.best-is-set-as-one-action`, `source.editor.shown.page-reading-aligns-onto-a-layout`
- Tests: test_set_best_and_align.py (not yet written)
- Depends on: 1.34
- Size: M

Engine only; waits for questions 1, 8 and 9. `reading.set_best` and `reading.align_to_layout` as registered actions
with their inverses and refusals; the alignment calls `align_and_build_artifact` and adds no second aligner. The
existing align-transcript route stays until its callers are counted. Regenerate the OpenAPI client.

#### Step 1.36 — the one shown layout and reading per page per window, read by every surface (#6670)
- Behaviours: `source.editor.shown.one-shown-layout-and-reading-per-page-per-window`
- Tests: ShownReadingSurfacesTests.swift (not yet written)
- Depends on: 1.34
- Size: M

App; waits for questions 2, 3 and 6. `pickedPassByDocument` becomes the shown pair, keyed by window and page, in one
renaming commit; then the Segments rows, the Reader's lines, the Reader's page text and the Source's text each ask
the engine with it. The menus still list passes after this step; a pass picked changes the text too.

#### Step 1.37 — Layout ▾ and Reading ▾ in the Source head: sections, order, Latest, the best in bold (#6670, #6741)
- Behaviours: `source.editor.shown.layout-and-reading-menus`
- Tests: ShownReadingMenuTests.swift (not yet written)
- Depends on: 1.33, 1.36
- Size: M

App; waits for the owner's head work (#6741) to land and for questions 5 and 10. `PassChoice` builds both menus'
rows from the listing as a pure function (the test's subject); `PassPickerMenu` draws them; the Pass menu's two
mounts become the one component. Align to Layout… and Promote… are listed and disabled until Step 1.38.

#### Step 1.38 — the labels that say what is shown and promoted; Promote…; Align to Layout… (#6670)
- Behaviours: `source.editor.shown.every-surface-says-what-is-shown-and-promoted`
- Tests: ShownReadingLabelTests.swift (not yet written), ShownReadingMenuTests.swift (not yet written)
- Depends on: 1.35, 1.37
- Size: M

App. One label function for the three places; Promote… through the set-best action and the window's undo; Align to
Layout… through the align action, its refusal shown as worded. The app half of
`source.editor.shown.page-reading-aligns-onto-a-layout` is this step's; its line stays in Step 1.35.

#### Step 1.39 — the page text panel; the renditions menu only where there is a choice (#6670, #6741)
- Behaviours: `source.editor.shown.page-text-has-a-panel`, `source.editor.shown.renditions-stay-their-own-menu-shown-where-there-is-a-choice`
- Tests: ShownReadingSurfacesTests.swift (not yet written), RenditionsMenuShownTests.swift (not yet written)
- Depends on: 1.37
- Size: M

App; the renditions half waits for question 4. The panel beside the page and the Reader's page view read the one
shown value. The always-shown renditions menu of the owner's polish branch goes back to shown-with-a-choice.

#### Step 1.40 — seen in the running app, and the manual's section (#6670)
- Behaviours: `source.editor.shown.seen-in-the-running-app`, `source.editor.shown.manual-says-layouts-readings-renditions`
- Tests: LayoutAndReadingUITests.swift (not yet written)
- Depends on: 1.38, 1.39
- Size: M

The window test last, on the engine harness, its three cases in the order a person does them; then the manual's
"Renditions, layouts and readings" section, written from what the test showed, and this spec's `Manual:` line naming it.

#### Step 1.41 — a reading is named from one table, says the step that made it, and a step's translation is listed by its language (#6429, #6492, #6463)
- Behaviours: `source.editor.reading-names-come-from-one-table`, `source.editor.a-reading-says-the-step-that-made-it`, `source.editor.a-step-translation-is-listed-by-its-language`
- Tests: test_reading_names_are_served_once, test_page_readings_list_translations_by_language (fichero-server/tests/unit/api/, to write); ReadingNameOnEverySurfaceTests, ReadingMakerNameTests, StepTranslationListedByLanguageTests (fichero/Tests/Unit/general/Models/, to write)
- Depends on: 1.17
- Size: M

Design review 2026-12-10; DRAFT until the owner rules. Engine first (the names table served with the readings), then
the labels. What that table holds for the readings a recipe makes is `processing-model.md`, section C. After `processing-model.md` Step 1.1 for the step names and `recipe-designer.md` Step 20.2 for the translation's language;
showing a translation beside its lines stays Steps 1.17, 1.24 and 1.27.

#### Step 1.42 — manage a page's orders and flows in one sheet (#7109)
- Behaviours: `source.editor.orders.managed-in-one-sheet`, `source.editor.orders.rename-duplicate-default-reorder-are-audited`, `source.editor.orders.flows-listed-changed-and-removed`, `source.editor.orders.outline-lists-orders-and-flows-read-only`; `inspector.artifacts-grouped-by-kind` (`build-notes-inspector.md`)
- Tests: test_reading_order_manage_7109.py, test_flow_continuations_7109.py, ManageOrdersModelTests.swift, ArtifactKindGroupingTests.swift, ManageOrdersUITests.swift
- Depends on: 1.13, 1.32
- Size: L

Engine first, one action per commit with its tests (rename, duplicate, set_default, reorder, the delete refusal, the continuations route, flow_update, flow_remove), then the regenerated client, then the sheet and its model, the Outline rows, the Artifacts groups, and the one UI test.

## Open questions

1. **Ruled** (manager 2026-11-30; the owner may change it): as written: each chord stands only if `MenuShortcutUniquenessTests` and the system-chord audit accept it. The proposed chords (⌥⌘A outside the Reader, ⌥⌘N, ⌥⇧⌘N, Edit Shape's free chord, Split's ⌥⌘S, Run next step's ⌥⌘⏎) stand only if `MenuShortcutUniquenessTests` and the system-chord audit accept them; a collision picks another chord, never a second meaning for one.
2. **Ruled** (manager 2026-11-30; the owner may change it): it stays a tool-bar state; handles on any selection are later, as recommended. Whether Edit Shape stays a tool-bar state or becomes handles that appear on any single selection with no tool at all (recommended later, once a drag on a selected shape is told apart from a pan).
