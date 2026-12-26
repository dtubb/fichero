# Source Model — What a segment keeps, and where it is seen and edited — Design Spec (#7108, #7109, #6070)

> Milestone: segment-editor
> Manual: TBD — the "Editing the layout of a page" section tracked by `segment-editor.md` must tell a researcher what
> the Metadata button of the Segments pane shows and hides, what each small icon on a row and a shape means, and how
> to mark a segment as not part of the text.
>
> Design-led (Testing Constitution). The creative director owns this intent; tests enforce it; code makes them pass.
> **Status: DRAFT — a review written 2026-11-28 from the owner's ask of that day; awaiting the answers to the
> questions below before tests or code.** A companion to `segment-editor.md` (the umbrella), `segment-editor-crud.md`
> (the row facts, `source.editor.segment-row-shows-its-facts-as-icons`) and `../ui/panes-workspaces.md`
> (`panes.chrome.one-filter-pattern`), which it does not reword. Ids here are `source.metadata.*`.
> Tags: [OK] built · [PARTIAL] exists in part / not wired · [GAP] not built.
> Read on disk 2026-11-28 with `git grep` and the files named; no code index was reachable. The density rules of the
> affordances review are not in this tree; the icon rules below stand until they land and are then checked against them.

## Questions for the owner (answer these first)

Each has a recommendation. The sketches use letters for icons; the icon table gives the SF Symbol for each.

1. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: one list. **One Metadata list for rows and shapes, or two?** *Recommendation: one list.* A field switched on shows on the
   outline row and on the shape; the shape draws its icons only for the selected and the hovered segment, so a page of
   300 lines is not covered in badges. The Source pane keeps its own layer switches (regions, lines, order numbers) in
   its own bar's Metadata button.
2. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation. **What is on by default?** *Recommendation:* the kind icon, the order number, "not part of the text", a doubtful
   reading and "made or edited by hand". Everything else is off until chosen.
3. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: a `name` column, versioned like `kind`. **Where does a segment's name live?** No name is stored today; the row reads "Region 2" from the order
   (`SegmentsPane.swift:163-177`). *Recommendation:* a `name` column on the segment, versioned like `kind`, so a rename
   is one audited edit with undo, and an imported name (a PAGE `@id` is not a name) is never invented.
4. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation (build on what exists): the annotation and comment records are reused. **Tags and notes: new columns, or the records that already point at a segment?** An annotation already targets a
   segment and carries tags and text; a comment already anchors to one. *Recommendation:* reuse them; the row shows a
   tag icon and a note icon with a count, and the Inspector lists them.
5. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: shown, and returned by the API. **The check mark (`mark_state`: ticked, crossed, struck).** It is stored and settable through the API, the MCP tool
   and the CLI; no screen reads it. *Recommendation:* show it (an icon on the row, a menu in the Inspector) and return
   it from the API; if it has no use, retire the column instead. Which?
6. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: "Part of the Text" everywhere. **One word for "not part of the text".** The same flag is "Page furniture" in the Inspector, "Not Part of the Text"
   in the row menu and "left out" in the recipe step. *Recommendation:* "Part of the Text" (on or off) everywhere, with
   the step's reason beside it ("off the page", "bleed-through").
7. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: the type proposes, the flag stays the one truth. **Does a region's type decide it?** *Recommendation:* typing a region stamp, picture, damage or blank proposes
   "not part of the text" for it and its lines; the flag stays the one truth and a person can turn it back.
8. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation. **A new pane's choice.** The choice is kept per pane (owner 2026-11-28). *Recommendation:* a new Segments pane
   starts from the last choice made in any Segments pane, then goes its own way.
9. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: no build step. **Strokes.** No stroke is stored and nothing makes one. *Recommendation:* no build step until the Pencil trace has
   a spec of its own; this file lists the level so it is not forgotten.
10. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation (one path): both become the Metadata button. **The same move in the other panes.** The Source bar's "What to show" menu and the Activity pane's column chooser
    are the same idea under other buttons. *Recommendation:* both become the Metadata button
    (`source.metadata.no-pane-keeps-a-second-what-to-show`).

### An outline row

```
 ▾ [R] Region 2 · Margin note                     3 ln   →   es   [H]
     [L] 7 · en la ciudad de Tunja a veinte        6 w   [!] 62%   [P]
     [L] 8 · (no reading)                                        [X] off the page
     [L] 9 · y lo firmo                            3 w   [2]  [T] [N]
```

`[R]` `[L]` the kind · `7` the order position · `3 ln` `6 w` the count · `→` direction · `es` language ·
`[H]` a hand is named · `[!] 62%` a doubtful reading · `[P]` made or edited by a person · `[X]` not part of the text,
with why · `[2]` two other readings · `[T]` tags · `[N]` notes. Icons sit after the words, right-aligned, in the
order of the Metadata menu; a row never grows taller. A value is in the tooltip and in the Inspector.

### A shape on the image

```
   7 [!][P]                                  8 [X]
  ┌──────────────────────────────────┐      ┌ ─ ─ ─ ─ ─ ─ ─ ┐
  │ en la ciudad de Tunja a veinte   │        (stamp)
  └──────────────────────────────────┘      └ ─ ─ ─ ─ ─ ─ ─ ┘
```

The order number and the chosen icons sit above the shape's leading corner, for the selected and the hovered segment
only. A segment that is not part of the text is drawn dashed and grey on every zoom, selected or not.

## Intent

A person can see every fact Fichero keeps about a segment, choose which of them a row and a shape show, and change
the ones a person may change. The choice is made in one place, the **Metadata** button of the pane's bottom bar
(`panes.chrome.one-filter-pattern`), and nowhere else. Most facts are a small icon whose value is in a tooltip and in
the Inspector. The surfaces are the Segments pane (`SegmentsPaneView.swift`), the Source canvas
(`DocumentOverlayView.swift`), the segment Inspector (`SegmentInspectorView.swift`) and the Reader; the record is the
engine's `Segment` (`segments.py:678`) and what hangs on it.

## Prior art

PAGE XML and ALTO are the interchange formats this inventory is checked against: a PAGE region has a type, an
orientation, a reading direction, a primary language and script, a `custom` string and user-defined attributes; an
ALTO string has a word confidence, a style and tags. eScriptorium and Transkribus both list regions and lines in an
outline beside the image with a type and an order number per row, and show the rest in a side panel; that split is
kept (row: icons; Inspector: values). Finder's View Options and Mail's column chooser are the model for a per-pane
"what each row shows" list. What is done differently: one list governs the row and the shape together.

## What exists today (read on disk 2026-11-28)

Short file names in this file stand for these paths:

| Short name | Path |
|---|---|
| segments.py (model) | fichero-server/src/fichero_server/models/segments.py |
| segments.py (routes) | fichero-server/src/fichero_server/api/routes/document/segments.py |
| segment_readings.py | fichero-server/src/fichero_server/api/routes/document/segment_readings.py |
| segment_inspect_rows.py | fichero-server/src/fichero_server/api/routes/document/segment_inspect_rows.py |
| format_import.py | fichero-server/src/fichero_server/api/routes/document/format_import.py |
| pagexml.py, alto.py | fichero-server/src/fichero_server/formats/pagexml.py, fichero-server/src/fichero_server/formats/alto.py |
| leave_out.py | fichero-server/src/fichero_server/recipes/leave_out.py |
| page_export.py | fichero-server/src/fichero_server/page_export.py |
| kraken_set.py | fichero-server/src/fichero_server/training/kraken_set.py |
| kraken_runtime.py | fichero-server/src/fichero_server/llm/kraken_runtime.py |
| SegmentsPaneView.swift, SegmentsFilterBar.swift, SegmentRowFactsView.swift | fichero/fichero/Views/Segments/ |
| PaneKindSelector.swift, PaneHead.swift, PaneChromeMenu.swift | fichero/fichero/Views/Shell/PaneHead/ |
| PaneFilterField.swift | fichero/fichero/Views/Components/PaneFilterField.swift |
| SegmentInspectorView.swift | fichero/fichero/Views/Inspector/Source/SegmentInspectorView.swift |
| ReaderToolbar.swift | fichero/fichero/Views/Reader/ReaderToolbar.swift |
| Segment.swift, SegmentRowFacts.swift, SegmentsPane.swift | fichero/fichero/Models/ |

### The header menu that moves

The "what to show in rows" choices are `showInRowsMenu` (`SegmentsPaneView.swift:239-252`): a **Show in Rows ▸**
submenu of five toggles, Count, Direction, Language, Script and Reading (`SegmentRowFacts.swift:89-90`), saved per
window in `@SceneStorage("segments.rowFacts")` (`SegmentsPaneView.swift:29`). Beside it sits **Other Readings ▸**
(`SegmentsOtherReadingsMenu.swift:11-28`, `@SceneStorage("segments.otherReaders")`, `SegmentsPaneView.swift:33`). Both
are handed to the pane head as `extraLensMenu` (`SegmentsPaneView.swift:233`), which draws them in three places: the
view chooser at the head's left (`PaneKindSelector.swift:213-216`), **View As ▸ in the pane menu at the head's top
right** (`PaneKindSelector.swift:236-238`, `PaneChromeMenu.swift:97`) and the head's context menu
(`PaneHead.swift:131-139`). The pane's bottom bar is `SegmentsFilterBar` (`SegmentsPaneView.swift:81-88`): its own
filter icon, a text field and a facet menu (`SegmentsFilterBar.swift:14-64`). It has no Metadata button and uses
neither `PaneFilterField` nor `PaneMetadataButton`; `PaneMetadataButton` has one caller, the sidebar
(`SidebarBottomToolbar.swift:57`). Two choices are saved per window, not per pane, so two Segments panes in one window
share them.

### The other panes' menus, checked for the same duplicate

| Pane | Head (top) | Bottom bar | Duplicate or misplaced "what to show" |
|---|---|---|---|
| Segments | Show in Rows ▸, Other Readings ▸ (`SegmentsPaneView.swift:233`) | filter only (`SegmentsFilterBar.swift:13-36`) | **yes**: the choice is in the head and the bar has no Metadata |
| Source | modes and "Show folder as" (`ContentView+PreviewPaneHead.swift:65-78`) | "What to show" under a `switch.2` icon, ten switches (`ReaderToolbar.swift:239-301`); a Filter that says "No filters yet" (`ReaderToolbar.swift:307-321`) | no duplicate; the bar's menu is not the shared Metadata button and its Filter is a placeholder |
| Activity | the tab list (`ActivityPaneView+Chrome.swift:176-191`) | columns are chosen from the table's column header (`ActivityPaneView+Chrome.swift:207-209`); "Show Archived" is in the Filter menu (`:214`) and again in More (`:234`) | one choice twice in the bar; no Metadata button, though `activity-pane.md:793` asks for it |
| Reader | "Showing" chooses the content (`ReaderArtifactLensContent.swift:99-148`) | find only (`ReadingPaneView+Tabs.swift:280-328`) | none; no Metadata or Filter yet (`panes-workspaces.md:440`) |
| Items | views only (`LibraryView+PaneHead.swift:36-74`) | Metadata, Sort, Filter (`LibraryView+MiniToolbar.swift:89-111`) | none |
| Sidebar | no head | `PaneMetadataButton` and `PaneFilterField` (`SidebarBottomToolbar.swift:57-61`) | none |
| Models | no head | Filter reads "Nothing to filter yet" (`ModelsPaneView.swift:42-47`) | none |
| Entities, Claims | none | the type filter is in the bar's field (`LibraryView+MiniToolbar.swift:114-125`) | none |
| Inspector | no pane head | the attribute chooser is inline in the Info tab (`DocumentInspectorInfoTab+AttributeChooser.swift:25`) | none |

### Who makes each level

| Level | Step that makes it | Tool | Fills | Not filled |
|---|---|---|---|---|
| Region | Find Regions | Kraken blla regions (`kraken_runtime.py:1905-1938`); YOLO (`regions.py:24-40`); Make Region from Lines (`segments.py:2915`, routes); a person; PAGE, ALTO, hOCR and YOLO files | shape, type (`kind_raw`); YOLO also a confidence | language, script, direction, name, orientation |
| Line | Find Lines | Kraken blla (`kraken_runtime.py:2016-2037`); Apple Vision, Textract and vision-model boxes once converted; a person; files | shape, baseline, parent; the Kraken reader also a confidence (`kraken_runtime.py:2121`) | language, script, direction, orientation |
| Word | **no step** (Find Words is #7111 part 14) | the action `segment.cut_words` (`segments.py:4668`, routes), run after a Kraken read (`working_lines.py:275`); OCR word boxes once converted; PDF text layer; files | shape, baseline, parent, `cut_source`, `cut_confidence` | a confidence column, language, script |
| Character | **no step** | the action `segment.cut_characters` (`segments.py:4925`, routes); PAGE and ALTO glyphs, Tesseract box files | shape, parent | everything else |
| Stroke | **no step, no tool, no kind** | nothing: the word "stroke" is only the brush, knife and marker input (`segments.py:1484-1497`, routes) | nothing | everything |

No recipe step writes a segment's language, script or direction: Find the Script runs `classify_script`
(`start.py:30`), whose tool file names no segment; the conversion from a tool's boxes (`segment_from_box`,
`segments.py:482-556`, model) fills none of the three. They come from a person (`segment.update`, `segment.update_many`)
or a file (`format_import.py:741-750`).

## The inventory: level × attribute

Gap letters: **S** not stored · **P** no step or tool produces it · **V** kept but shown to a person nowhere ·
**E** shown but not editable where it should be · **A** kept but not in the API's segment answer (`SegmentRead`,
`segments.py:132-213`, model). A row with no letter has no gap found.

| Level | Attribute | Stored | Produced by | Shown where | Editable where | Spec id | Gap |
|---|---|---|---|---|---|---|---|
| all | id | `Segment.id` | the engine | inside Copy Reference only; MCP, CLI | never | `source.metadata.every-kept-field-can-be-shown` | V |
| all | name | not stored; the row says "Region 2" from the order (`SegmentsPane.swift:163-177`) | nothing | the row's label | nowhere (Return edits the words, not a name) | `source.metadata.a-segment-has-a-name` | S P E |
| all | level (kind) | `Segment.kind`, an open word nothing checks (`segments.py:694-697`, model) | the level's step, above | row icon; shape stroke; Inspector title | Change Kind, Convert to Line / Region | `source.segment.open-kinds` | |
| region | type | `Segment.kind_raw` | Kraken region type, YOLO class, PAGE `structure{type}`, ALTO tag label, a person | Inspector Type row; not on the row or the shape | Inspector; Type ▸ in the menus | `source.metadata.each-field-has-one-icon` | |
| line | type | `kind_raw` from an ALTO tag; `foreign["alto:tags"]` | ALTO import only | nowhere (the Type row is a region's, `segment_inspect_rows.py:32-36`) | nowhere | `source.segment.alto-line-types-are-shown` | P V E |
| all | parent | `Segment.parent_segment_id` | the step; a person | outline nesting; Inspector crumbs | drag, Tab / Shift-Tab, Move Into ▸ | `source.editor.regions-nest` | |
| all | shape | `Segment.anchor` (rect, polygon) | the level's step | the canvas | the canvas tools | `source.segment.box-is-derived` | |
| line | baseline | `Segment.baseline` | Kraken blla; PAGE `Baseline`, ALTO `@BASELINE` | the canvas, a heavier line; no switch for it | the canvas | `source.metadata.every-kept-field-can-be-shown` | |
| all | orientation | `anchor.rotation`, 0 by default (`anchors.py:399`) | nothing; PAGE `@orientation` and ALTO `@ROTATION` are not read | nowhere (decoded and ignored) | nowhere | `source.editor.rotate-a-segment-as-one-action` (#7108) | P V E |
| region, line | shape confidence | `Segment.confidence` | YOLO (regions); the Kraken reader's line confidence lands here too | the shape's opacity and dash; no number anywhere | never (a machine's) | `source.metadata.file-confidence-is-kept` | V |
| all | confidence from a file | not stored: PAGE `@conf`, ALTO `@WC` `@CC` `@GC` are not read | nothing | nowhere | never | `source.metadata.file-confidence-is-kept` | S P |
| all | language | `Segment.language` | a person; PAGE `@primaryLanguage`, ALTO `@LANG`; no step | row capsule; Inspector | Inspector; not the row menu (no Language…) | `source.metadata.script-and-language-have-a-step` | P E |
| all | script | `Segment.script` | a person; PAGE `@primaryScript`; no step | row capsule; Inspector | Inspector; not the row menu | `source.metadata.script-and-language-have-a-step` | P E |
| all | direction | `Segment.direction` | a person; PAGE `@readingDirection`; no step | row arrow; Inspector; the Reader's layout | Inspector; Direction ▸ | `source.dir.per-segment` | P |
| all | where language, script and direction came from | `language_meta`, `script_meta`, `direction_meta` | the engine, on each set | set / inherited in the Inspector; the source only to VoiceOver | never | `source.editor.facts-say-where-they-come-from` | A V |
| region | line progression | `Segment.line_progression` | a person | Inspector; the model in `Segment.swift` drops it | Inspector (PATCH only; `PUT` cannot set it) | `source.metadata.api-returns-every-kept-field` | P |
| region, line | part of the text or not | `Segment.is_furniture`, `metadata.left_out.why`, `metadata.kept_by_person` (`segments.py:2691-2703`, routes) | the Leave Out step, lines only (`leave_out.py:142`); a person | Inspector "Page furniture"; not the row, not the shape | Inspector; Mark as Text / Not Part of the Text | `source.metadata.part-of-the-text-is-shown-and-toggled` | A V |
| word, character | part of the text or not | the same column | nothing | nowhere (no form row, `segment_inspect_rows.py:37`) | the menu only | `source.metadata.part-of-the-text-is-shown-and-toggled` | P V E |
| all | check mark | `Segment.mark_state` | nothing | nowhere | API, MCP and CLI only | `source.metadata.check-mark-is-shown-or-retired` | A P V E |
| all | made by | `Segment.provenance_kind`, `created_by` | the engine | nowhere (`provenance_kind` reaches `Segment.swift` and is not drawn) | never | `source.metadata.made-by-and-dates-are-shown` | A V |
| all | dates | `Segment.created_at`, `updated_at` | the engine | nowhere for the segment; History dates each version | never | `source.metadata.made-by-and-dates-are-shown` | A V |
| all | versions | `Segment.version`, `SegmentVersion` (`segments.py:1114-1164`, model) | the engine | Inspector History | Restore | `source.edit.stale-is-refused` | |
| all | joined, split, forwarded | `SegmentForwarding` (`segments.py:1032-1067`, model) | the engine | nowhere | never | `source.segment.history-says-it-was-merged-or-split` | V |
| all | reading: the words | `ContentRepresentation.content` | Read (lines); files; a person | row; Reader; Inspector; inline on the shape | row (Return); Reader; Inspector Edit… | `source.editor.segment-row-is-the-same-in-every-lens` | |
| all | other readings: how many | rows of `ContentRepresentation` | readers | their words under the row when chosen; no count | — | `source.metadata.other-readings-are-counted` | V |
| all | the shown reading's maker | `producer_model`, `producer_tool`, `producer_run_id`, `created_by`, `created_at` | readers | Inspector detail line; `read_by` and `counting_basis` are in the API and dropped by `Segment.swift` | never | `source.reading.why-it-counts-is-its-record` | V |
| all | reading confidence | `machine_confidence`, `char_confidences` | readers | row, below 0.8; Inspector %; per-letter nowhere | never | `source.reading.doubted-letters-are-tinted` | V |
| all | which reading counts | `ReadingChoice` | a person, else the rule | Inspector icon; Reader label | Make This Count | `source.editor.the-shown-reading-is-the-counting-one-and-says-so` | |
| all | hand | `HandAttribution` → `Hand` (`hands.py:33-72`) | a person | Inspector Hands | Add ▸ Hand…; Hand ▸ | `source.metadata.each-field-has-one-icon` | P |
| all | order position | `ReadingOrderEntry.position` (`reading_orders.py:85-101`) | Kraken's order; a file's order; a person | row number; canvas order numbers | drag, the move buttons, the Order tool | `source.editor.orders.say-where-they-came-from` | |
| all | flows | a `ReadingOrder` of kind `flow`; `continues` and `next_logical` links | a person | the order picker only | New Flow | `source.metadata.each-field-has-one-icon` (#7109) | V |
| all | tags | not on the segment; `Annotation.tags` with a segment target (`knowledge.py:1520-1620`) | a person | not on any segment surface | not from a segment | `source.metadata.tags-and-notes-ride-on-annotations` | V E |
| all | notes | not on the segment; a comment anchored to it (`kg_comments.py:23-35`), an annotation's text | a person | not on any segment surface | not from a segment | `source.metadata.tags-and-notes-ride-on-annotations` | V E |
| all | unclear, lost, supplied | `EditorialFact` (`editorial.py:48-77`) | a person; PAGE `unclear{}` | Inspector Certainty and Damage; Reader | Add ▸ Certainty Mark…; Reader | `source.editor.segment-row-shows-its-facts-as-icons` | |
| all | table cell place | `metadata.foreign["pagexml:row"]` and three more (`segments.py:108-129`, model) | PAGE import only | nowhere (`cell` reaches `Segment.swift`) | nowhere | `source.segment.table-cells` | P V E |
| all | what the file said | `metadata.foreign` (`custom`, `alto:TAGREFS`, `alto:TYPE`, `alto:SUBS_TYPE`, `alto:SUBS_CONTENT`, `alto:HYP`, `alto:ALTERNATIVE`, `alto:STYLEREFS`, `hocr:x_wconf`), `source_id`, `file_position` | imports | nowhere | never | `source.metadata.custom-attributes-are-shown` | V |
| all | what the file said and is dropped | not stored: PAGE `@type`, `@production`, `TextStyle`, `UserDefined`; ALTO's declared `Styles` once the page leaves the format, a `TextBlock`'s `@TYPE` | nothing | nowhere | never | `source.metadata.import-keeps-what-the-file-said` | S |
| all | what a tool left | `metadata` keys `raw_polygon_px`, `cut_source`, `cut_confidence`, `read_no_writing`, `unread_reason`, `geometry_problem` | tools | `unread_reason` in the row's tooltip; the rest nowhere | never | `source.metadata.custom-attributes-are-shown` | V |
| all | the pass's maker | `SegmentPass` (`segments.py:614-665`, model) | the engine; imports | the pass picker; ground truth has no caller | — | `source.pass.list-shows-ground-truth-rank-and-original` | V |
| word | the level itself | `kind="word"` | no step | row, shape | the canvas | `source.metadata.every-level-says-its-producer` (#7111) | P |
| character | the level itself | `kind="character"` | no step | row, shape | the canvas | `source.metadata.every-level-says-its-producer` | P |
| stroke | the level itself | not stored | nothing | nowhere | nowhere | `source.metadata.every-level-says-its-producer` | S P V E |

**Gap count: 32 of the 42 rows carry a gap** (S 4 · P 15 · V 22 · E 11 · A 5).

Left out is not honoured everywhere. The page's text, search, the catalogue sheet and the kept export skip a
left-out segment (`segment_readings.py:1840`, `page_text_cache.py:351`, `kept_export.py:286`). Three readers do not:
the Read step's line list (`ordered_lines`, `segment_readings.py:1453-1462`, filters deleted rows and kind only); the
PAGE, ALTO and TEI page export (`page_export.py:165`), which writes such a segment as an ordinary one; and the Kraken
training set (`kraken_set.py:187`), which is built from that export.

One column holds two meanings: `Segment.confidence` is documented as the shape's (`segments.py:722`, model) and the
Kraken reader's line confidence is written into it (`kraken_runtime.py:2121`, `segments.py:1782`, model). Not traced
further in this review.

## The field table (the guard reads this)

One row per stored `Segment` field. **Shown** and **Edited** name a surface, a `[GAP]` behaviour id, or `engine-only`
with the reason. `test_segment_fields_have_a_surface.py` fails when a field has no row, a row has an empty cell, or a
row names a field the model no longer has.

| Field | Attribute | Shown | Edited |
|---|---|---|---|
| `Segment.id` | Identity | [GAP] `source.metadata.every-kept-field-can-be-shown`; today inside Copy Reference | engine-only: an identity is not edited |
| `Segment.document_id` | Page | the Segments pane's first crumb and page row | engine-only: a segment does not change page |
| `Segment.pass_id` | Pass | the Source head's pass picker | engine-only: a segment stays in its pass (`source.pass.never-overwrites`) |
| `Segment.parent_segment_id` | Parent | the outline's nesting; the Inspector's crumbs | drag, Tab and Shift-Tab, Move Into ▸ |
| `Segment.kind` | Level | the row's icon; the shape's stroke; the Inspector's title | Change Kind; Convert to Line or Region |
| `Segment.kind_raw` | Type | the Inspector's Type row (regions); lines [GAP] `source.segment.alto-line-types-are-shown` | the Inspector; Type ▸ |
| `Segment.anchor` | Shape and orientation | the canvas; orientation [GAP] `source.editor.preview-draws-the-rotated-box` | the canvas tools; orientation [GAP] `source.editor.rotate-a-segment-as-one-action` |
| `Segment.baseline` | Baseline | the canvas | the canvas (the Line tool, Redraw Outline from Baseline) |
| `Segment.bbox_x` | Derived box | engine-only: worked out from the anchor (`source.segment.box-is-derived`); the shape is what is shown | engine-only: no action accepts it |
| `Segment.bbox_y` | Derived box | engine-only: worked out from the anchor; the shape is what is shown | engine-only: no action accepts it |
| `Segment.bbox_w` | Derived box | engine-only: worked out from the anchor; the shape is what is shown | engine-only: no action accepts it |
| `Segment.bbox_h` | Derived box | engine-only: worked out from the anchor; the shape is what is shown | engine-only: no action accepts it |
| `Segment.tile` | Index key | engine-only: an index over the derived box | engine-only: written with the box |
| `Segment.doc_kind` | Index key | engine-only: an index over page and kind | engine-only: written with the kind |
| `Segment.confidence` | Shape confidence | the shape's opacity and dash; the number [GAP] `source.metadata.every-kept-field-can-be-shown` | engine-only: a machine's number is not typed |
| `Segment.language` | Language | the row's capsule; the Inspector | the Inspector; the row menu [GAP] `source.metadata.menu-shows-and-hides-each-field` |
| `Segment.script` | Script | the row's capsule; the Inspector | the Inspector; the row menu [GAP] `source.metadata.menu-shows-and-hides-each-field` |
| `Segment.language_meta` | Where the language came from | [GAP] `source.editor.facts-say-where-they-come-from` | engine-only: written when the language is set; the API refuses it |
| `Segment.script_meta` | Where the script came from | [GAP] `source.editor.facts-say-where-they-come-from` | engine-only: written when the script is set; the API refuses it |
| `Segment.direction` | Direction | the row's arrow; the Inspector; the Reader's layout | the Inspector; Direction ▸ |
| `Segment.direction_meta` | Where the direction came from | [GAP] `source.editor.facts-say-where-they-come-from` | engine-only: written when the direction is set; the API refuses it |
| `Segment.line_progression` | Line progression | the Inspector (regions) | the Inspector (regions) |
| `Segment.orientation` | Text orientation | the Inspector's Orientation row (lines and regions; a line not stating one shows its region's) | the Inspector's Orientation row; Edit › Segments ▸ Rotate 90° (`source.segment.text-orientation`) |
| `Segment.is_furniture` | Part of the text or not | the Inspector's "Page furniture"; row and shape [GAP] `source.metadata.part-of-the-text-is-shown-and-toggled` | the Inspector; Mark as Text, Not Part of the Text |
| `Segment.mark_state` | Check mark | [GAP] `source.metadata.check-mark-is-shown-or-retired` | [GAP] `source.metadata.check-mark-is-shown-or-retired`; today the API, MCP and CLI only |
| `Segment.ground_truth_by` | Marked ground truth by | [GAP] `truth.mark.on-a-region` | engine-only: set by `segment.ground_truth` (API, MCP, CLI, AppleScript); the app's control [GAP] `truth.mark.on-a-region` |
| `Segment.ground_truth_at` | Marked ground truth | [GAP] `truth.mark.on-a-region` | engine-only: set by `segment.ground_truth` (API, MCP, CLI, AppleScript); the app's control [GAP] `truth.mark.on-a-region` |
| `Segment.provenance_kind` | Made by | [GAP] `source.metadata.made-by-and-dates-are-shown` | engine-only: set by the engine, never by a client |
| `Segment.created_by` | Made by | [GAP] `source.metadata.made-by-and-dates-are-shown` | engine-only: set by the engine |
| `Segment.version` | Version | the Inspector's History ("Version 3, now") | the Inspector's History: Restore |
| `Segment.created_at` | Created | [GAP] `source.metadata.made-by-and-dates-are-shown` | engine-only: set by the engine |
| `Segment.updated_at` | Edited | [GAP] `source.metadata.made-by-and-dates-are-shown` | engine-only: set by the engine |
| `Segment.deleted_at` | Deleted | engine-only: a deleted segment is in no list | Delete, and its undo |
| `Segment.deleted_by` | Deleted | engine-only: a deleted segment is in no list | engine-only: set by the engine on Delete |
| `Segment.metadata` | What a file or a tool left | the row's tooltip for a line not read; the rest [GAP] `source.metadata.custom-attributes-are-shown` | engine-only: files and tools write it; the left-out reason rides on the Part of the Text toggle |

## The icon table

One icon per field, the same on the row, the shape and the Inspector. "In use" names where it is drawn today; the
rest are proposed, and their names are checked by `source.metadata.each-field-has-one-icon`'s test.

| Field | SF Symbol | Means | State |
|---|---|---|---|
| Level: region | `rectangle.dashed` | a region | in use (`SegmentHierarchy.swift:146-153`) |
| Level: line | `text.alignleft` | a line | in use |
| Level: word | `textformat` | a word | in use |
| Level: character | `character` | a character | in use |
| Type (table, picture, stamp) | `tablecells`, `photo`, `seal` | the region's type, where it has a picture; else its name in the tooltip | proposed |
| Order position | the number itself | its place in the shown order | in use (the row's label) |
| Count | "3 ln", "6 w", "5 ch" | lines, words or characters inside | in use (`SegmentRowFactsView.swift:15-21`) |
| Direction | `arrow.right`, `arrow.left`, `arrow.down`, `arrow.up` | left to right, right to left, top to bottom, bottom to top; dimmed when inherited | in use (`SegmentRowFactsView.swift:77-84`) |
| Line progression | `arrow.turn.right.down` | how a region's lines or columns follow one another | proposed |
| Orientation | `rotate.right` | turned from upright; the angle in the tooltip | proposed (#7108) |
| Language | a capsule with the code ("es") | the language; dimmed when inherited | in use (`SegmentRowFactsView.swift:42-51`) |
| Script | a capsule with the code ("Latn") | the script; dimmed when inherited | in use |
| Hand | `signature` | a hand is named; its label in the tooltip | proposed |
| A person's reading | `person.fill` | the shown reading is a person's | in use (`SegmentRowFactsView.swift:56`) |
| A doubtful reading | `exclamationmark.triangle.fill` with the percent | a machine's reading below 0.8 | in use (`SegmentRowFactsView.swift:62`) |
| A machine's reading | `cpu` | the shown reading's model and step in the tooltip | proposed |
| Other readings | `square.on.square` with the number | how many other readings the segment has | proposed |
| Made or edited by hand | `hand.draw` | a person drew it or changed it after a tool made it | proposed |
| Created, edited | `calendar`, `clock` | the two dates, in the tooltip | proposed |
| Not part of the text | `text.badge.xmark` | left out of the reading, with why | proposed (#6070) |
| Check mark | `checkmark`, `xmark`, `strikethrough` | ticked, crossed, struck | proposed (question 5) |
| Flagged | `flag.fill` | the teacher-line check flagged it | in use (`FlaggedLineMark.swift:10`) |
| Flow | `arrow.triangle.branch` | it is in a flow; the flow's name in the tooltip | proposed (#7109) |
| Tags | `tag` | it has tags; their names in the tooltip | proposed |
| Notes | `note.text` | it has notes; the first line in the tooltip | proposed |
| Table cell | `tablecells` | row and column in the tooltip | proposed |
| From a file | `curlybraces` | the file said more; the Inspector lists it | proposed |
| Unclear, lost, supplied | `questionmark.diamond` | an editorial mark is on it | proposed |

## What the person sees

- **Where it opens.** The Segments pane's bottom bar has the shared five controls; **Metadata** opens a menu with one
  switch per field of the icon table, in that order, and a "Other Readings" group with one switch per reader on the
  page. The pane menu at the head's far left keeps List, Strip and Grid and loses both submenus.
- **Empty.** A page with no segments shows the pane's existing "No Reading Order" state; the Metadata menu still
  opens and its switches still hold. A field no segment on the page has is listed with its switch and draws nothing.
- **Loading.** While the page's segments are loading the rows show what has arrived; an icon whose fact has not
  arrived is absent, never a placeholder.
- **Error.** When the segments cannot be read the pane shows its existing "Segments Unavailable" state; the Metadata
  choice is kept.
- **Acceptance.** With Language and Not Part of the Text switched on in one Segments pane and off in a second pane of
  the same window, the first pane's rows show both icons and the second's show neither; after closing and reopening
  the window each pane shows what it showed.

## Behaviors

- `source.metadata.field-table-guard` — **[OK]** (owner 2026-11-28) every stored field of the engine's `Segment` has a row in the field table of this file naming where it is shown and where it is edited; a field added to the model with no row, a row with an empty Shown or Edited cell, and a row for a field the model no longer has each fail the test by name. *Test:* `fichero-server/tests/unit/models/test_segment_fields_have_a_surface.py`.
- `source.metadata.header-menu-moves-to-the-bottom-bar` — **[GAP]** (#4374; owner 2026-11-28: the choices "belong in the Metadata control in the bottom bar", "with nothing left behind in the header and no second place for the same choice") the Segments pane's bottom bar is the shared bar of `panes.chrome.one-filter-pattern` (`PaneMetadataButton`, `PaneFilterField`); Show in Rows and Other Readings are in its Metadata menu and in no other menu: not the head's view chooser, not View As ▸ in the pane menu, not the head's context menu. Acceptance: the pane menu's View As ▸ lists List, Strip and Grid only, and the bar's Metadata menu lists every row fact. *Test:* `SegmentsBottomBarPatternTests.swift` (not yet written).
- `source.metadata.menu-shows-and-hides-each-field` — **[GAP]** (#6482; owner 2026-11-28) the Metadata menu has one switch for each field of the icon table: name, created and edited dates, other readings (their count, and the shown reading's model and step), hand, script, language, direction, orientation, kind and type, confidence, made or edited by hand, the order position, flows, tags, notes, and part of the text or not. A switch shows or hides that field on every outline row and on the shapes of the page. Acceptance: switching Hand off removes the hand icon from every row and shape and from nothing else. *Test:* `SegmentMetadataMenuTests.swift` (not yet written).
- `source.metadata.choice-is-remembered-per-pane` — **[GAP]** (#6482; owner 2026-11-28: "remembered per pane") each Segments pane keeps its own Metadata choice across a relaunch (`PaneStorage`), where today one choice is saved for the window (`@SceneStorage("segments.rowFacts")`); a choice saved under the old key is read once as the pane's first choice. Acceptance: two Segments panes in one window show different fields and still do after the window is reopened. *Test:* `SegmentMetadataMenuTests.swift` (not yet written).
- `source.metadata.each-field-has-one-icon` — **[GAP]** (#6482, #7108, #7109; owner 2026-11-28: "most of these can be small icons") each field is drawn with the one SF Symbol the icon table gives it, the same on the row, the shape and the Inspector, from one table in code; every name in that table resolves to a system symbol on the oldest macOS and iOS the project builds for. *Test:* `SegmentFieldIconTests.swift` (not yet written).
- `source.metadata.icon-says-its-value` — **[GAP]** (#6482; owner 2026-11-28: "with the value in a tooltip and in the Inspector") every icon has a tooltip and an accessibility label that give the field's name and value in words ("Hand: the notary's", "Created 3 March, edited 12 March"), and the Inspector shows the same value for the selected segment. An icon never stands for a value the person cannot read. *Test:* `SegmentFieldIconTests.swift` (not yet written).
- `source.metadata.shape-carries-the-chosen-icons` — **[GAP]** (#6482; owner 2026-11-28: "what each row and shape displays") on the Source canvas the selected and the hovered segment draw the chosen fields' icons above the shape's leading corner, after the order number, at a fixed size on screen whatever the zoom; no other segment draws them, except "not part of the text", which every such segment shows by its dashed grey outline. *Test:* `DocumentOverlayTests.swift` (a case not yet written).
- `source.metadata.part-of-the-text-is-shown-and-toggled` — **[GAP]** (#6070; owner 2026-11-28: every segment carries whether it counts as text, "set by the step, shown as an icon, and toggled by hand in Source, the outline and the Inspector") every segment of every level says whether it is part of the text. The Leave Out step sets it; a segment that is not is drawn with the icon and the step's reason on its row, dashed on the image, and as a switch in the Inspector; a person turns it on or off from the Source canvas, the outline row and the Inspector, each one audited action with one undo, and a segment a person brought back is not left out again by a later run. Acceptance: a line the step left out as "off the page" shows the icon with that reason in all three places, and switching it on in any one updates the other two. *Test:* `SegmentPartOfTextTests.swift` (not yet written).
- `source.metadata.left-out-is-excluded-everywhere` — **[GAP]** (#6070; owner 2026-11-28: "left-out segments are kept, but excluded from the reading, the search, the export text and the training lines") a segment that is not part of the text keeps its row and its readings and is skipped by the Read step, the page's text, the search index, every text export and every training set; a PAGE, ALTO or TEI export that keeps the segment says in the file that it is not text. Acceptance: a page with one left-out line is read, exported and made into a training set, and that line is in none of the three texts and is still in the library. *Test:* `test_left_out_is_excluded_everywhere.py` (not yet written). Not yet: (#8185, source model review 2026-12-19) the one function every consumer calls is source.metadata.left-out-one-predicate; what a parent's flag does to its children, a split, a merge and a rerun is source.metadata.left-out-follows-the-parent.
- `source.metadata.left-out-one-predicate` — **[GAP]** (#8185, #6070; source model review 2026-12-19) one engine function answers whether a
  segment is part of the text, and the Read step, the page's text, the search index, every export and every training
  set call it; a grep of the engine for a second test of the flag finds none. *Test (to write):*
  `test_left_out_one_predicate_8185.py`.
- `source.metadata.left-out-follows-the-parent` — **[GAP]** (#8185, #6070; source model review 2026-12-19) a segment is part of the text only
  when it and every parent are: leaving a region out leaves out its lines, words and characters, and turning one of
  them on under a left-out parent is refused in words naming the parent. A split gives both halves the segment's flag;
  a merge is part of the text when any of its parts was; a rerun never overrides a person's choice
  (`source.metadata.part-of-the-text-is-shown-and-toggled`). Acceptance: a left-out region holding lines in two scripts
  is in none of search, export, training and the Reader, and one undo brings all of it back. *Test (to write):*
  `test_left_out_follows_the_parent_8185.py`.
- `source.metadata.api-returns-every-kept-field` — **[GAP]** (#6551) the engine's answer for a page's segments carries every field of the field table that is not marked engine-only, among them part of the text or not, the check mark, the created date, who made it and where its language, script and direction came from; the app's segment model keeps every field the answer carries, among them the edited date, the line progression, who read the shown reading and why it counts. *Test:* `test_segment_read_returns_kept_fields.py` (not yet written), `SegmentModelKeepsEveryFieldTests.swift` (not yet written).
- `source.metadata.every-kept-field-can-be-shown` — **[GAP]** (#6551; owner 2026-11-28: "in Source, make sure we can show everything we keep") for the selected segment the Inspector has an All Fields group that lists every field of the field table with its value, read-only where the table says engine-only: the id, the coordinates, the baseline, the shape confidence as a number, the dates, who made it, the version, and what a file or a tool left. Acceptance: no field of the table is absent from the group. *Test:* `InspectorAllFieldsTests.swift` (not yet written).
- `source.metadata.made-by-and-dates-are-shown` — **[GAP]** (#6551; owner 2026-11-28) a segment says who or what made it, whether a person has changed it since, and when it was created and last edited: one icon for "made or edited by hand" and the dates in its tooltip and in the Inspector. *Test:* `SegmentFieldIconTests.swift` (not yet written).
- `source.metadata.other-readings-are-counted` — **[GAP]** (#6492; owner 2026-11-28: "other readings (count, and the current one's model/step)") a row shows how many readings its segment has beyond the shown one, and the shown reading's model and step in the tooltip, from the page's one answer and never a call per row. *Test:* `SegmentOtherReadingsTests.swift` (a case not yet written).
- `source.metadata.a-segment-has-a-name` — **[PARTIAL]** (#6512; owner 2026-11-28; awaits question 3) a segment can be given a name; the row shows the name in place of "Region 2", renaming is one audited edit with undo from the row and the Inspector, and a segment with no name reads as today. Built: under #7111 (`source.editor.rename-in-place`, `segment-editor.md`), the action `segment.rename` keeps a region's, word's or character's name as `name` in the segment's metadata, one audited edit with one undo, and the outline and the Inspector edit it in place. Not built: Rename as a Segments bar button (`source.bar.every-verb-shown-grey-when-it-cannot-apply`, `segments-bar-and-display.md`). Not reconciled: question 3 was ruled as a `name` column versioned like `kind`; the build keeps the name in the metadata, which a version snapshot does not carry (the undo writes the metadata back itself). *Test:* `fichero-server/tests/unit/api/test_segment_rename.py`; `fichero/Tests/Unit/general/Models/OrderRenameTests.swift` (Swift, not compiled or run).
- `source.metadata.tags-and-notes-ride-on-annotations` — **[GAP]** (#6551; owner 2026-11-28; awaits question 4) a segment's tags and notes are the tags and text of the annotations and comments that target it; the row shows a tag icon and a note icon, the Inspector lists them, and a tag or a note is added and removed from the Inspector and the row's menu as one audited action each. *Test:* `SegmentTagsAndNotesTests.swift` (not yet written).
- `source.metadata.check-mark-is-shown-or-retired` — **[GAP]** (#4928; awaits question 5) the check mark a segment stores is either shown on its row and set from the Inspector and the row's menu, or the column is retired with its API field; it is never kept and unseen. *Test:* `SegmentCheckMarkTests.swift` (not yet written).
- `source.metadata.custom-attributes-are-shown` — **[GAP]** (#6551; owner 2026-11-28: "PAGE/ALTO custom attributes") what a file said and Fichero has no field for, and what a tool left, is listed for the selected segment in the Inspector by its own name and value, read-only, and a row with any carries the "from a file" icon. Acceptance: a PAGE region imported with `custom="structure {type:marginalia;} myProject {folio:12r;}"` shows `myProject {folio:12r;}`. *Test:* `InspectorAllFieldsTests.swift` (not yet written).
- `source.metadata.import-keeps-what-the-file-said` — **[GAP]** (#6551; owner 2026-11-28: "what PAGE XML and ALTO import bring in (custom attributes, TextStyle, @conf and the rest)") an attribute of a PAGE or ALTO element that has no field is kept under the file's own name and written back on export: a PAGE region's `@type`, `@production`, `TextStyle` and `UserDefined` attributes; an ALTO element's `@STYLEREFS` and a text block's `@TYPE`. Acceptance: each of those six, imported and exported, is in the exported file; a loss report naming one of them does not pass (the loss report is for the constructs `source.format.every-construct-is-classified` marks unsupported). *Test:* `test_import_keeps_what_the_file_said.py` (not yet written). Not yet: (#8185, source model review 2026-12-19) `source.format.keeps-unrecognised` was [OK] while this line listed six losses; the contract both rest on is `source.format.every-construct-is-classified` (`formats-and-training.md`).
- `source.metadata.file-confidence-is-kept` — **[GAP]** (#6551) a confidence a file states is kept, not dropped: a PAGE `Coords@conf` as the shape's, a `TextEquiv@conf` and an ALTO `@WC` as the reading's, an ALTO `@CC` and `@GC` per character; and the shape's confidence and the reading's are two stored numbers, so a reader's line confidence is never written as the shape's. *Test:* `test_file_confidence_is_kept.py` (not yet written).
- `source.metadata.orientation-is-imported-and-has-an-icon` — **[GAP]** (#7108) a PAGE region's `@orientation` and an ALTO element's `@ROTATION` are read into the segment's rotation and written back; a segment turned from upright shows the orientation icon with its angle. Turning one by hand is `source.editor.rotate-a-segment-as-one-action`. *Test:* `test_orientation_round_trips.py` (not yet written).
- `source.metadata.script-and-language-have-a-step` — **[GAP]** (#4938) Find the Script writes what it finds on the regions it looked at, with its confidence and "detected" as the source, and never over a value a person set; a row then shows it as any other. Today no step writes a segment's language, script or direction. *Test:* `test_find_the_script_writes_segments.py` (not yet written).
- `source.metadata.every-level-says-its-producer` — **[GAP]** (#7111; owner 2026-11-28: "which have no producer today") each level of region › line › word › character › stroke names the recipe step that makes it, or says in the recipe designer and the roadmap that none does: words by Find Words (#7111 part 14), characters by a step that runs the existing cut, strokes by none until the Pencil trace is specified. *Test:* `test_every_level_has_a_step.py` (not yet written).
- `source.metadata.no-pane-keeps-a-second-what-to-show` — **[GAP]** (#4374; owner 2026-11-28: "check the other panes' header menus for the same duplicates") in every pane the choice of what rows, cards or shapes show is in the bottom bar's Metadata button and nowhere else: the Source bar's "What to show" menu is that button, the Activity pane's columns are chosen from it, and Show Archived is offered once. *Test:* `PaneMetadataIsTheOnePlaceTests.swift` (not yet written).

## Issues to file

The worker holds no tracker access; the pipeline files one issue per build-order step. Beyond those, each missing
producer and surface below wants its own issue on milestone `segment-editor`:

| Missing | Kind | Behaviour |
|---|---|---|
| Words have no recipe step | producer | `source.metadata.every-level-says-its-producer` (#7111 part 14) |
| Characters have no recipe step | producer | `source.metadata.every-level-says-its-producer` |
| Strokes are not stored and nothing makes them | producer | `source.metadata.every-level-says-its-producer` |
| No step writes a segment's language, script or direction | producer | `source.metadata.script-and-language-have-a-step` |
| No step names a hand | producer | none here; `read-any-hand.md` owns hands |
| File confidences are dropped on import | producer | `source.metadata.file-confidence-is-kept` |
| Orientation is dropped on import and never set | producer, surface | `source.metadata.orientation-is-imported-and-has-an-icon` (#7108) |
| The Read step, the page export and the training set keep left-out lines | engine | `source.metadata.left-out-is-excluded-everywhere` (#6070) |
| Part of the text or not is on no row and no shape, and not in the API answer | surface | `source.metadata.part-of-the-text-is-shown-and-toggled` |
| The check mark is shown nowhere | surface | `source.metadata.check-mark-is-shown-or-retired` |
| Made by, created and edited are shown nowhere | surface | `source.metadata.made-by-and-dates-are-shown` |
| A table cell's row and column are shown nowhere | surface | `source.metadata.every-kept-field-can-be-shown` |
| What a file or a tool left is shown nowhere | surface | `source.metadata.custom-attributes-are-shown` |
| Flows have no icon on a row or a shape | surface | `source.metadata.each-field-has-one-icon` (#7109) |
| Tags and notes are on no segment surface | surface | `source.metadata.tags-and-notes-ride-on-annotations` |
| A segment has no name | stored, surface | `source.metadata.a-segment-has-a-name` |

## Build order

### Stage 1 — the engine says what it keeps

#### Step 1.1 — the segment answer carries every kept field
- Behaviours: `source.metadata.api-returns-every-kept-field`
- Tests: test_segment_read_returns_kept_fields.py, SegmentModelKeepsEveryFieldTests.swift
- Size: M

`SegmentRead` gains the fields the table marks A; the OpenAPI, MCP and CLI files are regenerated; `Segment.swift`
keeps what it drops today.

#### Step 1.2 — left out: one predicate, following the parent (#8185)
- Behaviours: `source.metadata.left-out-one-predicate`, `source.metadata.left-out-follows-the-parent`
- Tests: test_left_out_one_predicate_8185.py (to write), test_left_out_follows_the_parent_8185.py (to write)
- Depends on: 1.1
- Size: S

#### Step 1.3 — left out means left out
- Behaviours: `source.metadata.left-out-is-excluded-everywhere`
- Tests: test_left_out_is_excluded_everywhere.py
- Depends on: 1.2
- Size: M

`ordered_lines` skips a left-out line; the page export marks one; the training set skips one. Each reader of
`ordered_lines` is listed and its tests run.

#### Step 1.4 — a file's facts survive import
- Behaviours: `source.metadata.import-keeps-what-the-file-said`, `source.metadata.file-confidence-is-kept`, `source.metadata.orientation-is-imported-and-has-an-icon`
- Tests: test_import_keeps_what_the_file_said.py, test_file_confidence_is_kept.py, test_orientation_round_trips.py
- Depends on: 1.1
- Size: M

After `source-model.md` Step 6.3, which classifies every construct a file carries.

#### Step 1.5 — producers for what has none
- Behaviours: `source.metadata.script-and-language-have-a-step`, `source.metadata.every-level-says-its-producer`
- Tests: test_find_the_script_writes_segments.py, test_every_level_has_a_step.py
- Depends on: 1.1
- Size: M

Find Words itself is #7111 part 14 and is not rebuilt here.

### Stage 2 — the Metadata control

#### Step 2.1 — the bar, the menu, the pane's own choice
- Behaviours: `source.metadata.header-menu-moves-to-the-bottom-bar`, `source.metadata.menu-shows-and-hides-each-field`, `source.metadata.choice-is-remembered-per-pane`
- Tests: SegmentsBottomBarPatternTests.swift, SegmentMetadataMenuTests.swift
- Size: M

The existing five facts first, moved; new fields join the menu as their steps land.

#### Step 2.2 — one icon per field, its value in words
- Behaviours: `source.metadata.each-field-has-one-icon`, `source.metadata.icon-says-its-value`, `source.metadata.made-by-and-dates-are-shown`, `source.metadata.other-readings-are-counted`
- Tests: SegmentFieldIconTests.swift, fichero/Tests/Unit/general/Models/SegmentOtherReadingsTests.swift
- Depends on: 1.1, 1.5, 2.1
- Size: M

#### Step 2.3 — part of the text, on the row, the shape and the Inspector
- Behaviours: `source.metadata.part-of-the-text-is-shown-and-toggled`, `source.metadata.shape-carries-the-chosen-icons`
- Tests: SegmentPartOfTextTests.swift, fichero/Tests/Unit/general/Views/Preview/DocumentOverlayTests.swift
- Depends on: 1.3, 2.2
- Size: M

#### Step 2.4 — everything kept, in the Inspector
- Behaviours: `source.metadata.every-kept-field-can-be-shown`, `source.metadata.custom-attributes-are-shown`
- Tests: InspectorAllFieldsTests.swift
- Depends on: 1.4
- Size: M

#### Step 2.5 — the other panes' one place
- Behaviours: `source.metadata.no-pane-keeps-a-second-what-to-show`
- Tests: PaneMetadataIsTheOnePlaceTests.swift
- Depends on: 2.1
- Size: M

### Stage 3 — what the owner's answers unlock

#### Step 3.1 — name, tags and notes, the check mark
- Behaviours: `source.metadata.a-segment-has-a-name`, `source.metadata.tags-and-notes-ride-on-annotations`, `source.metadata.check-mark-is-shown-or-retired`
- Tests: test_segment_name.py, SegmentTagsAndNotesTests.swift, SegmentCheckMarkTests.swift
- Depends on: 2.2
- Size: M

Waits on questions 3, 4 and 5.

## Test matrix

| Behaviour | Test | State |
|---|---|---|
| `source.metadata.field-table-guard` | `fichero-server/tests/unit/models/test_segment_fields_have_a_surface.py` | written; fails without this file's field table |
| every other `source.metadata.*` | the file its line names | not yet written |

## Decisions

- 2026-12-01 owner (#6749): A region has free key/value fields. (moved from the master plan of 2026-11-28, §0.1 (Q39), #8514)

## Open questions

The ten at the top. None is answered in this file.
- Whether the newer Apple RecognizeDocuments request's word containers are stored as word segments was not verified; if not, it is a second word-box producer for print beside the reader's cuts. Give this to spec-seg-metadata. (asked 2026-11-28 in the master plan of 2026-11-28, §15.2; moved #8514)
