# The Editable Reader — Design Spec (#5289)

> Milestone: editable-reader
> Manual: TBD — the user manual must explain that the Reader's text is edited in place, what an
> edit becomes (a new reading by you, the earlier one kept), what happens to a word's box on the
> image, and which views cannot be edited and why.
>
> Design-led. **Status: DRAFT — awaiting the design lead's rulings before tests or code.**
> Written 2026-09-30 from the code and the source-model specs as they stood that day. This spec
> does NOT restate the editing rules already written in
> [`segment-editor.md`](segment-editor.md) (`source.textedit.*`) and
> [`readings-and-apparatus.md`](readings-and-apparatus.md) (`source.reading.*`). It names them,
> says what is built, and adds only what #5289 asks for that they do not cover. Where this file
> and those differ, those win until the design lead rules otherwise.
> The line editor's spec (`source.lineeditor.*`, #5209, #5211, #5212) was folded into this file on
> 2026-11-30 (see History); this file is now where those behaviours are defined.

## Intent (the design)

To a person reading, the Reader's text is a document. If a word is wrong they expect to click
and fix it, the way Descript lets you edit a recording by editing its transcript: you edit the
text, and the edit flows back to what the text was made from. Here the text is made from
**segments** (regions, lines, words, each a shape on the image with readings), so a fix in the
Reader is a new reading on a segment, by the person, undoable, with the earlier reading kept.
When the edit changes words (splits one, joins two, adds one, removes one), the word boxes on the
image must still be right afterwards.

The same holds for any text in the Reader that is someone's or some model's reading of the
source: the transcription, a translation, a transliteration, a normalised text. Text that is not
a reading (a comparison, a run log, a table) is not editable, and the Reader says why.

Lives in: the WebKit Reader (`fichero-server/src/fichero_server/api/templates/document_view.html`, served by
`api/routes/system/views.py`), its bridge (`DocumentKGWebPaneCoordinatorMacOS.swift`,
`ReaderTextEditRunner.swift`, `ReaderTextEdit.swift`), and the engine's audited actions
(`representation.create`, `segment.split`, `segment.merge`, `reading_order.place`).

### The line editor: one editor, three homes (from the line editor's spec, #5209, #5211, #5212)

The maintainer, 2026-09-28: transcribing a manuscript means looking at one line of ink and typing what it says,
then the next line, and the next, without hunting for either. eScriptorium's transcription panel and
Transkribus's line editor are built around exactly that pairing: the picture of the line, and a field for
its text, with a key to move on. Fichero already cuts every line's picture (`GET /api/segments/{id}/picture`)
and already saves a typed line as a person's reading with a stale check and ⌘Z (`ReaderTextEditRunner`).
The line editor puts the two together.

It is ONE editor with three homes, so the three can never disagree about how a line is saved. It adds no new
way to WRITE a reading: every home below saves through the Reader's one path.

| Home | Where | Issue |
|---|---|---|
| The Segments pane's strip | a column of line pictures, each with its field under it | #5209 |
| The Preview image | a field opened over the line, on the page itself | #5211 |
| The Inspector | Edit… on the reading that counts (built, #5201) | #5201 |

It fits the ruled three-column workspace (pane linking rulings, 2026-09-19). The Preview is on one side and
the Segments strip in the middle, and the Inspector follows the focused line.

## Prior art / best practices (don't invent from scratch)

- **Descript** (the maintainer's model): the transcript is the editing surface; an edit to the
  text is an edit to the media; word timing is kept by alignment, and a corrected word keeps its
  place in the recording. The analogue here: a corrected word keeps its place on the page.
- **Transkribus and eScriptorium** edit a line's text beside or over the line image; word boxes,
  where they exist, come from the recogniser or from a proportional cut of the line. Neither
  re-measures a word when its text changes. eScriptorium stores one transcription per line per
  "transcription layer", which is this model's set of readings.
- **PAGE XML and ALTO** carry `TextLine` and `Word` with their own coordinates and text. PAGE
  allows a `custom` attribute, which `source.lineeditor.estimated-words` below already uses to mark estimated geometry.
- **Forced alignment** (aligning known text to ink or audio) is the established way to recover
  word positions from a corrected line. It needs a recognition model per script. We do not build
  one here; a proportional estimate that is always labelled as an estimate is the honest floor,
  and a later alignment pass can replace estimates with measurements.
- **`difflib.SequenceMatcher`** token alignment is already the engine's word-diff
  (`views.diff_word_tokens`) and already chosen for `source.textedit.a-word-leaves-the-line`.
  We reuse it.
- What we do differently from a word processor: nothing is overwritten. A correction is a new
  reading that outranks the one it corrects (`source.reading.corrections-are-new`, #5175).

### Conventions taken from eScriptorium and Transkribus

- **The picture sits above its text.** Both tools show the line's image directly above the field that
  holds its transcription, so the eye moves down, not across. Fichero does the same in the strip.
- **Return goes to the next line.** Both move the cursor on to the following line when you finish one, so
  a page is typed without the mouse. Fichero: Return or ↓ at a field's end moves to the next line in the
  page's reading order, and ↑ at a field's start to the previous. ⇧Return inserts nothing. A line is one
  line; splitting it is the Reader's Return in the middle of a line, `source.textedit.*`.
- **A virtual keyboard for what the keyboard lacks.** Both offer a configurable palette of special
  characters. Fichero offers one per script (below).
- **The line's own direction.** eScriptorium lays a line out in its script's direction. Fichero lays each
  field out in the line's RESOLVED direction (`source.editor.labels-in-their-direction`): right to left for
  Syriac, a column for vertical Han.

## What is built today (2026-09-30)

- **The Reader's Content view is already editable by line, on the Mac, with no mode.** A page's
  text is `contenteditable` when the page has a line map and the engine is reachable
  (`document_view.html`, `makeEditable`). Typing on a line saves one new line reading through
  `representation.create`; Return splits the line (`segment.split`); Backspace at a line's start
  joins it to the one before (`segment.merge`); moving a line is `reading_order.place`. Each is
  one audited action and one ⌘Z. A stale edit (409) keeps the person's words.
- **It is silent when it is not editable.** A page has no line map when it has no working pass,
  when a person edited its page text directly, or when the cached text is stale
  (`views.page_line_map`). Then the text does not accept typing and nothing says so.
- **Only the Content view gets a line map.** Translation, summary, conversion, a named artifact
  and the compare view are served without one (`views.py`), so none can be edited in the Reader.
- **iPhone and iPad cannot edit.** The iOS bridge handles none of the edit messages.
- **Words are untouched by an edit.** A Reader edit writes one line-level reading. Word segments
  and their readings are not changed. Once a person has a reading on a line, the page reads the
  line from that reading and skips its words (#5224, commit `61d332e63`; the matching behavior
  `source.textedit.an-edited-line-reads-from-itself` is still tagged GAP in `segment-editor.md`).
- **Retiring a word whose text left the line is ruled (2026-09-28, #5190); the engine half is built** (`models/word_spans.py`, `segment_readings.py`; pinned by `tests/unit/models/test_word_spans.py` and `tests/unit/api/test_a_word_left_out_of_its_line_is_retired.py`). The Reader's own use of it is not seen in the app.
- **The only geometry ever worked out from text is the split's cut:** one rectangle cut in two at
  `offset / length`, both halves marked `metadata.cut = "estimated"` (`segments.py`,
  `estimated_cut`). The app does not read that mark.
- **A second writer exists.** The native page pane in the PDF reading view
  (`PageContentPane+Editing.swift`) has an Edit button that saves the whole page's text straight
  to the document, outside segments, readings, audit and undo.
- **A translation is an artifact, whole-page.** `artifact.translate` translates the page text in
  one call and stores one artifact. It can be edited only in the Inspector's artifact pane
  (`artifact.update`), which overwrites it. `translation` is also a reading kind the engine
  accepts, but nothing creates one.
- **The Inspector's Text section can edit a reading** (#5201) through the Reader's own runner.

## Behaviors

Tags: [OK] built · [PARTIAL] partly built · [MISSING] not built ([GAP] is the same word, kept on the bullets that came from the line editor's spec).

### The text is editable wherever it is a reading

- `reader.edit.content-is-editable-by-line` [PARTIAL] (#5289; the rules are `source.textedit.*`,
  #5001) — in the Content view a person types on a line and the line has a new reading by them.
  Built on the Mac; the open parts are the ones `segment-editor.md` lists.
- `reader.edit.a-page-without-lines-is-editable` [MISSING] (#5289) — a page that has text and no
  line map is still editable. The edit is one page-level reading by the person that corrects the
  text shown, through `representation.create` with no segment. The page has no boxes before and
  none after.
- `reader.content.a-page-shows-its-own-reading` [OK] (#6470) — a page with no text from its lines
  but a reading stored on the page itself (no segment) shows that reading in the Content view, not
  "No transcription yet". Of the page's own readings the one as written comes first, then the
  shipped levels in order; a person's over a machine's; the newest. The page says which level it
  shows (`reading_level`), and a page shown this way has no line map, since no line carries it.
  A page with text from its lines is never replaced. Test: `fichero-server/tests/unit/api/test_routes_views.py`.
- `reader.content.a-page-reads-its-own-lines` [OK] (#6579; owner 2026-11-13) — the Content view of
  a page shows that page's text in its reading order, built from its working lines' counting
  readings: the text the segment list and the Inspector's Order tab show. A page whose stored text
  is empty while its lines have readings has its text derived from those lines when it is shown,
  and shows it with its line map. A page's crops and its regions are not its pages: a hand-drawn
  crop is never a section of the Reader, and a page's regions are its sections only when one of
  them has text of its own; otherwise the page reads as itself, never as a list of empty "Page N
  … crop — No transcription yet" sections. A request for one region still lists that region's
  cohort. Test: `fichero-server/tests/unit/api/test_reader_content_reads_the_lines.py`.
- `reader.edit.no-second-writer` [MISSING] (#5289) — the native page pane's Edit saves through
  the same runner as the Reader. Nothing writes a page's text to the document directly.
  (`source.lineeditor.one-path`, #5209, says the same of every home.)
- `reader.edit.translation-is-editable` [MISSING] (#5289) — in the Translation view a person
  edits the translation in place. The edit is a new reading of kind `translation` by the person
  that names the machine's translation as what it corrects. The machine's text is kept and can be
  shown again. The Reader shows the reading that counts.
- `reader.edit.other-readings-are-editable` [MISSING] (#5289) — the same for any view whose text
  is a reading kind of the source: transliteration, normalised text, description.
- `reader.edit.ios-and-ipad` [MISSING] (#5289) — the iPad and iPhone Readers send the same edit
  messages through the same runner. No second implementation.

### What is not editable, and saying so

- `reader.edit.not-a-reading-is-read-only` [PARTIAL] (#5289) — the compare view, a workflow run
  log, a table and the knowledge lenses are not editable in the Reader.
  Built in `fichero-server/src/fichero_server/api/routes/system/views.py` (only the Content view is given a
  line map, and `makeEditable` in `document_view.html` makes a page editable only when it has one); no test
  pins it.
- `reader.edit.read-only-says-why` [PARTIAL] (#5289) — typing into text that cannot be edited
  shows one line naming the reason: the engine is out of reach (built), this view compares
  readings, this text is a table, the page's text is being refreshed. Never a beep and never
  nothing.
- `reader.edit.a-summary-is-the-models` [PARTIAL] (#5289) — a summary or a conversion is a
  model's product about the text, not a reading of the source. Whether a person may edit one is
  open question 4; until ruled, it is read-only and says so.
  Built: a summary and a conversion are served with no line map (`views.py`), so neither takes typing; no
  test pins it. Not built: saying so.

### Words and their boxes

The line rules stand as written: `source.textedit.word-spans-in-the-line`,
`source.textedit.a-word-leaves-the-line`, `source.textedit.retiring-is-part-of-the-edit` (#5190)
and `source.lineeditor.estimated-words` (#5212). These add what each kind of word edit does to
geometry. All of it happens inside the one `representation.create` the edit already is: one
audit row, one ⌘Z, worked out by the engine.

- `reader.edit.an-unchanged-word-keeps-its-box` [PARTIAL] (#5289, #5190) — a word whose token is
  untouched by the edit keeps its segment, its measured shape and its reading, and takes its new
  span in the new line text.
  Built: a word whose tokens the edit left alone is not retired and nothing writes to its segment
  (`fichero-server/src/fichero_server/models/word_spans.py`, `words_that_leave`).
  Tests: `fichero-server/tests/unit/models/test_word_spans.py::test_a_deleted_word_leaves_and_its_neighbours_stay`,
  `fichero-server/tests/unit/api/test_a_word_left_out_of_its_line_is_retired.py::test_a_line_typed_unchanged_retires_nothing_and_a_machines_line_retires_nothing`.
  Not built: the word's new span is worked out as a token run inside `words_that_leave` and is neither
  stored nor served.
- `reader.edit.a-removed-word-keeps-its-ink` [OK] (#5289, #5190) — a word whose text is
  deleted has its reading retired. Its segment and shape stay: the ink is still on the page.
  Built: `fichero-server/src/fichero_server/models/word_spans.py`, read at read time by
  `fichero-server/src/fichero_server/api/routes/document/segment_readings.py`.
  Tests: `fichero-server/tests/unit/api/test_a_word_left_out_of_its_line_is_retired.py::test_the_word_the_edit_took_out_stops_counting_and_undo_brings_it_back`,
  `::test_the_export_writes_a_retired_word_with_its_shape_and_no_text`.
- `reader.edit.an-added-word-is-estimated` [MISSING] (#5289, #5212) — a word typed where there
  was none has no box of its own. It is shown laid along the line between its neighbours, by
  its share of the characters, dashed and labelled estimated. It is never stored as a measurement.
  Was also stated for every word without geometry by `source.lineeditor.estimated-words` below, which holds
  the layout rule, the engine's mark and the export.
- `reader.edit.a-corrected-word-keeps-its-box` [MISSING] (#5289) — a word replaced by exactly one
  word (one token for one token) keeps its segment and measured shape and gets a new word reading
  by the person that corrects the old one. **This differs from the default in
  `source.textedit.a-word-leaves-the-line`, where a changed word leaves.** Open question 1.
- `reader.edit.a-split-word-is-cut` [MISSING] (#5289) — one word typed as two becomes two word
  segments, the original shape cut at the character offset, both marked estimated, as Return
  already cuts a line.
- `reader.edit.joined-words-are-joined` [MISSING] (#5289) — two words typed as one become one word
  segment whose shape is the two shapes joined, by the same rule `segment.merge` uses for lines.
  The shape stays measured.
- `source.lineeditor.estimated-words` — **[GAP]** (#5212) a word with text but no geometry of its own is
  still shown, laid along its line's baseline. Each word gets its share of the line's length by its share
  of the line's characters, the spaces between words included.
  - It is drawn DASHED and labelled "estimated" in the Inspector and on hover. It is never drawn as
    measured.
  - Dragging it, or any reshape, gives it real geometry through `segment.update`, and it is no longer
    estimated.

  **Decided here: the ENGINE computes the estimate,** as it computes the box cut when Return splits a line
  (the precedent: the split's estimated geometry is the engine's, not the app's). So every surface and
  every export sees the same estimate.
  - The engine serves estimated words as segments marked `geometry: estimated` in their metadata. It
    never stores an estimate as a measurement.
  - PAGE XML carries the mark on the `Word` (`custom="geometry:estimated"`). ALTO and hOCR have nowhere
    to say it, and the export's loss report names each estimated word.

  The engine half goes to the bugs lane (bugs2). The app half draws what is served.
  Was also `reader.edit.an-estimate-can-be-made-real` (#5212), this file's earlier one-line statement of the
  drag; that id is removed and this bullet is the one definition.
- `reader.edit.the-image-follows` [PARTIAL] (#5289) — after an edit the Source view draws the
  line's words as they now are, without a reload of the page: measured solid, estimated dashed,
  retired hollow.
  Built: after each edit the runner re-reads the page's segments (`SegmentStore.load(documentId:force:)` in
  `fichero/fichero/Views/Reader/Knowledge/ReaderTextEditRunner.swift`), and the audit row names the words the
  edit retired (`fichero-server/tests/unit/api/test_a_word_left_out_of_its_line_is_retired.py::test_the_audit_names_the_words_the_edit_retired`).
  Not built: drawing an estimated word dashed or a retired word hollow; no view draws a word's state.
- `reader.edit.a-line-without-words-has-none-made` [PARTIAL] (#5289) — an edit to a line that has
  no word segments creates none. Word boxes are kept right; they are not invented.
  Built in `fichero/fichero/Views/Reader/Knowledge/ReaderTextEdit.swift` (a typed line only ever becomes
  `representation.create`, which makes no segment); no test pins it on a line that has no words.

### Structure, undo, other people

- `reader.edit.return-and-backspace` [PARTIAL] (#5001) — Return splits a line and Backspace joins
  two, as built (`source.textedit.return-splits-the-line`, `…backspace-joins-in-reading-order`).
  When the line has word segments the cut falls between words.
- `reader.edit.one-undo-per-edit` [OK] (#5001) — a run of typing on one line is one reading,
  one audit record and one ⌘Z; the word changes it caused come back with it.
  Built: `fichero/fichero/Views/Reader/Knowledge/ReaderTextEditRunner.swift` (one `readingEdit` is one
  `representation.create`); the retiring is read from the counting line reading, so the undo brings the words back.
  Tests: `fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift::testARunOfTypingIsOneReadingOneAuditOneUndo`,
  `fichero-server/tests/unit/api/test_a_word_left_out_of_its_line_is_retired.py::test_the_word_the_edit_took_out_stops_counting_and_undo_brings_it_back`.
- `reader.edit.someone-elses-edit` [OK] (#5001) — an edit to a line someone else has changed
  since is refused and the person keeps their words (`source.textedit.stale-keeps-your-words`).
  Built: `representation.create` answers 409 to a stale `expected_counting_id`; the Mac bridge answers the page with the
  words kept (`ReaderTextEdit.staleAnswer` in `fichero/fichero/Views/Reader/Knowledge/ReaderTextEdit.swift`).
  Tests: `fichero-server/tests/unit/api/test_stale_keeps_your_words.py`,
  `fichero-server/tests/unit/api/test_reader_stale_keeps_your_words.py::test_a_stale_line_is_held_never_re_sent`,
  `fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift::testATypedLineAgainstAReadingThatNoLongerCountsKeepsTheWordsAndNamesWhatCounts`.
- `reader.edit.typing-never-waits` [PARTIAL] (#5289) — what is typed shows at once. Saving a line
  redraws that page only, never the whole Reader, on a document of any length. A budget for the
  save is open question 6.
  Built: the typed text is the page's own text, shown as typed; a saved line is answered with `lineCommitted`
  and `refreshPage` in `fichero-server/src/fichero_server/api/templates/document_view.html` patches that one page
  (`fichero-server/tests/unit/api/test_reader_runs_and_empty_lines.py::test_words_being_typed_survive_the_page_being_re_read`).
  Not built: the 300 ms budget of open question 6 is neither measured nor pinned; no test under
  `fichero-server/tests/perf/` saves a line on a long document.

### The line editor: a field per line, in three homes (#5209, #5211, #5212)

Moved here from the line editor's spec on 2026-11-30, ids kept. Agent parity is not a second bullet here:
everything the line editor does is an existing audited action (`representation.create`, `segment.update`), so
a script or an agent can do it too; the behaviour is `source.editor.agent-parity` in
[`segment-editor.md`](segment-editor.md), which applies unchanged.

- `source.lineeditor.one-path` — **[PARTIAL]** (#5209) every home saves a line the way the Reader does.
  - The message is `ReaderTextEdit.Message.edited`, `basedOn` the reading shown, run through
    `ReaderTextEditRunner`.
  - One field's run of typing is one `representation.create`, a person's correction of the reading shown.
  - It is refused when another reading counts now: stale, nothing written, and Keep Mine / Take Theirs /
    Compare offered as in the Reader.
  - ⌘Z undoes it.

  No home has a writer of its own. The Inspector's Edit… already does this (#5201, `InspectorReadingEdit`).
  Built: the Inspector's Edit…, the Reader's Lines row and the Preview's double-click popover all save through
  `InspectorReadingEdit.save` and `ReaderTextEditRunner`
  (`fichero/fichero/Views/Inspector/Source/InspectorReadingEditor.swift`, `fichero/fichero/Models/ReaderLines.swift`).
  Tests: `fichero/Tests/Unit/general/Views/InspectorEditReadingTests.swift::theReadersMessage`,
  `fichero/Tests/Unit/general/Views/Reader/ReaderLinesTests.swift::anEditSavesThroughTheInspectorsSaveAsAPersonsReading`.
  Not built: the strip home; and two writers of their own remain: Correct This Line
  (`fichero/fichero/Views/Segments/CorrectThisLine.swift`, `POST /api/segments/{id}/correct`, no ⌘Z step) and the
  native page pane's Edit (`reader.edit.no-second-writer`).
- `source.lineeditor.strip` — **[GAP]** (#5209) the Segments pane's strip lens becomes the line editor.
  - Each line shows its picture, cut by the engine as the strip already shows it, with an editable field
    directly under it holding the line's counting reading.
  - The field is laid out in the line's resolved direction and set in the line's font
    (`source.fonts.per-script`).
  - A line with no reading shows an empty field, and typing in it is Type a Reading
    (`deleting-words-keeps-ink`).
  - The strip scrolls to keep the focused line in view, and the focused line is the window's selection,
    so the Preview highlights its box and the Inspector follows (`source.textedit.one-selection`).

  Not built: the Segments pane's strip (`fichero/fichero/Views/Segments/SegmentsPictureGrid.swift`) shows
  pictures and no field. The same row (a line's picture above its editable reading, in its direction and font,
  following the selection) is built in the Reader's Lines lens and is defined there: see
  `reader.lines.image-above-text`, `reader.lines.edit-saves-a-persons-reading` and `reader.lines.follow-direction`
  in [`../ui/reader-view.md`](../ui/reader-view.md).
- `source.lineeditor.moves-by-line` — **[PARTIAL]** (#5209) Return or ↓ at a field's end commits the run and
  moves to the next line of the page's reading order, and ↑ at a field's start moves to the previous one.
  - The order is the named order shown, else as written.
  - At the page's last line, Return moves to the next page's first line when the Preview pages there
    (‹ ›).
  - Tab is left to the system (focus).

  Built in `fichero/fichero/Views/Reader/Page/Lines/ReaderLinesView.swift` (Return in a line's field saves the
  run, `onSubmit`); no test pins it. Not built: moving to the next or the previous line's field, the named order,
  the next page.
- `source.lineeditor.special-characters` — **[GAP]** (#5209) a palette of the characters the script uses
  that a keyboard lacks:
  - MUFI's medieval Latin for Latin pages;
  - the vowel points and diacritics for Syriac and Hebrew;
  - a project's own set, which a project can add to.

  It is opened from the field, and a click inserts at the caret. It shows the recently used characters
  first, and it is drawn in the bundled fonts (`source.fonts.bundled`), so a MUFI character is a glyph,
  not a box. The macOS Character Viewer stays available.
- `source.lineeditor.on-the-image` — **[PARTIAL]** (#5211) double-clicking a line on the Preview image, or
  Return on the selected line, opens a field OVER the line on the page.
  - The field is placed along the line's baseline, in its direction and its font.
  - It saves through the one path (`one-path`). Escape cancels it; Return commits and moves to the next
    line (`moves-by-line`).
  - A vertical line's field is a column over the column.
  - Reading mode never opens it. It belongs to Edit Segments, or to a Transcribe preset that turns it on.

  Built: a double-click on a line's box opens a popover holding the line's picture and its editable reading,
  saved through the one path; that popover is defined as `preview.segment.double-click-popover` in
  [`../ui/preview-surface.md`](../ui/preview-surface.md) and is not defined again here.
  Tests: `fichero/Tests/Unit/general/Views/Reader/ReaderLinesTests.swift::aDoubleClickedBoxOpensTheLinesModesRowForItsSegment`.
  Not built: a field over the line along its baseline, Return on the selected line, Escape, Return moving on, the
  column field. The double-click's newer rule is `source.editor.right-click-selects-first-double-click-edits`
  (#6413) in [`segment-editor-crud.md`](segment-editor-crud.md).

### Comparing readers: the diff lens (#5900)

- `reader.compare.diff-lens` [MISSING] (#5900; the Reader half of `source.compare.*` in `segment-editor.md`, built after the
  engine answer `source.compare.readers-answer` and the Segments pane's Compare mode) the Reader has a **diff lens**: the
  lens menu's "Compare Passes" shows the page's passes (and runs) as readings of the same text: the person ticks two or
  more, the first ticked is the baseline, and each other pass is shown as a word-level diff against it (insertions and
  deletions marked in the annotation palette, never a new colour set). It is the existing "Where the Readers Disagree" lens
  (`source.disagree.lens`) given a chosen baseline instead of the medoid, and it reads the same engine answer
  (`GET /api/documents/{page_id}/compare-readers`), so the Reader and the Segments pane can never disagree about which
  words differ. Clicking a differing word lists its variants (`source.disagree.popover`) and offers the pick of that line from
  the reader that said it (`source.compare.pick`: `reading.choose`, the same audit and undo, a person only); the lens makes no
  edit of its own and a pass is never edited in it (`reader.edit.not-a-reading-is-read-only`). The lens is per pane (two
  Reader panes may hold different baselines: the pane-slot state remembers it) and is a lens, not a pane or window kind. With
  fewer than two passes it says so in one line. *Tests:* the baseline choice, the diff marks and the pick call in test, when built: `CompareLensTests`; the
  engine's answer is test, when built: `test_compare_readers_5900`.

## Build order

### Stage 1 — One writer, and saying why

#### Step 1.1 — Every home saves a line through the Reader's runner; no writer of its own is left (#5289)
- Behaviours: `reader.edit.no-second-writer`, `source.lineeditor.one-path`
- Tests: fichero/Tests/Unit/general/Views/InspectorEditReadingTests.swift (extended), fichero/Tests/Unit/general/Views/Reader/CorrectThisLineTests.swift (extended)
- Size: M

#### Step 1.2 — Text that is not a reading takes no typing and one line says why (#5289)
- Behaviours: `reader.edit.not-a-reading-is-read-only`, `reader.edit.read-only-says-why`, `reader.edit.a-summary-is-the-models`
- Tests: fichero-server/tests/unit/api/test_reader_line_map.py (extended), fichero-server/tests/unit/api/test_reader_out_of_reach_is_read_only.py (extended)
- Size: S

#### Step 1.3 — Typing on a line of the Content view, with Return's cut between words (#5001)
- Behaviours: `reader.edit.content-is-editable-by-line`, `reader.edit.return-and-backspace`
- Tests: fichero-server/tests/unit/api/test_return_splits_the_line.py (extended), fichero-server/tests/unit/api/test_reader_typing.py (extended), fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift (extended)
- Size: M

### Stage 2 — Words keep the right boxes (engine)

#### Step 2.1 — An unchanged word keeps its box and takes its span, a corrected word keeps its box, a line without words gains none (#5289)
- Behaviours: `reader.edit.an-unchanged-word-keeps-its-box`, `reader.edit.a-corrected-word-keeps-its-box`, `reader.edit.a-line-without-words-has-none-made`
- Tests: the word-box test to write in fichero-server/tests/unit/api/ (the file the Test matrix names), fichero-server/tests/unit/models/test_word_spans.py (extended)
- Size: M

#### Step 2.2 — One word typed as two is cut; two typed as one are joined (#5289)
- Behaviours: `reader.edit.a-split-word-is-cut`, `reader.edit.joined-words-are-joined`
- Tests: the word-box test to write in fichero-server/tests/unit/api/ (the file the Test matrix names)
- Depends on: 2.1
- Size: M

#### Step 2.3 — A word without geometry is served as an estimate, marked, exported with the mark, and a drag makes it measured (#5212)
- Behaviours: `source.lineeditor.estimated-words`, `reader.edit.an-added-word-is-estimated`
- Tests: the word-box test to write in fichero-server/tests/unit/api/ (the file the Test matrix names), fichero-server/tests/unit/api/test_a_word_left_out_of_its_line_is_retired.py (extended, the export), fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift (extended, the drawing and the drag)
- Depends on: 2.1
- Size: M

### Stage 3 — The image and the save

#### Step 3.1 — After an edit the Source view draws measured, estimated and retired words without a reload (#5289)
- Behaviours: `reader.edit.the-image-follows`
- Tests: fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift (extended)
- Depends on: 2.2, 2.3
- Size: M

#### Step 3.2 — A saved line redraws one page within the budget on a long document (#5289)
- Behaviours: `reader.edit.typing-never-waits`
- Tests: fichero-server/tests/unit/api/test_reader_runs_and_empty_lines.py (extended), a load test to write in fichero-server/tests/perf/
- Depends on: 2.1
- Size: S

### Stage 4 — Every reading is editable

#### Step 4.1 — A page with text and no line map takes a page-level reading (#5289)
- Behaviours: `reader.edit.a-page-without-lines-is-editable`
- Tests: the any-reading test to write in fichero-server/tests/unit/api/ (the file the Test matrix names), fichero-server/tests/unit/api/test_routes_views.py (extended)
- Depends on: 1.2
- Size: M

#### Step 4.2 — A translation, and any other reading kind, is edited in place as a new reading (#5289)
- Behaviours: `reader.edit.translation-is-editable`, `reader.edit.other-readings-are-editable`
- Tests: the any-reading test to write in fichero-server/tests/unit/api/ (the file the Test matrix names), fichero-server/tests/unit/api/test_routes_views.py (extended)
- Depends on: 4.1
- Size: M

#### Step 4.3 — The iPad and iPhone Readers send the same edit messages through the same runner (#5289)
- Behaviours: `reader.edit.ios-and-ipad`
- Tests: fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift (extended, through the iOS coordinator)
- Depends on: 1.1
- Size: M

### Stage 5 — The line editor's homes

#### Step 5.1 — The Segments strip has a field under each line's picture, and Return and the arrows move line by line (#5209)
- Behaviours: `source.lineeditor.strip`, `source.lineeditor.moves-by-line`
- Tests: fichero/Tests/Unit/general/Models/SegmentsPaneTests.swift (extended), fichero/Tests/Unit/general/Views/Reader/ReaderLinesTests.swift (extended)
- Depends on: 1.1
- Size: M

#### Step 5.2 — A field opens over the line on the Preview image (#5211)
- Behaviours: `source.lineeditor.on-the-image`
- Tests: fichero/Tests/Unit/general/Views/Reader/ReaderLinesTests.swift (extended)
- Depends on: 5.1
- Size: M

#### Step 5.3 — A palette inserts the characters the keyboard lacks (#5209)
- Behaviours: `source.lineeditor.special-characters`
- Tests: fichero/Tests/Unit/general/Views/InspectorEditReadingTests.swift (extended; the palette's own test to write beside it)
- Depends on: 5.1
- Size: M

### Stage 6 — Comparing readers

#### Step 6.1 — The Reader's diff lens shows the ticked passes against a chosen baseline (#5900)
- Behaviours: `reader.compare.diff-lens`
- Tests: fichero-server/tests/unit/api/test_compare_readers_5900.py, fichero/Tests/Unit/general/Models/CompareViewTests.swift (extended)
- Size: M

## Where the code and the specs disagree

1. `source.textedit.an-edited-line-reads-from-itself` is tagged GAP (#5190) and is built and
   tested under #5224 (`61d332e63`). It should be retagged by whoever owns `segment-editor.md`.
2. `source.textedit.no-second-path` and `source.lineeditor.one-path` say no home has a writer of
   its own. The native page pane has one.
3. The source model calls a translation a reading. The engine stores it as an artifact and
   nothing creates a translation reading.
4. `source.lineeditor.estimated-words` has the engine mark estimated words `geometry: estimated`. The one estimate
   the engine makes today is marked `cut: estimated`, and the app reads neither.
5. `ReaderLens.swift` says translation "does not exist" as a lens; it exists as a choice in the
   Page tab's representation menu.

## Test matrix

Tests follow the rulings. This is what would pin the design.

| Leg | This surface? | Pins | File |
|-----|---------------|------|------|
| Backend (pytest) | y | each word-edit kind (unchanged, removed, added, corrected, split, joined) gives the stated segments, shapes, marks and readings, from one action and undone by one undo | `fichero-server/tests/unit/api/test_reader_edit_keeps_word_boxes.py` |
| Backend (pytest) | y | a page with no line map takes a page-level reading; a translation edit is a `translation` reading that corrects the machine's and the view serves it | `fichero-server/tests/unit/api/test_reader_edits_any_reading.py` |
| Backend (pytest) | y | real files: a PAGE XML page with words, edited, exports words with the right marks | the formats harness |
| Pure rule (Swift) | y | the read-only reasons; which views are editable | `fichero/Tests/Unit/general/Views/Reader/…` |
| Availability (Swift) | y | the iOS bridge routes every edit message; the native page pane has no writer of its own | same, through the real coordinator |
| MCP | y | an agent's edit goes through the same actions (`source.editor.agent-parity` in `segment-editor.md`) | `fichero-mcp/tests/test_mcp_generated.py` |
| CLI | n | | |
| Click-around (XCUITest, Mac) | y | type a word, see the box; ⌘Z, see it back | `fichero/Tests/UI/…` |
| iPhone (iOS) | y | the edit path on iPhone | `fichero-ui-ios` plan |
| iPad | y | the edit path on iPad | `fichero-ui-ipad` plan |
| Load (#4634) | y | one line saved on a long document redraws one page, within the budget | `fichero-server/tests/perf/…` |

## Documentation matrix

| Audience | Doc leg | This feature? | Lives in |
|----------|---------|---------------|----------|
| User | user manual + screenshot | y | the maintainer's manual: editing in the Reader |
| Contributor | developer docs | y | this spec; `segment-editor.md` |
| AI / agent | MCP tool description | y | the descriptions of `representation.create`, `segment.split`, `segment.merge` |
| Scripter | CLI `--help` | n | |
| Reference | capability/endpoint reference | y | generated |

## Preview harness

`ReaderEditWordBoxesPreview`: one line drawn over a sample image with its words in each state
(measured, estimated, retired), before and after each of the six word edits, from fixture data.
It is the picture the manual uses.

## Accessibility identifiers

- `reader.page.<id>.text` — a page's editable text
- `reader.readOnlyReason` — the line that says why text cannot be edited
- `source.word.<id>` — a word on the image, with its state (measured, estimated, retired) in its
  accessibility value

## UX completeness

| Control (a11y id) | Label | Tooltip/help text | Localized key | Verified by |
|---|---|---|---|---|
| `reader.readOnlyReason` | the reason itself | none | [MISSING] | [MISSING] |
| `source.word.<id>` | the word's text | Estimated position / Retired, when so | [MISSING] | [MISSING] |

## Out of scope

From the line editor's spec:

- A second writer for any home. The Reader's runner is the only path.
- Recognising the line as you type (suggestions from a model). That is a later layer, #2056.
- Keyboard layouts. The OS switches those; the palette only inserts characters.
- Word boxes and cut marks on the page. The word layer and its link to the field's selection are
  `../ui/segment-editor.md` (`segment-editor.word-view`).

## Open questions for the creative director

1. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation, which is what #5289 asks: a one-for-one replacement keeps the segment and its measured shape. **A corrected word: keep its box, or retire it?** The written default (2026-09-28) retires a
   word whose text changed at all. #5289 asks that correcting a word updates that word and keeps
   the box right. Recommended: a one-for-one replacement keeps the segment and its measured shape
   and gives the word a corrected reading; anything else (split, join, move, delete) follows the
   rules above.
2. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: the written default is kept. **A moved word.** The written default treats a word moved within its line as removed and
   added: the old box is retired and the new place is an estimate. Recommended: keep that.
3. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: a new reading that corrects the machine's. **A translation edit: a new reading, or overwrite the artifact?** Recommended: a new reading
   that corrects the machine's, so the machine's text and its provenance are kept. That means the
   Translation view reads readings as well as artifacts.
4. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: not in this spec. **Summaries and conversions.** A person's edit of a model's summary is a new text by the
   person. Should the Reader allow it, as a person's version beside the model's? Recommended: not
   in this spec.
5. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: a later spec. **Translation line by line.** A translation is one text for the page. Aligning it to lines, so
   a click in the translation shows the line on the image, is a larger piece of work
   (`representation.pair` exists for pairs). Recommended: a later spec.
6. **Answered** (design lead 2026-10-04, applying the spec's lean): Typing never waits, and a line saves and redraws within 300 ms on a 60-line page, measured before it is pinned. **The save budget.** Recommended: the typed text never waits, and a line's save returns and
   redraws its page within 300 ms on a page of 60 lines with word boxes. To be measured before
   it is pinned.
7. **Ruled** (manager 2026-11-30; the owner may change it): confirmed by the strict-project rule the question cites: the person's reading counts over the model's lines. **A page that gains lines later.** A page edited as one page-level reading and then segmented
   by a model: does the person's reading still count over the model's lines? By the strict-project
   rule it does. Confirm.
8. **iPhone.** Editing on a phone by line is possible; is it wanted, or is the phone read-only by
   design?
9. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: no lock. **Always editable, and accidents.** With no mode, a stray key edits a line. Recommended: no
   lock; ⌘Z, the kept earlier reading and the audit trail are the protection.

## History

- 2026-11-30: the line editor's spec (its own file in this directory until then; DRAFT, #5209, #5211, #5212) was
  folded into this file and deleted. Its six behaviours kept their ids (`source.lineeditor.one-path`, `strip`, `moves-by-line`,
  `special-characters`, `on-the-image`, `estimated-words`); its seventh, `source.lineeditor.agent-parity`, became
  a pointer to `source.editor.agent-parity` in `segment-editor.md`; `reader.edit.an-estimate-can-be-made-real`
  was removed in favour of `source.lineeditor.estimated-words`. Its intent, its conventions and its out-of-scope
  list are in the sections above.
