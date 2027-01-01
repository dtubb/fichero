# Build notes: the Inspector, rethought from the archive model

**RULED 2026-09-27.** The maintainer ruled on all four questions in section 7; the rulings are in
section 8 and in `segment-editor.md`. Nothing here is built yet.

Asked for on 2026-09-27: rethink the Inspector from the archive model, not from the layout it had
before the model existed. It was read on disk on 2026-09-27 on `spec/page-model`.

## 1. What the Inspector is today, and why that is the wrong starting point

The Inspector is a **document** inspector (`Views/Inspector/InspectorSection.swift`,
`InspectorTab.swift`). It has four sections: Source, Notes, Knowledge and Artifacts. Behind them
are eleven tabs, from Content to Info. The Source section has one picker:
**Content / Info / Outline / Order** (`SourceSectionView.swift`, `SourceSectionMode`).

- **Order** was added in slice 13 (Q5). It is a bolt-on, built and kept, but provisional.
- **Artifacts** lists an artifact's line regions as rows, with Join (`ArtifactPanel+Regions.swift`).

Every tab answers "what is this DOCUMENT". None of them answers the model's question, "what is this
SEGMENT". The model says the Inspector "shows one segment: readings, versions, hand, links,
statements" (`source-model.md`, "One store, many uses"). The editor spec says it shows "the facts
about the one selected segment" (`segment-editor.md`). Today no tab shows a segment's readings,
hands, rights, certainty or signs; the app has no view of any of those records.

## 2. The proposal, in one paragraph

**The Inspector inspects the SELECTION, and a page or a source is a segment like any other.** Its
head is a **path**: Source › page 2 › block 3 › line 14 › word 5. Clicking a crumb inspects that
level, so the path is how you move up. Below the head sit **the same sections at every level**, in
a fixed order:

1. Text
2. Order
3. Language & script
4. Hands
5. Certainty
6. Signs
7. Links
8. Rights
9. Making

A section with nothing to say at that level is hidden, never shown empty. The document-level tabs
(Knowledge, Notes, Artifacts, Info) stay, as what the Inspector shows when the selection is the
source itself. Level changes what a section *holds*, not which sections exist, so the Inspector
never re-lays itself out when you go up or down.

## 3. What the Inspector shows at each level

The levels are the physical ladder. Any of them may be missing on a given source
(`source.segment.levels-optional` [GAP]). A source can also carry a logical ladder (article,
entry, letter) beside the physical one (`source.segment.physical-and-logical` [GAP]). The path
then shows whichever ladder the selection was made in, and a menu on the crumb switches ladders.

| Level | The one thing it adds | Text section shows | Order section shows |
|---|---|---|---|
| **Stroke** | the ink itself: which hand, which campaign | none of its own (it is below the reading) | stroke order, when traced (`source.editor.pencil-traces-strokes` [GAP]) |
| **Character / glyph** | the sign: its character, or its declared sign if it has none | the character, its confidence (`source.reading.char-confidence-on-line` [OK]), its variant (`source.sign.variants` [PARTIAL]) | none: characters follow the line's direction |
| **Word** | the reading of one word; its entity mentions | its readings (section 5.1) | its place among the line's words |
| **Line** | the unit readings are typed in; the unit that is moved | its readings, the line's picture beside them | its place under its block (**where "lines move in the text" happens**) |
| **Region / block** | the kind (paragraph, column, marginalia, table…) | the joined text of its lines, read-only here | its place in the page's as-written order, plus its lines as a list you can reorder |
| **Page** | the image, its passes, the page's own orders | the page text (derived, `source.point.text-is-derived` [OK]) | every order over the page (section 4) |
| **Source** | the whole: metadata, knowledge, notes | today's Content tab | the source's flows across pages (`source.segment.flow` [PARTIAL]) |

**A mixed selection** is a line and a word, or two lines from different blocks. It shows:

- the path of the **nearest common parent**;
- a count by kind ("3 lines, 1 word");
- only the facts that are **the same across all of them**. Where they differ, the row says "mixed" and
  lists the values, never picking one;
- the verbs that apply to every selected segment (set kind, language, hand), and no verb that only
  applies to some.

This follows the visible-surface selection ruling: a verb acts on what you can see is selected.

## 4. Moving through the hierarchy, and how it ties to the other two surfaces

The model's rule is: "up to the parent, down to the children, next and previous in a reading order,
across a link" (`source-model.md`).

- **Up** is the path's crumbs, and a menu command. It is not a back button: going up changes the
  selection, so the Source view and the Reader follow it (`source.editor.selection-shared` [PARTIAL]).
- **Down**: the Order section of any level lists its children. Selecting a row there selects that
  child everywhere.
- **Next / previous** are always asked *of a named order* (`source.order.next-previous` [OK]). The
  Inspector's next and previous use the order picked in its Order section, which is as-written by
  default.
- **Across** a link: the Links section's rows are the way across (`source.link.both-ways` [OK]).

**The Inspector follows the focused pane's selection** (the per-pane selection ruling, 2026-09-27):

- **Source view:** the Inspector shows the focused Source view pane's selection.
- **Reader:** the Reader's caret is a selection of one line, so the Inspector shows that line. A text
  selection across lines shows the lines it touches (`source.textedit.one-selection` [GAP]).
- **Segments pane:** once it exists (`source.segments-pane.exists` [GAP]), its selection counts the
  same way.

The Inspector has no selection of its own to keep in sync; it is always showing someone else's.

## 5. What each level carries, section by section

### 5.1 Text: readings, and which one counts
- Every reading of the segment, each with its kind, maker, author and the guideline it followed
  (`source.reading.set`, `source.reading.kinds`, `source.reading.author-and-guideline`,
  `source.reading.machine-is-labelled`, all [OK]).
- The one that counts is marked, with WHY it counts: chosen by a person, or the project's rule
  (`source.reading.chosen-is-worked-out`, `source.reading.chosen-follows-project-rule` [OK]).
  Equal alternatives are shown as equal until one is chosen (`source.reading.equal-alternatives` [OK]).
- Written / read pairs (orig, reg, sic, corr, abbr, expan) are shown as pairs
  (`source.reading.written-read-pair` [OK]).
- **Choosing** a reading is the one text verb the Inspector keeps. It changes which reading counts
  and types nothing. **Typing a reading belongs in the Reader** (`source.textedit.typing-is-a-new-reading` [PARTIAL]).

### 5.2 Order
- Every order the segment sits in: as-written, the named orders, and flows
  (`source.order.named-multiple` [OK], `source.segment.flow` [PARTIAL]).
- Its position in each order, and its children in the order picked here.
- **Reordering happens here, in the Reader and in the Segments pane, with ONE implementation**
  (segment-editor Q5 ruling; `source.editor.reorder` [PARTIAL], `source.textedit.lines-move-in-the-order` [GAP]).
  Today's `ReadingOrderList` is that one implementation. It moves out of the Source picker into this
  section unchanged.
- **Word under line** is reordered too, with the same verbs as lines (ruled, section 8).
  Its place still follows the line's direction when nobody has moved it
  (`source.dir.per-segment` [PARTIAL]).

### 5.3 Language, script and direction
- The three facts, each saying where it came from: set here, inherited from the block, the page or
  the project, or detected (`source.lang.three-facts`, `source.lang.says-where-from`,
  `source.lang.cascade` [OK]).
- "Unknown" is shown differently from "not examined" (`source.lang.unknown-is-not-unexamined` [OK]).
- Set through the Segment menu verbs (`source.editor.set-language-script`, `source.editor.set-direction` [PARTIAL]).

### 5.4 Hands
- Every attribution on the segment, rival ones side by side, never merged
  (`source.hand.attributed` [PARTIAL]).
- Each attribution shows its certainty, who judged it, and its source ("file: <name>" for an
  imported `<handShift>`).
- The hand record (scribe, date, style) is one click away (`source.hand.record` [OK]).
- **Who wrote the ink** and **who made the record** are shown on separate rows
  (`source.hand.not-provenance` [PARTIAL]).
- Campaigns are shown with the hand (`source.campaign.ordered` [GAP]).

### 5.5 Certainty and damage
- The three kinds are shown apart, never as one number (`source.sure.three-kinds` [GAP]):
  - machine confidence;
  - scholarly certainty;
  - the state of the page.
- The editorial facts: unclear, lost, restored, supplied, deleted (`source.sure.editorial-facts` [GAP]).

### 5.6 Signs
- A declared sign shows its name, its picture and its list (`source.sign.declared`,
  `source.sign.list-authority` [PARTIAL]; its picture is `source.sign.shown-as-picture` [GAP]).
- "Every instance of this sign" is a link to the Segments pane, which gathers them
  (`source.sign.gather-instances` [PARTIAL]).

### 5.7 Links and statements
- Typed links, both ways (`source.link.typed` [PARTIAL], `source.link.both-ways` [OK]), at any
  depth (`source.link.any-depth` [GAP]).
- The claims and mentions that point at this segment (`source.statement.on-segment`,
  `source.statement.both-ways` [GAP]). This is the segment-level view of today's Knowledge section.

### 5.8 Rights
- What applies here, worked out from the library down, with the records that added up to it (the
  `/rights/effective` route; `source.rights.record` [PARTIAL], `source.rights.tighten-only` [OK]).
- A restricted segment says it is restricted to those who may not see it
  (`source.rights.restricted-is-said` [GAP]).
- Setting a record is a verb here, for owners and editors only (`source.rights.who-acts` [PARTIAL]).

### 5.9 Making (provenance)
- How the segment came to be, as a short chain you can walk: "found by Kraken, read by model X,
  corrected by Daniel" (`source.making.in-inspector`, `source.making.walkable` [GAP]).
- Its versions, which one is current, and that older ones exist
  (`segment.inspector.version-visible`, `source.segment.versioned-alone` [OK]).
- The pass it belongs to, which is not the hand (section 5.4).

## 6. Where each thing lives: three surfaces, plus the Segments pane

| Stays in the Inspector | Belongs elsewhere |
|---|---|
| The facts of the selection, at its level (sections 5.1–5.9) | **Source view:** shapes. Drawing, reshaping, cutting, joining, marks on the page (`source.editor.shapes-in-source-view`) |
| Choosing which reading counts | **Reader:** typing readings, Return splits, Backspace joins (`source.textedit.*`) |
| Reordering children in the Order section (one of Q5's three places) | **Reader:** moving lines in the text, the same verb as the Inspector's |
| Set-kind / language / hand / rights verbs on the selection, the same verbs as the Segment menu (`source.editor.set-*`) | **Segments pane:** many segments at once. Every instance of a sign, every line by hand B, the order list for a whole page when it is long (`source.segments-pane.same-actions`) |
| The path and up / down / next / previous | The document tabs (Knowledge, Notes, Artifacts, Info): kept, shown when the selection is the source |

The Artifacts tab's line-region rows are the Order section at the page level seen through one
artifact. Once the Order section exists they fold into it; Join stays (#5115), as a verb on the
selection.

## 7. Questions for the maintainer

1. **"The Inspector shows and does not edit"** (`segment-editor.md`) against the rulings that it
   reorders (Q5) and joins (#5115). **Proposed reading:** the Inspector edits no *content*. It never
   types a reading and never draws a shape. It does offer *verbs on the selection*: choose a
   reading, reorder, set a fact. Is that right?
2. **The path head**: a breadcrumb path, with the same sections at every level. Or a different
   layout per level?
3. **Word order under a line**: reorderable in the Order section, or shown only, since a word's
   place follows the line's direction?
4. **The document tabs**: keep the eleven tabs as the source level's view, or fold them into the
   same nine sections? (Knowledge folds into Links; Info into Making.)

## 8. Ruled 2026-09-27

1. **Verbs, not typing.** The Inspector never types a reading or draws a shape. It offers verbs on the
   selection: reorder, Join, set language or hand, attribute. `segment-editor.md`'s "shows and does not
   edit" is reworded to say this.
2. **A path plus the same sections at every level**, empty sections hidden, as proposed.
3. **Words can be reordered under a line**, with the same verbs as lines: drag, ⌥⌘↑/↓, start and end.
   The same `ReadingOrderStore` does it.
4. **The eleven document tabs stay** for the source level. The Artifacts tab's region rows fold into
   Order.

**Build order:** first the path head plus the Text and Order sections at line, word, block and page,
using what exists (readings through the segment routes; `ReadingOrderList`). Then Language & script,
Hands and Making, the facts with engine data behind them.

## Future (ideas, not scheduled)
- (#1853) Inspector attributes as a compact list with click-to-view/edit (progressive disclosure)

## Triaged from the backlog (2026-10-04)
- `inspector.attributes.entities-as-lozenges` — **[PARTIAL]** (#4422) the Attributes strip shows nothing by default (shipped, c83036b5c); entities as blue lozenges instead of a count row, and user-added attributes (stars, keywords), are still to build.
- `inspector.artifacts-never-404-for-a-selected-folder` — **[BROKEN]** (#5306) the Inspector asks for artifacts only with an id the open library holds, so a selected folder reads an empty list, never 'Couldn't load artifacts 404'; not yet reproduced.
- `inspector.artifact-shows-whole-text` — **[PARTIAL]** (#8115; owner 2026-12-18) selecting a text or JSON artifact shows all of it: the preview scrolls inside the inspector and takes the height the pane gives it, with no fixed height, line limit or character cut (JSON is pretty-printed, other text shown verbatim). *Test:* `ArtifactStructuredPreviewTests.swift` (a 200-line artifact keeps all 200 lines, plain and JSON).
- `inspector.artifacts-grouped-by-kind` — **[GAP]** (#7109; owner 2026-11-28) the Artifacts tab groups a page's artifacts by kind, in this order: **Readings and Transcriptions**, **Layout and Orders**, **Knowledge**, **Exports**, **Other**. Each group is a collapsible section whose heading carries its count; a group with nothing in it is not shown. Each artifact row names its step, its model and its date. The page's orders and its flow continuations are rows of **Layout and Orders**, and a click on one opens the Manage Orders… sheet (`source.editor.orders.managed-in-one-sheet` in `segment-editor-crud.md`), the one editor. Which group a kind falls in is one table (`ArtifactKindGroup`); a kind the table does not name falls in Other. *Test:* `ArtifactKindGroupingTests.swift` (each kind's group; the group order; counts; an empty group is left out; an unknown kind is Other).
- `inspector.reveal-does-not-change-the-subject` — **[BROKEN]** (#4981) clicking a statement in the Inspector reveals its source in the Preview without replacing the Inspector's subject: selection and evidence are two things.
- `inspector.multi-selection.acts-at-once` — **[PARTIAL]** (#6082) a multi-selection in the Inspector is read in ONE request and edited in ONE audited step each, never one request per line. Read: `POST /api/source-settings/resolve-many` (`segment_ids`, up to 500) answers, per segment, its resolved language, script, direction and encoding (each with the rung that answered), its live hands, its whole-segment certainty facts, its rights records and the restriction and model use they add up to, and `mixed` (per field, whether the selection disagrees: the app shows "Mixed"); a segment that does not exist, or is on a page the caller may not read, is left out and counted in `withheld` (never a 404, which would say which ids exist behind a denied page). Writes, each all or nothing (every line is checked before any is written), one audit id, one undo, each line's other fields untouched: `hand.attribute_many` (`POST /api/hands/attributions/many`; a line already in that hand is skipped and listed in `skipped`, not doubled) and `hand.unattribute_many` (`.../withdraw-many`, by attribution id); `editorial.record_many` (`POST /api/editorial/many`: certainty and damage are editorial facts on a segment, there is no segment certainty field; a whole-segment fact, no span) and `editorial.withdraw_many`; `rights.set_many` (`POST /api/rights/many`, `targets:[{kind, id}]`, the same rules as `rights.set` for every target, a target named twice refused) and `rights.withdraw_many`. A withdraw changes, and so undoes, only what was live: a judgement, fact or record already withdrawn before is not revived by undoing a later withdraw (the single actions too). Language, script and direction stay `segment.update_many`. *Built, engine only (the app half is bugs'):* `api/routes/document/{hands,editorial,rights,source_settings}.py`. *Test:* `fichero-server/tests/unit/api/test_inspector_batch_actions_6082.py`. *App half, built 2026-10-24 (Swift, uncompiled):* the multi-selection's Language row reads the whole selection with ONE `resolve-many` (`SegmentService.resolvedSettings(segmentIds:)`), and `InspectorBulkSection` offers Hand, Certainty and Rights menus that each send one audited action over every selected line (`SegmentBulkEdit` builds the request, refuses an empty or over-500 selection in words; `AuditedAction` gives one step, one ⌘Z; the engine's refusal is shown as it answered). *Test:* `SegmentBulkEditTests`. *Not built:* a certainty value or span, rights holders/conditions and withdraw controls for a batch (the menus set a whole-line fact, a model rule).

## The Artifacts tab by run, and History's names (2027-01-01, #9543; DRAFT)

`inspector.artifacts-grouped-by-kind` (#7109) stays as an arrangement a person can choose. The default becomes a tree
by run (run, then step, then what the step made), which also lists imported files' readings, hand work and agent work,
and shows the working mark and each reading's rank: `runs.list.artifacts-by-run` in `readings-and-runs.md` (#9554), to
be confirmed by the owner. The Making section of 5.9 lists each reading by the same name, the working one first and
then newest first (`runs.list.history-names-and-order`, #9546); a line's Readings row of 5.1 names the reading its text
comes from (`runs.list.line-reading-names-its-run`, #9546); and dates in all three are the date and time made
(`runs.name.dates-are-absolute`, #9545).

## The page's Info tab, cleaned up (owner 2026-12-21, #8353; DRAFT)

Owner report on an imported page of vertical Chinese: the Info tab is long, repeats itself and carries project things. These lines extend the Info lines above; the run-history outcome is `activity.document.outcome-per-entry` (#8349), the picker is `source.settings.picker-one-search-field` (#8350) and inheritance is `source.settings.set-once-inherit` (#8321).

- `inspector.info.values-first-short` **[GAP]** (#8353) — Direction, Language and Script show the short value ("Top to bottom") with a small source badge (person, folder, file or guessed) and the full sentence ("set by a person, on the page") on hover; the row is one line. A page in a folder that sets a language shows it, never "Not determined". Test (to write): test_direction_row_is_one_line_with_source_badge_8353.
- `inspector.info.one-run-history` **[GAP]** (#8353) — a page's Info has one run history, not two that disagree ("Workflow History" and "What has been run"); each run shows its outcome (#8349). Test (to write): test_page_info_has_one_run_history_8353.
- `inspector.info.page-shows-the-page` **[GAP]** (#8353) — a page's Info shows the page: how it was made (imported from, pass), language, script and direction, runs, claims and attributes. Project things (the recipe, the languages help, the search model and its change control, Set Up, sharing and roles) live in the project's Info or Settings, with at most a one-line link from the page. Sharing shows on a page only when the project is multi-user. Test (to write): test_project_groups_are_not_in_a_pages_info_8353.
- `inspector.info.empty-groups-collapse` **[GAP]** (#8353) — a group with nothing in it (no related claims, no attributes declared) collapses to one line or is hidden; it takes no more room than that. Test (to write): test_empty_groups_collapse_8353.
- `inspector.info.waits-are-one-line` **[GAP]** (#8353) — a long wait shows one line ("Waiting: memory tight") with the detail on hover, never a paragraph. Test (to write): test_wait_state_is_one_line_with_detail_on_hover_8353.
- `inspector.info.narrow-width` **[GAP]** (#8353) — the Info tab holds its layout at the Inspector's narrowest width. Test (to write): a snapshot of page Info at narrow and wide widths, test_page_info_snapshot_narrow_and_wide_8353.

## Following an entity's mentions keeps the entity selected (owner 2026-12-21, #8386, #8374; DRAFT)

Owner report: with an entity selected (in the entity list or the Inspector), clicking one of its locations opens that page but clears the selected entity, so the person loses the entity they were following and cannot step through its mentions.

- `inspector.entity.following-a-mention-keeps-it` **[GAP]** (#8386) — clicking a location of the selected entity opens that page with the entity still selected in the Inspector and the entity list, the clicked mention highlighted and the entity's other mentions on that page marked. Test (to write): test_following_a_location_keeps_the_entity_selected_8386.
- `inspector.entity.step-through-mentions` **[GAP]** (#8386) — next and previous mention move through the entity's locations without losing the entity; Back returns to the previous page and to the selection held there. Test (to write): test_next_previous_mention_keeps_entity_and_back_restores_8386.
- `inspector.entity.selection-changes-only-by-the-person` **[GAP]** (#8386) — the selected entity changes only when the person picks another entity or clears it; opening a page, following a link or stepping never changes it. Test (to write): test_entity_selection_changes_only_when_the_person_changes_it_8386.

## One owner (#8407)

Entity selection and mentions (#8374, #8386): one implementation, the section above.
