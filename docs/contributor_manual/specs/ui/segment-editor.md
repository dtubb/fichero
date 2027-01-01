# Segment Editor Tools — the Source pane and segment lines — Design Spec (#TBD)

> **A slice, not the owner (2026-12-20, #8203).** The segment editor has one owner spec, `source/segment-editor.md`; this file is its tools slice (what each correction does under the hand).
> Read the owner first; the chords are `ui/keyboard-shortcuts.md` and the menu bar is `ui/menus-and-commands.md`.

> Milestone: source-model
> Manual: TBD — the "Editing the layout of a page" section tracked by `../source/segment-editor.md`
> must also tell a researcher how to merge, split, reassign and redraw lines, how to cut words,
> and what the Pencil does on the iPad.
>
> Design-led (Testing Constitution). The creative director owns this intent; tests enforce it;
> code makes them pass. **Status: DRAFT — awaiting approval before tests/code.**
> Direction given 2026-11-13 (paraphrased throughout). This file is the TOOLS slice of
> `../source/segment-editor.md`, which stays the umbrella: the Source view and its panes, editing a
> page by its text (`source.textedit.*`), the Segments pane, colours and hierarchy, the speed
> trial, and the rulings of 2026-09-27 and 2026-10-04 all live there and are not repeated here.
> This file says what each correction feels like under the hand, what the engine has to do for
> it, and in what order it is built. Ids here are `segment-editor.*`; where an umbrella behaviour
> already covers part of one, it is named and built on, never restated.
> Tags: [OK] built · [PARTIAL] exists in part / not wired · [GAP] not built · [BROKEN] seen fail.

## Intent

The segmenter (Kraken's blla, or a YOLO region detector) hands a page back as regions, text
lines with an outline and a baseline, and a reading order. People look at hundreds of those
pages before any transcription is trusted, and the corrections they make are few and repeated:
join two lines the segmenter cut in two, cut one it fused, move a note out of the main block,
redraw a baseline the model missed, fix the order, say what a region is. The editor is tuned
to those corrections. It is not a drawing program: there is one selection, a handful of tools,
a modifier for the next most common thing, and no dialog on the way to any of them. It is the
same editor on the Mac with a mouse and on the iPad with a finger and the Pencil.

Everything below holds to the rules the umbrella already fixed: shapes are edited in the Source
view and readings are typed in the Reader; the editor owns no data; **every edit is one audited,
undoable action sent to the engine**, which answers with the changed segments; the app is a
client of the generated OpenAPI client; the logic (geometry, cuts, order) is the engine's, so
MCP, the command line and a workflow can make every edit a hand can.

## What exists today (read on disk 2026-11-13)

Engine (`fichero-server/src/fichero_server/api/routes/document/segments.py`,
`reading_orders.py`, `segment_readings.py`):
- Audited, undoable actions: `segment.create`, `create_many`, `update`, `update_many`, `delete`,
  `undelete`, `merge` / `unmerge`, `split` / `unsplit`, `carry` / `uncarry`, `match_propose` /
  `match_accept` / `match_reject`, `pass_create` / `pass_delete` / `pass_restore`,
  `restore_version`; `reading_order.create` / `delete` / `place` / `remove` / `restore_place` /
  `renumber`; `representation.create` for a reading. Every write takes the version last read
  and refuses a changed row (`source.segment.versioned-alone`).
- The `segment.update` action takes an anchor (rect, polygon, extra shapes), a `baseline` on its own,
  `kind`, `parent_segment_id`, `is_furniture`, `mark_state`, language, script, direction.
- The `segment.merge` action keeps one id and leaves forwarding notes; `segment.split` takes explicit
  `parts` (anchor, baseline, `reading_span`) **or** `at_offset`, which cuts the box in
  proportion along the line's direction and marks both parts `cut: estimated`, because, in the
  code's own words, nothing records where a character sits on the image (`_parts_cut_at`,
  `estimated_cut`). Merge and split keep the parts in every reading order (`source.segment.delete-is-undoable`).
- A segment's picture cut to its outline and straightened on its baseline
  (`media/segment_pictures.py`, `_straightened`).
- Geometry is stored as fractions of the page's upright photograph whatever image a step read;
  `media/current_image.py` and `media/frame_map.py` carry shapes between the photograph, a
  person's edit chain and a run's rendition, and refuse an image whose frame cannot be worked out.
- Reading order from geometry: `media/layout_order.py` (`reading_order`, columns, right-to-left).
- Kraken: `llm/kraken_runtime.py` segments with blla and reads with a recognition model
  (`_read_given_raw`, `read_given_lines`); per line it keeps the text, the line confidence and
  the per-character confidences. **It does not keep Kraken's per-character cuts** (section 7.2 below).
- A reading row already has `char_confidences` and `char_positions` (each character's place
  along the line, 0 to 1), served by `GET /api/segments/{id}/readings`. **No producer writes
  `char_positions`**; only tests do.
- Apple Vision's word boxes are kept packed per line (`source.words.packed-per-line`).
- ALTO export writes a `String` per word segment with its box; PAGE XML carries `custom`
  attributes both ways (`formats/alto.py`, `formats/pagexml.py`); both have a loss report.
- The Kraken training set is PAGE XML beside each photograph (`training/kraken_set.py`), lines
  with a baseline and some text, flagged lines left out.

App (`fichero/fichero/Views/Preview/ImageViewer/Regions/`, `fichero/fichero/Models/`):
- `RegionInteractionLayer` (Mac only, `#if os(macOS)`): click, shift-click and band selection;
  move one box; the one Shape tool draws a box, a polygon or a baseline; `+Reshape` drags a
  point, adds one on a side, removes one with ⌥-click; arrow keys nudge the pressed point by a
  pixel (ten with ⇧); ⌫ deletes in the mode; Join is ⌥⌘J with a plan (`SegmentEditCommand.mergePlan`)
  and no caller yet; `SegmentEditingMode` decides what Edit Segments allows; `SegmentEdit.move/set/delete/join`
  build the requests; `SegmentEditRunner` sends them and registers undo by audit id.
- `PreviewPointerFeed` is the one input seam on the Mac; `ZoomableImagePreviewIOS` zooms and
  pans and has no segment editing at all (`source.editor.one-input-seam` is a GAP).
- `SegmentShapes` draws a segment as its shapes and reshapes them; `RegionColours` gives each
  region a hue and its lines a gradient along the order; `SegmentSelection` is the one selection.
- PDF pages: select and reshape only (`SegmentVerbs.pdfPage`). The import saves a born-digital page's words and rectangles as a geometry artifact (#4418,
  `_save_pdf_text_layer_geometry`), but they never become segments, and a segment selected in a list
  is not highlighted on the PDF page (#6664, Stage 8).

## Prior art (what is adopted, what is done differently)

- **eScriptorium** has the closest editor: select, merge, cut with a line, link lines to a
  region, edit baselines, and *recalculate masks* (line polygons) from baselines by calling
  Kraken's polygonal-environment routine over the page image. Its merge joins baselines end to
  end. Fichero adopts those four verbs and the recompute-from-baseline call, and makes every
  one of them an audited engine action rather than a canvas edit saved later.
- **Transkribus** adds reading-order editing by numbered overlay and a text-region type list;
  adopted. Its many tools and dialogs are not: Fichero keeps one Select tool with modifiers.
- **Kraken's own serialisers** (ALTO and PAGE) write words and glyphs from the recogniser's
  per-character cuts; section 7 derives words the same way and says what the cuts cannot do.
- **Apple's Pencil conventions** (PencilKit, Notes, Freeform): the Pencil draws while a finger
  scrolls, a two-finger tap undoes, palm rejection is the system's, lasso selection is a drawn
  loop. Adopted as the iPad grammar; nothing is invented there.
- **Procreate / Pixelmator** brush selection (paint a mask, hold a modifier to subtract):
  adopted for the brush selection and the paint-to-polygon tool, with the size on a slider.
- Illustrator's pen tool, nested groups and compound paths are deliberately not the model: a
  line is a polygon and a baseline, and the common fix must never need a vertex.

## User stories

1. A researcher opens a page Kraken segmented. Two short lines of one sentence were found as
   two; she drags across both and presses ⌥⌘J. One line, its reading joined, one step to undo.
2. Two lines of a cramped hand came back as one tall line. He holds K, draws a stroke across
   the fused line between the two baselines, lets go. Two lines, each with its own baseline,
   the reading cut at the nearest word gap.
3. A marginal note was folded into the main text block. She drags the note's line out of the
   block onto the margin region; it is now that region's line and sits in its order.
4. The segmenter missed a faint line. He holds the Pencil along the ink; the stroke becomes a
   baseline, the engine draws the outline around it, and the new line is in the order between
   its neighbours.
5. A baseline wanders off the ink at one end. She drags the baseline's last point onto the ink
   and presses ⌘⇧R; the outline is redrawn from the corrected baseline.
6. The page reads in the wrong order: a second column is interleaved with the first. He turns
   the order overlay on, clicks the lines in the order they should read, and is done.
7. Twenty pages of a register have the same three regions in the same places. She corrects
   one, chooses Apply Regions to Similar Pages, and reviews the proposals on the rest.
8. A page is read; she wants word boxes for a name index. Cut Words derives them from the
   recogniser's character positions; where the hand is cursive the cuts show as uncertain,
   and she drags two of them.
9. Before exporting to PAGE XML, the validator lists a line outside every region and a
   self-crossing polygon; she fixes both from the list.
10. On the iPad in the archive, with the Pencil, she merges, cuts and redraws through a box of
    pages without a keyboard; a two-finger tap undoes.

## The interaction model

### Tools, modes and modifiers

One tool is always armed: **Select**. The others are **modes** a person steps into and out of,
and three of them are also **spring-loaded**: hold the key for a stroke, let go, back to Select.

| Tool | Key | Spring-loaded | What a drag does |
|---|---|---|---|
| Select | Esc | — | band (marquee); ⌃-drag lasso; ⌥-drag draws a new box; ⌥-clicks place a baseline (⌥-double-click or Return finishes); drag on a selected shape moves it; drag a handle reshapes |
| Select Brush | B | hold B | paints a selection mask; ⌥ subtracts; `[` `]` size |
| Knife | K | hold K | one stroke cuts every line it crosses |
| Marker | M | hold M | freehand outline (closed) or baseline (open), simplified on release |
| Line Brush (the Paintbrush) | P | — | paints a polygon along the ink; width on a slider, pressure optional |
| Order | O | — | click segments in sequence to set the reading order |
| Expand Vertically | V | — | a drag over the selection moves the top or bottom edge only (`segment-editor.expand-one-axis`) |
| Expand Horizontally | H | — | a drag over the selection moves the left or right edge only |
| Shape (box / polygon / baseline by points) | S | — | the umbrella's one Shape tool, unchanged (`source.editor.draw-shapes`) |

Space held pans in any tool. The Pencil's double-tap switches between the current tool and
Select (the system's gesture; a setting may map it to the last tool instead).

Rules:
- Escape, in order: cancels a stroke in progress; leaves the current mode for Select; clears
  the selection. One thing per press, never two (`WindowState.abandonDrawing` already does
  the first).
- A spring-loaded tool lasts one stroke. Letting go mid-stroke finishes the stroke.
- A tool never opens a dialog. Its one or two settings (brush size, marker smoothing,
  paintbrush width, pressure on or off) are a small popover on the tool's button, remembered
  per window.
- Nothing writes a segment outside Edit Segments (`source.editor.segment-focus`). Outside it,
  Select selects and the tools are not offered.

### Cursor states (Mac) and the hover

| Over | Cursor | Hover feedback |
|---|---|---|
| empty page | arrow (crosshair in a drawing tool) | none |
| a segment | arrow | the smallest segment under the pointer gets the hover wash and its label (`source.editor.hover-picks-the-line`) |
| a selected segment's body | open hand; closed while moving | — |
| a handle (point) | crosshair | the handle fills |
| a side midpoint | crosshair with a plus | a hollow handle appears |
| a handle with ⌥ | crosshair with a minus | — |
| a cut mark (word / character) | horizontal resize | the mark thickens and its two words' text shows |
| a line while dragging another line | copy cursor over a region that will take it | the target region's outline lights |
| Knife, Marker, Brush | the tool's own cursor; the Brush shows its size as a circle | — |

Touch has no cursor: the hover feedback appears on the first finger-down and the handle
targets are at least 44 pt.

### Selection feedback

- Selected segments draw the Mac selection look the umbrella fixed (`source.editor.selection-like-preview`):
  a filled wash in the region's hue and a 2 px outline; handles only when exactly one is selected,
  or for every selected segment when fewer than six are.
- A selection of mixed kinds shows a count in the head ("3 lines, 1 region") and the verbs that
  apply to all of them; the rest are disabled with the reason in their help text.
- The selection is the one selection the Reader, Inspector and Segments pane share
  (`source.editor.selection-shared`); the brush and lasso write to it the same way a click does.

## The tools, one by one

### Structure: merge, split, reassign

- `segment-editor.merge-lines` — **[OK]** (→ #4941; app + engine; builds on `source.editor.join-is-easy`, #6182) two or
  more selected lines and ⌥⌘J become one line: the first picked keeps its id; the outlines are
  joined into one polygon (their union, hulled across the gap when they do not touch); the
  baselines are joined end to end in the page's reading order; the readings join with the
  script's separator; the result sits where the first line sat in every order; the others
  leave forwarding notes. **Across different regions (owner 2026-11-13):** the other lines are
  moved into the first line's region and merged in the same action, one undo; the merged line
  is that region's line in its order. (This overrides the refusal `source.editor.join-is-easy`
  wrote; `segment.merge` gains the move.) *Built (2026-11-13):* `segment.merge` with `join_geometry`
  and `move_into_region` (off by default, so the Reader's join is unchanged): the union on a raster,
  hulled across a gap (`media/line_join.py`), the baselines end to end in reading order, the readings
  joined with the script's separator, the move across regions, one undo (`unmerge` with
  `keep_restore`) and redo; the Preview's Join sends both flags (`SegmentEdit.join(_:asLines:)`).
  The key is ⌥⌘J, the owner's ruling of 2026-11-08 in menus-and-commands.md. Lines measured on another image are refused, not carried. *Tests:* `tests/unit/api/test_segment_merge_lines.py` (union,
  hull, baseline order, across regions is one action and one undo); `SegmentJoinTests.swift`.
- `segment-editor.move-keeps-selection` — **[OK]** (→ #7089; app) after a move of one or more segments by dragging, the moved
  segments stay selected, in the Preview, the Inspector and the Segments list; ⌘Z puts them back and keeps them selected
  (`SegmentEdit.selectionAfterMove`, written again by segment id after the store re-reads, since a box's identity key
  includes its rect and a moved box was no longer found). *Tests:*
  `fichero/Tests/Unit/general/Views/Source/SegmentMoveSelectionTests.swift`.
- `segment-editor.join-selects-the-joined-segment` — **[OK]** (→ #7068; app) after a Join answers, the selection is the
  kept segment (the first picked), so the Inspector shows the joined line; after ⌘Z it is the segments that were joined,
  after ⇧⌘Z the kept one again. The Preview's Join and the segment menu's Join both do it, once the store has re-read the
  page (`SegmentEdit.selectionAfterJoin`: the kept id alone while the others are gone, all ids once they are back); the
  Join no longer clears the selection. Boxes with a zero rect and no text are found again by their segment id, so the
  kept one is lit, not the first. *Tests:*
  `fichero/Tests/Unit/general/Views/Source/SegmentJoinSelectionTests.swift` (`joinedSelectsTheKept`,
  `undoneSelectsTheRestored`, `zeroRectBoxesAreToldApartByTheirId`).
- `segment-editor.join-lines-in-the-same-row` — **[OK]** (→ #7071; engine + app) Edit › Segments ▸ Join Lines in the Same
  Row (⌥⇧⌘J), the Preview's context menu and the line verb menu join the lines that share a row into one line each: the
  selection's lines, or the page's when none is selected. A row is lines of one region (the same parent) whose heights
  (widths for vertical text) overlap by at least half of the shorter, chained; the first line in reading order keeps its
  id. The engine's `GET /api/segments/document/{doc_id}/join-rows-preview` names the rows and the lines left alone, and
  one `segment.join_rows` (`POST /api/segments/join-rows`) joins every row in one undo step (`segment.unmerge_rows` is its inverse). *Tests:*
  `fichero-server/tests/unit/api/test_segment_join_rows.py`,
  `fichero/Tests/Unit/general/Models/SegmentJoinRowsTests.swift`.
- `segment-editor.join-rows-keeps-parts-as-words` — **[OK]** (→ #7071; engine) the words of the joined lines become the
  kept line's words, in page order. *Tests:* `fichero-server/tests/unit/api/test_segment_join_rows.py` (`TestPartsAsWords`).
- `segment-editor.join-rows-says-what-it-will-do` — **[OK]** (→ #7071; app) before it joins, the page's notice says how
  many lines go into how many rows and how many lines are left alone; once done it says what it did; when no two lines
  share a row it says so and sends nothing (`SegmentEdit.joinRowsWillSay`, `joinRowsDone`, `joinRowsNothing`). *Tests:*
  `fichero/Tests/Unit/general/Models/SegmentJoinRowsTests.swift`.
- `segment-editor.merge-regions` — **[PARTIAL]** (→ #4941; engine) two or more selected regions and ⌥⌘J become one region
  whose outline is the union; their lines become the kept region's lines, interleaved into its
  order by page position (`layout_order`), with the result shown before it lands as a
  highlighted order overlay for two seconds.
  *Built (2026-11-13):* `segment.merge` with `join_geometry` moves what the absorbed members held
  (a region's lines, a line's words) to the kept one, placed in every order that held them by
  page position (`place_in_page_order`), and `unmerge` puts parents and entries back; the
  Preview's Join on selected regions sends it. *Built (2026-11-14):* after a Join of regions lands, the
  page shows its order numbers for two seconds (`WindowState.flashOrderOverlay`), then hides them unless
  Show Order Numbers is on. *Not built:* showing the order before the merge lands (the merge lands at
  once, `segment-editor.every-edit-lands-at-once`), and lighting only the kept region's lines.
  *Tests:* `test_segment_merge_lines.py::TestMergeRegions`;
  `fichero/Tests/Unit/general/Views/Source/SegmentJoinTests.swift::mergedRegionsFlashTheOrder`.
- `segment-editor.split-knife` — **[OK]** (→ #4941; app + engine; refines `source.editor.cut`) a Knife stroke, a
  polyline drawn across one or many lines, splits every line it crosses at the crossing: the
  engine (`segment.split` gains `cut_path`, points in the frame of the image drawn on) cuts each
  outline along the stroke, cuts each baseline where the stroke crosses it, and gives each part
  its own baseline; a stroke that crosses a line twice makes three parts; a line the stroke only
  grazes (no baseline crossing) is left alone and said so in the answer. The reading is cut at
  the character whose position is nearest the crossing when positions are known
  (`segment-editor.char-positions-kept`), else in proportion and marked `cut: estimated` as
  today. One stroke over many lines is one action, one undo. *Built (2026-11-13):* `segment.split`
  with `cut_path` and `expected_versions` (the lines the stroke may cross), `media/line_cut.py`
  (crossings, baseline pieces, the outline cut along the stroke on a raster), the reading cut at the
  nearest `char_positions` else in proportion, `left_alone` naming grazed lines and lines with no
  baseline, the undo `segment.unsplit_many`; the app holds the Knife while K is down in Edit
  Segments and sends the stroke once on release (`SegmentEdit.knife`, `RegionInteractionLayer+Knife`).
  The Knife button (scissors) in the segment editor's tool row stays on until another tool is
  chosen; when it leaves lines alone the page says how many for five seconds
  (`SegmentEdit.knifeNotice`). *Built (2026-11-14):* a tap of K (pressed and let go with no stroke between)
  chooses the Knife until another tool is chosen; Esc puts it down before it clears the selection
  (`WindowState.letGoOfKnifeKey`). *Not built:* the Pencil.
  *Owner 2026-11-19 (#6734):* drawing a cut across a segment currently splits and saves nothing; the cut must split each
  segment it crosses into two, saved and undoable, with a test that drives the commit path. *Not built.*
  *Owner 2026-11-21 (#6734):* the Knife offers lines AND regions: a stroke across a region splits its polygon in two as
  it splits a line at its baseline. *Built (2026-11-21):* `segment.split` with `cut_path` cuts a named region's polygon
  along the stroke into the pieces it leaves (`media/line_cut.cut_region`); the first piece keeps the region's id, the
  others are new regions after it in the reading order, and each line of the region goes whole with the piece holding
  its baseline's middle (a line the stroke crosses inside a cut region moves, it is not cut again); a stroke that does
  not cut through leaves the region alone (`grazed`); one action, one undo (`segment.unsplit_many`). The app offers the
  shown pass's regions with its lines (`SegmentEdit.knife`).
  *Tests:* `fichero-server/tests/unit/api/test_segment_split_knife.py` (two crossings, graze, rtl, vertical; the undo
  takes the `cut` mark off the line again, 2026-11-14, as a version snapshot carries no metadata; `TestRegions`: a region
  becomes two with the right lines in each, undo restores it, a short stroke leaves it) and
  `fichero/Tests/Unit/general/Views/Source/KnifeStrokeTests.swift` (the stroke is sent once, in the drawn frame, with
  versions; `aTapOfKChoosesTheKnife`; `regionsAreOffered`).
- `segment-editor.split-at-a-point` — **[OK]** (→ #4941; app) with one line selected, ⌘⇧K splits it under the
  pointer (a vertical cut through that point at right angles to the baseline), for the common
  case where a stroke is more than is needed; the same engine call with a two-point `cut_path`.
  *Built (2026-11-13):* Edit › Segments ▸ Split Line at Point (⌘⇧K), at the point last pressed on the
  page (the Preview tracks presses, not hover), `SegmentEdit.splitAtPoint`. *Tests:*
  `fichero/Tests/Unit/general/Views/Source/KnifeStrokeTests.swift::splitAtAPoint`.
- `segment-editor.reassign-by-drag` — **[PARTIAL]** (→ #4941; app + engine) dragging a line (or a selection of lines)
  onto another region, in Select, makes them that region's lines: one `segment.reparent`, which
  also moves each line's entry, in every order that holds it, among the region's lines by page
  position (the entry keeps its id, so whatever is nested under it stays). The target region's outline lights while the drag is over it; dropping on no region
  makes the lines regionless (`source.editor.colour.regionless-lines-are-one-region`); dropping
  back where it started is nothing, not an action. ⌘-drag moves the shape instead (a move is
  the default when the drag stays inside the line's own region, a reassignment when it leaves
  it; the head says which while dragging). One drop, one undo: the undo puts back the parents AND
  the order entries where they were (`segment.restore_versions` with `order_entries`), and a redo
  moves them again. *Built (2026-11-14):* the engine half (`segment.reparent` places by page position
  in every order, `_reposition_entries`; the undo restores the entries) and the drag in Edit Segments:
  a drag of selected lines let go on another region, or on none, is one `segment.reparent`
  (`SegmentMover.drop`, the region holding the point, the smaller on a tie), the target region's
  outline lit while the drag is over it; inside their own region, or with ⌘, the box moves as before.
  *Not built:* the head's word while dragging.
  *Tests:* `fichero-server/tests/unit/api/test_segment_reassign_by_drag.py`;
  `fichero/Tests/Unit/general/Views/Source/ReassignDragTests.swift`.
  *Built note (#6577):* the drag landed 2026-11-14, after the report of 2026-11-13; the engine tests pass on base (`test_segment_reassign_by_drag.py`, `test_segment_reparent.py`: 12 passed). The Swift test was not run by the lane (no build in the jail). Status stays PARTIAL until the app run.

### Selecting and moving

- `segment-editor.select-marquee-lasso` — **[PARTIAL]** (→ #4941; app) a drag on empty page is a band; ⌃-drag is a
  lasso (a drawn loop), and ⌥-drag draws a new box (`source.editor.make-new-in-the-preview`; the owner's ruling of 2026-11-26); both select every segment whose outline is mostly (over half its area)
  inside, at the level being edited (lines by default; regions when the band starts on nothing
  and ⌘ is held). *Built:* the band on the Mac (`finishBand`, regions and words). *Built (2026-11-14):*
  the lasso (⌃-drag from empty page in Select, drawn dashed), the over-half rule and the level rule
  for the band and the lasso (`SegmentSelectionGestures.inside`, `level`: lines when the page shows
  any, regions with ⌘, else what is shown). *Not built:* touch. *Tests:*
  `fichero/fichero-core/Tests/FicheroCoreTests/SegmentSelectionGesturesTests.swift` (the click cases that name app-only types run hosted in `fichero/Tests/Unit/general/Views/Segments/SegmentSelectionClickTests.swift`).
  *Built note (#7033, found by reading, needs an on-screen check):* Select's press always starts the band, so a drag that
  starts ON a box (every press on a page) draws it; a click that does not move still selects. The band selects every box it
  touches or encloses (`SegmentSelectionGestures.touching`); the lasso keeps the over-half rule. The band runs in the Source
  view as well as Edit Segments. *Tests:* `fichero/Tests/Unit/general/Views/Segments/SelectPointerTests.swift`.
  *Built note (#7080):* a region wholly inside the band is selected too, with its lines; a band inside a region selects only
  the lines it touches (`SegmentSelectionGestures.bandHits`, `withLines`). One rule for every way of adding a region
  (click, ⇧-click, ⌘-click, band): the region comes with its lines, and ⌘/⇧-click on a selected region removes its lines too
  (`SegmentSelectionGestures.group`, `RegionSelection.toggleGroup`). *Tests:*
  `fichero/fichero-core/Tests/FicheroCoreTests/SegmentSelectionGesturesTests.swift` (`bandEnclosingRegion`, `bandInsideRegion`,
  `regionBringsLines`, `clickAddsAndRemovesGroup`).
- `segment-editor.select-shift-toggles` — **[PARTIAL]** (→ #4941; app) ⇧-click and ⇧-band add to the selection;
  ⇧-click on a selected segment removes it; ⌘A selects every segment of the level shown; ⌘⇧A
  selects the same kind as the selection ("select the same kind" from the umbrella); ⌘-click toggles one box, in the Source view
  too (#7033). *Built:*
  ⇧-click and band on the Mac, ⌘A (Edit › Segments ▸ Select All Segments: every box shown).
  *Built (2026-11-14):* ⇧-click on a selected segment in Edit Segments removes it (it no longer starts
  a move, `SegmentEditingMode.pressStartsMove`); Edit › Segments ▸ Select Same Kind (⌘⇧A,
  `SegmentSelectionGestures.sameKind`). *Built note (#7033, needs an on-screen check):* ⌘-click toggles a box as ⇧-click does.
  Join keeps its one shortcut, ⌘⌥J (no new chord; `canJoin` is tested in `SegmentJoinTests.swift`). *Tests:* `fichero/Tests/Unit/general/Views/Segments/SelectPointerTests.swift`;
  `fichero/fichero-core/Tests/FicheroCoreTests/SegmentSelectionGesturesTests.swift`.
- `segment-editor.simplify-always-answers` — **[OK]** (→ #7069; app + engine) Simplify always answers. When no point
  can be removed, `segment.simplify` answers success with `removed` 0 (not a 422; the usual audit row is written), and the
  page says "Simplify removed no points". An outline whose tolerance would leave fewer than three points (a baseline two)
  is simplified as far as that floor allows, not left as it was. The answer carries `removed`, the points taken out. The
  slider's release sends in any mode, not only Edit Shape, and only for the focused pane. The menu's tolerance is a
  thousandth of the page image's width in pixels, never under 2 (`SegmentEdit.menuSimplifyTolerance`). *Tests:*
  `fichero-server/tests/unit/api/test_segment_simplify.py` (`test_a_shape_already_simple_answers_removed_zero_and_is_left_alone`,
  `test_the_answer_says_how_many_points_went`, `test_a_dense_outline_at_a_big_tolerance_keeps_at_least_three_points_and_still_simplifies`,
  `test_an_outline_that_would_fall_under_the_floor_is_held_not_discarded`);
  `fichero/Tests/Unit/general/Views/Segments/SegmentSimplifyTests.swift` (`releaseIsForTheFocusedPane`, `noticeReadsTheEnginesCount`, `menuToleranceScalesWithTheImage`).
  *Not built:* ⌘Z on a Simplify that removed nothing is refused by the engine (the audit row holds no segment to restore).
- `segment-editor.select-brush` — **[PARTIAL]** (→ #4941; app) the Brush paints a mask on the page; every segment the
  mask touches is selected when the stroke ends; ⌥ while painting subtracts; `[` and `]` change
  the size, shown as a circle under the pointer; on the iPad the size follows the slider and,
  optionally, pressure. The mask is drawn locally and sent nowhere: selection is not an action.
  *Built (2026-11-14), Mac:* in Edit Segments B held paints one stroke, a tap of B (or the tool row's Brush) chooses
  it; letting go selects what the paint touches at the level being edited (lines; regions with ⌘), ⇧ adds, ⌥ at the
  start takes away; `[` `]` resize between 6 and 120 points (`SegmentSelectionGestures.touched`). *Not built:* the
  size circle under the pointer before painting, the iPad slider and pressure. *Tests:*
  `fichero/Tests/Unit/general/Views/Source/BrushSelectTests.swift`.
  *Named for what it does (#6734, owner 2026-11-19):* the tool is called Select Brush, tooltip "Select Brush — brush over
  segments to select them"; brushed segments end up selected and visibly so. *Not built:* the new name and tooltip; a test
  that drives the commit path and checks the selection (owner saw it record nothing).
- `segment-editor.group-drag` — **[PARTIAL]** (→ #4941; app + engine) dragging one of several selected segments
  moves all of them by the same offset, as one `segment.update_many`, one undo. *Built:* a single
  box moves (`finishMove`, `SegmentEdit.move`). *Built (2026-11-14):* `segment.translate` (one offset for every
  segment named: rect, outline, shapes and baseline, the offset held at the page's edge so the group keeps its shape,
  all or nothing, one undo); a drag of a selected box whose selection is all saved segments sends it for the whole
  selection (`SegmentEdit.translate`). *Not built:* the other selected boxes following the pointer while the drag is
  live (they land on release). *Tests:* `fichero-server/tests/unit/api/test_segment_translate.py`;
  `fichero/Tests/Unit/general/Views/Source/GroupMoveAndNudgeTests.swift`.
  *Built note (2026-11-20):* a segment's shapes move with its outline; the answer names the offset used after it was held at
  the page edge; a segment named twice or already deleted refuses the whole move and moves nothing
  (`fichero-server/tests/unit/api/test_segment_translate_edges.py`). Needs an on-screen check.
- `segment-editor.nudge` — **[PARTIAL]** (→ #4941; app) with a selection and no pressed point, the arrow keys move
  the whole selection one image pixel, ⇧ ten, ⌥⇧ a hundred; with a pressed point, the point
  alone (built). A held key gathers into one action, committed when the key is released or
  after half a second of stillness (`undo.typing.commit-is-one-step` applied to keys).
- `segment-editor.make-region-from-lines` — **[OK]** (#6737, owner 2026-11-19; app + engine) **Make Region from Lines**
  (Edit › Segments ▸, ⌘G, and the page's context menu on two or more selected segments) makes one new region whose box is the
  union of the lines' shapes and moves the lines into it as its children, in their reading order (`segment.group_lines`;
  the region takes the lines' own parent, so lines inside a region that keeps other lines make a region nested in it; when the
  selected lines are every line of their region, that region is left empty and is deleted in the same edit and the new region
  takes its place, with no question asked; lines under different parents are refused with the reason). **Ungroup Region** (the same menus, no chord: ⇧⌘G shows or hides Items) sends a
  region's lines to its parent and deletes the region (`segment.ungroup_region`). Each is one audit row and one undo, and
  each is the other's undo: undoing a group deletes the region (and brings back the region it emptied), undoing an ungroup
  brings the same region back with the same lines and their reading-order entries as they were. The region joins the pass's `as-written` order only.
  *Tests:* `fichero-server/tests/unit/api/test_segment_group_lines.py` (including the emptied region's delete, undo and redo); `fichero-server/tests/unit/api/test_segment_redo_of_drawn_and_converted.py` (redo of each puts back the same region); `fichero/Tests/Unit/general/Views/Preview/SegmentGroupLinesTests.swift`.
  *Left, now `segment-editor.make-region-opens-for-its-type`:* the new region open for its type; the region in orders other than `as-written`; the existing marquee path "New Region from
  Selection…" stays as it was (it names a drawn selection, it does not group segments).
- `segment-editor.make-region-opens-for-its-type` — **[GAP]** (#6737; app + engine) split from `segment-editor.make-region-from-lines`
  (manager 2026-11-27 retag); what that line left: the new region open for its type; the region in orders other than `as-written`. Not built.
- `segment-editor.make-region-in-every-menu` — **[OK]** (#6737, #7070; app) Make Region from Lines (two or more selected
  segments) and Ungroup Region (a selected region) are in every menu that lists the verbs: the Segment menu, the page's
  context menu and `SegmentVerbMenu` (the Order list's row menu and the Reader's line menu); a verb that cannot apply is
  absent. Join and Delete in the Preview's menus say what is selected ("Join 3 Segments", "Delete 2 Segments").
  *Tests:* `fichero/Tests/Unit/general/Views/Preview/SegmentVerbMenuTests.swift` (what the menu offers for two lines, one line, a region; the titles).
- `segment-editor.make-region-selects-the-region` — **[OK]** (#6737, #7070; app) after Make Region from Lines the new
  region is the selection, read from the `region_id` the engine answers (`segment.group_lines`), in the Preview and in the
  lists; a re-read after the answer shows it selected, and an answer with no `region_id` leaves the selection alone.
  *Tests:* `fichero/Tests/Unit/general/Views/Preview/SegmentVerbMenuTests.swift` (`selectionAfterGroup`, the answer's strings).
- `segment-editor.vertices` — **[PARTIAL]** (→ #4941; app + engine) a click on a side adds a point; ⌥-click a
  point removes it (built); ⌫ with a pressed point removes it; **Simplify** (⌘⌥S, and a slider
  in the Shape popover) asks the engine for a simpler outline, `segment.simplify` with a
  tolerance in image pixels (Douglas-Peucker on the outline and the baseline), shown live as
  the slider moves and committed once on release. A dense outline from an import or a paint
  stroke comes down to a handful of points without the person touching one.
  *Built (2026-11-13):* `segment.simplify` (Douglas-Peucker in the page image's pixels, outline closed
  and baseline open, never below three and two points, re-checked for a self-crossing; a shape
  already that simple is left alone; one undo through `segment.restore_versions`) and
  Edit › Segments ▸ Simplify Outline at 2 px. *Built note (#7035, needs an on-screen check):* Simplify says how many points it
  removed in the page notice (`SegmentEdit.pointCount`, `simplifyNotice`; `SegmentSimplifyTests.swift`); it needs a
  selection, which Select could not make until #7033 was fixed. *Built (2026-11-14):* the slider (0.5 to 20 px) in
  Simplify's popover in the segment tools row, beside the shape tools (there is no Shape popover yet);
  while it is held the page draws, dashed, what the engine would make of the selection
  (`GET /api/segments/document/{doc_id}/simplify-preview`, the same computation the action writes,
  writing nothing), and letting go sends one `segment.simplify` at that tolerance; ⌫ with a pressed point
  removes that point (before the selection; a shape at its fewest points keeps it and says so,
  `SegmentEditingMode.deleteKey`). *Not built:* the chord: ⌥⌘S is Star's in the markup row
  (`PreviewMarkupToolsRow`).
  *Tests:* `fichero-server/tests/unit/api/test_segment_simplify.py` (the preview);
  `fichero/Tests/Unit/general/Views/Segments/SegmentSimplifyTests.swift` (`theSlider`, `thePreviewPaths`);
  `fichero/Tests/Unit/general/Views/Preview/SegmentEditingModeTests.swift` (⌫ on a pressed point).
  *Built note (2026-11-20):* a tolerance far above the outline's size still leaves three outline points and two baseline
  points; several segments simplify as one action and one undo restores all; one stale version refuses the whole simplify
  and changes nothing (`fichero-server/tests/unit/api/test_segment_simplify_edges.py`). Needs an on-screen check.
  *Built note (2026-11-23, #7035):* a shape the tolerance cannot make simpler is no longer refused: the action answers
  success with `removed` 0 (see `segment-editor.simplify-always-answers`); the page notice reads the engine's `removed`
  where it used to count points before and after.

### Drawing

- `segment-editor.marker` — **[PARTIAL]** (→ #4941; app + engine) the Marker draws freehand: a stroke that ends near
  where it began (within 12 pt) is a closed outline and makes a region or a line of **the kind
  last used** (owner 2026-11-13; the same rule for the Paintbrush); any other stroke is a
  baseline and makes a line of that kind with its outline regenerated from the
  baseline (`segment-editor.regenerate-polygon-from-baseline`). The engine simplifies the
  stroke on the way in (`segment.create` with `stroke` and `smoothing`, 0 to 1, default the
  popover's) so the record never holds a point per pixel. The new segment lands in the region
  holding it and in the order by position, as the Shape tool's lines do (`source.editor.draw-shapes`).
  *Built (2026-11-14):* `segment.create` takes `smoothing` (Douglas-Peucker in the page image's
  pixels, 0.5 px at 0 to 5 px at 1, `MARKER_TOLERANCE_PX`) and `outline_from_baseline` (the line's
  outline drawn from the ink as Redraw does; on no ink the line keeps its baseline alone and the
  answer says `outline: none`). In Edit Segments, M held is the Marker for one stroke and a tap of M
  (or the tool row's Marker) chooses it until another tool or Esc; a stroke ending within 12 points of
  its start is an outline of the kind last drawn, any other a line on it as a baseline, in the
  region holding most of it (`MarkerStroke`). *Not built:* the popover's smoothing (0.5 is sent),
  the Pencil. *Tests:* `fichero-server/tests/unit/api/test_segment_create_from_stroke.py`;
  `fichero/Tests/Unit/general/Views/Source/MarkerToolTests.swift`.
  *Built note (#6412):* the Marker sends its stroke to the shown pass (`ocrGeometryPassId`); on a page whose segments are not saved rows yet (an unconverted artifact) it refuses with a logged reason and makes nothing.
- `segment-editor.paintbrush` — **[PARTIAL]** (→ #4941; app + engine) the Paintbrush paints along a line of ink with a
  finger, the pointer or the Pencil; the painted area is the outline, its centreline is the
  baseline. The app sends the stroke as points with a width each (the slider's; pressure is
  **off by default** and an option in the tool's popover turns it on, owner 2026-11-13); the
  engine turns it into the polygon and the centreline (`segment.create`
  with `brush_stroke`). Strokes that overlap a line painted in the same session merge into that
  line (its outline grows, the baseline is recomputed) rather than making a second line; a
  stroke over an existing line that was not painted this session is a new line, never a silent
  merge. Width is remembered per window. *Built (2026-11-14):* the engine half: `segment.create` with `brush_stroke`
  (`[x, y, width]` per point, the width in image pixels) makes the line's outline from the painted area (discs joined
  by bands, simplified) and its baseline from the path (`media/paint_stroke.py`), one undo. In Edit Segments P (or
  the tool row's Paintbrush) chooses it, a drag paints, letting go sends the stroke with the width in image pixels
  (`PaintbrushStroke`), in the region holding most of it; `[` `]` change the width. *Not built:* the width slider and
  its per-window memory (the width is per window but kept only while the window lives), merging strokes painted in
  one session, pressure. *Tests:* `fichero-server/tests/unit/api/test_segment_create_from_brush.py`;
  `fichero/Tests/Unit/general/Views/Source/PaintbrushToolTests.swift`.
  *Named for what it does (#6734, owner 2026-11-19):* the tool is called Line Brush, tooltip "Line Brush — paint along a line
  of writing to make a line" (it was Paintbrush; the name and the id change together). A stroke becomes a new line segment,
  selected and open for text; when the engine refuses it, a message says why. *Not built:* a test that drives the stroke's
  commit path and checks the stored segment (owner saw it record nothing).
  *Built note (#6734):* the stroke goes to the shown pass (`ocrGeometryPassId`), as the Marker's does, whether or not the page
  has a result artifact (it was dropped there before, with a log line only); a page with no saved segments refuses with a
  message on the page. The tool row calls it **Line Brush** ("paint along a line of writing to make a line") and the Brush
  **Select Brush** ("brush over segments to select them").

- `segment-editor.one-tool` — **[OK]** (#6734, owner 2026-11-19) the tool row is one choice: exactly one tool is active
  and shown. The Knife, Marker, Order, Select Brush and Line Brush leave Select empty while chosen (`chooseSegmentTool`);
  choosing another tool, its key, Return (Order) or Esc moves the choice, and putting a tool down returns to Select.
  Every refused or failed tool edit says why on the page. *Tests:*
  `fichero/Tests/Unit/general/Views/Preview/SegmentToolChoiceTests.swift`.

### Lines and baselines

- `segment-editor.baseline-independent` — **[OK]** (app + engine) a baseline is reshaped on its own and
  sent on its own (`segment.update` with `baseline` only); the outline does not change until
  asked. Pinned by `fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift::testReshapingABaselineSendsItAloneAndTheRefusalsHold`.
  Built 2026-12-26: fixtures re-recorded from the engine's answer (#7410); this suite reads them unchanged apart from the statements row, which carries no confidence.
- `segment-editor.regenerate-polygon-from-baseline` — **[PARTIAL]** (→ #4941; engine + app) with one or more lines
  selected, **Redraw Outline from Baseline** (⌘⇧R) asks the engine for a new outline for each
  from its baseline and the page image: `segment.regenerate_outline`, which runs Kraken's
  polygonal-environment routine (`kraken.lib.segmentation.calculate_polygonal_environment`)
  on the current image in the line's frame, with the neighbouring baselines as bounds so
  outlines do not overlap, and an optional fixed height in image pixels for a page with no ink
  to measure; the old outline is the version before, so one undo restores it. A selection of
  lines is one action. It is also what the Marker and the knife use for a part with a baseline
  and no good outline, and it is offered on a line whose outline is missing or invalid
  (`segment-editor.edge.no-baseline`). *Built (2026-11-13):* `segment.regenerate_outline` and
  `POST /api/segments/regenerate-outline` (`media/outline_from_baseline.py`, with an ink check
  because Kraken answers a blank page with an outline to the page edge, and the fixed-height band
  as the fallback); Edit › Segments ▸ Redraw Outline from Baseline and the Preview's context menu,
  which say why for a line with no baseline. *Not built:* the ⌘⇧R chord (it is Run Workflow on
  Selection's today), the fixed height in the app, the background helper for a whole page.
  *Tests:* `test_regenerate_outline.py` (a tilted line, two
  close lines do not overlap, a line with no ink gets the fixed height, undo restores);
  `RedrawOutlineTests.swift`.

### Semantics: reading order and kinds

- `segment-editor.order-by-clicking` — **[PARTIAL]** (→ #4941; app + engine; refines `source.editor.reorder`) in Order,
  the page shows every segment of the level with its number; clicking segments in turn gives
  them positions 1, 2, 3 … in the chosen named order; the first click starts at 1, ⇧-click
  continues from the selection's number, and clicking a numbered segment again removes its
  number. The engine takes the clicks as one `reading_order.sequence` on release of the mode
  (Return, Escape or picking another tool), one undo for the whole sequence (confirmed, owner
  2026-11-13: never per click). Segments not clicked keep their relative order after the clicked ones.
  (`reading_order.renumber`, named here first, must stay order-preserving and not undoable: the
  undo of a move depends on it, so the clicks are a new action.) *Built (2026-11-14):* the engine
  half: `reading_order.sequence` (the clicked segments, all at one level of the order, in click
  order, first or right after `after_segment_id`; the level numbered 1, 2, 3 again; refused with
  segments from two levels or not in the order), its undo `reading_order.restore_positions` and the
  redo; both refresh the page's cached text. The Order tool in Edit Segments (O, or the tool row's
  Order): the page shows its order numbers, each click numbers a segment in an accent badge (a second
  click takes it away, ⇧ on the first continues after the selected segment), and leaving the tool
  (O, Return, Esc, another tool) sends one `reading_order.sequence` in the pass's `as-written` order, through the
  actions door (`POST /api/actions/invoke`, as every segment-editor tool's call: `SegmentEditRunner` → `AuditedAction`),
  which has no route of its own.
  *Not built:* ordering a named order the Segments pane chose (the Preview knows only `as-written`); the page's numbers
  after the order is set (they follow the boxes' own order, `SegmentDisplay`, not `as-written`, so the new order shows in
  the text, the Order list and the export, not yet in the Preview's numbers).
  *Tests:* `fichero-server/tests/unit/api/test_reading_order_renumber_by_clicks.py`;
  `fichero/Tests/Unit/general/Views/Source/OrderToolTests.swift`.
- `segment-editor.order-overlay` — **[PARTIAL]** (→ #4941; app) the order is visible as the gradient the umbrella
  fixed (`source.editor.colour.reading-order-gradient`) and, with the overlay on, as numbers at
  each segment's start and a thin arrowed line from each to the next; the overlay is a layer
  (`segment-editor.layers`). *Built:* the gradient in the model; the numbers (Show Order Numbers, each line's
  number at its box's top-left). *Built (2026-11-14):* the arrows: with the numbers shown, a thin arrowed line from
  each numbered line's start to the next number's (`DocumentOverlay.orderArrows`). *Not built:* the overlay as a
  layer of its own (`segment-editor.layers`). *Tests:*
  `fichero/Tests/Unit/general/Views/Preview/DocumentOverlayTests.swift::orderArrows`.
- `segment-editor.type-by-key` — **[PARTIAL]** (→ #4941; app; refines `source.editor.set-kind`) the selection's kind
  is set from a **Kind menu** (under Segment in the menu bar, in the context menu and the
  Inspector) that lists the project's kinds in its order (main text, heading, marginalia, stamp,
  signature, table, picture, damage, blank by default; a project can reorder the list); the
  first nine carry menu shortcuts with a modifier, ⌃⌥1 … ⌃⌥9. **Never bare number keys**
  (owner 2026-11-13). The menu shows each kind's shortcut as menus do. *Built:*
  `SegmentEditCommand.plan` for `kind`. *Not built:* the menu, its shortcuts, the project list.
- `source.editor.region-type-is-seen-and-set` — **[PARTIAL]** (#7073-3a; app + engine; refines `segment-editor.type-by-key`)
  a region's type is seen in the Inspector (a Type row at the top of the Details group) and set from a **Type**
  submenu of the Segment menu, on every selected segment at once; the first nine types carry ⌃⌥1 … ⌃⌥9. A person's
  choice is written to the segment's `kind_raw` in ONE audited `segment.update_many` with one undo, and the version
  history keeps the model's label; segments get no tag fact. The list comes from the engine: the labels it knows
  (DocLayNet's, each with its SegmOnto zone) and any other label a live segment of the page carries.
  *Built:* `segment.update_many` takes `kind_raw`; `GET /api/segments/document/{doc_id}/types` (`list_region_types`) answers the list;
  `SegmentEdit.Attribute.type`, the Type submenu in the Inspector's Segment menu, the Inspector's Type row. *Built also:* the menu bar's Edit › Segments ▸, the Preview's context menu and the Order list's row menu get the
  list from `SegmentStore.regionTypesByDocument`, read with the page's segments. *Not built:* the Inspector's list of
  notes anchored to a segment; the Swift tests were not run in the worker. *Tests:* `fichero-server/tests/unit/api/test_segment_update_many.py`;
  `fichero/Tests/Unit/general/Models/SegmentEditTests.swift`.

- `source.editor.inspector-is-a-form-at-every-level` — **[PARTIAL]** (→ #7074; app; refines `source.editor.set-kind`) the
  Inspector shows a grouped form for the selection at every level (region, line, word, or a mix), one labelled row per
  property in the engine's order, which is the Tab and VoiceOver order. Switches are switches; the others are menus, and
  language and script also take typed codes. *Built:* `InspectorFormView` (a `Form` with `LabeledContent` rows) in
  `SegmentInspectorView`, replacing the Details sentence and the Segment pull-down in the Inspector's head (the Segment menu
  in the menu bar keeps its items). *Not built:* the notes anchored to a segment (the Inspector shows them, manager
  ruling), a window never seen (no worker can run the app). *Tests:* `SegmentInspectorFormTests.swift` (the model; not run).
- `source.editor.inspector-form-comes-from-the-engine` — **[OK]** (→ #7074; engine) `GET /api/segments/inspect?segment_ids=..`
  answers the rows for the level: a region has type, furniture, language, script, direction and line_progression; a line
  has furniture, language, script and direction; a word has language, script and direction. Each row is `set`, `inherited`
  (with the level it came from), `mixed` (with every distinct value) or `none`, and carries its choices; ids the person may
  not read are counted as withheld. The app keeps no table of rows. *Built:* `segment_inspect_rows.py`, the route in
  `segments.py`, `SegmentService.inspectForm`. A line under a region that states a fact answers `inherited` from `parent`, not a 500 (#8413).
  *Tests:* `fichero-server/tests/unit/api/test_segment_inspect.py`,
  `fichero/Tests/Unit/general/Models/SegmentInspectorFormTests.swift`.
- `source.editor.inspector-form-edits-the-selection-at-once` — **[PARTIAL]** (→ #7074; app + engine) a change in the form
  is ONE `segment.update_many` over every selected segment (type, furniture, language, script, direction; a region's
  line_progression), so one ⌘Z undoes it, and the form is read again after it. *Built:* `InspectorForm.edit`,
  `SegmentEdit.Attribute.lineProgression`, `update_many` taking `line_progression`.
  *Not built:* `updated_at` and `line_progression` on the app's `Segment`. *Tests:* `test_segment_inspect.py`,
  `SegmentInspectorFormTests.swift`.
- `source.editor.inspector-form-keyboard-and-voiceover` — **[PARTIAL]** (→ #7074; app) every row is reachable by Tab in the
  engine's order and reads as its label, its value and how it stands ("Mixed: a, b", "inherited from page", "Not set").
  Each row carries the identifier `inspector.form.<key>`, the form `inspector.form`. *Built:* `InspectorForm.Row.accessibilityValue`
  and the identifiers in `InspectorFormView`. *Not built:* the chords ⌥ArrowKeys / ⌃⌥ArrowKeys (edges),
  which no menu uses and no step builds yet (the row-join chord ⌥⇧⌘J is built by `segment-editor.join-lines-in-the-same-row`); a window never seen. *Tests:* `SegmentInspectorFormTests.swift`.

#### What the person sees: the Inspector form

- **Opener:** the Inspector pane (View menu, Show Inspector) with one or more segments selected; the form sits under the pane's head.
- **Loading:** while the engine's answer is on its way the form area says "Reading the form…"; a newer selection replaces the older read.
- **Empty:** nothing selected (page level) shows no form and no note.
- **Error:** a failed read says "The form could not be read. Select again to retry."; ids the engine knows none of say "Fichero Server knows none of the selected segments."; a selection over 500 segments says "N segments selected; the form shows up to 500. Select fewer." The form never goes blank without a word.
- **Acceptance:** select two lines whose languages differ; the Language row reads "Mixed", VoiceOver reads "Mixed: a, b", and choosing a language sends one `segment.update_many` that one ⌘Z undoes. *Tests:* `fichero/Tests/Unit/general/Models/SegmentInspectorFormTests.swift` (the model and the notes; not run).

### Words and characters

See section 7.2 below for what exists. The design:

- `segment-editor.char-positions-kept` — **[OK]** (→ #5154; engine) when Kraken reads a line, the recogniser's
  per-character cuts are kept on the reading as `char_positions` (the fraction of the baseline's
  length at which each character starts, in the frame the line was read in) beside
  `char_confidences`, so every later cut can be measured instead of guessed. A reading from a
  reader that gives no positions (a vision model, a cloud reader) has none and says so (absent,
  never faked: `segment.rep.honest-absence`).
  *Built (2026-11-13):* `kraken_runtime.char_positions` reads each record's raw cuts (start and end
  along the dewarped line) over the baseline's length; `ReadLine` and the full-page read carry them;
  the read-given-lines path in `vision_base` keeps them (and `char_confidences`) on the box and
  `write_readings` passes them to `representation.create`, which keeps them on a machine's reading
  when there is one per character. `segment.split(at_offset)` cuts at the position and marks
  `cut: measured` (not for right-to-left lines yet: their positions run along the baseline as
  drawn). *Built 2026-11-21:* the full-page read's writer: `recognize_to_geometry` keeps each line's positions on
  its box (trimmed with the text), and converting the result into a pass puts them on the line's reading when there
  is one per character (`fichero-server/tests/unit/llm/test_full_page_read_keeps_char_positions.py`).
  *Built 2026-12-19 (#8218):* `write_readings` now sends a page's readings to `representation.create_many` (not one
  `representation.create` per line): one transaction, one derived refresh, one audit row and one undo step for the page, each
  reading checked and stored as `representation.create` stores it; a failure halfway writes none of the page.
  *Left:* `segment-editor.char-positions-on-the-reading-model`. *Tests:* `fichero-server/tests/unit/llm/test_kraken_char_positions.py`.
- `segment-editor.char-positions-on-the-reading-model` — **[GAP]** (→ #5154; app) split from `segment-editor.char-positions-kept`
  (manager 2026-11-27 retag); what that line left: the app's `Reading` model. Not built: no Swift file names `char_positions`.
- `segment-editor.cut-words-from-positions` — **[PARTIAL]** (→ #5212; engine + app) **Cut Words** (⌘⇧W) on selected lines, or
  a page, derives word segments from the counting reading: each space in the text is a gap
  between two characters; the cut is the point on the baseline midway between the end of the
  character before and the start of the one after; the line's outline is cut across the
  baseline at right angles there; each piece is a `word` child of the line with its
  `reading_span`, made by `segment.cut_words` as one action per line (one undo per line, one
  batch for a page). **It runs by itself after every Kraken read** (owner 2026-11-13): the
  words it makes are a machine's, marked `cut_source: ctc` with their confidence, and ⌘⇧W runs
  it again by hand. **Positions win over Apple Vision's words** (owner 2026-11-13): where a line
  has both, the word layer shows the words cut from the positions and Vision's boxes stay in
  their packed row for the missed-words check; a hand-drawn word is kept and matched by overlap,
  never duplicated. Only lines with a reading and positions are cut this way; the rest fall to
  the ink-gap fallback and say so. *Built (2026-11-13):* `segment.cut_words` (one action for the
  lines given, undo `segment.uncut_words`, redo through its own invert; a machine's earlier words
  are replaced, a person's kept and not duplicated; the page's text is unchanged). A re-cut keeps
  a person's word only where its outline lies, not its bounding box, so a slanted hand-drawn word
  does not swallow the machine words beside it. Words a re-cut replaces (`segment.cut_words`,
  `segment.cut_characters`) leave "deleted" forwarding notes, and `segment.uncut_words` leaves
  "restored" notes, so a link to a replaced word still finds its way; it runs after
  every Kraken read-given-lines read on the lines with positions (`cut_words_after_read`, never
  failing the read); Edit › Segments ▸ Cut Words (⇧⌘W), which says how many lines it could not
  cut. **Each word gets its own reading** (#7332): its stretch of the line's reading, from the same reader, run and
  model; a line reading that comes later (a correction, a page reader) is tied to the existing word boxes by order where the
  word and box counts agree, else the boxes say why they have none (`no_reading_reason`, shown in the Segments list). *Not built:* the full-page read's hook, right-to-left lines from positions (they take the
  ink-gap path), Vision's packed row beside them. *Tests:* `test_segment_cut_words.py`;
  `CutWordsTests` in `SegmentSimplifyTests.swift`.
- `segment-editor.cut-characters` — **[PARTIAL]** (→ #5212; engine + app) **Cut Characters** does the same inside a word
  from its character positions, giving `character` children; offered only at a zoom where a
  character is at least 24 pt tall on screen. *Built (2026-11-14):* `segment.cut_characters` (each word cut where
  its next character starts, from the positions on its line's reading, across the line's baseline; `cut_source: ctc`,
  the confidence at its cuts, the reading and its `reading_span`; a machine's earlier characters replaced, a person's
  word left alone; a word with no positions, right-to-left or of one character left alone and named; one undo,
  `segment.uncut_words`) and Edit › Segments ▸ Cut Characters on the selected words. *Not built:* the zoom gate,
  an ink-gap fallback for characters. *Tests:* `fichero-server/tests/unit/api/test_segment_cut_characters.py`;
  `fichero/Tests/Unit/general/Views/Segments/SegmentSimplifyTests.swift::cutCharacters`.
- `segment-editor.cut-fallback-ink-gaps` — **[OK]** (→ #5212; engine) a line with a reading and no positions is
  cut by the ink-gap projection profile along its baseline: the dark pixels of the current
  image inside the outline are summed across the baseline, gaps wider than a fraction of the
  line's height are candidate cuts, and the N widest gaps are taken for N spaces in the reading.
  It is much less reliable and is marked so (`cut_source: ink-gap`, confidence from the gap's
  width against the median, capped low). **Kept** (owner 2026-11-13): the fallback stays, with
  its source and its low confidence on every cut it makes. A line with no reading cannot be cut
  into words at all and says why. *Built (2026-11-13):* `line_cut.cuts_from_ink_gaps` (the profile
  along the chord of the baseline, gaps a seventh of the line's height, confidence at most 0.4);
  a line with too few gaps is left alone and named. *Tests:* `fichero-server/tests/unit/api/test_segment_cut_words.py::TestFallback`.
- `segment-editor.cut-records-source-and-confidence` — **[OK]** (→ #5212; engine) every word and character made by a cut
  carries `cut_source` (`ctc`, `ink-gap`, `person`), `cut_confidence` (0 to 1; the recogniser's
  character confidence at the cut for `ctc`, the gap measure for `ink-gap`, 1 for `person`) and
  the reading it was cut from, in the segment's metadata, so a later pass, the Check lens and an
  export can tell a measured cut from a guessed one and a person's from a machine's.
  *Built (2026-11-13):* `cut_source` (`ctc`, `ink-gap`), `cut_confidence`, `cut_from_representation_id`
  and `reading_span` on every word `segment.cut_words` makes. *Built (2026-11-14):* the same on every character
  `segment.cut_characters` makes, and `person` with confidence 1 on both pieces of a cut moved by `segment.move_cut`.
  *Built 2026-11-21:* the engine for a cut a person adds: `segment.split` with a `cut_path` across a word marks both
  pieces `cut_source: person` with confidence 1 and the reading they were cut from
  (`test_segment_move_cut.py::test_a_cut_added_inside_a_word_splits_its_stretch_of_the_reading_at_the_nearest_character`).
  *Left to `segment-editor.cut-marks-editable`:* its "click that adds a cut", which sends this.
  *Tests:* `fichero-server/tests/unit/api/test_segment_cut_characters.py`,
  `fichero-server/tests/unit/api/test_segment_move_cut.py`.
- `segment-editor.cut-marks-editable` — **[PARTIAL]** (→ #5212; app + engine) in the word layer each cut is a short mark
  across the baseline: drag it to move the cut (one `segment.update` of the two words' anchors
  and spans, `cut_source: person`); click on the baseline between two words to add a cut
  (`segment.split` of the word under the click, `at_offset` chosen from the positions); click
  a mark and press ⌫ to remove it (`segment.merge` of the two words). The same marks appear for
  characters inside a word at a deeper zoom. A mark whose confidence is under 0.5 is drawn
  dashed; a person's is solid. *Built (2026-11-14):* the engine for the drag: `segment.move_cut` (two neighbouring
  pieces of one line, a word's or a character's, their joined outline and baseline cut again across the line's
  baseline at the new place; both become `cut_source: person` with confidence 1; spans unchanged; a cut outside the
  two pieces refused; one undo), a new action rather than the `segment.update` named above, as one update cannot
  change two rows. In Edit Segments the selection's line (a selected line, or a selected word's line) shows a mark
  where each word after the first begins (`CutMarks`); dragging one moves it with the pointer and letting go sends one
  `segment.move_cut`. Adding a cut, in the engine: `segment.split` with a two-point `cut_path` across a word divides its
  stretch of the reading where a character begins nearest the cut and marks both pieces a person's (one undo puts the
  word back whole, its metadata with it; the moved cut's undo likewise puts the machine's cut back as the machine's,
  `restore_versions` with `metadata`, since a version snapshot carries no metadata). A click on a mark picks it and ⌫
  removes the cut: one `segment.merge` joining the two pieces, which then read from both their stretches (a person's
  join; its undo puts the pieces' metadata back, `kept_metadata`). *Not built:* the click that adds a cut, the
  characters' marks, a dashed mark for a cut
  under 0.5 (the box the page draws does not carry the cut's confidence yet). *Tests:*
  `fichero-server/tests/unit/api/test_segment_move_cut.py`; `fichero/Tests/Unit/general/Views/Source/CutMarksTests.swift`.
- `segment-editor.word-view` — **[GAP]** (→ #5212; app; ties to `../source/line-editor.md`) with the word layer on, words
  are shown as alternating tints of the line's hue (two steps) or, by a setting, as outlines
  only; hovering a word shows its text; selecting a word selects its stretch of the reading in
  the Reader and the line editor, and selecting text there selects the word on the page (one
  selection, `source.textedit.one-selection`). The word and character layers are two toggles
  with opacity (`segment-editor.layers`), off by default, and characters only draw at the zoom
  where they can be seen (`source.editor.level-of-detail`).

### Workflow helpers

- `segment-editor.rerun-on-area` — **[GAP]** (→ #6185; app + engine) **Find Lines Here** (⌘⇧F) with a region or a
  band selected runs the segmenter on that area of the current image, as the existing
  `find-lines` job scoped to the selection (`source.tool.scope-is-a-segment-selection`); the
  result is a new pass named for the run (`source.segment.rerun-is-new-pass`) and its lines
  are shown as proposals over the area with Accept All / Replace the lines in this area /
  Discard, each an action: accept creates the lines in the working pass, replace is a delete of
  the area's old lines and the creates in one batch (`undo.batches.whole`). Nothing is replaced
  without the person pressing it.
- `segment-editor.low-confidence-lens` — **[PARTIAL]** (→ #6185; app + engine) a Check lens over the page (`../source/checking.md`)
  lists the page's lines by confidence, lowest first: the segmenter's line confidence where it
  gave one, the reading's confidence, a cut's confidence, and the validator's findings; a row
  selects the line on the page; the head's **Next Doubtful** (⌘⌥N) steps through them. *Built (2026-11-14):* the
  engine half, `GET /api/segments/document/{doc_id}/doubtful`: the working pass's lines, a validator finding first
  (confidence 0), then the least sure of the shape's confidence, its words' cut confidences and its counting
  reading's (the mean of its characters' confidences, where the recogniser gave them), then lines nothing measured;
  each with its reasons in words ("shape 42%", "cut 30%", "reading 50%", "no-baseline"); reads only. *Not built:* the
  lens's list, the chord (⌘⌥N is the markup row's Note).
  Edit › Segments ▸ Next Doubtful Line selects the next measured line in that order, from the top again after the last, and says when nothing is
  doubtful (`SegmentSelectionGestures.nextDoubtful`); the head's button is not built. *Tests:*
  `fichero-server/tests/unit/api/test_segments_doubtful.py`;
  `fichero/fichero-core/Tests/FicheroCoreTests/SegmentSelectionGesturesTests.swift::NextDoubtfulTests`.
- `segment-editor.layers` — **[PARTIAL]** (→ #5114; app; applies Q2 of the umbrella's rulings and `layers.toggle.one-menu-per-surface`)
  the What-to-show menu's segment entries are layers: regions, lines, baselines, words,
  characters, reading order, each on or off with an opacity, remembered per pane
  (`layers.toggle.remembered-per-pane`); the defaults follow the workspace; a layer whose data
  the page lacks says so instead of drawing nothing (`layers.toggle.empty-layer-says-so`).
  *Built:* the image and overlay switches. *Not built:* per-layer entries, opacity, words,
  characters, order.
- `segment-editor.batch-apply-template` — **[GAP]** (→ #5382; app + engine) **Apply Regions to Similar Pages** takes the
  selected page's regions as a template and proposes them on the pages the person names (the
  folder or a selection); the match is **by the page layout box only** (owner 2026-11-13: no
  ink-layout similarity measure); each target page gets a proposed pass (`proposed: true`, as the missed-lines
  check does), reviewed in the Check lens, accepted per page or all at once. Regions are placed
  by the page box where one exists (`image.enhance.page-crop`) so a shift in the scan does not
  shift the template. A line correction has no template: lines are found, not copied.
- `segment-editor.validate-before-export` — **[PARTIAL]** (→ #4943; engine + app) `GET /api/segments/document/{doc_id}/validate`
  lists, per page: lines outside every region; outlines that cross themselves; outlines that
  overlap another of the same level by more than a tenth; segments with no shape; lines with
  no baseline; a reading order with a gap, a repeat or a segment missing from it; words whose
  spans do not tile their line's reading. The export sheet runs it first and shows the count
  with Fix (opens the lens) or Export Anyway; the loss report names what was exported invalid.
  MCP and the CLI get the same list. *Built (2026-11-13):* the checks (`media/segment_checks.py`,
  per pass, plus empty regions) behind that route (beside the other per-page segment reads rather than under
  `/api/documents`, where the first draft put it). *Built (2026-11-14):* Export Page
  As and the Inspector's per-pass Export check the page first (`PageExportRunner.checkedBeforeExport`):
  problems show their count, each kind in words, with Export Anyway or Cancel, and the report then
  begins "Exported with N segment problems"; a check that fails does not block the export and the
  report says the page was not checked. MCP (`fichero_segments_validate_document`) and the CLI
  (`fichero segments validate-document`) are generated from the route and answer exactly what it answers.
  *Not built:* Fix (there is no lens to open yet; Cancel stands in), the loss report naming what was
  exported invalid beyond the count. *Tests:* `test_segments_validate.py`;
  `fichero/Tests/Unit/general/PageExportTextTests.swift::problemsBeforeExport` (the export formats it runs under now come from `GET /api/formats`, `source.format.export-page-as-offers-every-choice`);
  `fichero-server/tests/unit/mcp/test_segment_validation_reaches_mcp_and_cli.py`.
- `segment-editor.every-edit-lands-at-once` — **[PARTIAL]** (→ #4957; app + engine) there is no autosave because
  there is nothing unsaved: a gesture is local until it ends, and its end is one action the
  engine has written before the app draws the result. The app holds no dirty state; closing
  the window loses at most the stroke in progress. ⌘Z and ⇧⌘Z are the window's undo stack
  over audit ids (`undo.window`, `source.editor.system-undo`); a refused undo says why in words
  (`undo.refusal.in-words`). *Built:* for move, delete, draw, reshape. *Not built:* for every
  tool here; the coalescing rules above.
  *Built 2026-11-21:* in the engine, redo (the undo of the undo) of a Marker segment, a Line Brush line, Convert to Box and
  Convert Level makes the same edit again, and undo after it ends where the first undo did
  (`fichero-server/tests/unit/api/test_segment_redo_of_drawn_and_converted.py`). Needs an on-screen check.
- `segment-editor.every-tool-works` — **[PARTIAL]** (#6734; app + engine; owner 2026-11-19) every tool in the segment toolbar
  (select, box, lasso, knife, combine, order, select brush, line brush, and the rest) does its job on a real page, and its
  result is saved (survives a reload) and undoable. Walked once per tool, with a test per tool that drives its gesture and
  commit path and checks the stored segments; both brushes fail that test today.
  *Built note (#7034, needs an on-screen check):* the Region tool in Edit Segments saves its dragged box as a polygon region on
  the shown pass with `segment.create`, selects it, one undo (`onDrawRegionBox`;
  `fichero/Tests/Unit/general/Views/Segments/DrawRegionPointerTests.swift` checks the hand-over, not the stored segment).
  *Built 2026-11-21:* the engine half: the action each of Box, Marker, Line Brush, Knife, Combine, a drag's move and
  delete sends through `POST /api/actions/invoke` is in the page read the app reloads with
  (`GET /api/segments/document/{doc_id}`), and one undo takes it back there
  (`fichero-server/tests/unit/api/test_segment_every_tool_saves_and_undoes.py`). *Not built:* a test per tool that drives
  the app's gesture to its commit; the Order tool and the Select Brush are not in that file. Needs an on-screen check.
- `segment-editor.one-active-tool` — **[PARTIAL]** (#6734; app; owner 2026-11-19) the toolbar is one choice: exactly one tool shows
  as active, and picking another, by click or key, moves the highlight. Today Select stays highlighted beside the tool just
  picked and still handles the drag, which may be why the brushes seem to do nothing. Test: choosing each tool leaves only
  that tool active, in the model and in the toolbar.
  *Built 2026-11-20:* the model half, as `segment-editor.one-tool`: `chooseSegmentTool` leaves exactly one flag tool chosen
  and Select empty, another tool or its key moves the choice, putting it down returns to Select
  (`fichero/Tests/Unit/general/Views/Preview/SegmentToolChoiceTests.swift`). *Not built:* a test that reads the highlight
  from the toolbar itself. Needs an on-screen check.
- `segment-editor.expand-one-axis` — **[PARTIAL]** (#6735; app) owner rulings 2026-11-21 and 2026-12-15 (Shift-drag stays the main gesture; add the tools and keys): dragging a handle with ⇧ held changes
  one axis, chosen by the way the drag first moves; the other edges stay; without ⇧ the drag is as before; one undoable move; lines
  and regions both. *Built note (needs an on-screen check):* `BoxResize.axis`, `resized(axis:)` and `handleResize`;
  `fichero/Tests/Unit/general/Views/Segments/ShiftDragOneAxisTests.swift`. *Built 2026-12-15:* the two tools, Expand Vertically (V)
  and Expand Horizontally (H), in the tool row and chosen by their keys (`SegmentFlagTool.expandVertical`, `.expandHorizontal`,
  `BoxResize.expandHandle`): a drag over the selection moves the edge nearest the press along that axis only, the other edges locked,
  one undoable commit; `fichero/Tests/Unit/general/Views/Segments/ExpandToolsTests.swift` (tool logic; not run in the app, needs an
  on-screen check). *Not built:* a click that grows the axis to fit the ink. Still **[PROPOSED]**, C: keys on a selection,
  ⌥↑ and ⌥↓ for height and ⌥← and ⌥→ for width, 1 px a press (10 px with Shift), working on many lines at once. Edge handles
  that move one axis with ⌥-drag are left out as fiddly on small line boxes. Saved and undoable; a test per gesture.
- `segment-editor.edges-drag-and-say-so` — **[PARTIAL]** (#6735; app) an edge of a box is grabbed anywhere along its length (a corner first), in
  any mode; with several boxes selected the same edge of every box moves by the same amount, as one undoable change. *Built:*
  `BoxResize.grab`, `resizedTogether`, `cursor(overHandle:)`, `handleResize` for the selection, and the host commit
  `resizeSegments` (shapes scale with the box). *Not built:* the pointer-over cursor (the pointer feed has no hover phase, so
  `BoxResize.cursor` is not wired to `NSCursor`) and the handles drawn on the union rectangle. Needs an on-screen check.
  Tests: `fichero/Tests/Unit/general/Views/Segments/BoxResizeEdgeTests.swift`.
- `segment-editor.edges-move-by-key` — **[OK]** (#6735; app) with saved segments selected, ⌥-arrow moves the edge on the arrow's
  side in the arrow's direction (the box grows), ⌃⌥-arrow moves that edge back (it shrinks); 1 px a press, 10 with ⇧; held to the
  page, and a press that would leave a box thinner than the minimum leaves it unchanged; several boxes are one ⌘Z; the key is
  taken even when nothing changes, so it does not page. Tests: `fichero/Tests/Unit/general/Models/EdgeKeysTests.swift` (the plan
  only; the key handlers are not unit-tested).
- `segment-editor.edges-set-by-number` — **[GAP]** (#6735; app) set a box's edges by number. Waits on the Shape rows of step 5,
  which have not landed (no "Shape rows" in the spec or the code).
- `segment-editor.convert-to-box` — **[PARTIAL]** (#6736; app + engine; owner 2026-11-19) Convert to Box replaces each selected
  segment's polygon with its axis-aligned bounding rectangle, from the Segment menu, the context menu of the selected
  segments, the toolbar's shape menu and a shortcut (⌥⌘B proposed); it works on many at once. An optional second form,
  Convert to Box (fit ink), makes the rectangle of the ink inside the polygon instead. The segment keeps its id, text,
  readings, order and children; the change is a new version, undoable, with the old shape kept in history; a box can be turned
  back into a polygon by editing its points. Tests: one polygon gives its box; three selected give three boxes; id, text and
  order unchanged; undo restores the polygon.
  *Built 2026-11-20:* the engine half: `segment.convert_to_box` (the plain bounding rectangle; all or nothing, one undo,
  a stale version refuses all; `fichero-server/tests/unit/api/test_segment_convert_to_box.py`). *Built note (#6736):* Edit ›
  Segments ▸ Convert to Box (⌥⌘B) and the page's context menu on a selection send one `segment.convert_to_box` for the
  selection's segments that have a polygon; a segment that is already a box is left out, and a selection of only boxes is
  refused with the reason (`SegmentConvertToBoxTests.swift`). *Not built:* the toolbar shape-menu entry and the fit-ink form.
  Needs an on-screen check.
- `segment-editor.convert-level` — **[PARTIAL]** (#6740; app + engine; owner 2026-11-19) a region can become a line and a line a
  region. Convert to Line on a region keeps its shape, text and order position and computes a baseline (or draws one from its
  box, the lower third, editable); a region that holds lines is refused with the notice "This region holds N lines; move or
  delete them first" (no merge of their text, no question). Convert to Region on a line keeps its shape and text; the line does
  not stay as a child line (ruled by the manager). Both are in the Segment menu, the context menu and the segment list's row
  menu; they work on many at once; each is a new version, undoable; readings and ids are kept where the level allows. Tests:
  each direction keeps shape, text and order; a region with children is refused; undo restores.
  *Built 2026-11-20:* the engine half: `segment.convert_level` (region to line with a baseline along the lower third; line to
  region; a region holding lines is refused with the reason; one undo; `fichero-server/tests/unit/api/test_segment_convert_level.py`).
  *Built note (#6740):* Convert to Line and Convert to Region (Edit › Segments ▸, the page's context menu, and the segment
  list's row menu) send one `segment.convert_level` for the selection's segments not already at that level; a selection of
  only those is refused with the reason (`SegmentConvertLevelTests.swift`); the engine's refusal of a region that holds lines
  carries the notice above (`test_segment_convert_level.py`). *Not built:* an editable baseline prompt. Needs an on-screen check.
- `segment-editor.list-drag-reorder` — **[PARTIAL]** (#6739; app + engine; owner 2026-11-19; extends
  `segment-editor.reassign-by-drag`, which covers dropping into a region) in the segment list, dragging also reorders, as in a
  Finder or Mail outline. Dropping between rows shows a thin insertion line with a circle at its left end, indented to the
  level it will land at, and the dragged segments move to that place in the reading order and under that parent. Dropping on
  a row (the row highlights) still puts the segments inside that region. Many selected rows move at once and keep their
  relative order. The change is saved to the current reading order as a new version, undoable, and the page's order numbers
  update at once. Tests: a drop between rows reorders; a drop on a region nests; a multi-row drag keeps relative order; undo
  restores.
  *Built 2026-11-20:* the engine half: `reading_order.move` (entries to a place under a parent, relative order kept, one undo
  by `reading_order.restore_places`; `fichero-server/tests/unit/api/test_reading_order_move.py`). *Built 2026-11-21:* the list
  half: a drop on a row that is not a region sends the dragged rows, in list order, as one `reading_order.move` just before
  that row, and the row shows the insertion line with its circle (`ReadingOrderMove.move`, `OrderListDropReorderTests.swift`).
  *Not built:* the line's indent to a deeper level (a drop lands in the level the list shows), a drop above or below a
  region row (a drop on one nests). Needs an on-screen check.
- `segment-editor.shortcuts-for-everything` — **[GAP]** (→ #4941; app; refines `source.editor.keyboard-complete`) every
  verb in this file is in the menu bar under Segment with its shortcut, in the context menu of a
  segment, and on the pane head; the map below is the one list, and
  `MenuShortcutUniquenessTests` reads it.

### iPad and touch

- `segment-editor.touch-pinch-pan` — **[PARTIAL]** (→ #4941; app) pinch zooms about the pinch's centre, two fingers
  pan, in every tool; one finger in Select taps to select and drags a selected shape; a long
  press opens the context menu. *Built:* zoom and pan in `ZoomableImagePreviewIOS`. *Not built:*
  the editor on iOS at all (`source.editor.one-input-seam`).
- `segment-editor.pencil-draws-finger-pans` — **[GAP]** (→ #4941; app) with a Pencil paired, the Pencil draws, cuts,
  paints and drags handles in every tool, and a finger only selects, pans and zooms; a setting
  lets a finger draw for people without a Pencil. The Pencil's hover (where supported) shows the
  cursor states above.
- `segment-editor.palm-rejection` — **[GAP]** (→ #4941; app) palm rejection is the system's (`UIPencilInteraction`,
  PencilKit's touch policy), never Fichero's own heuristics; a finger touch that begins while
  the Pencil is down is ignored by the editor.
- `segment-editor.two-finger-tap-undo` — **[GAP]** (→ #4941; app) a two-finger tap undoes, three fingers redo (the
  system gestures, `UIEditingInteraction`), through the same stack as ⌘Z on a keyboard.
- `segment-editor.one-input-seam` — **[GAP]** (→ #4941; app; is `source.editor.one-input-seam`) pointer, touch and
  Pencil events become the same `PreviewPointerEvent` with a `source` (pointer, finger, pencil),
  pressure and tilt where given; `RegionInteractionLayer` loses its `#if os(macOS)`; the
  decisions in `SegmentEditingMode` and the tools above read the event, never the platform.

**Which reading is being edited (2027-01-01, #9543, #9547).** The editor's head and the Segments list's head name the
reading whose regions and lines are on screen and the order shown, by the one name of `../source/readings-and-runs.md`
(`runs.orders.editor-says-what-it-edits`, `runs.orders.named-by-their-reading`); every tool in this file acts on that
reading's segments only. Editing a reading that is not the page's working reading is allowed and is said before the
first change.

### Integration

- `segment-editor.export-carries-every-edit` — **[PARTIAL]** (→ #4943; engine; ties to `../source/formats-and-training.md`)
  every edit this editor makes reaches the formats without loss where the format can carry it,
  and the loss report names it where it cannot (`source.format.loss-report`): word and character
  segments go to ALTO `String` and `Glyph` (with `WC` / `GC` from the cut's confidence) and PAGE
  `Word` / `Glyph`; the cut's source and confidence go to PAGE `custom`
  (`cut {source:ctc; confidence:0.82;}`) and are reported lost in ALTO and hOCR; the reading order
  to PAGE `<ReadingOrder>` and ALTO's line sequence; kinds to PAGE region types and ALTO
  `TYPE`, with the raw label beside; provenance (model or person, who, when) to PAGE's
  `<MetadataItem>` per segment and the package sidecar; a merged or split segment's forwarding
  notes to the sidecar only. *Built:* ALTO and PAGE lines, words, order, loss report; and
  (2026-11-13) the cut's source and confidence: PAGE `custom` (`cut {source:ctc; confidence:0.82;}`),
  ALTO `WC` with the source named in the loss report (`page_export.CUT_FACTS`).
  *Built 2026-11-21:* glyphs: a character segment goes into its word's ALTO `String` as a `Glyph` (one character as
  `CONTENT`, `GC` from the cut's confidence, the cut's source reported lost; a character with no single-character
  reading is reported), and the ALTO reader takes a `Glyph` back as a character; PAGE already wrote `Glyph`.
  *Not built:* hOCR's cut, per-segment provenance. *Tests:* `test_cuts_in_page_and_alto.py`;
  `test_segment_cut_words.py::TestExport`; `fichero-server/tests/unit/formats/test_glyphs_in_page_and_alto.py`.
- `segment-editor.coordinates-one-frame` — **[PARTIAL]** (→ #5382; engine + app; ties to `../source/image-enhancement.md`)
  the page a person draws on may be an enhanced or deskewed image; what is **stored** is always
  fractions of the upright photograph (`prep.image.one-upright-frame`, `current_image.py`). The
  app sends every drawn point in the frame of the image it drew on, naming that image
  (`SourceAnchor.rendition_id`); the engine carries it to the photograph with `frame_map`
  before writing and carries stored shapes to the shown image before the app draws them, so a
  line drawn on a deskewed rendition sits on the ink when the person switches back to the
  original. An image whose transform is not known cannot be drawn on: the tools are disabled and
  the head says why (`source.segment.no-guessing-across-images`). **Export offers both frames
  now** (owner 2026-11-13): the export sheet asks for the original photograph or the prepared
  (deskewed, enhanced) image; the prepared choice re-maps every shape to that rendition and
  writes the image beside the file; either way the loss report names the frame written and,
  for the prepared one, the transform, since ALTO and PAGE have no place for it. *Built:*
  storage in the upright frame; the carry for Kraken, YOLO and crops. *Not built:* the app
  naming the shown rendition on a create or update; the export choice and its loss-report line.
- `segment-editor.corrections-train` — **[OK]** (→ #4947; engine; ties to `../compute/training-and-evaluation.md`)
  a corrected page's working pass, with its lines, baselines, outlines, regions and order, is
  what the Kraken training set writes (`training/kraken_set.py`); word and character cuts made
  or confirmed by a person are included as PAGE `Word` / `Glyph` so a recogniser trained on
  them learns the alignment; a corrected region set is a YOLO label
  (`prep.yolo.fine-tune-from-corrected-regions`); a machine's cut no person touched is left
  out by default (`source.train.human-checked-by-default`). *Built:* the line set.
  *Built 2026-11-21:* the set (a full PAGE export) carries regions, words and glyphs; a word or glyph whose `custom`
  names a machine's cut (`cut {source:ctc|ink-gap}`) is left out (`kraken_set.drop_flagged_lines`), a person's cut
  and a word no cut made stay (`fichero-server/tests/unit/training/test_training_set_keeps_a_persons_cuts.py`).
  *Built under `prep.yolo.fine-tune-from-corrected-regions`:* the YOLO label from corrected regions (`persons_regions`;
  `fichero-server/tests/unit/training/test_yolo_regions_training.py::test_a_persons_regions_become_labels_and_a_models_do_not`).
  *Left, now `segment-editor.corrections-train-machine-cuts`:* an option to include a machine's cuts, the manifest counting the cuts left out.
- `segment-editor.corrections-train-machine-cuts` — **[GAP]** (→ #4947; engine) split from `segment-editor.corrections-train`
  (manager 2026-11-27 retag); what that line left: an option to include a machine's cuts, the manifest counting the cuts left out. Not built.
- `segment-editor.provenance-on-every-segment` — **[PARTIAL]** (→ #4923; engine) every segment says who made it
  (`created_by`, `provenance_kind`: model and run, or person, set by the engine from the
  action's context, never from the client) and every change is a version with who and when
  (`source.segment.versioned-alone`); a merged line names the lines it came from; a cut names
  its source. The Inspector shows it; the Segments list can sort by it. *Built:* maker and
  versions. *Built 2026-11-21:* `GET /api/segments/{segment_id}` answers `merged_from`, every id merged into the
  segment directly or through a segment merged into it, an undone merge's id taken out
  (`fichero-server/tests/unit/api/test_segment_merged_from.py`). *Not built:* the Inspector and the list row showing
  the merged-from list, the cut's source on the row. Needs an on-screen check.


#### PDF pages (owner 2026-11-16 evening; #6664; first when segment work resumes)

- `segment-editor.pdf.segments-from-the-text-layer` — **[PARTIAL]** (#6664) a PDF page with a text layer
  gets regions, lines and words as segments built from the geometry the import already saved
  (#4418), mapped from PDF page coordinates to the page's rendition, with no model run and no
  network. They are ordinary segments: they carry their text as a reading, take every verb, and
  survive a re-render. Where the artifact is missing the engine reads the PDF again; a page with no
  text layer (a scan) gets no segments and says so in one line ("No text layer on this page;
  find lines to make segments"). Re-running never duplicates: an existing text-layer segment set
  is kept, not added again.
  *Built 2026-11-21:* the engine half: `POST /api/segments/document/{doc_id}/text-layer` (the import's geometry, or
  the PDF read again where it is missing; the same conversion as an import's; an existing set kept with nothing added; a
  scan answers the one line; `fichero-server/tests/unit/api/test_pdf_text_layer_segments.py`). *Not built:* the app
  calling it when a PDF page opens and showing the line. Needs an on-screen check.
- `segment-editor.pdf.selection-highlights-on-the-page` — **[GAP]** (#6664; owner: clicking a
  segment line does not highlight it on the PDF) selecting a segment anywhere, in the Segments
  pane, the Inspector or a reading, highlights its shape on the rendered PDF page in the region's
  colour and brings it into view (scroll, and zoom only if it is off screen); clicking a shape on
  the page selects its row. The same selection rule and drawing as an image page
  (`SegmentSelection`, `SegmentShapes`), one code path.
- `segment-editor.pdf.same-verbs-as-an-image` — **[GAP]** (#6664) a PDF page offers the full verb
  set an image page does (new region, split, join, delete, reorder, kinds), replacing "select and
  reshape only"; every verb is the same audited engine action.

### Visual design

- Region hue and the order gradient are the umbrella's (`source.editor.colour.*`); nothing here
  adds a colour of its own. Kinds are told apart by a small label at the region's top-left in
  its hue, not by colour, so a page with nine kinds does not need nine hues.
- Lines are drawn thin by default and the selected one thick (`source.editor.thin-by-default`);
  baselines are drawn heavier than outlines and a shade darker; words are the alternating tints;
  characters are outlines only; cut marks are short strokes across the baseline, 8 pt on the Mac
  and 14 pt on touch.
- Confidence is shown on demand, never always: the low-confidence lens, a dashed cut mark, and a
  dotted outline for a proposed segment (`proposed: true`). An estimated cut from the Reader's
  Return keeps its handle (`source.textedit.return-splits-the-line`).
- Legibility over varied scans: every stroke is drawn with a 1 px contrasting halo (white under
  a dark hue, black under a light one) so it reads over dark paper, pale ink and binarised
  pages alike; the halo and the wash are the only two tricks, and both scale with zoom so a
  line does not become a band when zoomed in. Opacity per layer is the person's.
- Dark mode uses the same hues at the same lightness; the wash is lighter.

### The outline: no move buttons, and density (owner 2026-11-28)

> The owner, 2026-11-28 (`affordances-and-commands.md`, rules 4, 6, 7 and 9): the segment outline
> (the nested Order list, `ReadingOrderList`) showed Move Up and Move Down as buttons twice. SETTLED
> (#7111, part 13): the reorder buttons are removed; a row moves by drag and by the keyboard, and Edit › Segments ▸ Move ▸. The outline also gains the density icons the Reader has. These lines restate none of
> `source.editor.order-list-*` (`../source/segment-editor-crud.md`), which own the drag, the keys and
> the row's menu; which keys move a row while the outline has focus is question Q3 of
> `affordances-and-commands.md`, and the row's density is its Q2, with a sketch.

- `segment-editor.outline.no-move-buttons` — **[PARTIAL]** (#7111; owner 2026-11-28, settled) app. The segment outline draws NO Move Up, Move Down, Move to Start or Move to End button, at its top, at its bottom or on a row, in any pane that mounts it (the Segments pane, the Inspector's Order tab, the Reader's list). The four moves stay: by drag (`source.editor.order-list-drag-reorders-and-reparents`), by key while the outline has focus (⌥⌘↑ ⌥⌘↓ ⌥⌘⇞ ⌥⌘⇟, and ⌥↑ ⌥↓, ⌘↑ ⌘↓ for one place; `source.editor.order-list-moves-with-command-arrows`), in the row's context menu and in Edit › Segments ▸ Move ▸ (`source.editor.order-list-context-menu-and-menu-commands`), each showing its chord. *Built:* `ReadingOrderList.keyRow`, `stepButton` and `ReadingOrderListKeys` are removed; the keys are `onKeyPress` handlers on the list. *Not built:* the Move items in the row's context menu (`SegmentVerbMenu` has none) and the chords on the menu-bar items. *Tests:* `OrderListHasNoMoveButtonsTests` (to write: no button with a move title is mounted by the list; each of the four moves is in the row's menu and in the menu bar with its chord, so removing the buttons removes no verb); the engine's reorder is `test_reading_order_move.py`.
- `segment-editor.outline.drop-target` — **[PARTIAL]** (#7111 part 6; owner 2026-11-28) app. One decision (`OrderDrop.decide`) serves the lit row, the insertion line and the drop: a region that takes the dragged rows one level in takes them (`into`); any other row is an insertion before it among ITS siblings (`before`), which needs every dragged row at that level; the rest is refused in words under the list. The drop sends ONE `reading_order.move` with the target's parent. *Cause of "nothing moves" (found 2026-11-29):* `ReadingOrderList.reordered` looked the target up in the top level only (`store.shown`), so a line beside a line, inside a region, was `notInThisOrder` and the drop returned false; and the nested outline ordered a region's lines by the segments' own order, ignoring the order's sequence, so a move that did land did not show (`SegmentsPane.outline(order:)`). The insertion line and the lit row clear on a drop, on leaving a row and on a cancel (`OrderDrop.Indicator`). *Not built:* the system's own drop indicator in place of the hand-drawn one, the line's position at the row edge (needs an on-screen check), edge auto-scroll, Escape during a drag, and a drop of a line before a line of another region. *Tests:* `OrderDropDecisionTests.swift`.
- `segment-editor.outline.empty-space-is-the-page` — **[GAP]** (#7111; owner 2026-11-28, settled: the Finder convention) app. A right-click on empty space in the outline (below the last row, or anywhere in an outline with no rows) shows the PAGE's menu, the same menu the page's row and the page's path component show: New Region, New Line, Paste, Run Recipe on This Page…, Order ▸ (the picker's choices), Show ▸ (the kinds of `segment-editor.density.show-hide-toggles`), Get Info. With a region opened as the outline's root, empty space is that region. A drop on empty space takes the dragged rows out of their region to the page, after the last row. *Tests:* `OutlineEmptySpaceMenuTests` (to write: the menu's items as a pure function of the root; the same table as the page row's menu; the drop's target).
- `segment-editor.density.row-shows-what-differs` — **[GAP]** (#7108, #6482; owner 2026-11-28) app. An outline row shows a small value glyph for direction, orientation (#7108), script and hand, and language ONLY where the segment's value differs from its parent's (a right-to-left line in a left-to-right region, a region turned 90°); an inherited value is not repeated on the row. Each glyph is a pop-up menu button showing the value, listing every value with the current one check-marked, and making the same audited edit as the attribute menu (`source.editor.segment-verbs-are-the-same-everywhere`). This narrows where `source.editor.segment-row-shows-its-facts-as-icons` draws a fact; it changes none of that line's facts. *Tests:* `OutlineRowDensityTests` (to write: the glyphs shown as a pure function of the row's and its parent's resolved values; none when all are inherited; the menu's inventory).
- `segment-editor.density.head-row-shows-the-pages-values` — **[GAP]** (#7108, #6482; owner 2026-11-28) app. The outline's head row (the page row of `source.editor.segments-list-starts-at-the-page-with-its-orders`) shows the page's own direction, orientation, script and language as the four value buttons of `reader.density.value-buttons-show-and-change`, so the values every row inherits are read in one place. *Tests:* `OutlineRowDensityTests` (to write: the head row's four values equal the page's resolved values).
- `segment-editor.density.show-hide-toggles` — **[GAP]** (#5114, #4856; owner 2026-11-28) app. The outline's bottom bar carries the same toggle group as the Reader's (`reader.density.show-hide-toggles-in-the-bar`): Regions, Lines, Words and the Kinds pop-up, beside the filter field. A hidden kind's rows stay in the outline, dimmed and marked "hidden", never removed, so the tree's shape does not change under the person; its boxes leave the page (`segment-editor.layers`, the same switch). Each state has its glyph, tooltip and accessibility value. *Tests:* `DensityBarInventoryTests` (to write, shared with the Reader's), `OutlineHiddenKindTests` (to write: a hidden kind's rows are dimmed and present; the layer switch and the toggle are one state).

## Keyboard and gesture map

- `segment-editor.draw-a-line` — **[OK]** (→ #7083; app) the tool row has a New Line tool (⌘⌥⇧L): click the corners of a line, click the
  first point or double-click to close it, or drag a box from the first point. The new segment is a line, in the region that holds most of it; outside every region it
  is a line with no region and the page says "This line is in no region". The new segment is selected, and ⌘Z removes it.
  *Tests:* `fichero/Tests/Unit/general/Views/Segments/SegmentDrawLevelTests.swift` (`polygonAtALevel`, `parents`, `noRegionNotice`);
  `fichero/Tests/Unit/general/Views/Segments/DrawRegionPointerTests.swift` (the drag hands one box to the host and leaves no point; clicks
  still place points; at the Region or Word level, or under Follow Selection, the Polygon tool's drag makes no box). Needs an on-screen check.
- `segment-editor.draw-kind-picker` — **[OK]** (→ #7083; app) beside the tools a Makes picker says what the polygon and rectangle tools
  draw: Region, Line or Word, kept for the window; Follow Selection (the default, until one is chosen) draws a line when a region is
  selected and a word when a line is selected, else a region. A word goes into the line that holds most of it. Before this every
  polygon was a region. *Tests:* `fichero/Tests/Unit/general/Views/Segments/SegmentDrawLevelTests.swift` (`levelFollowsSelection`, `defaultIsRegion`, `polygonAtALevel`).
  Needs an on-screen check.
- `segment-editor.add-line-and-add-word` — **[OK]** (→ #7083; app) with one region selected, Add Line (Edit › Segments ▸, the
  Preview's context menu and the Inspector's head) arms the polygon tool at the Line level; with one line selected, Add Word does
  the same at the Word level; the shape drawn inside the selection goes into it. Neither is offered for any other selection.
  *Tests:* `fichero/Tests/Unit/general/Views/Segments/SegmentDrawLevelTests.swift` (`addVerbs`, `parents`). Needs an on-screen check.
- `segment-editor.change-kind` — **[PARTIAL]** (→ #7083, #7111 part 10; app) Change Kind (Edit › Segments ▸, the
  Preview's context menu and the Inspector's head) is one `segment.convert_level`, one ⌘Z. Which kind becomes which: a region
  becomes a line, a line a region or a word, a word a line; nothing else (said in words). A line becomes a word of the line
  named by `parent_segment_id`, keeping its polygon and text; a word becomes a line under the region its line sits in, with a
  baseline along the lower third when it has none. A region that holds lines, a line that holds words (becoming a word) and a
  word that holds characters are refused: "This line holds N words; move or delete them first (id)". *Built:* the engine
  half (`test_segment_convert_level.py`: each allowed change and its undo, the refusals). *Built (app, unbuilt and untested here):* `SegmentShapes.changedKinds/changeKinds/offersChangeKind`
  offer each kind every selected segment is or can become (region ↔ line ↔ word) in the three menus;
  `SegmentConvertLevelRequest.parentSegmentId`; a line made a word goes under `SegmentShapes.wordParent` (the other line holding
  most of it; none: refused "No line holds this one, so it cannot become a word."). *Not built:* choosing the parent line, and "a
  new parent line". Needs an on-screen check.

- `segment-editor.selection-survives-edits` — **[OK]** (#7111 part 7; owner 2026-11-28) app. A selected shape stays selected through any edit to it: a resize, move, vertex drag or baseline edit, its undo and redo, and the engine's write and the refresh after it. `RegionSelection.resolvedIndices` finds a selected box by its segment id first; it used to match on the box's rect, text and level, so an edit that changed the rect made the key stop matching and the selection was dropped. *Tests:* `fichero/Tests/Unit/general/Models/BoxKeyIdentityTests.swift` (`selectionSurvivesAnEditOfTheShape`) (a drag, then an undo that reorders the boxes). Needs an on-screen check that the handles stay shown.

- `segment-editor.click-modifiers` — **[PARTIAL]** (#7111 part 8; owner 2026-11-28, Finder's convention) app. The click table, on the canvas and in the outline:

  | Gesture | Canvas | Outline |
  |---|---|---|
  | click | selects only that shape (a region with its lines) | selects only that row |
  | ⌘-click | toggles the shape in or out; on a selected shape it deselects | toggles the row (the List's own) |
  | ⇧-click | extends: adds the shape, never removes (Finder's icon view) | extends by the range of rows (the List's own, Finder's list view) |
  | click on empty canvas, Escape | clears the selection (a click with ⌘ or ⇧ held does not) | — |
  | ⌥-drag | draws a new box | — |
  | Control-drag | the lasso | — |

  ⌘ wins when ⌘ and ⇧ are both held. *Built:* the canvas rule (`SegmentSelectionGestures.click`, used by `RegionInteractionLayer.handleTap`); before this ⌘ and ⇧ both toggled. Escape already clears (`clearEphemeralRegionState`). *Not built:* ⌥-click adds a vertex (part 11). *Tests:* `fichero/Tests/Unit/general/Models/SegmentClickModifierTests.swift`; the outline's modifiers are the system List's and are not tested.

Mac keys (every one is also a Segment menu item; ⌘ chords stay unique across the app):

| Action | Key |
|---|---|
| Select tool / leave mode / clear | Esc |
| Expand Vertically / Expand Horizontally | V / H |
| Brush select, Knife, Marker, Paintbrush, Order, Shape | B, K, M, P, O, S (hold B/K/M for one stroke) |
| New Line tool | ⌥⇧⌘L |
| Brush size down / up | [ / ] |
| Pan while held | Space |
| Add to / remove from selection | ⇧-click, ⇧-drag |
| Lasso | ⌃-drag on empty page |
| Draw a new box in Select | ⌥-drag on empty page |
| Draw a line by its baseline | ⌥-click points on empty page; ⌥-double-click or Return finishes, Esc abandons |
| Select all (level) / same kind | ⌘A / ⌘⇧A |
| Merge (Join) | ⌥⌘J |
| Join Lines in the Same Row | ⌥⇧⌘J |
| Split under pointer | ⌘⇧K |
| Redraw Outline from Baseline | ⌘⇧R |
| Simplify outline | ⌘⌥S |
| Cut Words / Cut Characters | ⌘⇧W / ⌘⌥W |
| Find Lines Here | ⌘⇧F |
| Set kind (Kind menu, first nine of the project's list) | ⌃⌥1 … ⌃⌥9 |
| Remove point / delete selection | ⌫ |
| Nudge selection or point | ← ↑ → ↓ (⇧ ×10, ⌥⇧ ×100) |
| Next / previous in reading order | Tab / ⇧Tab |
| Up to parent / down to first child | ⌘↑ / ⌘↓ |
| Move in order | ⌥⌘↑ / ⌥⌘↓ / ⌥⌘⇞ / ⌥⌘⇟ (the umbrella's) |
| Next doubtful | ⌘⌥N |
| Reading order overlay / words / characters layers | ⌘⌥O / ⌘⌥1 / ⌘⌥2 |
| Undo / redo | ⌘Z / ⇧⌘Z |

iPad gestures (finger unless said):

| Action | Gesture |
|---|---|
| Zoom / pan | pinch / two-finger drag |
| Select / add to selection | tap / tap with a second finger held on the page |
| Lasso | Pencil drag in Select on empty page (finger with the setting on) |
| Move selection | drag a selected shape |
| Reshape | drag a handle (44 pt target) |
| Context menu | long press |
| Draw, cut, paint, brush-select | Pencil in the tool |
| Switch tool ↔ Select | Pencil double-tap (system) |
| Undo / redo | two-finger tap / three-finger tap (system) |
| Tool popover | tap the tool button again |
| Kind | long press › Kind, or an attached keyboard's ⌃⌥1 … ⌃⌥9 |

## Data model and which operations are engine calls

Nothing new is stored for the common fixes: a merge, a split, a reassignment, a reshape, a
regenerate and a reorder are the existing records changed by the existing actions. The
additions, all on the engine:

| Operation | Action | New? |
|---|---|---|
| merge lines / regions | `segment.merge` (joins geometry and readings) | existing; joins geometry |
| knife split | `segment.split` with `cut_path` | parameter |
| reassign to a region | `segment.update_many` (`parent_segment_id`) + `reading_order.place` | existing |
| move / nudge a group | `segment.update_many` | existing |
| simplify | `segment.simplify` (tolerance) | new action |
| marker stroke | `segment.create` with `stroke`, `smoothing` | parameter |
| paintbrush stroke | `segment.create` with `brush_stroke` (points, widths) | parameter |
| regenerate outline | `segment.regenerate_outline` (ids, fixed height) | new action |
| order by clicking | `reading_order.renumber` | existing |
| set kind | `segment.update` (`kind`) | existing |
| cut words / characters | `segment.cut_words`, `segment.cut_characters` | new actions |
| move / add / remove a cut | `segment.update`, `segment.split`, `segment.merge` on words | existing |
| find lines here | `find-lines` job scoped to segments; accept = `segment.create_many` | existing job, scope |
| apply template | `segment.create_many` into a proposed pass per page | existing, new caller |
| validate | `GET …/segments/validate` | new read |
| character positions | `char_positions` on the reading (field exists) | producer |
| cut provenance | `metadata.cut_source`, `metadata.cut_confidence` on a word or character | metadata keys |

Every new action has an inverse that reads only its own `after` (ids and versions, never
geometry), as `segment.merge` and `segment.split` do, and a compare-and-set on every row it
touches. Selection, hover, the brush mask, a stroke in progress and the live Simplify preview
are app-local and are never sent.

## State, undo and redo

- The app's state is: the one selection; the armed tool and its popover settings per window;
  the stroke in progress; the layers per pane. All of it is rebuilt from the engine's answer
  after any action; none of it is persisted except the tool settings and layers.
- One gesture is one action, committed on release; a run of nudges is one; an Order sequence
  is one; a page-wide Cut Words is one batch per page (`undo.batches`); the Edit menu names it
  ("Undo Merge Lines", "Undo Cut Words on 3 lines": `undo.naming`, `undo.naming.counts`).
- Undo is by audit id through the one path (`undo.one-path`); a stale undo (someone reshaped the
  line since) is refused in words and the page reloads that line.
- Out of reach of the engine the editor is read-only and says so (ruled 2026-09-20, the umbrella).

## Performance

The umbrella's speed trial (slice 12) is the gate and is not restated. This file adds:
- Cut marks, words and characters draw only at a zoom where they are at least 2 pt apart on
  screen, and only inside the visible rect; a page of 20,000 characters draws its lines when
  zoomed out.
- The brush mask and a stroke in progress are rasterised locally at screen resolution, never at
  image resolution.
- The engine's answer to any action names only the changed segments; the store patches them in
  place (`source.app.segment-events-patch-in-place`); a knife across forty lines returns forty
  changed rows and no page reload.
- A `segment.regenerate_outline` over a page of lines runs in the background compute helper and
  reports per line; the page stays usable (`core/background_compute.py`).
- Hit-testing for cut marks uses the same spatial index as segments; a mark is a segment edge.

## Accessibility

- Every segment, word, character and cut mark is an accessibility element with its kind, its
  reading (or the two words a cut divides), its place in the order and its confidence when
  shown (`source.editor.voiceover`). Tools are buttons with labels and help; a mode announces
  itself when entered and left.
- Every tool has a keyboard path: Merge, Split under pointer (the pointer being the selected
  line's centre when driven by keyboard), Redraw, Simplify, Cut Words, kinds, order (Tab to the
  next segment, Return to number it in Order). A drawn stroke has no keyboard equivalent, and the
  Shape tool by points is its equivalent.
- Handles and marks meet 44 pt on touch; contrast of every stroke is held by the halo
  regardless of the image under it; Reduce Motion drops the two-second order flash.

## Edge cases

- `segment-editor.edge.overlapping-regions` — **[PARTIAL]** (→ #4941; engine) two regions that overlap are allowed (a
  stamp over text is two regions); a line inside both belongs to the one that holds more of it,
  then the smaller (`SegmentShapes.containingRegion`'s rule, moved to the engine for the create
  and the reassignment); the validator reports overlaps over a tenth without refusing them. *Built (2026-11-14):*
  `segment.create` with `place_in_region` puts a segment given no parent in the live region of its pass holding most
  of it, the smaller on a tie (`_containing_region`), for every caller (MCP, the CLI); the validator's `overlap`.
  *Not built:* the app still works the region out itself (`SegmentShapes.containingRegion`, the same rule) for the
  Shape tool and the Marker; the reassignment's target is the region under the pointer. *Tests:*
  `fichero-server/tests/unit/api/test_segment_overlapping_regions.py`.
- `segment-editor.edge.self-intersecting` — **[PARTIAL]** (→ #4941; engine) a self-crossing outline is never written: a
  reshape, a marker stroke or a merge that would make one is answered with the nearest simple
  polygon (the outer boundary of the shape's union) and the answer says it was simplified; an
  imported one is reported by the validator and offered Redraw from Baseline.
  *Built (2026-11-13):* `segment.create` and `segment.update` store a self-crossing polygon as the
  outer boundary of the area it covers (`line_join.simple_outline`), mark the row
  `outline_simplified` and answer `simplified: true`; a merge's outline is traced from a raster and
  is simple by construction. *Built 2026-11-21:* the validator names an imported crossing outline
  (`self-crossing`; `test_segments_validate.py::test_a_self_crossing_outline_written_by_an_import_is_named`), and
  `segment.update_many` takes no shape (its items are attributes only), so it cannot write one. *Not built:* the app
  offering Redraw from Baseline beside the finding (the export sheet names it, `PageExportRunner.swift`). Needs an
  on-screen check. *Tests:* `test_segment_self_intersecting.py`.
- `segment-editor.edge.empty-region` — **[PARTIAL]** (→ #4941; engine + app) a region with no lines is kept (a person
  may draw into it), drawn with its label only, and listed by the validator as empty before export.
  *Built (2026-11-13):* the validator lists it (`empty-region`). *Not built:* the label-only drawing.
  *Built note (2026-11-20):* deleting every line of a region keeps the region, and the validator then names it empty
  (`fichero-server/tests/unit/api/test_segment_empty_region_and_stale_delete.py`). Needs an on-screen check.
- `segment-editor.edge.no-baseline` — **[OK]** (→ #4941; app + engine) a line with no baseline (a box from an older
  result, an Apple Vision line) cannot be cut by the knife, redrawn or cut into words by
  positions; the tools say so and offer **Add Baseline**, which proposes one through the box's
  middle in its direction (`segment.update` with `baseline`, marked estimated) for the person to
  drag onto the ink. *Built (2026-11-13):* Redraw refuses such a line in the engine and the menu says
  why; the knife leaves it alone and names it (`left_alone`, `no-baseline`); Add Baseline
  (`segment.add_baseline`, Edit › Segments ▸ Add Baseline) proposes one a quarter up from the
  box's bottom along its direction (down the middle of a vertical line), marked
  `baseline: estimated`, one undo. *Not built:* the offer on the tools' own refusal (the menu says
  it). *Tests:* `fichero-server/tests/unit/api/test_segment_add_baseline.py`; `fichero/Tests/Unit/general/Views/Source/RedrawOutlineTests.swift`.
- `segment-editor.edge.word-across-lines` — **[OK]** (→ #5212; engine) a word broken at a line end is one segment with
  two shapes (`source.segment.shape-kinds`); Cut Words on both lines makes the two pieces and
  offers to join them as one word when the second line's reading starts without a space and the
  first's ends with a hyphen; the join is `segment.merge` keeping both shapes. *Built (2026-11-14):* the engine:
  `segment.cut_words` answers `joinable`, [the first line's last word, the next line's first word] for each line in
  page order whose reading ends with a hyphen (`-`, `¬`, `⸗`, `=`, a soft hyphen) and whose next cut line's reading
  starts with no space; `segment.merge` with `keep_shapes` (and `move_into_region`, the pieces being on two lines)
  gives the kept word every member's outline as a polygon shape, one undo. In the app, Cut Words says how many words
  go on onto the next line and Edit › Segments ▸ Join Broken Words joins each (one merge and one undo per word,
  `SegmentEdit.joinBrokenWord`). *Tests:* `fichero-server/tests/unit/api/test_segment_word_across_lines.py`;
  `fichero/Tests/Unit/general/Views/Segments/SegmentSimplifyTests.swift::brokenWords`.
- `segment-editor.edge.knife-through-words` — **[OK]** (→ #4941; engine) a knife split of a line that already has
  words assigns each word to the part its centre falls in and splits a word the stroke crosses.
  *Built (2026-11-13):* words go with the part holding their centre, and undo puts them back
  (`moved_children`; `test_segment_split_knife.py::TestWords`). *Built 2026-11-21:* a word the stroke divides is split
  between the parts, each piece under the part it lies in (`line_cut.pieces_in_parts`), and the answer names it in
  `split_words`; a word the stroke names is split as a line is and each piece moves to the part holding its centre; one
  undo makes every word whole again under the line (`fichero-server/tests/unit/api/test_segment_split_knife.py::TestWords`).
- `segment-editor.edge.merge-across-passes` — **[OK]** (engine) refused in words by
  `SegmentPassMismatchError`; the app offers nothing across passes but a match. Pinned by
  `fichero-server/tests/unit/api/test_segments_matches_forwarding.py`.
- `segment-editor.edge.stale` — **[OK]** (engine) every action here is refused when the row changed
  since it was read; the app reloads the row and shows what changed. Pinned by
  `fichero-server/tests/unit/api/test_segment_update_many.py::test_one_stale_line_refuses_the_whole_edit`.
- `segment-editor.edge.rtl-vertical` — **[PARTIAL]** (→ #5154; engine) a knife cut, a word cut and an order
  sequence follow the line's resolved direction: "before the cut" is the right part of a
  right-to-left line and the upper part of a vertical one (`estimated_cut` already does this
  for the proportional case). *Built (2026-11-13):* the knife (`test_segment_split_knife.py`, rtl and
  vertical). *Built 2026-11-21:* the word cut from the ink (an rtl line's first word is its right-hand piece, a
  vertical line's its top piece) and the order sequence (`segment.cut_words` puts a line's new words in the reading
  order in the sequence they are read; `test_segment_cut_words.py::TestDirections`). *Not built:* the word cut from
  positions on an rtl line (it takes the ink instead).

## 7.2 — Does Fichero keep Kraken's per-character positions today?

**No.** Read in `fichero-server/src/fichero_server/llm/kraken_runtime.py` on 2026-11-13:

- Both recognition paths call `net.predict(image, segmentation, config)` and keep, per line,
  `record.prediction` (the text), a line confidence (`_line_confidence`) and, on the
  read-given-lines path, `record.confidences` rounded per character (`ReadLine.char_confidences`).
  Neither reads `record.cuts`, which is where Kraken's baseline OCR record carries each
  character's extent along the line (the per-character boxes its own ALTO and PAGE serialisers
  write as `String` and `Glyph` positions).
- The reading row (`ContentRepresentation`, `models/__init__.py`) **already has the field**:
  `char_positions: list[float] | None`, documented as each character's place along the line
  from 0 to 1, served by `GET /api/segments/{id}/readings` and round-tripped by the reading
  tests. `char_confidences` beside it is written by the Kraken paths; `char_positions` is
  written by no producer in `src/` (the only writers are tests).
- A `segment.split` with `at_offset` therefore cuts the box in proportion along the direction and
  marks both parts `cut: estimated`; the code says why in its own docstring.
- ALTO export (`formats/alto.py`) writes a `String` per existing word segment and invents an
  implicit one for a line with none; it writes no `Glyph` and nothing from character positions.
  PAGE export writes `Word` and `Glyph` from existing segments only.
- Apple Vision's word boxes exist (packed per line) and are a separate source of word geometry,
  not character positions.

**What the engine must expose** (all behind `segment-editor.char-positions-kept`):

1. `kraken_runtime.ReadLine` gains `cuts`: per character, its start and end along the line in
   the page pixels of the frame read (from `record.cuts`; Kraken gives each as a small polygon
   in page coordinates, and the engine takes its extent projected onto the baseline). Both
   paths (`_read_given_raw` and the full-page read) fill it; a reader that gives none leaves it
   `None`.
2. The writers that turn a `ReadLine` into a reading (`llm/working_lines.write_readings` and the
   Kraken branches in `workflows/tools/vision_base.py` and `economy_htr.py`) pass
   `char_positions` to `representation.create`: the start of each character as a fraction of the
   baseline's arc length, carried to the photograph frame like every shape. A migration is not
   needed; the column exists.
3. `segment.split(at_offset)` reads the positions when the counting reading has them and cuts
   at the midpoint between the two characters, marked `cut: measured`; it keeps the proportional
   estimate only when it has none.
4. `segment.cut_words` and `segment.cut_characters` (new actions) derive the pieces from the
   positions and the outline, with the ink-gap fallback and the provenance keys above.
5. `GET /api/segments/{id}/readings` already serves the field; the generated client gets it on
   the next contract sync; the app's `Reading` model reads it for the cut marks.

Limits to say out loud in the manual: the positions are the recogniser's alignment, not a
measurement of the ink, and on cursive and notarial hands they drift by a character or two;
they exist only for lines a positional reader read (Kraken; not a vision model); and a
corrected reading typed by a person has no positions until the line is read again or cut by
hand, so the cut marks on such a line are the fallback's and say so.

## Build order

### Stage 1 — Structure: merge, split, regenerate (engine first)
#### Step 1.1 — Merge joins geometry and readings (#TBD)
- Behaviours: `segment-editor.merge-lines`, `segment-editor.merge-regions`
- Tests: test_segment_merge_lines.py, SegmentJoinTests.swift
- Size: M
#### Step 1.2 — Regenerate an outline from a baseline (#TBD)
- Behaviours: `segment-editor.regenerate-polygon-from-baseline`, `segment-editor.edge.no-baseline`, `segment-editor.edge.self-intersecting`
- Tests: test_regenerate_outline.py, RedrawOutlineTests.swift
- Depends on: 1.1
- Size: M
#### Step 1.3 — The knife (#TBD)
- Behaviours: `segment-editor.split-knife`, `segment-editor.split-at-a-point`, `segment-editor.edge.knife-through-words`, `segment-editor.edge.rtl-vertical`
- Tests: test_segment_split_knife.py, KnifeStrokeTests.swift
- Depends on: 1.2
- Size: M

### Stage 2 — Selecting, moving, reassigning
#### Step 2.1 — Selection: shift, lasso, all, same kind (#TBD)
- Behaviours: `segment-editor.select-marquee-lasso`, `segment-editor.select-shift-toggles`
- Tests: SegmentSelectionGesturesTests.swift
- Size: S
#### Step 2.2 — Group move, nudge, vertices and simplify (#TBD)
- Behaviours: `segment-editor.group-drag`, `segment-editor.nudge`, `segment-editor.vertices`
- Tests: test_segment_simplify.py, GroupMoveAndNudgeTests.swift
- Size: M
#### Step 2.3 — Reassign a line by drag (#TBD)
- Behaviours: `segment-editor.reassign-by-drag`, `segment-editor.edge.overlapping-regions`
- Tests: test_segment_reassign_by_drag.py, ReassignDragTests.swift
- Size: M
#### Step 2.4 — Brush selection (#TBD)
- Behaviours: `segment-editor.select-brush`
- Tests: BrushSelectTests.swift
- Size: S

### Stage 3 — Drawing tools
#### Step 3.1 — The marker (#TBD)
- Behaviours: `segment-editor.marker`
- Tests: test_segment_create_from_stroke.py, MarkerToolTests.swift
- Size: M
#### Step 3.2 — The paintbrush (#TBD)
- Behaviours: `segment-editor.paintbrush`
- Tests: test_segment_create_from_brush.py, PaintbrushToolTests.swift
- Depends on: 3.1
- Size: M
#### Step 3.3 — Tools, modes, cursors and the shortcut map (#TBD)
- Behaviours: `segment-editor.shortcuts-for-everything`, `segment-editor.every-edit-lands-at-once`
- Tests: fichero/Tests/Unit/general/Views/Shell/MenuShortcutUniquenessTests.swift, ToolModesTests.swift
- Size: S

### Stage 4 — Order, kinds, layers
#### Step 4.1 — Order by clicking and the overlay (#TBD)
- Behaviours: `segment-editor.order-by-clicking`, `segment-editor.order-overlay`
- Tests: test_reading_order_renumber_by_clicks.py, OrderToolTests.swift
- Size: M
#### Step 4.2 — Kinds by key and layers (#TBD)
- Behaviours: `segment-editor.type-by-key`, `segment-editor.layers`, `segment-editor.edge.empty-region`
- Tests: KindKeysAndLayersTests.swift
- Size: S

### Stage 5 — Words and characters
#### Step 5.1 — Keep Kraken's character positions (#TBD)
- Behaviours: `segment-editor.char-positions-kept`
- Tests: test_kraken_char_positions.py
- Size: S
#### Step 5.2 — Cut words and characters, with provenance (#TBD)
- Behaviours: `segment-editor.cut-words-from-positions`, `segment-editor.cut-characters`, `segment-editor.cut-fallback-ink-gaps`, `segment-editor.cut-records-source-and-confidence`, `segment-editor.edge.word-across-lines`
- Tests: test_segment_cut_words.py
- Depends on: 5.1
- Size: L (split: positions path / ink-gap path)
#### Step 5.3 — Cut marks and the word view (#TBD)
- Behaviours: `segment-editor.cut-marks-editable`, `segment-editor.word-view`
- Tests: CutMarksTests.swift, WordViewSelectionTests.swift
- Depends on: 5.2
- Size: M

### Stage 6 — Helpers and integration
#### Step 6.1 — Validate before export, and export carries every edit (#TBD)
- Behaviours: `segment-editor.validate-before-export`, `segment-editor.export-carries-every-edit`
- Tests: test_segments_validate.py, test_cuts_in_page_and_alto.py
- Size: M
#### Step 6.2 — Coordinates: draw on a rendition, store on the photograph (#TBD)
- Behaviours: `segment-editor.coordinates-one-frame`, `segment-editor.provenance-on-every-segment`
- Tests: test_segment_drawn_on_a_rendition.py, DrawnFrameTests.swift
- Size: M
#### Step 6.3 — Find lines here, the low-confidence lens (#TBD)
- Behaviours: `segment-editor.rerun-on-area`, `segment-editor.low-confidence-lens`
- Tests: test_find_lines_scoped.py, DoubtfulLensTests.swift
- Size: M
#### Step 6.4 — Templates and training (#TBD)
- Behaviours: `segment-editor.batch-apply-template`, `segment-editor.corrections-train`
- Tests: test_region_template_proposals.py, test_kraken_set_words_and_regions.py
- Size: M

### Stage 7 — iPad
#### Step 7.1 — One input seam (#TBD)
- Behaviours: `segment-editor.one-input-seam`, `segment-editor.touch-pinch-pan`
- Tests: InputSeamTests.swift, SegmentEditorTouchTests.swift
- Size: L (split: the seam / the iOS layer)
#### Step 7.2 — Pencil, palm, two-finger undo (#TBD)
- Behaviours: `segment-editor.pencil-draws-finger-pans`, `segment-editor.palm-rejection`, `segment-editor.two-finger-tap-undo`
- Tests: SegmentEditorPencilTests.swift
- Depends on: 7.1
- Size: M

### Stage 8 — PDF pages: segments from the text layer, selection on the page (do first when segment work resumes)
#### Step 8.1 — Segments from the text layer (#6664)
- Behaviours: `segment-editor.pdf.segments-from-the-text-layer`
- Tests: test_pdf_text_layer_segments.py
- Size: M
#### Step 8.2 — A selected segment lights up on the PDF page; the page's verbs (#6664)
- Behaviours: `segment-editor.pdf.selection-highlights-on-the-page`, `segment-editor.pdf.same-verbs-as-an-image`
- Tests: PDFSegmentHighlightTests.swift, SegmentEditorUITests.swift
- Depends on: 8.1
- Size: M

## Test matrix

| Leg | This surface? | Pins | File |
|-----|---------------|------|------|
| Pure rule (Swift) | y | tool decisions, plans, gesture-to-request | `fichero/Tests/Unit/general/Views/Segments/*Tests.swift` |
| Availability (Swift) | y | every verb reachable in Edit Segments | same |
| Backend (pytest) | y | every new action and parameter, inverses, refusals | `fichero-server/tests/unit/api/test_segment_*.py` |
| MCP | y | the new actions map | `fichero-mcp/tests/test_mcp_generated.py` |
| CLI | y | the new actions wire | `test_segments.py` |
| Click-around (XCUITest, Mac) | y | merge, knife, redraw end to end | `SegmentEditorUITests.swift` |
| iPhone (iOS) | n (iPad first) | — | — |
| iPad | y | Pencil and finger paths | `fichero/Tests/UI/ipad/` |
| Load (#4634) | y | regenerate over a page, cut words over a page, bounded | `test_segment_editor_load.py` |

## Accessibility identifiers

- `segment-editor.tool.<select|brush|knife|marker|paintbrush|order|shape>` — the tool buttons
- `segment-editor.tool.<name>.popover` — a tool's settings popover
- `segment-editor.verb.<merge|split|redraw|simplify|cut-words|cut-characters|find-lines-here|validate>` — the head's verbs
- `segment-editor.segment.<id>` / `segment-editor.cut.<id>` — a drawn segment / a cut mark
- `segment-editor.layer.<regions|lines|baselines|words|characters|order>` — the layer toggles
- `segment-editor.lens.doubtful.row.<id>` — a row in the low-confidence lens

## UX completeness

| Control (a11y id) | Label | Tooltip/help text | Localized key | Verified by |
|---|---|---|---|---|
| `segment-editor.tool.knife` | Knife | Cut every line the stroke crosses (K; hold for one stroke) | `segmentEditor.tool.knife` | [MISSING] |
| `segment-editor.verb.merge` | Join | Join the selected lines into one (⌥⌘J) | `segmentEditor.verb.merge` | [MISSING] |
| `segment-editor.verb.join-rows` | Join Lines in the Same Row | Join the lines that share a row, one line per row (⌥⇧⌘J) | `segmentEditor.verb.joinRows` | [MISSING] |
| `segment-editor.verb.redraw` | Redraw Outline | Draw the outline again from the baseline (⌘⇧R) | `segmentEditor.verb.redraw` | [MISSING] |
| `segment-editor.verb.cut-words` | Cut Words | Make word boxes from the reading's character positions (⌘⇧W) | `segmentEditor.verb.cutWords` | [MISSING] |
| (every other control above) | its name | its one-line rule above with its key | `segmentEditor.*` | [MISSING] |

## Rulings (owner 2026-11-13; the twelve questions of the first draft, all answered)

1. **Merge across regions:** move the other lines into the first line's region and merge, one action, one undo (`segment-editor.merge-lines`).
2. **A Marker or Paintbrush line takes the kind last used** (`segment-editor.marker`, `segment-editor.paintbrush`).
3. **Paintbrush pressure on the iPad is off by default**; an option turns it on.
4. **Kraken's character positions win over Apple Vision's words** when a line has both (`segment-editor.cut-words-from-positions`).
5. **Cut Words runs after every Kraken read**; its words are a machine's, marked as such.
6. **The ink-gap fallback stays**, marked with its source and a low confidence (`segment-editor.cut-fallback-ink-gaps`).
7. **Export offers both frames now**, the original photograph and the prepared image, chosen at export, the loss report naming the frame (`segment-editor.coordinates-one-frame`).
8. **Kinds are set from a menu whose shortcuts carry a modifier** (⌃⌥1 …), listing the project's kinds; never bare number keys (`segment-editor.type-by-key`).
9. **The Order tool commits on leaving the mode**, one undo for the sequence.
10. **Templates match by the page layout box only** (`segment-editor.batch-apply-template`).
11. **The touch stage is iPad only** (Stage 7).
12. **The build order stands as written**: merge, then redraw from baseline, then the knife, first.

## Open questions for the creative director

None outstanding; all twelve are answered (see Rulings).
