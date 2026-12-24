# Accessibility: VoiceOver, keyboard focus, text size, motion and contrast — Design Spec (#8203)

> Milestone: menus-and-commands
> Manual: TBD — an "Accessibility" section for the user manual's Part I once the rotors and pane keys exist (what VoiceOver
> reads on a page, the rotors, Next Pane / Previous Pane, the text-size setting).
>
> **Status: DRAFT.** Written 2026-12-20 from the owner's rulings in #8203 (Tab keeps the native control traversal of Full
> Keyboard Access; panes get their own keys) and two read-only reviews of the code at `origin/integration` (2026-12-19,
> each with a VoiceOver and accessibility section), checked against the code. This file is the home of accessibility;
> the bullets other specs already hold are listed under "Owned elsewhere" and stay where they are.

Legend: **[OK]** built · **[GAP]** decided, not built · **[BROKEN]** the code contradicts the rule ·
**[PROPOSED]** not yet ruled. Paths are under `fichero/fichero/` unless they start with `docs/`, `scripts/` or
`fichero/Tests/`. Line numbers are from 2026-12-20 and drift; the symbol is the anchor.

## Intent

A person who uses VoiceOver, Full Keyboard Access, a larger text size, Reduce Motion or Increase Contrast reaches every
command and reads every page the way a pointer user does. Every control says what it is and what state it is in; the
content a researcher works through (pages, regions, lines, doubtful words, marks, notes) can be walked by rotor; Tab
moves between controls and never leaves a control unreachable; nothing is shown by colour alone; a change that matters
is announced.

## What the code has today (2026-12-20)

Counted over `fichero/fichero` with comment lines excluded (the reviews' counts, spot-checked):

| What | Today |
|---|---|
| `.accessibilityLabel(` | 406 sites in 201 files |
| `.accessibilityValue(` / `.accessibilityHint(` | 19 / 14 sites |
| `.accessibilityRotor(` | none |
| `.accessibilityAddTraits` | 15 sites, against 55 `.onTapGesture` and 236 `.buttonStyle(.plain)` |
| Reduce Motion read | 5 files: `SkeletonPlaceholder.swift`, `FirstRunWindow+Pager.swift`, `StageShowcaseView.swift`, `ImmersiveReaderView.swift`, `ContentView.swift` |
| Increase Contrast, Reduce Transparency, Differentiate Without Colour read | none |
| Fixed font sizes (`.font(.system(size:`) | 72 sites in 49 files; `@ScaledMetric` or `dynamicTypeSize` in 4 files |
| VoiceOver announcements posted | 3 files: `Models/ActivityStore+Announce.swift`, `ContentView.swift`, `FirstRunWindow+Pager.swift` |
| UI tests with `performAccessibilityAudit()` | one file, `KGInspectorCRUDUITests` (one review said none) |

Built and kept: `scripts/check_accessibility.py` holds every icon-only `Button` to a label and its baseline
(`scripts/check_accessibility_known_violations.json`) is empty; `scripts/check_tooltips.py` does the same for toolbar
tooltips; segment shapes on the page are accessibility elements (`Views/Preview/ImageViewer/Regions/ShapeDrawing.swift`);
the graph has a list twin (`fichero/Tests/Unit/general/Views/Library/GraphAccessibleListTests.swift`); the pin entry has
a spoken value (`PaneChromeMenu.swift`); the shared filter field uses `.body` text (`Views/Components/PaneFilterField.swift`).

## Names and values

Every control's label is its command's title (the same words as the menu bar, `ui/menus-and-commands.md`), and a control
that has a state says it as its value. The contract, from the second review's table:

| Control | Label | Value |
|---|---|---|
| Sidebar, Chat, Inspector (toolbar toggles) | Sidebar / Chat / Inspector | Shown / Hidden |
| Filter field | Filter Items | its text |
| Filter options | Filter Options | "3 active filters" |
| Metadata control | Displayed Metadata | "Date, Author, Tags" |
| Workspace switch | Workspace | the workspace's name |
| Pane menu | "<Pane> Pane Options" | "Pinned, following Source" |
| Page navigator | Page | "7 of 42" |
| Word confidence overlay | Word Confidence | Shown / Hidden |
| Zoom | Zoom | "125%" |
| A markup tool (Draw Region, Select, …) | the tool's title | Selected when armed, and the selected trait |
| A segment on the page | "Line 12 of 31: <the reading>" | its region, hand and doubt |
| An empty pane | the pane's name | what would fill it (`panes.empty-state.blank`) |

## Behaviors

- `accessibility.labels-and-values-follow-the-contract` — **[GAP]** (#8203) every control in the table above has the
  label and value its row gives, and a control with a state (shown, armed, pinned, filtered) says it as its value, not by
  tint alone. Acceptance: a unit test renders each control in both states and reads the label and value it names.
  *Test:* `AccessibilityContractTests.swift` (not yet written).
- `accessibility.segment-says-its-reading` — **[GAP]** (#8203) a segment on the page is announced by its kind, its place
  and its reading ("Line 12 of 31: <the reading>"), with region, hand and doubt as its value. Today every element's label
  is its kind alone (`ShapeDrawing.swift`, `setAccessibilityLabel(kind.capitalized)`), so every line reads "Line, group".
  Acceptance: the element for line 12 of a 31-line page has that label and the reading. *Test:*
  `SegmentAccessibilityElementTests.swift` (not yet written).
- `accessibility.rotors` — **[GAP]** (#8203) a page offers rotors for its regions, lines, doubtful words, marks and
  notes; a document for its pages; the Items list for its folders and documents; a search for its matches. Today there
  is no `.accessibilityRotor` in the app. The Reader's paragraph rotor is `reader.voiceover-paragraphs`; paragraphs and
  marks come first (the second review: they carry the research work). Acceptance: with VoiceOver on a transcribed page,
  the rotor lists Lines, Doubtful Words and Marks and choosing an entry moves the VoiceOver cursor and the selection to it.
  *Test:* `PageRotorTests.swift` (not yet written).
- `accessibility.canvases-have-a-list-twin` — **[GAP]** (#8203) the 2D canvas, the 3D Space view and the workflow canvas
  each give VoiceOver an outline of what they draw (`.accessibilityRepresentation`), as the graph's list twin does, and a
  workflow connection can be made without a drag (an accessibility action on the node). Today the canvas folder
  (`Views/Library/ViewModes/Canvas`) labels its buttons only and the workflow canvas has one label. Acceptance: VoiceOver
  on each canvas reads its items in order, and a test connects two workflow nodes through the action. *Test:*
  `CanvasAccessibleListTests.swift` (not yet written).
- `accessibility.tap-targets-are-buttons` — **[GAP]** (#8203) a view that acts on a tap is a `Button`, or carries the
  button trait and is focusable, so VoiceOver and Full Keyboard Access reach it. Today 55 `.onTapGesture` sites act on a
  tap and 15 sites add a trait; `scripts/check_accessibility.py` reads `Button`s only. The look of those sites is
  `affordances.look.clickable-looks-clickable` (`ui/affordances-and-commands.md`). Acceptance: the guard counts
  `.onTapGesture` sites with no button trait against a baseline that only falls. *Test:* `test_check_accessibility.py`
  (the new case not yet written).
- `accessibility.no-invisible-controls` — **[GAP]** (#8203) no control in the accessibility tree is invisible or
  untitled. Today Leave Focus is an `opacity(0)` button that answers Esc
  (`Views/Shell/ContentView/Layout/ContentView+RootLayout.swift`), and the Set Up pager has empty-title buttons
  (`Views/Onboarding/FirstRun/FirstRunWindow+Pager.swift`). Leave Focus becomes a View › Pane ▸ item with Esc
  (`ui/keyboard-shortcuts.md`, "Focused pane"). Acceptance: the accessibility audit finds no element with an empty label
  in a focused pane or in Set Up. *Test:* `AccessibilityAuditUITests.swift` (not yet written).
- `accessibility.tab-is-control-traversal` — **[GAP]** (#8203, owner ruling) Tab and Shift-Tab move keyboard focus
  between controls, as Full Keyboard Access does in every Mac app; they never move between panes. Today the root view
  takes Tab whenever no text field is editing and cycles panes with it (`Views/Shell/ContentView/ContentView.swift`,
  `cyclePaneFocus`), so a focused button cannot Tab to the next control. The outline's Tab indent
  (`Views/Components/ReadingOrderList.swift`, #6476) stays, and only while a row of an editable outline is selected.
  Pane movement is Next Pane / Previous Pane (`shortcuts.pane-navigation-keys`). Acceptance: with Full Keyboard Access
  on, Tab from a pane's first button reaches its next control and every control of the pane in turn. *Test:*
  `PaneFocusOrderTests.swift` (not yet written).
- `accessibility.focus-lands-somewhere-visible` — **[GAP]** (#8203) when a sheet closes, a pane closes or hides, or a
  focused pane leaves focus, keyboard focus moves to a fixed visible place: the control that opened the sheet, else the
  pane that was before it in reading order (sidebar, Items, Source, Reader, Inspector). Acceptance: closing the focused
  pane leaves focus on the pane before it, never on nothing. *Test:* `PaneFocusOrderTests.swift` (not yet written).
- `accessibility.chords-leave-voiceover-keys` — **[PROPOSED]** (#8203) no chord is ⌃⌥ plus a key, because ⌃⌥ is the
  VoiceOver modifier and VoiceOver takes those keys while it runs. Today the first nine region types are ⌃⌥1 to ⌃⌥9
  (`Views/Components/SegmentAttributeMenu.swift`, `segment-editor.type-by-key`). Check with VoiceOver on before ruling;
  the chord table is `ui/keyboard-shortcuts.md`. Acceptance: the uniqueness test refuses a ⌃⌥ chord. *Test:*
  `MenuShortcutUniquenessTests` (the new case not yet written).
- `accessibility.text-follows-the-size-setting` — **[GAP]** (#8203) text is drawn in semantic styles that follow the
  system text size and the app's own font scale; a fixed point size is used only for a glyph drawn to a measured frame,
  with a comment saying why. Today 72 sites in 49 files fix a size, most in the Workflow bar
  (`Views/Shell/Toolbar/WorkflowStepsDisclosure.swift` has six). At the largest sizes a bar's controls wrap or move into
  its overflow menu; none disappears. Extends `shell.dynamic-type`. Acceptance: a guard counts `.font(.system(size:`
  against a baseline that only falls. *Test:* `test_check_fixed_font_sizes.py` (not yet written).
- `accessibility.reduce-motion` — **[GAP]** (#8203) with Reduce Motion on, nothing repeats or slides: pulses, spinners
  drawn as animation, symbol effects and pane show and hide become a fade or nothing. Today five files read the setting;
  the sidebar row pulse (`Views/Sidebar/ItemRow/SidebarRowLabelCore.swift`), the run trace
  (`Views/Activity/Trace/RunTraceView.swift`), the workflow node (`Views/Workflow/Nodes/WorkflowNodeView.swift`), two
  `.symbolEffect(.pulse)` sites and pane show and hide (`Views/Shell/ContentView/ContentView+PaneToggleMenu.swift`,
  `withAnimation(FrameAnimation.snappy)`) do not. Extends `shell.system-accessibility-settings`. Acceptance: every
  `withAnimation`, `.animation(` and `.symbolEffect(` site reads the setting or goes through one motion helper that
  does; a guard counts the rest against a baseline that only falls. *Test:* `test_check_reduce_motion.py` (not yet
  written).
- `accessibility.never-colour-alone` — **[GAP]** (#8203) a state shown by colour is also shown by shape, a word, a
  checkmark or the selected trait, and with Differentiate Without Colour on the shape is always drawn. Today an armed
  markup tool is accent tint only (`Views/Shell/PaneHead/PreviewMarkupToolsRow.swift`, the tool button's
  `foregroundStyle`), as are the Dataset filters (`Views/Library/ViewModes/Dataset/DatasetFilterCluster.swift`) and the
  zoom-controls button (`Views/Shell/PaneHead/PreviewHeadControls.swift`). The toggles' glyphs and tooltips are
  `affordances.states.every-state-is-labelled`; this bullet adds the spoken state and the system setting. Acceptance: each of these sites gives the
  selected trait or a value when on, and draws a filled or badged symbol. *Test:* `AccessibilityContractTests.swift`
  (not yet written).
- `accessibility.increase-contrast` — **[GAP]** (#8203) with Increase Contrast on, custom fills, borders, selection
  colours and low-opacity text reach the system's contrast (secondary text becomes primary, hairlines become borders).
  Today no view reads `colorSchemeContrast`; about 294 sites draw text or glyphs in tertiary, grey or opacity 0.1 to 0.4.
  Extends `shell.system-accessibility-settings`. Acceptance: a snapshot of the Source head, the Items list and the
  Inspector with Increase Contrast on shows no text below the system's secondary colour. *Test:*
  `IncreaseContrastSnapshotTests.swift` (not yet written).
- `accessibility.changes-are-announced` — **[GAP]** (#8203) a change a person waits for or did not cause is announced:
  a run finishing or failing, an import ending, an undo refused, a filter that empties a list ("No matching items"), a
  page change on the iPhone (`ios.item.voiceover-reaches-every-page`). One helper posts every announcement (today three
  files post them, one of them `Models/ActivityStore+Announce.swift`). Acceptance: each of these events calls the helper
  with its sentence, proven by a recording stand-in. *Test:* `AccessibilityAnnouncementTests.swift` (not yet written).
- `accessibility.empty-states-differ` — **[GAP]** (#8203) a pane with nothing selected stays blank with its spoken
  explanation (`panes.empty-state.blank`); every other empty state says what happened and offers its action: an empty
  new project (Import…), a filter with no matches (No Matching Items, Clear Filters), a search with no results, loading
  (progress), a lost connection (Retry), a missing original (Locate Originals…), a needed permission (Grant Access…), a
  failed operation (the error and its recovery). Acceptance: each state is a distinct view whose label names it. *Test:*
  `PaneEmptyStateKindsTests.swift` (not yet written).
- `accessibility.settings-controls-are-named` — **[GAP]** (#8203) every Settings control has a label a person hears and
  the order VoiceOver reads matches the order on screen. Today Settings has 77 files and 22 labels; step 2.3 of
  `ui/settings-window.md` (#7403) gives controls identifiers, which a test presses but VoiceOver does not read.
  Acceptance: the accessibility audit on each Settings pane finds no unlabelled control. *Test:*
  `AccessibilityAuditUITests.swift` (not yet written).
- `accessibility.every-ui-flow-ends-with-an-audit` — **[GAP]** (#8203) every UI test flow ends with
  `performAccessibilityAudit()`, as `KGInspectorCRUDUITests` already does, so a missing label, a clipped text or a low
  contrast fails a test. Acceptance: a guard lists UI test classes with no audit call against a baseline that only falls.
  *Test:* `test_check_ui_tests_audit.py` (not yet written).

## Owned elsewhere (not repeated here)

| Bullet | Spec | What it holds |
|---|---|---|
| `shell.accessibility-labels` | `ui/panes-workspaces.md` | every control labelled, with traits and grouping (#3691) |
| `shell.dynamic-type` | `ui/panes-workspaces.md` | text follows the system size (#3694); `accessibility.text-follows-the-size-setting` extends it |
| `shell.system-accessibility-settings` | `ui/panes-workspaces.md` | Reduce Motion and Increase Contrast (#3695); its "only two views" is stale, five read Reduce Motion |
| `panes.empty-state.blank` | `ui/panes-workspaces.md` | the blank empty pane with its spoken label |
| `reader.voiceover-paragraphs`, `reader.voiceover-paragraph-to-note` | `ui/reader-view.md` | the Reader's paragraph rotor and the paragraph-to-note action |
| `reader.keyboard.navigate-without-mouse` | `ui/reader-view.md` | keys inside the Reader's web content |
| `ios.item.voiceover-reaches-every-page`, `ios.a11y.rows-say-what-a-tap-does` | `ui/iphone-ipad.md` | iPhone page traversal and row words |
| `shortcuts.pane-navigation-keys` | `ui/keyboard-shortcuts.md` | Next Pane / Previous Pane, the keys that replace Tab |
| `affordances.look.clickable-looks-clickable` | `ui/affordances-and-commands.md` | how a plain button looks clickable |
| `affordances.states.every-state-is-labelled` | `ui/affordances-and-commands.md` | a state shown by glyph or text, never tint alone |

## What the person sees

- **Where it opens:** in every window, menu, pane, toolbar and sheet of the app, read by VoiceOver, reached with Full
  Keyboard Access and drawn at the Accessibility settings' text size, motion and contrast. There is no window of its own.
- **Empty:** an empty pane says why it is empty, and the reason is read aloud (`accessibility.empty-states-differ`).
- **Loading:** a pane that is loading says so to VoiceOver and announces when it is done
  (`accessibility.changes-are-announced`).
- **Error:** an error a person did not ask for is announced, not shown only in colour or only in the log
  (`accessibility.changes-are-announced`, `accessibility.never-colour-alone`).
- **Acceptance:** each main surface passes `performAccessibilityAudit()` with no issue outside its shrinking known-issues
  list (`accessibility.every-ui-flow-ends-with-an-audit`).

## Build order

The accessibility step is in the build order (the GitHub Project's milestones; snapshot `milestones.txt`), section "Mac interface quality (#8203)": the Tab ruling and pane keys
first (they change what every keyboard user does), then the contract table and the segment label, then rotors, then
motion, contrast and text size behind their counting guards.
