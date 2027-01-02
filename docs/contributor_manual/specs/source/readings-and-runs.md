# Source Model — Runs, readings and their names: one model in every view — Design Spec (#9543)

> **A slice, not the owner.** The source model has one owner spec, `source/source-model.md`; this file is its slice on
> what a run makes, how each thing a run made is named, which reading is the working one and why, and how two readings
> are compared. Its plan steps are Stage 15 of `source-model.md`.

> Milestone: source-model
> Manual: TBD — a "The readings of a page" section: what a run is, how to tell a page's readings apart (recipe and
> step, who or what made it, when), which one is the working reading and why, how to make another one the working
> reading, how to compare two, where imported files appear, and how to tell and hide the folders and documents an
> agent made for its own work.
> **Status: DRAFT — awaiting approval before tests/code.** Written 2027-01-01 from the code on `integration` and the
> owner's report of that day (#9543). Tags: **[OK]** built and tested · **[PARTIAL]** part built or not wired ·
> **[GAP]** not built · **[BROKEN]** built and failing. Every line that is not [OK] cites an issue.

## Intent (the design)

A person looking at a page should be able to answer five questions in any view, with the same words in each: what
does this page have, what made each thing, which is newest, which is the one the page is using, and how do two of them
differ. Today the answer depends on the view, because a page's results are held in four stores and named by twelve
separate pieces of code (the table under "What exists today").

The model a person sees has four words.

- **Run.** One act that makes things on pages: a recipe step run, a file import, a person's editing of a page, an
  agent's batch. A run has what it was (recipe > step, or Imported file, or By hand), who or what did it (a model
  through a provider, a person, a named agent, or what a file says made it), when it started, and a name of its own that
  a person can change. Importing a file with many lines is one run.
- **Reading.** A page's text as one run read it, with the lines it sits on: in the engine a pass (`SegmentPass`, its
  segments and their line readings) together with the result it was made from (an `Artifact`, when there is one). A
  result that is text for the whole page and is not yet on lines is still a reading; it says it is not on the image.
- **Layout and order.** A reading's layout is its regions and lines. A reading order is an order over one reading's
  lines. Both are named with the reading they belong to.
- **Working reading.** The one reading the page's text, search and edits come from. Either a person (or an agent, named
  as such) chose it, or the project's rule picked it; the view says which, and shows how the other readings rank.

What a run keeps of what it sent and what came back (the image hashes, the guide and its version, the prompt, the
model, the settings, the raw answer, the reasoning where it is returned, and later the person's corrections and the
checked reading) is owned by `reading/reading-guides.md` (`guides.capture.run-keeps-the-full-record`, #9595), as is the
guide a reading names and the trust shown for it (`guides.record.reading-stores-its-guide`,
`guides.trust.how-made-recorded-and-shown`). A review made of several checks is one run and one item in a page's list,
with its findings under it (`guides.review.one-review-with-findings`, #9594). This file cites those lines and does not
restate them.

An agent's run may also make folders and documents for its own work: copies to read on, scratch folders. Those are
marked as the agent's, kept apart from the person's, and say where their work went (section H).

Everything a run made is listed under its run, and named by one rule built in the engine. The app, the command line
and the MCP render that name; none assembles its own. The Reader's **Showing** submenu (results grouped by step, with
model and time) is the form the owner approved, and the rule below is that form made general.

The code this spec rules on: the engine's `fichero-server/src/fichero_server/models/segments.py` (`SegmentPass`,
`SegmentPassChoice`), `fichero-server/src/fichero_server/models/readings.py` (`ContentRepresentation`, `ReadingChoice`,
`rank_passes`), `fichero-server/src/fichero_server/models/reading_orders.py`,
`fichero-server/src/fichero_server/api/routes/document/compare_readings.py` and
`fichero-server/src/fichero_server/api/routes/document/format_import.py`; in the app
`fichero/fichero/Models/Segments/PassChoice.swift`, `fichero/fichero/Models/ReadingOrderChoice+Passes.swift`,
`fichero/fichero/Models/InspectorMaking.swift`, `fichero/fichero/Views/Reader/Page/Lenses/ReaderArtifactMenu.swift`,
`fichero/fichero/Views/Inspector/Artifacts/ArtifactListView.swift` and
`fichero/fichero/Views/Segments/SegmentsOtherReadingsMenu.swift`.

## What exists today (read from the code, 2027-01-01)

**The stores.** A page's results live in four places, joined only by ids:

| Store | Holds | Names its maker by |
|---|---|---|
| `artifacts` | a step's whole-page result (transcription, translation, regions, entities) | `run_id`, `workflow_id`, `step_name` (a node id), `provider`, `model` |
| `segment_passes` | one pass: a set of regions, lines and words | `name` (a run's or tool's name), `provenance_kind`, `actor`, `provider`, `model`, `run_id`, `source_artifact_id`, `import_file` |
| `contentrepresentations` | one reading of one segment (or of the page, with no segment) | `provenance_kind`, `created_by`, `producer_run_id`, `producer_tool`, `producer_model`, `derived_from_artifact_id` |
| `readingorders` | one order over one pass | `name`, `kind`, `provenance_kind`, `created_by`, `pass_id` |

A workflow run is a row (`Run`: a workflow and its documents) with no name of its own. An import, a person's edits and
an agent's writes have no run row. The working pass is not stored: `rank_passes` works it out from
`segmentpasschoices` (a person's choice) and the project's rule, and every route asks that one function. A line's
counting reading is worked out the same way from `readingchoices` (`resolve_counting`). So there is one ranking in the
engine; the divergence is in the names and the lists.

**The names.** Each row below is a separate piece of code building a name or a list for the same things:

| View | Code | What it says |
|---|---|---|
| Reader and Source head, Pass menu | `PassChoice.items` over `ReadingOrderChoice.passLabel` | "from FILE, date at time · default": the file, else the model id, else the provider, else the pass's name; sorted by rank |
| Reader, View As > Showing | `ReaderArtifactMenu.groups` over `WorkflowBarPolicy.artifactChoiceLabel` | grouped by run, headed by the step's name and time; "Type — model, time"; artifacts only, newest run first |
| Inspector, History (Making) | `InspectorMaking.entries` | "Imported from FILE" or the pass's raw name; counts; no maker, no date; imports first, then by name |
| Inspector, a line's Readings | `InspectorTextSection.detail` | the model, else the stored kind capitalised; a relative time; the basis in words |
| A line's shown-reading label | `ShownReadingLabel` | model or author, and the level |
| A line's versions | `ReaderLineVersions.caption` | kind, model or author, a relative time |
| Inspector, Artifacts | `ArtifactListView`, `ArtifactKindGroup`, `Artifact` provenance display | grouped by kind; "This document · step · provider · model", cut in the middle; a relative time; passes made by an import are not listed |
| Segments, Other Readings | the engine's `compare_readings.py` (`_model_label`, ", run N") | a model's name and a run counted per reading row |
| Orders picker | `ReadingOrderChoice.title` and `.sections` | "Order: As in the File" or "Layout Order", then the pass label with the day only |
| Reader lens label | `ReadingPaneView+ArtifactLens` | type, model, a relative date |
| Page's run history | `DocumentInspectorInfoTab+Workflow` | a relative date |
| Scope menu | `WorkflowBarPolicy.artifactLabels` | the Showing form, with six characters of an id when two rows are equal |

Where they diverge: the maker (file, model id, provider slug, stored kind, tool id or step name, depending on the
view); the date (none, day only, day and time, or relative); the order (rank, newest first, imports first, or first
met); the working mark ("default", "promoted", "Working · by the project's rule", a checkmark, or nothing); and what is
listed at all (the Pass menu lists passes, the Showing submenu and the Artifacts tab list artifacts, so an imported
reading is in one and not the other, and a recipe's reading is in both under two names).

**Words or lines.** A reading is tied to a segment, and a segment is a region, a line or a word
(`ContentRepresentation.segment_id`); a reading of the whole page has no segment. In practice the text is read and
stored per line. A word has a reading of its own only when the line has been cut into word boxes: each word then gets
its stretch of the line's reading, linked to it (`word_readings.py`, `derived_from_representation_id`), placed by the
reader's character positions or, without them, only where the number of words and of boxes agree. An imported file's
words are kept when the file has them. Comparison is by line, and only among readings that sit on the working pass's
own lines (`page_compare`); two readings on different passes have different line segments and can only be scored as
whole texts (`POST /documents/{id}/readings/compare`). Differences inside a line are found by comparing the two texts,
not from word records.

## Prior art / best practices (don't invent from scratch)

- **W3C PROV** (entity, activity, agent): a run is an activity, what it made are entities, the maker is an agent. We
  adopt the three-part shape and the rule that every entity names the one activity that generated it. We do not store
  PROV documents; the existing columns carry it.
- **PAGE XML and ALTO** record how a page was made in `Metadata` (`Creator`, `MetadataItem` processing steps) and
  `processingSoftware`; the importer already reads these as the file's maker. We keep that as the maker of an import.
- **eScriptorium and Transkribus** list a page's transcriptions as named layers or versions with the tool, the user
  and a timestamp, one of them current; Transkribus compares two versions line by line with the differing words
  marked. We adopt the named list with one current item and the two-version line comparison.
- **TEI critical apparatus** (`<app>`, `<rdg wit>`): variant readings of one locus, each naming its witness. A
  reading names its run as a `rdg` names its witness; agreement and difference are per locus (our line).
- **Experiment trackers** (MLflow, Weights and Biases): a run has a generated name a person can change, a start time
  shown in full, and its outputs listed under it. We adopt the run's own editable name and outputs under the run.
- **Collation tools** (CollateX, and `difflib`-style alignment) align two witnesses before comparing them. We reuse the
  engine's existing character-error-rate alignment (`transcription_accuracy.character_error_rate`) and the existing
  segment match (`segments.propose_match`) to pair lines, and add no second alignment.
- **Apple Human Interface Guidelines** on dates: show a full date where a person compares or records times. We show
  the date and time made; relative times are not used in these views.

What we do differently: the name is built in the engine from the run, so three clients cannot drift; and the project's
ranking rule is shown beside each reading, which the transcription tools above do not do.

## Behaviours

### A. A run makes everything

- `runs.model.a-run-makes-everything` — **[PARTIAL]** (#9552) every pass, artifact, line reading and reading order names
  the one run that made it, and no such row is without one: a recipe step's run, an import's, a person's editing of a
  page (one run per person, page and day) and an agent's batch each have a run record. Today only a workflow run is a
  row, and imports, hand edits and agent writes name none. Acceptance: after a two-step recipe run, an import and a
  hand edit on one page, every pass, artifact, reading and order of the page resolves to one of three runs.
- `runs.model.run-has-a-name` — **[GAP]** (#9552) a run has a name of its own. Its default is "recipe > step" for a
  recipe step, the file's name for an import, and the person's or agent's name for hand or agent work. A person
  changes it with one audited action, undone with one undo; the new name shows wherever the run is named. Acceptance:
  renaming a run changes its title in the pass read, the artifact read and the page's run tree, and undo restores it.
- `runs.model.import-is-one-run` — **[BROKEN]** (#9548) importing a file is one run however many lines it holds: the
  pass and every reading the import writes carry the same run id, minted by the import when the caller gives none.
  Today the readings carry no run, and the compare answers count each reading row as a run, so an import of 35 lines
  lists 35 readers. The same rule holds for every action that writes many readings at once. Readings stored by earlier
  imports take their pass's run on open. Acceptance: a 35-line import gives one reader in the compare answers, and a
  library with old import readings gives one reader after it is opened.
- `runs.model.maker-is-never-assumed` — **[GAP]** (#9539, #9482) the maker of a run is the model, the named agent, the
  person or the file that did the work, with its kind (first reader, second reader, expert read, review, correction,
  import, demo); work an agent did is never recorded as the library owner's. Acceptance: the same change made from the
  app, the command line and the MCP gives three runs whose makers differ.
- `runs.model.page-tree-answer` — **[GAP]** (#9552) one engine read, for a page or a document, returns its runs newest
  first; under each run its steps in recipe order; under each step the passes, artifacts and orders it made, each with
  its name (`runs.name.one-rule`), whether it is the working reading, and its rank. Every list in B to F is drawn from
  this read or from the same names on the segment and artifact reads. Acceptance: the read is one request for a page
  with 20 runs, inside its time budget, and the command line and MCP return the same tree.

### B. One name, built once

- `runs.name.one-rule` — **[GAP]** (#9550) a thing a run made has one name, in two forms, and no view uses another.
  The **run heading** is "RECIPE > STEP — DATE, TIME" ("Imported file > FORMAT — DATE, TIME" for an import, "By hand >
  PERSON — DATE" for a person's work), followed by the run's own name when a person has changed it. The **item name**
  is "WHAT — MAKER, DATE, TIME": what it is (Transcription, Regions, Translation, Order: NAME, and so on), then the
  maker's display name (the model's short name, the person's or agent's name, or the file's name), then when it was
  made. Where there is no room for a heading (a menu's own label, a column head, a caption) the **short name** is "STEP
  · MAKER · DATE, TIME". The raw model id, the provider and any free label (#9539) are secondary text: a tooltip or a
  second line, never the name. Acceptance: for one reading, the heading, item name and short name are each equal in
  every view of D and in the command line's and MCP's output.
- `runs.name.engine-gives-the-parts` — **[GAP]** (#9550) the pass read and the artifact read each return one typed
  field holding the parts of the name (the run's id and own name, the recipe's and step's display names, what the item
  is, the maker's display name and kind, the time made, an ordinal) and a plain-text title built from them, from one
  engine function. Acceptance: a recipe-step pass, an imported pass, a hand-made pass and an agent-made pass each
  return the field, declared in the schema with no free dictionary.
- `runs.name.readings-and-orders-carry-it` — **[GAP]** (#9551) a line's reading, a reading order and a compare reader
  return the same typed field from the same function: a reading names the run that read it, an order names its own
  maker and time and the reading it orders, and a compare reader is named as its run. Acceptance: one run's title is
  equal when read through the segments, readings, orders and compare-readers routes.
- `runs.name.same-names-told-apart` — **[GAP]** (#9550) two items on one page whose names would be equal (two imports
  of files with one name in the same minute, two cached re-runs) are told apart by an ordinal in time order ("(2)",
  "(3)") after the maker, never by part of an id. Acceptance: two imports of one file name give two different titles,
  and the ordinal of each stays the same after a third import.
- `runs.name.no-raw-ids` — **[BROKEN]** (#9546) no view shows a stored kind, a tool id, a provider slug path or an
  internal pass name as a name. Today a line's Readings row says "External_Import", Other Readings says "file-import",
  History shows a pass's raw name ("regions") and the Pass menu shows a full provider and model path. Acceptance: for a
  page with an import, two model readings and a person's reading, no row of any view in D contains one of those
  strings. Built: (#9543, part) a line's Readings row and a line's versions name a reading with no model or author by
  its maker's kind in words (`RunNameMaker.words` in `fichero/fichero-core/Sources/FicheroCore/Segments/RunNameMaker.swift`),
  never the stored kind. Not built: Other Readings, History and the Pass menu. Tests:
  `fichero/fichero-core/Tests/FicheroCoreTests/RunNameMakerTests.swift`, `fichero/Tests/Unit/general/Models/RunNameDateViewsTests.swift`.
- `runs.name.dates-are-absolute` — **[OK]** (#9545) every view that lists a reading, pass, artifact, order or run
  shows the date and time it was made, through one formatter: day, month and time, and the year when it is not the
  current year. A relative time ("2 hours ago") is not used in these views. Today the Artifacts tab, a line's Readings
  row, a line's versions and the page's run history use relative times. Acceptance: a date from today, from earlier
  this year and from last year each format as specified, and each view's row builder returns that text. Was: the "Today" sentence above is the state before this was built.
  Built: (#9543) `RunNameDate.text` in `fichero/fichero-core/Sources/FicheroCore/Segments/RunNameDate.swift` is the one formatter (one cached
  `DateFormatter` per template); the Artifacts list and panel (`Artifact.createdText`), a line's Readings row, a line's versions, the
  run history and the scope menu's `provenanceTime` call it. Not changed: the document's Modified row and Kept Exports, which are not
  lists of readings. Tests: `fichero/fichero-core/Tests/FicheroCoreTests/RunNameDateTests.swift`, `fichero/Tests/Unit/general/Models/RunNameDateViewsTests.swift`.
- `runs.name.one-renderer-in-the-app` — **[GAP]** (#9546) the app has one pure builder for these names, and the app's
  eleven places in "What exists today" call it; the first build reads the fields the app already holds, and it reads the
  engine's typed field once `runs.name.engine-gives-the-parts` lands. Acceptance: every view's row model returns the
  same name for the same reading, from one function.
- `runs.name.cli-and-mcp-say-the-same` — **[GAP]** (#9550) the command line and the MCP print the engine's title for a
  pass, artifact, reading and order, and accept a run's name or id where they take a reading. Acceptance: a contract
  test reads one page through the API, the command line and the MCP and the titles are equal.

### C. The working reading and the ranking

- `runs.working.named-and-why` — **[PARTIAL]** (#9534) the page view, the Reader's head and the Inspector name the working
  reading by its name and say why it is the one: "Working · chosen by PERSON, DATE" or "Working · by rule: REASON".
  Acceptance: a page with a chosen reading, and one with none chosen, each show the name and the reason.
  **Built** (part 1, engine): `GET /api/documents/{doc_id}/working-reading` (`api/routes/document/working_reading.py`)
  returns the working reading's pass id, name, maker (person, model and provider), date, basis, and the reason in
  words, with who chose it and when for a chosen one. **Not built:** the page view, Reader head and Inspector wording
  (part 4). Test: `fichero-server/tests/unit/api/test_working_reading_named_and_why.py` (chosen, fallback).
- `runs.working.rank-and-reason-for-each` — **[GAP]** (#9555) every reading in the read carries its rank and the
  reason for its place, from a closed list: chosen; a person's work; marked ground truth; the file's own text; measured
  better on this project; newest machine reading; not ranked. The lists show the rank as a number and the reason in
  words beside each reading. Today only the working pass has a basis. Acceptance: a page with a chosen pass, a
  person's pass, an imported pass and two machine passes returns a rank and a reason for each of the five.
- `runs.working.who-chose` — **[GAP]** (#9555, #9542) a chosen working reading says who chose it and when, and a choice
  made by an agent is recorded and shown as the agent's; a person's later choice is never outranked by it.
  Acceptance: the chooser's name, kind and time are returned for a chosen pass, and an agent's differs from a
  person's in the stored record.
- `runs.working.one-wording` — **[BROKEN]** (#9546) the working reading carries the same mark and the same words in
  every view, and the action that sets it is "Make Working" everywhere. Today it is "default" or "promoted" in the
  Pass menu, "Working · by the project's rule" in History, "shown on the page" in the order picker and unmarked in the
  Artifacts tab. Acceptance: the mark's words are equal in the readings menu, History, the order picker and the
  Artifacts tab.
- `runs.working.import-does-not-take-over` — **[BROKEN]** (#9535) importing a file adds a reading and does not change
  the working reading unless the caller asks; behaviour and the tool's description agree. Acceptance: after importing a
  two-line file onto a page with a full machine reading, the working reading and the page's text are unchanged.
- `runs.working.not-on-the-image` — **[PARTIAL]** (#9534) a reading with no line boxes is listed with the others and says
  "not on the image", with an action to place it on the page's lines; it is never left out of a list. Acceptance: a
  page with a page-level transcription and no pass for it lists that reading with the note and the action.
  **Built** (part 1, engine): the same route lists, as `not_on_image`, each transcription result with text and no line
  boxes and no pass made from it, with the note "not on the image". **Not built:** the place-on-the-lines action
  (part 3) and the row in the app (part 4). Test: `test_working_reading_named_and_why.py` (no line boxes).

### D. The lists, the same in every view

- `runs.list.same-order-everywhere` — **[GAP]** (#9553) every list of a page's readings is in one order: runs newest
  first, and inside a run its steps in recipe order. The working reading is marked where it falls, and is also named in
  the list's own label. Acceptance: the Reader's head, the Source pane's head, History and the Artifacts tab list one
  page's readings in the same order.
- `runs.list.one-readings-menu` — **[GAP]** (#9553) the Reader's head, the Source pane's head and View As > Showing
  mount one readings menu: run headings, under each the readings and other results the run made, imports and hand work
  as runs, the working reading marked with its reason, a checkmark on the one shown, and "Compare With…" on each row.
  Picking a row shows it without making it the working reading. It replaces the Pass menu and the Showing submenu,
  which today list overlapping things under two naming rules. Acceptance: the three surfaces return equal sections and
  titles for one page, and a pick in the Reader's head changes what the Source pane shows.
- `runs.list.artifacts-by-run` — **[GAP]** (#9554) the Inspector's Artifacts tab lists what the page has as a tree: run
  > step > what the step made, from `runs.model.page-tree-answer`, with imports, hand work and agent work as runs. Each
  row shows its name, the working mark with its reason, and its rank. Grouping by kind (`inspector.artifacts-grouped-by-kind`)
  stays as a second arrangement a person can switch to. Acceptance: a page with a two-step run, an import and a hand
  pass shows three runs, the import's reading among them, and switching to kind lists the same rows.
- `runs.list.history-names-and-order` — **[BROKEN]** (#9546) the Inspector's History lists each of the page's readings
  by its name (maker, date and time), the working one first and then newest first, with the format and the counts as
  detail. Today four imports of one file name are four equal rows, with no date. Acceptance: four imports made at
  different times give four different rows, in time order after the working one.
- `runs.list.line-reading-names-its-run` — **[BROKEN]** (#9546) a line's Readings row names the reading the text comes
  from by its short name, and says when the line's counting reading is from a reading other than the page's working
  one. Acceptance: a line whose text is an import's shows the import's short name, and a line corrected by a person
  on a machine reading names both.

### E. Orders and layouts

- `runs.orders.named-by-their-reading` — **[PARTIAL]** (#9547, #9551) a reading order is titled "Order: NAME" (or
  "Layout Order" for a reader's own, "Order: As in the File" for a file's) followed by its reading's short name with
  the date and time; a flow says it is a flow. The order picker lists the shown reading's orders first and the others
  under their readings. Built: the sections, and a title with the day. Not built: the time, and the one name rule.
  Acceptance: two orders from two readings made on one day have different titles.
- `runs.orders.editor-says-what-it-edits` — **[GAP]** (#9547) the head of the Segments list and of the segment editor
  names the reading whose layout is being edited and the order shown, and says whether that reading is the working
  one; the first change to a reading that is not the working one is preceded by a notice that says so. Acceptance: on a
  page with three readings the head names the one shown, and the notice appears when it is not the working one.

### F. Comparing readings

- `runs.compare.reader-is-a-run` — **[BROKEN]** (#9548) in the compare answers and the disagreement answer a reader is
  one run, named by `runs.name.one-rule`; a counter is never appended to a tool's name. Acceptance: an import is one
  reader, and two runs of one model are two readers with different names.
- `runs.compare.any-two-across-readings` — **[GAP]** (#9556) a compare request names any two to four readings of a
  page, on the same pass or not. The engine pairs their lines: the same line box where they share one, else by overlap
  of the boxes, else by aligning the text. A line with no partner is returned as unpaired, never dropped. Nothing is
  written. Acceptance: two imports of one page with one changed word give one differing line; a reading of 35 lines
  against one of 34 gives one unpaired line; a page-level result against a line pass is paired by text.
- `runs.compare.agreed-and-differing` — **[GAP]** (#9556, #9557) for each pair of lines the answer holds both texts,
  whether they agree under the stated normalisation, and the differing stretches by word and character; for the page,
  the number of lines agreed, differing and unpaired. The view shows agreed lines plain, differing words marked and
  unpaired lines as such, with the three counts and "Show Only Differences". Acceptance: a fixture with one differing
  and one unpaired line returns and shows those marks and counts.
- `runs.compare.compare-with-from-any-list` — **[GAP]** (#9557) every row that names a reading offers "Compare With…",
  listing the page's other readings by the same names; the Compare view shows the chosen readings in columns headed by
  their short names, beside the line's picture, with "Make Working" on each column (`panes.compare.one-column-per-pass`
  in `ui/panes-workspaces.md` is the workspace). Acceptance: choosing two readings from the Artifacts tree opens two
  named columns, and "Make Working" sends the audited choice.
- `runs.compare.other-readings-by-id` — **[GAP]** (#9549) the Segments list's Other Readings menu lists one row per run
  that read the page, by name, newest first, the working reading marked, and keeps the ticks by the reader's id.
  Acceptance: two readers with one label keep two ticks, and renaming a run keeps its tick.

### G. Words and lines

- `runs.words.a-reading-is-of-a-segment` — **[OK]** (#7332; pinned by
  `fichero-server/tests/unit/api/test_segment_cut_words.py::TestFromPositions::test_each_word_is_a_child_of_the_line_cut_midway_between_the_words`)
  a reading is tied to one segment (a region, a line or a word) or to the whole page. Text is read per line; a word
  has a reading of its own only where the line was cut into word boxes, as its stretch of the line's reading.
- `runs.words.compare-is-by-line-words-by-diff` — **[GAP]** (#9556) readings are compared line by line; the differing
  words inside a line come from comparing the two texts, and where both readings have word boxes for the line the
  difference names the word's box so the view can mark it on the picture. Acceptance: a differing word in a line with
  word boxes returns that word's segment id, and in a line without them returns the character range only.

### H. Folders and documents an agent made for its own work

- `runs.agent-items.maker-recorded-at-creation` — **[GAP]** (#9599, #9539) a folder or a document made by an agent
  session records, when it is made, the agent's name and that it is working material, from the caller's identity; the
  document read, the command line and the MCP return both. An item made before this is not guessed at: it stays
  unmarked until a person or the agent marks it with one audited action. Acceptance: a folder made through the MCP by
  a named agent returns that name and the working mark; one made in the app by a person returns neither. *Tests (to
  write):* `test_agent_made_items_name_their_agent` in the engine's unit tests under api.
- `runs.agent-items.badge-with-the-agents-name` — **[GAP]** (#9599) in the app a folder or document an agent made
  carries a badge and the agent's name in the sidebar, the list views and the Inspector, with an accessibility label
  that says both; a person's own item never carries it. *Test:* AgentMadeItemsTests (to write, in the app's unit
  tests).
- `runs.agent-items.grouped-apart-behind-a-toggle` — **[GAP]** (#9599) the app lists a project's agent-made working
  items together under one "Agent Work" section, apart from the person's folders, shown or hidden by one View toggle
  that the window remembers; a hidden item is still found by search, marked as an agent's. Acceptance: with the
  toggle off the sidebar's row model holds no agent-made item and the count of hidden items is shown; search returns
  one with its mark. *Test:* AgentMadeItemsTests (to write, in the app's unit tests).
- `runs.agent-items.where-the-work-was-carried` — **[GAP]** (#9599) when readings or edits made on a working copy are
  carried to another document, the engine records on the copy where and when; the document read returns "carried to"
  with the target, or "not carried"; the app shows it on the row and in the Inspector and opens the target; an item
  whose work was all carried says it is safe to delete, and deleting it is the ordinary move to the Trash.
  Acceptance: after a reading made on a copy is carried to its original, the copy's read names the original and the
  date, and a copy with one reading not carried does not say it is safe to delete. *Tests (to write):*
  `test_carried_to_is_recorded` in the engine's unit tests under api. *Test:* AgentMadeItemsTests (to write, in the
  app's unit tests).

## What the person sees

- **Where it opens.** The readings menu sits in the head of the Reader pane and of the Source pane, and under View As
  > Showing; its label is the shown reading's short name. The Artifacts tree is the Inspector's Artifacts tab. History
  is in the Inspector's page level. The Segments list's head and the segment editor's head name the reading being
  edited. "Compare With…" is on every row that names a reading and opens the Compare view. Agent Work is a section of
  the sidebar, under the project's own folders, with Show Agent Work in the View menu.
- **Empty.** A page with no reading shows the menu greyed, labelled "No Reading Yet", and the Artifacts tree says
  "Nothing has been made for this page yet" with the action to run a recipe. A run that made nothing for this page is
  not listed. A project in which no agent made anything has no Agent Work section.
- **Loading.** While the run tree is loading, the menu keeps the last names it had for the page and the tree shows its
  rows greyed; neither shows another page's readings. A name is never shown half built.
- **Error.** When the read fails, the menu and the tree say "Couldn't load this page's readings" with Try Again, and
  the page keeps showing the reading it had. A reading whose run record is missing is listed under "Run not recorded"
  with its maker and date, never dropped. A working copy whose target was deleted says "carried to a document that
  is in the Trash".
- **Acceptance.** On a page with an imported file, two runs of one model and a person's reading, a person can say from
  any of these views which reading is the working one and why, which is newest, and what made each; the names are
  word for word the same in each view; and two of them can be put side by side from any list. A folder an agent made
  for reading copies carries the agent's name, sits under Agent Work, and each copy says where its reading was carried.

## Decisions

- 2027-01-01 owner (#9543): the Reader's Showing submenu, grouped by step with model and time, is the form to follow
  (`runs.name.one-rule`, `runs.list.one-readings-menu`).
- 2027-01-01 owner (#9543): dates are shown as dates, not as relative times (`runs.name.dates-are-absolute`).
- 2027-01-01 owner (#9543): an import of many lines is one run, never a run per line (`runs.model.import-is-one-run`,
  `runs.compare.reader-is-a-run`).
- 2027-01-01 owner (#9543): a page's artifacts are probably best shown by run, with their order and what is promoted
  or ranked; proposed here as the default with kind as the second arrangement, to confirm (`runs.list.artifacts-by-run`).
- 2027-01-01 owner (#9543, fourth point; now #9599): folders and documents an agent makes for its own work are marked
  with a badge and the agent's name, grouped apart or hidden behind a toggle, and show where their work was carried
  (`runs.agent-items.*`).
- 2026-11-28 owner (#7109): the Artifacts tab groups by kind; kept as the second arrangement
  (`runs.list.artifacts-by-run`).

## Test matrix (paste from `../TEST-TEMPLATE.md`, tick the legs this surface touches)

| Leg | This surface? | Pins | File |
|-----|---------------|------|------|
| Pure rule (Swift) | y | the one name builder; the date formatter; the working mark's words; list order; the tree from the run-tree answer; the agent badge, the Agent Work section and its toggle | RunNameTests, ReadingsMenuTests, ArtifactsByRunTests, AgentMadeItemsTests (to write, in the Swift unit tests under Models and Views) |
| Availability (Swift) | y | the readings menu is mounted in the Reader's head, the Source pane's head and Showing; "Compare With…" on every reading row | same |
| Backend (pytest) | y | the typed name field on pass, artifact, reading, order and compare reader; an import is one run; rank and reason; the run tree; compare across passes; an agent-made item names its agent; carried-to | test_run_names, test_import_is_one_run, test_pass_rank_reasons, test_page_run_tree, test_compare_across_readings, test_agent_made_items_name_their_agent, test_carried_to_is_recorded (to write, in the engine unit tests under api) |
| MCP | y | the run tree and the compare request are tools; titles equal the API's | `fichero-mcp/tests/test_mcp_generated.py` |
| CLI | y | `fichero` prints the engine's titles; the run tree and compare commands | `fichero-cli/tests/` |
| Click-around (XCUITest, Mac) | y | pick a reading in the Reader's head and the Source shows it; Artifacts tree shows an import; Compare With… opens two columns | `fichero/Tests/UI/` |
| iPhone (iOS) | n (later) | — | — |
| iPad | n (later) | — | — |
| Load (#4634) | y | the run tree for a page with 20 runs; a compare of two 60-line readings | `fichero-server/tests/perf/` |

Hard-gate: the cross-surface invariant (one reading has one title through the API, the MCP, the command line and the
app) and the availability of the readings menu.

## Documentation matrix (paste from `../DOC-TEMPLATE.md`, tick the audiences this reaches)

| Audience | Doc leg | This feature? | Lives in |
|----------|---------|---------------|----------|
| User | user manual + screenshot | y | the maintainer's "The readings of a page" section (facts from this spec) |
| Contributor | developer docs | y | this spec and `docs/contributor_manual/architecture/vocabulary.md` (run, reading, working reading) |
| AI / agent | MCP tool description | y | `fichero-mcp/**` (`description=`): the run tree, the compare request, the import's run |
| Scripter | CLI `--help` | y | `fichero-cli/**` (`help=`) |
| Reference | capability/endpoint reference | y | generated (`check_capability_reference_current`) |

## Preview harness (fast visual verification + doc screenshots)

`ReadingsMenuPreview` and `ArtifactsByRunPreview` render the menu and the tree from a fixed page (an import, two model
runs of one step, a person's pass, one chosen working reading), beside the pure models, `#if DEBUG`. The manual's
screenshots come from these.

## Accessibility identifiers (required for the click-around leg)

| Identifier | What it is |
|---|---|
| `readings.menu` | the readings menu in a pane's head |
| `readings.menu.run.<run id>` | a run heading |
| `readings.menu.row.<item id>` | a reading or other result |
| `readings.menu.compare-with.<item id>` | "Compare With…" on a row |
| `readings.working-mark` | the working mark and its reason |
| `artifacts.tree.run.<run id>`, `artifacts.tree.row.<item id>` | the Artifacts tree |
| `artifacts.tree.arrange` | By Run or By Kind |
| `segments.head.reading` | the reading named in the Segments list's and the editor's head |
| `compare.column.<item id>`, `compare.only-differences`, `compare.make-working.<item id>` | the Compare view |
| `sidebar.agent-work`, `sidebar.agent-work.toggle` | the Agent Work section and Show Agent Work |
| `item.agent-badge.<item id>`, `item.carried-to.<item id>` | the badge with the agent's name, and where the work was carried |

## UX completeness (required on EVERY surface)

| Control (a11y id) | Label | Tooltip/help text | Localized key | Verified by |
|---|---|---|---|---|
| `readings.menu` | the shown reading's short name | "The page's readings, by the run that made each" | `readings.menu.help` | [MISSING] |
| `readings.working-mark` | "Working" and the reason | "The reading the page's text, search and edits come from" | `readings.working.help` | [MISSING] |
| `readings.menu.compare-with.<item id>` | "Compare With…" | "Show this reading beside another, line by line" | `readings.compare-with.help` | [MISSING] |
| `artifacts.tree.arrange` | "By Run" / "By Kind" | "How the page's results are grouped" | `artifacts.arrange.help` | [MISSING] |
| `segments.head.reading` | the shown reading's short name | "The reading whose lines you are editing" | `segments.head.reading.help` | [MISSING] |
| `compare.only-differences` | "Show Only Differences" | "Hide the lines where the readings agree" | `compare.only-differences.help` | [MISSING] |
| `sidebar.agent-work.toggle` | "Show Agent Work" | "Show or hide the folders and documents agents made for their own work" | `sidebar.agent-work.toggle.help` | [MISSING] |
| `item.agent-badge.<item id>` | the agent's name | "Made by this agent as working material" | `item.agent-badge.help` | [MISSING] |

## Open questions

- Artifacts by run as the default, with kind as the second arrangement: confirm, since it amends the 2026-11-28
  ruling (`runs.list.artifacts-by-run`).
- A person's editing of a page as one run per person, page and day: is a day the right grain, or one run per editing
  session (`runs.model.a-run-makes-everything`)?
- The date form: day, month and time always, the year only when it is not this year. The Showing submenu today drops
  the day for today's runs; this spec keeps the day (`runs.name.dates-are-absolute`).
- List order is newest first with the working reading marked where it falls, not moved to the top
  (`runs.list.same-order-everywhere`); History alone puts it first. Should every list put it first?
- The word on screen: "reading" for a pass with text, "layout" for its regions and lines, "run" for what made them; the
  word "pass" is no longer shown. Confirm before the menus are renamed (`runs.list.one-readings-menu`).
- Agent Work shown or hidden to begin with: proposed shown, so nothing an agent made is out of sight until the person
  hides it (`runs.agent-items.grouped-apart-behind-a-toggle`). Confirm.
- Items agents made before the maker was recorded: left unmarked, as written, or marked by a one-time pass over the
  audit log where it names an agent (`runs.agent-items.maker-recorded-at-creation`)?

## Plan steps

The steps are Stage 15 of `source-model.md` (Steps 15.1 to 15.16), the index spec of this milestone.
