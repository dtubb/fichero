# UX review, first pass: the Inspector, editing a line, several readings, Activity, the Models window (2026-12-10)

Asked for by the owner on 2026-12-10 (paraphrased): a review of the screens the owner finds weak, with screenshots,
judged against the macOS Human Interface Guidelines and Mac conventions (autosave, Escape, Undo; how an inspector is
laid out; toolbar toggles for reading layers). For each screen: what is wrong, a proposed layout, and builder steps
with issues. This is a review and a proposal. It changes no app or engine code.

Read at `origin/integration` d27c9306da. Every `path:line` below is under `fichero/fichero/` in that tree.

**No screenshot is in this review.** Section 1 says why, what stands in for them, and the step that takes them.
Every "today" sketch below is drawn from the view code, not from a running window, so it shows structure and
labels and cannot show spacing, clipping, colour or what a real library's data does to a row.

Where each part is folded into the specs:

| Screen | Section here | Spec that owns it | What was added there |
|---|---|---|---|
| The Inspector | 3 | `specs/ui/affordances-and-commands.md` | Q26, `affordances.inspector.one-form-of-sections`, Step 7.12 |
| Editing a line | 4 | `specs/ui/affordances-and-commands.md` | Q27, Q28, `affordances.reader.a-typed-line-is-never-lost`, `affordances.reader.one-saving-rule-for-a-line`, Step 7.13 |
| Several readings, comparing | 5 | `specs/ui/reader-view.md`, the proposal AWAITING OWNER | "Added by the conventions review": what the proposal missed, decisions 10 to 13; the owner's pick stays open |
| Activity | 6 | `specs/ui/activity-pane.md` | "Proposed 2026-12-10 (conventions review)": three lines, Stage 13, questions 10 and 11 |
| The Models window | 7 | `specs/ui/models-and-compute-window.md` | A5: three lines, Step 6.4, questions 4 to 6 |

## 1. The screenshots: not taken, and how they will be

The brief names two ways to take them. Neither could run from this lane:

- **The ux-reviewer screenshot runner has not landed.** `grep -rIl -i 'ux.reviewer\|ux_review'` over
  `fichero-builder`, `scripts`, `agents`, `harness.toml` and the specs finds nothing.
- **Dev Local on the tester GUI host.** This lane's account has no window session: `launchctl managername` answers
  `Background`, and `/usr/sbin/screencapture -x` answers "could not create image from display". The only command
  that reaches the tester's GUI session from a worker is `builder worker-swift-test`, which runs named test suites
  and returns their log (`local.worker.swift-test` in `specs/harness/building-fichero-locally.md`); it launches no
  app for a person to look at and brings no picture back. A direct build is refused by the policy hook.

What stands in: two full readings of the view code (every label, control type, key handler, sheet and alert of the
five screens), set against the specs. That finds structure, wording, keys, missing confirmations and silent
failures. It does not find what only a picture shows: crowding at the default width, truncation, misalignment,
contrast, the look of a row with real data.

**Step U0 (first; blocks nothing below):** take the pictures. On the tester GUI host, Dev Local over the fixture
library, one PNG per row of this table into a new folder ux-review-2026-12-10 under `docs/assets/contributor/` (an image
under the docs' asset folder is the one binary a batch may carry), and each "today" sketch in this file replaced by its picture.

| # | Screen and state | Why this state |
|---|---|---|
| S1 | Inspector, a document selected, Source › Info, default width | three rows of tabs stacked |
| S2 | Inspector, one line with three readings selected | the Readings group, the buttons on every row |
| S3 | Inspector, the same line, "Edit…" open | the second editor under the list |
| S4 | Inspector, twelve lines selected | the bulk section and the caption |
| S5 | Reader › Lines, a line being typed in | Revert and Save appearing; the caption |
| S6 | Reader › Lines, "N Versions" open on one line | the tree with no verbs |
| S7 | "Correct This Line…" sheet | the third editor |
| S8 | Reader head, the pane menu open on View As ▸ and Showing ▸ | where a reading is chosen |
| S9 | Reader, Compare With ▸ on, three columns | the HTML table |
| S10 | Reader › Where the Readers Disagree, a word's popover open | variants with no verb |
| S11 | Activity window, a recipe run open to its steps and files, one failed | the tree, the eight-word reason |
| S12 | Activity, a row hovered and a row selected | the controls that appear |
| S13 | Activity, empty, and with no project open | one line, and a blank |
| S14 | Models window, All Models, a model selected | sidebar, table, Inspector |
| S15 | Models window, a provider's page, and the add page | the key field with no Save |
| S16 | Models window, Setup › Defaults | ten groups of pickers |
| S17 | Models window, Setup › Downloads, a downloaded model | Delete with no question |

## 2. Questions for the owner

Each has a recommendation; the section named gives the reasons and the sketch. Questions 1 to 3 are also in
`affordances-and-commands.md` as Q26 to Q28; 4 is Q27's second half; 5 to 7 are decisions 10 to 12 of the Reader proposal; 8 and 9 are questions 11 and 10 of
`activity-pane.md`; 10 to 12 are questions 4 to 6 of `models-and-compute-window.md`.

1. **The Inspector for a line: one form of collapsible sections (option A), or today's tabs and boxes, tidied
   (option B)?** Recommended: **A** (section 3).
2. **When are a line's words saved?** Recommended: **when the person leaves the line** (Return, Tab, a click
   elsewhere, the page changing, the window closing), with Esc putting back what was saved and ⌘Z taking back the
   save; no Save button (section 4).
3. **One place to correct a line: the row in the Reader, or the Correct This Line sheet?** Q18 of
   `affordances-and-commands.md` picks the sheet; decision 8 of the Reader proposal recommends removing the sheet.
   They cannot both be built. Recommended: **the row**, and the sheet's larger picture becomes the row's own
   (section 4).
4. **Return in a line's field:** commit and go to the next line, or split the line at the caret? Both are written
   in the specs today. Recommended: **commit and go on**; Split Line at Caret takes a chord (section 4).
5. **Reading layers as toolbar toggles:** are Readings, Notes, Segments and Neighbouring Pages visible toggles in
   the Reader's bar, with View › Show … items that carry chords, or entries of the Options menu only?
   Recommended: **visible toggles for Readings and Notes**, the other two in Options (section 5).
6. **One compare, or three?** The Reader's Compare With ▸ (page results in columns), Set Up's Compare view (lines
   side by side) and the Disagree lens are three views of one question. Recommended: **one**: the proposal's
   Side by Side, which takes the other two's parts (section 5).
7. **A chord for the readings control.** Recommended: ⌃⌘R cycles One, Stacked, Side by Side, if
   `menus-and-commands.md`'s table has it free (section 5).
8. **Activity's Table / Graph / Visual picker:** stays in the content, or moves to the toolbar as the window's
   view switch? Recommended: **the toolbar** (section 6).
9. **A file row's verbs in Activity:** Show Page on every file row, and Restart and Copy Details on a failed one, in
   the row's menu? `activity.run.failed-page-inline` says "exactly Restart and Show Page" today. Recommended: **yes**
   (section 6).
10. **The window's name:** the code says "Models & Cluster", the spec's title says "Models and Cluster", the spec's
    file says models-and-compute, and the owner's request says "Models & Providers". Recommended: **Models &
    Providers** (a provider is what most people will add; a cluster is one kind of place), ruled once and used
    everywhere (section 7).
11. **One Add button and one search field in the Models window,** in place of Search Online, Add by id or URL…,
    Add Provider and Add a Cluster… in four places? Recommended: **yes** (section 7).
12. **Default Models as one table** (kind of work, model), in place of ten groups of two pickers? Recommended:
    **yes** (section 7).

## 3. The Inspector

### 3.1 Today (from the code)

Shown by the system's `.inspector` (`Views/Inspector/InspectorPresenter.swift:158-186`), 260 to 800 points wide,
270 by default; a toolbar button and View › Inspector ⌃⌘I toggle it.

```
a document selected                          one line selected
┌ Inspector ───────────────────────┐        ┌ Inspector ───────────────────────┐
│ (▤)  (✎)  (◇)  (▦)               │ icons  │ (▤)  (✎)  (◇)  (▦)               │
│ [Content│Info│Outline│Order]     │ tabs   │ Page › Region 2 › Line 4   Add▾ 🗑│
│ ┌ Form ────────────────────────┐ │        │ ┌ Form: kind, direction, … ────┐ │
│ │ Title      …                 │ │        │ └──────────────────────────────┘ │
│ │ Date       …                 │ │        │ [picture of the line]            │
│ └──────────────────────────────┘ │        │ ┌ Readings ────────────────────┐ │
│                                  │        │ │ Readings                     │ │
│                                  │        │ │ ✓ enel tiempo…               │ │
│                                  │        │ │   Kraken · Read · as_written │ │
│                                  │        │ │   View Run   Edit…           │ │
│                                  │        │ │ ○ enel tpo…                  │ │
│                                  │        │ │   View Run   Make This Count │ │
│                                  │        │ └──────────────────────────────┘ │
│                                  │        │ ┌ Details ─┐ ┌ History ─┐ …      │
│                                  │        │ ┌ Order (at most 260 high) ────┐ │
│ [Filter                        ] │        │ [Filter                        ] │
└──────────────────────────────────┘        └──────────────────────────────────┘
```

Notes and Knowledge add a second, segmented row of facets under the icons (`Document/DocumentInspector+TabBar.swift:36-77`).

### 3.2 What is wrong

| # | Finding | Where | HIG or Mac convention |
|---|---|---|---|
| I1 | Up to three rows of switches are stacked: the icon bar (Source, Notes, Knowledge, Artifacts), a segmented facet row, and under Source a second segmented row (Content, Info, Outline, Order). A person reads three levels before any content | `Views/Inspector/InspectorSection.swift:17-21`, `Document/DocumentInspector+TabBar.swift:36-77`, `Source/SourceSectionView.swift:89-99` | Tab views: do not nest one set of tabs in another. Xcode's and Keynote's inspectors have one row of tabs and then sections |
| I2 | For a line there are three containers in one scroll: a grouped Form, then titled boxes (Readings, Details, History, Links and Rights), then a list with its own scroll capped at 260 points. Two scroll areas in one column | `Source/SegmentInspectorView.swift:104-184`, `Models/InspectorSegmentLayout.swift:14-19` | Inspectors: one scrolling column of sections, each with a title and a disclosure, so a person closes what they do not use and it stays closed |
| I3 | The Readings box says "Readings" twice (the box's title and a headline in it) | `Source/Sections/InspectorTextSection.swift:48-61` | — (already in the Reader proposal) |
| I4 | The Inspector holds two text editors: "Edit…" opens an editor under the list with Cancel and Save; a line with no reading opens an alert with a text field. Elsewhere in the same column a change applies at once | `Source/SegmentInspectorView.swift:328-347`, `Source/InspectorReadingEditor.swift:62-108`, `Sections/InspectorNoReadingSection.swift:18-35` | Inspectors: a change applies as it is made; an inspector has no Save. Alerts: an alert is not a form. Already `affordances.inspector.offers-actions-never-edits` (GAP, after Q18) |
| I5 | A draft in "Edit…" is thrown away, with no word, when another line is selected | `Source/SegmentInspectorView.swift:186-191` (`editing = nil`) | Data a person typed is never dropped silently. Folded: `affordances.reader.a-typed-line-is-never-lost` |
| I6 | Make This Count, a form change and Type a Reading swallow a failure (`try?`) | `Source/SegmentInspectorView.swift:242,304`, `Sections/InspectorNoReadingSection.swift:45` | Already listed under "Failures that do not reach an alert" and owed to `affordances.failure.alert-names-what-and-why` (settled 2026-11-28); nothing new to file |
| I7 | Delete in the path head is a bare trash glyph beside the Add menu, with no confirmation. Undo exists (⌘Z) | `Source/SegmentInspectorView.swift:357-381` | Acceptable with Undo; the glyph alone is `affordances.inspector.actions-are-drawn-as-controls` (GAP). Nothing new |
| I8 | Per reading, up to two text buttons are always drawn on every row; with five readings the group is ten buttons | `Sections/InspectorTextSection.swift:63-115` | A list's row verbs belong to the selected row and to its context menu. In the Reader proposal, option I1 |
| I9 | The reading rows take no selection, no arrow keys and no context menu | the same file | Lists: a row is selectable, and Return, Space and the context menu act on it |
| I10 | The column's minimum is 260 points at the split and 220 in the view; the narrower one can never apply | `Views/Shell/ContentView/ContentView.swift:113-118`, `Document/DocumentInspector.swift:116` | Dead code; one number |
| I11 | With several lines selected, the caption tells the person to select one line to see its text, hands, certainty, rights and links, and the boxes vanish | `Source/SegmentInspectorView.swift:116-120` | Inspectors: with several things selected, show what they share and "Multiple Values" where they differ. Q17's pick (dim, never remove) applies |
| I12 | View › Inspector is ⌃⌘I. Apple's list of standard chords gives ⌥⌘I to showing an inspector | `App/Menus/ViewMenuPaneSections.swift:9-23` | Noted only: `menus-and-commands.md` records ⌥⌘I as taken by Copy Files and ⌃⌘I as the real chord. Not proposed for change |

### 3.3 Proposed layout

**Option A (recommended): one row of tabs, then one form of sections.** The four icons stay (they are the
document's four subjects). Under Source there is no second row: for a document, Info, Outline and Order are
sections of the one column, Content is the Reader's; for a line, the same column shows the line's sections. Every
section has a title and a disclosure triangle; a closed section stays closed across selections and launches
(`@AppStorage` per section). A section with nothing in it for this selection is hidden, as ruled on 2026-09-27
(`source/build-notes-inspector.md`, ruling 2). No box inside the form, no second scroll.

```
one line selected                              twelve lines selected
┌ Inspector ───────────────────────┐          ┌ Inspector ───────────────────────┐
│ (▤)  (✎)  (◇)  (▦)               │          │ (▤)  (✎)  (◇)  (▦)               │
│ Page › Region 2 › Line 4         │          │ Page › Region 2 › 12 lines       │
│ [picture of the line           ] │          │ ▾ Kind and Direction             │
│ ▾ Readings                  3  ⋯ │          │   Kind        Line             ▾ │
│   ✓ enel tiempo que el escriuio  │          │   Direction   Multiple Values  ▾ │
│     A person · As written · today│          │   Language    Spanish          ▾ │
│   ○ enel tpo q el escriuio       │          │ ▾ Readings                       │
│     Kraken · As written          │          │   12 lines: 9 read, 3 with none  │
│   ○ en el tiempo que él escribió │          │ ▸ Hands                          │
│     Cloud model · Modernised     │          │ ▸ Certainty and Damage           │
│   [Use] [Edit in Reader] [Compare…]         │ ▸ Order                          │
│ ▾ Kind and Direction             │          │ ▸ Links and Rights               │
│   Kind        Line             ▾ │          │                                  │
│   Direction   Left to right    ▾ │          │                                  │
│ ▸ Hands                          │          │                                  │
│ ▸ Certainty and Damage           │          │                                  │
│ ▸ Order                          │          │                                  │
│ ▸ History                        │          │                                  │
│ ▸ Links and Rights               │          │                                  │
│ [Filter                        ] │          │ [Filter                        ] │
└──────────────────────────────────┘          └──────────────────────────────────┘
```

The Readings section is the Reader proposal's option I1 if the owner picks it: the rows are selectable, the buttons
under the list act on the selected reading (dimmed with a reason when they cannot, Q17), and the same verbs are the
row's context menu. Add and Delete leave the path head for the Edit menu and the context menu, where the other
segment verbs are (`affordances.inspector.actions-are-commands`).

**Option B: today's structure, tidied.** Keep the second row under Source and the boxes; remove the doubled title,
give the Order list the column's scroll, show shared values for several lines. Less work; I1 and I2 stay.

### 3.4 Builder steps

| Step | What | Spec line | Issue | Waits for |
|---|---|---|---|---|
| 7.9, 7.10 (exist) | The Inspector's editors become actions; shapes, reasons, labels | `affordances.inspector.*` (six lines) | #7111, #6476; A56 to A58 to file | Q18 (question 3 here), Q17 |
| 7.12 (new) | One form of sections for a line and for several lines; no nested tabs, no second scroll; closed sections remembered | `affordances.inspector.one-form-of-sections` | #7111, #4540; U1 to file | Q26 (question 1 here); after 7.9 |

## 4. Editing a line

### 4.1 Today (from the code)

A person can change a line's words in five places, and each saves by its own rule:

| Where | Starts | Saves | Esc | ⌘Z after saving | A draft when the person moves on | Failure |
|---|---|---|---|---|---|---|
| Reader › Lines row (`Views/Reader/Page/Lines/ReaderLinesView.swift:124-370`) | always a field | Return, or the Save button that appears once the words differ | nothing | yes | kept in the row while the view lives; not saved; gone when the window closes | a note under the row |
| Inspector › Edit… (`Views/Inspector/Source/InspectorReadingEditor.swift:62-108`) | a button | Save (Return) | Cancel | yes | dropped without a word | a caption |
| Correct This Line… sheet (`Views/Segments/CorrectThisLine.swift`) | context menu | Save (Return) | Cancel | **no** (the file says so at `:9-10`) | the sheet is modal | an alert |
| Inspector › Type a Reading… (`Sections/InspectorNoReadingSection.swift:18-35`) | a button | Save in an alert | Cancel | yes | the alert is modal | swallowed |
| Reader › Content, the served page (`document_view.html` in the engine's templates) | always editable | by itself: 2 s after typing stops, on leaving the line, on leaving the field, ⌘S | nothing | the field's own undo | saved | a bar in the page |

The Content tab's page editor saves by itself after 800 ms (`Views/Inspector/Artifacts/ArtifactPanel+Save.swift:19`)
and the page-content pane on losing focus (`Views/Reader/Page/PageContentPane.swift:80-90`).

### 4.2 What is wrong

| # | Finding | HIG or Mac convention |
|---|---|---|
| E1 | Five editors, four saving rules. In one lens a person must press Return or Save; one lens over, the same words save themselves | Consistency; "Managing documents / saving": save a person's work for them, and behave the same everywhere |
| E2 | In the Lines row Esc does nothing; the way back is a Revert button that appears after typing | Esc cancels the edit in progress (Finder's rename, a table cell, Numbers). Already asked for by `affordances.reader.line-edit-is-commands` (Revert is Esc) |
| E3 | In the Lines row a typed line that was not committed is lost when the window closes, and nothing says so | Never drop what a person typed. Folded: `affordances.reader.a-typed-line-is-never-lost` |
| E4 | Return saves and stays on the line; there is no Tab between lines. Twenty corrections are twenty Returns and twenty clicks | A list of editable rows moves on with Return and Tab (Numbers, Finder's list rename with Tab). `source/line-editor.md` says the same of its on-image field: "Return commits and moves to the next line" |
| E5 | **The specs disagree on Return.** `affordances.reader.line-edit-is-commands` lists "Split Line at Caret (Return)", which is what the served page does. `source.lineeditor.on-the-image` and the Reader proposal's (b) say Return commits and moves on | One key, one outcome (`affordances.editor.one-key-one-outcome` says it for the segment editor). Question 4 |
| E6 | **The specs disagree on where a line is corrected.** Q18's pick makes the Correct This Line sheet the one place, reached from everywhere. The Reader proposal's decision 8 recommends deleting the sheet in favour of the row | Question 3. The sheet is the only one of the five with no Undo |
| E7 | Correct This Line has no ⌘Z | Undo and redo: every change a person makes can be taken back. The file marks it as waiting on an audited action; the other four editors already use one (`ReaderTextEditRunner`, `representation.create`) |
| E8 | While a field has the focus, ⌘Z belongs to the field; the committed save is undone only once the focus has left (`App/Menus/UndoRouting.swift:44-52`) | This is what AppKit does and is correct. It needs saying on the row: after Return the focus moves on (E4), so ⌘Z then takes back the save |
| E9 | Save and Revert are buttons that appear and vanish beside the field, shifting the row | Q19's pick replaces them with a mark ("Edited", "Saving…", "Saved"). With question 2's pick there is no Save button at all |

### 4.3 Proposed

One rule for a line's words wherever they are typed, the rule a Mac list has:

```
│ [picture of line 4                                                    ] │
│ ✓ enel tiempo que el escriuio|              A person · As written  Edited │   typing: the mark says Edited
│ [picture of line 5                                                    ] │
│ ✓ y en tal caso                             Kraken · As written           │

Return, Tab          save this line if it changed, go to the next line's field (⇧Tab: the previous)
⌥Return              a line break inside the field
Esc                  put back what was saved and leave the field
click elsewhere, another page, another pane kind, close the window, quit
                     save this line if it changed (never dropped; a failed save keeps the words and alerts)
⌘Z (focus outside a field)   take back the last save, one line per ⌘Z
⌃⌘Return             Split Line at Caret        ⌫ at the start: Join with Previous Line (as today, said with Undo)
```

- The mark on the row is Q19's: "Edited" while it differs, "Saving…", then "Saved" for a moment. No Save button.
- Saving never overwrites: it makes the person's reading, as today (`reader.lines.edit-saves-a-persons-reading`).
- The served page (Content) keeps its 2-second save, which is the same rule with a timer added; the Lines row
  gains the same timer so the two lenses behave alike.
- Correct This Line…: if the owner picks the row (question 3), the menu item selects the line's field in the Reader
  and the sheet is deleted with its route; if the owner keeps the sheet, it moves onto the audited action and gains
  ⌘Z. Either way one editor remains.
- The Inspector's two editors go (Step 7.9, after Q18).

### 4.4 Builder steps

| Step | What | Spec line | Issue | Waits for |
|---|---|---|---|---|
| 7.6 (exists) | The line editor's keys are commands; the Edited mark | `affordances.reader.line-edit-is-commands`, `affordances.reader.edit-shows-commit-and-cancel` | #6435, #6476, #7111; A51, A53 | Q19 |
| 7.13 (new) | A typed line is saved when the person leaves it and is never dropped; one saving rule in the Lines row and the served page; Esc reverts; Return and Tab move on | `affordances.reader.a-typed-line-is-never-lost`, `affordances.reader.one-saving-rule-for-a-line` | #6476, #7111; U2, U3 to file | Q27, Q28 (questions 2 to 4 here); after 7.6 |

## 5. Several readings at once, and comparing them in the Reader

The Reader proposal of the same day (`specs/ui/reader-view.md`, "Readings in the segment Reader and the Inspector",
AWAITING OWNER) holds what is built, options A, B and C for showing several readings, the row's verbs and the
Inspector's part. This section adds what a reading against the HIG finds and what that proposal did not list. The
owner's pick among A, B and C stays open; nothing here chooses it.

### 5.1 What the proposal did not list

| # | Finding | Where |
|---|---|---|
| R1 | **The Reader has a compare of its own already.** With the pane pointed at one result of a run, Showing ▸ offers Compare With ▸ and then Add to Comparison: two to five columns in an HTML table inside the pane, the first the baseline, a count of differing words and marked rows. It compares page results, not a line's readings, and it is offered only after a result is picked, three menus deep | `Views/Reader/Page/Lenses/ReaderArtifactLensContent.swift:155-168`, `Views/Reader/Page/Lenses/ReadingPaneView+ArtifactCompare.swift:105-121`, `ReaderArtifactDiff.swift:322-391` |
| R2 | So there are **five** places that set readings beside each other, each with its own layout and none reachable from another: the row's "N Versions" tree, the Segments pane's Other Readings ▸, the Disagree lens, Compare With ▸ (R1), and Set Up's Compare view | the proposal's table, plus R1 |
| R3 | **The Reader has no toolbar and no bar of its own.** Every choice is inside the pane's title menu: the lens under View As ▸ (eleven lenses, eight of them about knowledge, not text), the result under Showing ▸, the compare under that. The one visible control is the Pass menu in the head. `ReaderToolbar` is the image viewer's bar, not the Reader's | `Views/Reader/Page/ReadingPaneView.swift:468-500`, `Views/Shell/PaneHead/PaneKindSelector.swift:48-55`, `Views/Reader/Surfaces/ReaderLens.swift:53-83` |
| R4 | The two reading layers that have a menu item, Show Withdrawn Readings and Show Word Confidence, are in View with no chord and no toolbar twin | `App/Menus/ViewMenuPaneSections.swift:60-61,177-185` |
| R5 | "N Versions" opens one line; ⌥-click opens every line. The ⌥-click is the outline convention and is right, and it is the only way, with no menu item | `Views/Reader/Page/Lines/ReaderLineVersions.swift:60-100`; `affordances.reader.line-edit-is-commands` already asks for Show All Line Versions in the menus |

### 5.2 Against the HIG

- **Toolbars.** A layer a person turns on and off while reading (readings, notes, word confidence, withdrawn
  readings) is a toolbar toggle: visible, showing its state, with a twin in the View menu whose title or check mark
  follows the state, and a chord for the ones used often. Preview's markup and sidebar toggles, Maps' layers and
  Xcode's editor options work so. The Reader has menu items three levels deep and two View items with no chord.
- **One state, two doors.** The owner's ruling of 2026-11-13 puts the switches in the bottom bar's Options menu and
  in the pane menu (`reader.content.options-in-the-bottom-bar`), and `reader.density.show-hide-toggles-in-the-bar`
  puts small visible toggles at the bar's left end for segment kinds. A Readings toggle beside those is the same
  idiom; it does not need a new place.
- **Segmented controls** hold a small set of exclusive views (the proposal's One · Stacked · Side by Side fits);
  eleven lenses in a submenu do not, and are the lens ruling's, not this review's.
- **Outline rows.** A reading in the opened tree is a row a person will want to act on: select it, Return to
  edit, a context menu with Use, Mark as Ground Truth, Withdraw, Copy. Today the tree has no selection and no menu.
- **Compare** in Mac apps is one mode with one way in and out (FileMerge, Xcode's comparison editor, Pages' Track
  Changes): a visible control, the same in the View menu, Esc or the same control to leave. Five partial views
  with five doors are the opposite.

### 5.3 Proposed (added to the proposal; the pick stays the owner's)

The bar this would give, whichever of A, B or C is picked for the middle control:

```
┌ Reader ▾   Register 3 › p. 12                                          Pass: Kraken ▾ │  head: unchanged
│ …lines…                                                                              │
├───────────────────────────────────────────────────────────────────────────────────────┤
│ (▦)(≡)(a) Kinds▾ │ (❝ Readings) (✎ Notes) │ [ One | Stacked | Side by Side ] │ Order▾  Options▾ │
└───────────────────────────────────────────────────────────────────────────────────────┘
   density toggles     layer toggles             the proposal's control (A: two positions,
   (ruled 2026-11-28)  (question 5)              B: two positions, C: three)

View  ›  Readings ▸   One                 ⌃⌘R cycles (question 7)
                      Stacked
                      Side by Side
                      ───────────
                      Show Differences
                      Show Withdrawn Readings
                      Show Word Confidence
         Show Notes
```

- **One compare (question 6).** Side by Side takes Compare With ▸'s job (a column may be a page result as well as a
  reader or a level), Set Up's "Only lines that differ" and "Use This", and the Disagree lens's word tint as Show
  Differences. Compare With ▸ leaves Showing ▸; Set Up mounts the same view; the Disagree lens stays as the lens
  that needs no column picked, or folds into Show Differences if the owner prefers one fewer lens.
- **The opened tree is a list** with selection, arrow keys, Return to edit and a context menu carrying the row's
  verbs; this is the proposal's (b) with the keys of section 4.
- **Esc** in Side by Side leaves a field first, then nothing: it does not leave the mode (a mode is left by its
  control), so Esc never costs a person their place.

### 5.4 Builder steps

None is filed: the Reader proposal says its lines and steps are written once the owner has picked, and that holds
for these additions. When the pick is made, the order this review suggests is: (1) the bar's control and the View ›
Readings ▸ items over today's tree (cheap; most of it exists); (2) the tree as a list with its verbs; (3) Side by
Side taking Compare With ▸ and Set Up's view; (4) the layer toggles. Issue: #6492 holds all four until then.

## 6. Activity (Run › Step › File)

### 6.1 Today (from the code)

Its own window (⌥⌘0) and a pane kind. A split view: sidebar, centre, Inspector.

```
┌ Activity ───────────────────────────────────────────────────────── Pause All  Stop All ┐
│ ACTIVITY      │        [ Table | Graph | Visual ]                │ Inspector            │
│  Runs      2  │   Name                 State        Steps  Time  Cost │ (the selected  │
│  Files        │ ▾ Read Register 3      ◌           2 of 5  4m left $0.42│  row's details │
│  Recipes      │   ▾ Read               ◌           12 of 20             │  and versions) │
│ RESOURCES     │       p. 13            ◌                                │                │
│  Cost         │       p. 14            ✗ The model refused the pa…      │                │
│  ▸ Where      │       12 done          ✓                                │                │
│ Archived      │   ▸ Modernise          ○                                │                │
│               │ ▸ Prepare pages        ✓           3 of 3  2m      Free │                │
│               │ [Filter: model: Kraken state: failed            ] ⋯     │                │
└───────────────┴──────────────────────────────────────────────────┴──────────────────────┘
```

The table is three levels deep in the code: a run's `DisclosureTableRow`, its child's, then plain rows
(`Views/Activity/Pane/ActivityPaneView+Table.swift:84-113`).

### 6.2 What is wrong

| # | Finding | Where | HIG or Mac convention; what the spec already says |
|---|---|---|---|
| A1 | The tree stops at the third level. "12 done" is a row with children that cannot be opened, and a file's pages under a step are never shown | `ActivityPaneView+Table.swift:96-108`, `ActivityPane+Files.swift:122-131` | Outline views: a row that has children has a triangle. The ruling of 2026-12-08 (triangles all the way down, `activity.run.tree-follows-the-work`, #7330) covers it; the view needs a recursive outline, not three nested loops. A fold row that cannot open is new: line below |
| A2 | The row being worked on is not revealed. The functions that find it and its ancestors exist and no view calls them | `ActivityPane+Files.swift:136-155` | `activity.run.outline-current-row`, `activity.run.tree-running-path-opens` (GAP, #7118, #7330): already specified, nothing new |
| A3 | A failed row's reason is cut to eight words in red in the State column. The whole reason is in the Inspector only; the table has no tooltip with it and no Copy | `ActivityPane+Row.swift:168-180`, `ActivityPaneView+Table.swift:252-255` | Truncated text has a tooltip with the whole of it (every Mac table). Copy Details is specified for the Inspector and the alert, not the row. Line below |
| A4 | A File row has no verb at all: no context menu item acts on it, and nothing shows the file in the Library | `Views/Activity/Pane/ActivityPaneVerbs.swift:44-45` | A row that names a file offers to show it (Finder's Show in Enclosing Folder, Xcode's Reveal). `activity.run.failed-page-inline` (GAP) gives a failed page Restart and Show Page; a done page gets nothing. Question 9; line below |
| A5 | Pause, Continue and Stop on a row are glyph-only buttons that appear on hover or selection | `ActivityPaneView+Table.swift:259-278` | Acceptable: the same verbs are in the context menu, the toolbar and Project › Activity, and the worded fix button was ruled (`activity.pane.fix-button-has-words`). Noted only |
| A6 | Table / Graph / Visual is a segmented control inside the content, above the table; the toolbar carries only the run controls | `Views/Activity/Pane/ActivityCentreView.swift:11-35` | Toolbars: the control that switches how the window's content is shown sits in the toolbar (Finder's view switch, Activity Monitor's tabs). Question 8 |
| A7 | With no project open the pane is blank | `Views/Activity/Pane/ActivityPaneView.swift:248-249` | An empty window says why it is empty. `activity.window.no-empty-prose` removes sentences from an empty list of runs; it does not cover "no project". Line below |
| A8 | The filter field's placeholder is its syntax ("Filter: model: Kraken state: failed") | `ActivityPaneView+Chrome.swift:222-234` | Searching: a search field offers tokens and suggestions as the person types; a placeholder names what is searched. The field's place at the bottom is ruled (`panes.bar.one-filter-and-options-component`) and stays. Proposed with A6, not filed alone |
| A9 | View › Activity has Group by Run and Group by File while the sidebar has Runs and Files: one choice, two names | `App/Menus/FocusedCommands/FocusedCommandButtons+Activity.swift:181-193`, `ActivityPane.swift:32-52` | Decision 23 of the spec made them the Runs and Files tabs; the menu kept the old words. A wording fix inside Step 13.1 |

### 6.3 Proposed layout

The structure (sidebar, tree, Inspector) is the ruled one and is kept. What changes is in the tree and the bars:

```
┌ Activity ─────────────── [ Table | Graph | Visual ] ───────────── Pause All  Stop All ┐
│ ACTIVITY      │ Name                        State             Steps      Time   Cost  │ Inspector
│  Runs      2  │ ▾ Read Register 3           ◌ Running         2 of 5     4m left $0.42│
│  Files        │   ▾ Read                    ◌ Running         12 of 20                │
│  Recipes      │     ▸ p. 13                 ◌ Reading lines   31 of 40                │  ← the running path is open
│ RESOURCES     │       p. 14                 ✗ The model refused the page  [Restart]   │  ← tooltip: the whole reason
│  Cost         │     ▸ 12 done               ✓                             3m    $0.31 │  ← opens to its twelve pages
│  ▸ Where      │   ▸ Modernise               ○ Waiting for Read                        │
│ Archived      │ ▸ Prepare pages             ✓ Done            3 of 3     2m     Free  │
│               │ [Filter  ⌕ state: failed ✕ │ model…                          ]  ⋯     │
└───────────────┴────────────────────────────────────────────────────────────────────────┘

right-click on p. 14:   Restart
                        Show Page
                        Copy Details
                        ───────────
                        (the run's verbs, dimmed with the reason: "Stop applies to the run")

no project open:        ┌──────────────────────────────┐
                        │   No Project Open            │
                        │   Open a project to see its  │
                        │   work.      [Open Project…] │
                        └──────────────────────────────┘
```

### 6.4 Builder steps

| Step | What | Spec line | Issue | Waits for |
|---|---|---|---|---|
| (exist) | The tree to any depth, lazily; the running path opens; a finished level folds | `activity.run.tree-*`, `activity.run.tools-are-rows` | #7330, #7118 | nothing; these fix A1 and A2 and come first |
| 13.1 (new) | A cut reason has its tooltip and Copy Details on the row; a fold row opens; the menu says Runs and Files; no project says so | `activity.pane.cut-reason-is-readable-on-the-row`, `activity.pane.no-project-says-so` | #7330, #6441; U4 to file | nothing: each applies a settled rule |
| 13.2 (new) | A file row's verbs | `activity.pane.file-row-has-its-verbs` | #7330, #7118; U5 to file | question 9 |
| (proposal) | Table / Graph / Visual in the toolbar; the filter field offers its tokens | — | U6 to file | question 8 |

## 7. The Models window

### 7.1 Today (from the code)

Its own window, "Models & Cluster" (`Views/ModelsWindow/ModelsWindowScene.swift:13`), 1100 by 620 by default, at
least 900 by 480, opened from the Window menu (no chord) and from Settings › AI.

```
┌ Models & Cluster ──── Search Online  Add by id or URL…  Inspector  ▶ ⏸ ── [Search models] ┐
│ This Mac  (summary)     │ Name            Where     Size   Memory  Fits here │ Inspector   │
│ MODELS                  │ ▾ Kraken …      This Mac  1.2 GB  …      Yes       │ (a form of  │
│  All Models             │   …                                                │  labelled   │
│  Usable now             │                                                    │  lines)     │
│  Bookmarked             │                                                    │             │
│  Found                  │                                                    │             │
│ LOCAL                   │                                                    │             │
│ SHARED FICHERO PROJECTS │                                                    │             │
│ CLOUD  (a provider each)│                                                    │             │
│ CLUSTERS  Add a Cluster…│                                                    │             │
│ SETUP   Defaults        │                                                    │             │
│         Downloads       │                                                    │             │
│ WORK    Running now     │                                                    │             │
│         Failed today    │                                                    │             │
│ Add Provider            │                                                    │             │
└─────────────────────────┴────────────────────────────────────────────────────┴─────────────┘
```

### 7.2 What is wrong

| # | Finding | Where | HIG or Mac convention |
|---|---|---|---|
| M1 | The window has four names: "Models & Cluster" in the code, "Models and Cluster" in the spec's title, models-and-compute in the spec's file name, "Models & Providers" in the owner's words | `ModelsWindowScene.swift:13` | One thing, one name. Question 10 |
| M2 | Four ways to add, in four places: Search Online and Add by id or URL… in the toolbar, Add a Cluster… in the sidebar's list, Add Provider at the sidebar's foot | `Views/ModelsWindow/ModelsPaneView.swift:73-92,141-147`, `ModelsWindowModel.swift:104-121` | Sidebars and toolbars: one Add (+) control whose menu lists what can be added (Mail's accounts, System Settings' network services). Question 11 |
| M3 | Two searches: a Search Online button and a "Search models" field. The draft of 2026-11-27 already puts one search field in the sidebar that finds local and online (`models.sidebar.search-finds-local-and-online`) | `ModelsPaneView.swift:73-92,371` | Searching: one field, with a scope bar when there is more than one place to search |
| M4 | The sidebar has seven headed groups and a summary; two of them (Work: Running now, Failed today) are Activity's rows shown again | `ModelsWindowModel.swift:16-28,195-203` | Sidebars: few groups, each a place. A filter over the table is a filter, not a sidebar item |
| M5 | **Delete on a downloaded model in Setup › Downloads asks nothing**, while Delete from the table asks "Delete this model?". The same verb on the same thing, two behaviours, and gigabytes to download again | `Views/Settings/AI/LocalModelsSettingsView.swift:94-96`, `ModelsPaneView.swift:45-56` | Alerts: confirm an action that destroys data and cannot be undone. Line below |
| M6 | **Reset All Defaults** is a destructive button with no confirmation and no Undo; it clears every default of every kind of work | `Views/Settings/AI/AISettingsView+Tabs.swift:200-202` | The same. Line below |
| M7 | In the Add by id or URL sheet Cancel has the cancel role and no Esc; the other two sheets of the window answer Esc | `Views/ModelsWindow/ModelsAddByAddressSheet.swift:19` against `Views/Settings/AI/AddClusterSheet.swift:51-66`, `HpcSignInSheet.swift:46-57` | Sheets: Esc cancels, Return takes the default button. Line below |
| M8 | A provider's key saves on Return or when the field loses focus, and says "Key saved". No Save button | `Views/ModelsWindow/Providers/ModelsProviderPage.swift:68-79`, `ModelsProviderAddPage.swift:20-55` | Correct for a settings window (a change applies at once). Kept. What is missing is Test running by itself after a save, so "Key saved" is not read as "key works". Proposal only |
| M9 | A provider can be given a key and have it removed, but cannot be removed from the list | `ModelsProviderPage.swift:28-43` | A list a person adds to has a remove (the − beside the +). Part of question 11 |
| M10 | Failures are red text in the page (a provider that cannot be read, a key that did not save, a default that did not save) | `ModelsPaneView.swift:181-187`, `Views/Settings/AI/AISettingsView.swift:61-66,167` | `affordances.failure.alert-names-what-and-why` (settled 2026-11-28): an action a person started that fails is an alert. A list that cannot load may say so in place. The two saves are owed to that line; added to its list, nothing new to specify |
| M11 | Setup › Defaults is ten groups (Text, Vision, Audio, Video, Small, Medium, Large and three Vision sizes), each a provider pop-up and a model pop-up, then Generation and Prompt | `Views/Settings/AI/AISettingsView+Tabs.swift:38-203` | Twenty pop-ups to scan for one fact per row. A two-column table says it in ten lines. Question 12 |
| M12 | The window is opened from the Window menu with no chord, and its scene removes the commands (`.commandsRemoved()`), for a launch crash recorded in the file | `ModelsWindowScene.swift:20-23`, `FicheroApp.swift:480-483` | Noted only. Whether the Edit menu's Undo, Find and the Delete command reach this window with its commands removed is not known from the code; Step U0's pictures should include the menu bar with this window in front |
| M13 | The toolbar button that shows the Inspector is titled "Inspector" | `ModelsPaneView.swift:73-92` | A toggle's title says what a click does (Show Inspector / Hide Inspector), as the main window's does. A wording fix inside Step 6.4 |

### 7.3 Proposed layout

```
┌ Models & Providers ───────────────  [+▾]  Inspector ── [⌕ Search models                ] ┐
│ MODELS                  │ [ This Mac | My Providers | Online ]     ← the search's scope   │
│  All Models             │ Name            Where     Size   Memory  Fits here │ Inspector │
│  Usable Now             │ ▾ Kraken …      This Mac  1.2 GB  …      Yes       │           │
│  Bookmarked             │                                                    │           │
│ PROVIDERS               │                                                    │           │
│  This Mac               │                                                    │           │
│  Anthropic         ●    │                                                    │           │
│  OpenRouter        ○    │                                                    │           │
│  Shared projects        │                                                    │           │
│ CLUSTERS                │                                                    │           │
│  notebook-corp          │                                                    │           │
│ SETUP                   │                                                    │           │
│  Default Models         │                                                    │           │
│  Downloads              │                                                    │           │
│ [+▾] [−]                │  Filter: ( Running now ) ( Failed today )          │           │
└─────────────────────────┴────────────────────────────────────────────────────┴───────────┘
  [+▾]  Provider…   Model by ID or URL…   Cluster…   Another Mac…

Setup › Default Models, one table:
  Kind of work        Model                         Where
  Text                Claude Sonnet               ▾ Anthropic
  Vision              Kraken (Spanish hands)      ▾ This Mac
  Audio               Not set                     ▾ —
  …
                                                    [Reset All…]   ← asks first, names the count
```

It is the draft of 2026-11-27 (A4 of the spec: search in the sidebar, Providers, Clusters, Default Models and
Downloads each an item) with three additions: one Add control, Work's two items as filters over the table, and
Default Models as one table.

### 7.4 Builder steps

| Step | What | Spec line | Issue | Waits for |
|---|---|---|---|---|
| 6.4 (new) | Delete on Downloads and Reset All Defaults ask first; Esc cancels Add by ID or URL; the Inspector button says Show or Hide | `models.destructive.asks-first-everywhere`, `models.defaults.reset-asks-first`, `models.sheet.esc-cancels` | #6588; U7 to file | nothing: each applies a Mac rule the window already follows elsewhere |
| 6.1 to 6.3 (exist, DRAFT) | Search in the sidebar; the shared layout; Default Models, Downloads and Clusters as items | `models.sidebar.search-finds-local-and-online` and the rest of A4 | #TBD in the spec | the owner's approval of A4 |
| (proposal) | The name; one Add control and a remove; Default Models as one table; Test after a key is saved | — | U8 to file | questions 10 to 12 |

## 8. Issues to file

This lane has no GitHub token, so none is filed. Each new spec line cites the open issue its surface is tracked
under and "file: U<n>" for the one below.

| # | Title | Spec line |
|---|---|---|
| U0 | UX review 2026-12-10: take the seventeen screenshots on the tester GUI host and replace the sketches | this file, section 1 |
| U1 | Inspector: one form of collapsible sections for a line; no nested tabs, no second scroll (after Q26) | `affordances.inspector.one-form-of-sections` |
| U2 | A typed line is never lost: saved on leaving the line, the page, the pane and the window | `affordances.reader.a-typed-line-is-never-lost` |
| U3 | One saving rule for a line: Return and Tab move on, Esc reverts, one editor (after Q27, Q28) | `affordances.reader.one-saving-rule-for-a-line` |
| U4 | Activity: a cut reason has a tooltip and Copy Details; a fold row opens; no project says so; View › Activity says Runs and Files | `activity.pane.cut-reason-is-readable-on-the-row`, `activity.pane.no-project-says-so` |
| U5 | Activity: a file row's verbs (Show Page, Restart, Copy Details) | `activity.pane.file-row-has-its-verbs` |
| U6 | Activity: the view switch in the toolbar; the filter field offers its tokens (after question 8) | — |
| U7 | Models window: Delete and Reset All Defaults ask first; Esc cancels Add by ID or URL; Show / Hide Inspector | `models.destructive.asks-first-everywhere`, `models.defaults.reset-asks-first`, `models.sheet.esc-cancels` |
| U8 | Models window: its one name; one Add control and a remove; Default Models as a table (after questions 10 to 12) | — |
| U9 | Comment on #6492: the Reader already has Compare With ▸ for page results; five compare views to become one (section 5) | the Reader proposal, decisions 10 to 13 |
