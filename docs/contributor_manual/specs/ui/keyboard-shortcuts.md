# Keyboard shortcuts: the one chord table — Design Spec (#8203)

> Milestone: menus-and-commands
> Manual: `docs/reference_manual/3-appendix-c-keyboard-shortcuts.md` (the reference appendix; rewritten from this table
> on 2026-12-20; generated from it once `shortcuts.manual-appendix-is-the-table` is built).
>
> **Status: DRAFT.** Written 2026-12-20 from two read-only reviews of the code at `origin/integration` (2026-12-19: a
> full shortcut table and an independent shortcut inventory), checked against the code, and from the owner's rulings in
> #8203 and of 2026-11-08 (`ui/menus-and-commands.md`, review section 4, "DECIDED 2026-11-08 15:45 (owner): the audit
> is accepted in full"). This file is the home of every chord; the menus spec keeps the menu bar and the command table
> and points here for chords.

Legend: **[OK]** the code has the decided chord · **[GAP]** decided, the code still has the old chord or none ·
**[BROKEN]** two commands hold one chord · **[PROPOSED]** not yet ruled. Paths are under `fichero/fichero/` unless they
start with `docs/`, `scripts/` or `fichero/Tests/`. Line numbers are from 2026-12-20 and drift; the symbol is the anchor.

## Intent

A Mac user presses the chord they already know and gets what every Mac app gives them; Fichero's own commands take
chords that follow a family, or none. Every chord the app answers is one row of one table, minted once, shown in the
menu bar, and the manual's appendix is that table.

## The owner's rules

1. **Standard Mac shortcuts always win** (#8203; 2026-11-08: "standard Mac chords; never repurpose a standard one; new
   chords follow the pattern"). A chord in Apple's standard table (HIG, Keyboards) is used only for its standard
   meaning. A tool or an app command that holds one loses it.
2. **Tools get free chords or none** (#8203). A markup or shape tool takes a chord from the ⌥⌘ tool family only where
   that chord is free in Apple's table and in this one; otherwise it has a single-letter key on its bar (the Editing
   bar's tool keys) and no menu chord.
3. **Find** (#8203, supersedes the 2026-11-30 note in `ui/search.md`, question 2): ⌘F finds or filters in the focused
   pane; ⌥⌘F goes to the project search; Edit › Find ▸ is the standard submenu (Find… ⌘F, Find Next ⌘G, Find Previous
   ⇧⌘G, Use Selection for Find ⌘E).
4. **Keyboard focus** (#8203): Tab keeps the native control traversal of Full Keyboard Access; moving between panes has
   its own keys (View › Pane ▸ Next Pane / Previous Pane), never Tab.

## Families

| Family | Meaning | Examples |
|---|---|---|
| ⌘ letter | Apple's standard commands only | ⌘N ⌘O ⌘W ⌘S ⌘Z ⌘X ⌘C ⌘V ⌘A ⌘F ⌘G ⌘E ⌘, ⌘[ ⌘] ⌘⌫ |
| ⌘ digit | how the Items list looks | ⌘1 to ⌘6 |
| ⌘0 ⌘9 ⌘+ ⌘− | page zoom | Actual Size, Zoom to Fit, Zoom In, Zoom Out |
| ⌃⌘ letter or digit | view state: sidebar mode, Source position, pane focus | ⌃⌘1, ⌃⌘J, ⌃⌘B, ⌃⌘H, ⌃⌘R |
| ⌃⌥⌘ digit | Add View in the Source pane | ⌃⌥⌘1 to ⌃⌥⌘8 |
| ⌥⌘ digit | windows and workspaces | ⌥⌘1 to ⌥⌘5 workspaces, ⌥⌘9 Models & Providers, ⌥⌘0 Activity |
| ⌥⌘ letter | Segments ▸ verbs and the markup tools, where free | ⌥⌘J Join, ⌥⌘B Convert to Box, ⌥⌘S Split, ⌥⌘G Group |
| ⌃⌘ / ⌥⌘ brackets | magnifier and loupe zoom | ⌥⌘[ ⌥⌘], ⌃⌘[ ⌃⌘] |
| ⌃ variant of a standard | the standard's pattern for a Fichero object | ⌃⌘N New Chat, ⌃⌘G Next Doubtful Word |

## Reserved: Apple's standard chords

A chord in this list is held only by the command named, or by nothing in Fichero (the system or AppKit owns it). The
uniqueness test reads this list (`shortcuts.standard-chords-reserved`).

| Chord | Standard meaning | Fichero holder |
|---|---|---|
| ⌘W, ⌥⌘W, ⇧⌘W | Close, Close All, close a file and its windows | system only |
| ⌘M, ⌥⌘M | Minimize, Minimize All | system only |
| ⌘H, ⌥⌘H | Hide, Hide Others | system only |
| ⌘` , ⇧⌘` | next, previous window | system only |
| ⌘G, ⇧⌘G, ⌘E | Find Next, Find Previous, Use Selection for Find | Edit › Find ▸ |
| ⌘F, ⌥⌘F | Find, jump to the search field | Edit › Find ▸ (rule 3) |
| ⌘I | Get Info | none today (reserved for a future Get Info) |
| ⌥⌘I | Show Inspector | View › Show / Hide Inspector |
| ⌘J | Show View Options (Finder), Jump to Selection (editors) | none |
| ⇧⌘A | Deselect All | none |
| ⌘P, ⇧⌘P | Print, Page Setup | none |
| ⌘S, ⇧⌘S | Save, Save As | Save Project As… holds ⇧⌘S |
| ⌘T, ⌥⌘T | New Tab / Show Fonts, Show or Hide Toolbar | File › New Tab, Format; View › Show / Hide Toolbar |
| ⌥⌘V | Paste Style (⌥⇧⌘V Paste and Match Style) | none |
| ⌃⌘F | Enter Full Screen | system only |
| ⌃⌘S | Show or Hide the sidebar | View › Show / Hide Sidebar |
| ⌃⌘D, ⌃⌘Space, ⌃⌘Q, ⇧⌘/ | Look Up, Emoji & Symbols, Lock Screen, Help search | system only |
| ⌘[ , ⌘] | Back, Forward | Go › Back / Forward |
| ⌘⌫ | Delete / Move to Trash | Edit › Delete |

## The table: menu bar

"Today" is the code on 2026-12-20; "Decided" is the owner's chord. A row whose two chords are equal is [OK].

| Menu | Command | Today | Decided | State | Where (today) |
|---|---|---|---|---|---|
| Fichero | Settings… | ⌘, | ⌘, | [OK] | system |
| File | New Window | ⌘N | ⌘N | [OK] | `App/Menus/FileMenuCommands.swift:148` |
| File | New Tab | ⌘T | ⌘T | [OK] | `FileMenuCommands.swift:163` |
| File | Duplicate Window | ⇧⌘T | none | [GAP] | `FileMenuCommands.swift:173` |
| File | New Folder | ⇧⌘N | ⇧⌘N | [OK] | `FocusedCommandButtons+SidebarActions.swift:19` |
| File | Open… | ⌘O | ⌘O | [OK] | `FileMenuCommands.swift:67` |
| File | Open in New Tab / Open in New Window | ⌥⌘O / ⌥⇧⌘O | same | [OK] | `+SidebarActions.swift:71`, `:88` |
| File | Close Project | ⌃⌘W | ⌃⌘W | [OK] | `FileMenuCommands.swift:125` |
| File | Save Project As… | ⇧⌘S | ⇧⌘S | [OK] | `FileMenuCommands.swift:214` |
| File › Import | Link Files… / Copy Files… / Move Files… | ⌘I / ⌥⌘I / ⇧⌘I | none | [GAP] | `+SidebarActions.swift:42`, `:48`, `:54` |
| File › Export | Export a Copy… | none | ⇧⌘E | [GAP] | 11-08 table |
| Edit | Undo / Redo | ⌘Z / ⇧⌘Z | same | [OK] | `FocusedCommandButtons+UndoNavigation.swift:49`, `:111` |
| Edit | Select All | ⌘A | ⌘A | [OK] | `App/Menus/UndoRouting.swift:229` |
| Edit | Rename | ↩ on a focused row | same | [OK] | `ItemVerbs/FocusedCommandButtons+ItemVerbs.swift:301` |
| Edit | Delete | ⌘⌫, minted twice | ⌘⌫, minted once | [BROKEN] | `FicheroApp.swift:517`, `Views/Sidebar/ItemRow/SidebarItemContextMenu.swift:54` |
| Edit | Make Alias | none | ⌃⌘A | [GAP] | 11-08 table |
| Edit › Find | Find… (the focused pane's find or filter) | ⌘F on a hidden `Button("")` | ⌘F on a menu item | [GAP] | `Views/Library/LibraryView+Body.swift:209-214` |
| Edit › Find | Find Next / Find Previous | none | ⌘G / ⇧⌘G | [GAP] | |
| Edit › Find | Use Selection for Find | none | ⌘E | [GAP] | |
| Edit › Find | Search the Project | none (⌥⌘F is Find in Page) | ⌥⌘F | [GAP] | `App/Menus/ViewMenuPaneSections.swift:306`, `:312` |
| Edit › Segments | Select All Segments | none | ⌥⌘A outside the Reader (⌘A inside) | [GAP] | `SegmentMenuCommands.swift:102` |
| Edit › Segments | Select Same Kind | ⇧⌘A | none | [GAP] | `SegmentMenuCommands.swift:105` |
| Edit › Segments | Duplicate | ⌘D | ⌘D (one Duplicate for items and segments) | [OK] | `SegmentMenuCommands.swift:116` |
| Edit › Segments | Join | ⌥⌘J | ⌥⌘J | [OK] | `SegmentMenuCommands.swift:126` |
| Edit › Segments | Join Lines in the Same Row | ⌥⇧⌘J | ⌥⇧⌘J | [OK] | `SegmentMenuCommands.swift:129` |
| Edit › Segments | Split Line at Point (Split…) | ⇧⌘K | ⌥⌘S | [GAP] | `SegmentMenuCommands.swift:138` |
| Edit › Segments | Convert to Box | ⌥⌘B | ⌥⌘B | [OK] | `SegmentMenuCommands.swift:144` |
| Edit › Segments | Make Region from Lines (Group) / Ungroup | ⌘G / none | ⌥⌘G / ⌥⇧⌘G | [GAP] | `SegmentMenuCommands.swift:158` |
| Edit › Segments | Cut Words | ⇧⌘W | none | [GAP] | `SegmentMenuCommands.swift:167` |
| Edit › Segments › Hand | Attribute to Last Hand | ⌃⌘H | none | [BROKEN] | `SegmentMenuCommands.swift:179` (Hide Source holds ⌃⌘H) |
| Edit › Segments | Mark Unclear | none | ⇧⌘U | [PROPOSED] | 11-08 table, `source/segment-editor-crud.md` Step 1.19 |
| View | as Icons … as Space | ⌘1 to ⌘6 | ⌘1 to ⌘6 | [OK] | `App/Menus/ViewMenuLayoutSections.swift:101-141` |
| View | Show / Hide Sidebar | none | ⌃⌘S | [GAP] | |
| View | Show / Hide Inspector | ⌃⌘I | ⌥⌘I | [GAP] | `ViewMenuPaneSections.swift:20` |
| View | Show / Hide Toolbar | ⌥⌘T | ⌥⌘T | [OK] | system |
| View | Show / Hide Workflow Bar | ⌥⇧⌘W | none | [GAP] | `ViewMenuPaneSections.swift:340` |
| View › Sidebar | Items, Chat, Workflows, Automation | ⌃⌘1, ⌃⌘3, ⌃⌘4, ⌃⌘5 | ⌃⌘1 to ⌃⌘4, no hole | [PROPOSED] | `App/Menus/ViewMenuCommands.swift:158-200`, `App/ViewModeTypes.swift:45-51` |
| View | Show / Hide Items | ⇧⌘G | none (⇧⌘G is Find Previous) | [GAP] | `ViewMenuPaneSections.swift:45` |
| View › Source | at the Side / at the Bottom / Hidden | ⌃⌘J / ⌃⌘B / ⌃⌘H | same | [OK] | `App/Menus/ViewMenuSortAndModeSections.swift:121`, `:133`, `:145` |
| View › Source › Add View | Transcript … Related | ⌃⌥⌘1 to ⌃⌥⌘8 | same | [OK] | `Views/Reader/Knowledge/DocumentKGSurfaceTypes.swift:122-131` |
| View › Pane | Focus on Pane / Leave Focus | ⌃⌘R (Esc leaves) | ⌃⌘R, one name | [OK] | `ViewMenuPaneSections.swift:78` |
| View › Pane | Next Pane / Previous Pane | Tab (outside text fields) | ⌥⌘` / ⌥⇧⌘` | [GAP] | `Views/Shell/ContentView/ContentView.swift:645-659` |
| View › Workspaces | the five built-ins | ⌥⌘1 to ⌥⌘5 | same | [OK] | `ViewMenuPaneSections.swift:134-138` |
| View › Canvas | Zoom to Fit | ⌘9 | none (Page › Zoom to Fit serves the canvas) | [GAP] | `App/Menus/CanvasMenuCommands.swift:36` |
| View › Canvas | Jump Back / Forward | ⌘[ / ⌘] | merged into Go › Back / Forward | [GAP] | `CanvasMenuCommands.swift:42`, `:48` |
| Go | Back / Forward | ⌘' / ⇧⌘' | ⌘[ / ⌘] | [GAP] | `+UndoNavigation.swift:15`, `:28` |
| Go | Enclosing Folder (today "Go Up") | none | ⌘↑ | [GAP] | `ViewMenuPaneSections.swift:204` |
| Page | Next / Previous Doubtful Word | ⌃⌘G / ⌃⇧⌘G | same | [OK] | `FocusedCommands/DoubtfulWordCommands.swift:21`, `:24` |
| Page › Zoom | Actual Size, Zoom to Fit, Zoom In, Zoom Out | ⌘0, ⌘9, ⌘+, ⌘− | same, ⌘+ spelled one way app-wide | [OK] | `App/Menus/ImagePreviewMenuCommands.swift:56`, `:76`, `:82`, `:88` |
| Page › Magnifier | Show / Hide Magnifier | ⇧⌘M | ⇧⌘M | [OK] | `ImagePreviewMenuCommands.swift:107` |
| Page › Magnifier | Lock Magnifier | ⌥⌘M | none (⌥⌘M is Minimize All) | [GAP] | `ImagePreviewMenuCommands.swift:121` |
| Page › Magnifier | Zoom In / Out | ⌥⌘] / ⌥⌘[ | same | [OK] | `ImagePreviewMenuCommands.swift:128`, `:135` |
| Page › Loupe | Show / Hide Loupe / Lock Loupe | ⌥⌘L / ⇧⌘L | same | [OK] | `ImagePreviewMenuCommands.swift:154`, `:168` |
| Page › Loupe | Zoom In / Out | ⌃⌘] / ⌃⌘[ | same | [OK] | `ImagePreviewMenuCommands.swift:175`, `:182` |
| Page | Show / Hide Zoom Controls | ⌥⌘E on the Source head button | ⌥⌘E on a menu item | [PROPOSED] | `Views/Shell/PaneHead/PreviewHeadControls.swift:161` |
| Page | Rotate Left / Rotate Right | ⌘L / ⌘R | ⌥⌘← / ⌥⌘→ | [GAP] | `FocusedCommands/RotateImageCommands.swift:32`, `:35` |
| Page | Run Step… | ⌥⌘P | ⌥⌘P | [OK] | `FocusedCommands/RunSheet/FocusedRunSheetButton.swift:12` |
| Project | Start | ⇧⌘↩ | ⇧⌘↩ | [OK] | `FocusedCommandButtons+Recipe.swift:121` |
| Project | Run the Recipe on This Item / Run Again | none | ⌥⌘R / ⌥⇧⌘R | [GAP] | 11-08 table, #6411, #6437 |
| Project | Find the Documents | ⇧⌘D | none | [GAP] | `FocusedCommandButtons+Recipe.swift:333` |
| Project › Workflows | Run Workflow on Selection… | ⇧⌘R | none | [GAP] | `FocusedCommandButtons+Workflow.swift:13` |
| Project › Workflows | New Workflow | ⌃⇧⌘N | ⌃⇧⌘N | [OK] | `FocusedCommandButtons+CreationActions.swift:27` |
| Project › Chat | New Chat | ⌃⌘N | ⌃⌘N | [OK] | `FocusedCommandButtons+CreationActions.swift:14` |
| Window | Activity | ⌥⌘0 | ⌥⌘0 | [OK] | `FicheroApp.swift:694` |
| Window | Models & Providers | ⌥⌘9 | ⌥⌘9 | [OK] | `Views/ModelsWindow/ModelsWindowModel.swift:13-14` |
| View | Enter / Exit Full Screen | ⌃⌘F | ⌃⌘F | [OK] | system |

## The table: chords on a control, not in a menu

| Where | Command | Today | Decided | State | Where (today) |
|---|---|---|---|---|---|
| Source tools | Select Text | ⌥⌘U | ⌥⌘U | [OK] | `Views/Shell/PaneHead/PreviewMarkupToolsRow.swift:53` |
| Source tools | Select | ⌥⌘V (tooltip "⌘⌥V") | none, tool key V | [GAP] | `PreviewMarkupToolsRow.swift:68` |
| Source tools | Select Words | ⌥⌘W | none, tool key W | [GAP] | `PreviewMarkupToolsRow.swift:83` |
| Source tools | Shape, Star, Check, Note | ⌥⌘R, ⌥⌘S, ⌥⌘K, ⌥⌘N | none: ⌥⌘S is Split's and ⌥⌘R Run the Recipe's; tool keys only | [GAP] | `PreviewMarkupToolsRow.swift:102`, `:143`, `:157`, `:249` |
| Source tools | the (g) tool | ⌥⌘G | none: ⌥⌘G is Group's | [GAP] | `PreviewMarkupToolsRow.swift:124` |
| Source tools | Highlight | ⌥⌘Y | ⌥⌘Y | [OK] | `PreviewMarkupToolsRow.swift:296` |
| Source tools | Join (button) | tooltip says ⌘J and "Page › Segments" | tooltip says ⌥⌘J, Edit › Segments, from the command | [GAP] | `PreviewMarkupToolsRow.swift:226-227` |
| Source tools | New Line | ⌥⇧⌘L | none (the tool key L makes a line) | [GAP] | `PreviewMarkupToolsRow+Shapes.swift:42` |
| Segment menu | type 1 to 9 | ⌃⌥1 to ⌃⌥9 | same; check against VoiceOver's ⌃⌥ keys on screen | [PROPOSED] | `Views/Components/SegmentAttributeMenu.swift:60` |
| Correct This Line | zoom out / in | ⌘− / ⌘= | ⌘− / ⌘+ (one spelling) | [GAP] | `Views/Segments/CorrectThisLine.swift:157`, `:160` |
| SPARQL Console | Run | ⌘↩ | ⌘↩ | [OK] | `Views/SPARQLConsole/SPARQLConsoleView.swift:89` |
| Set Up pager | previous / next | ⌘[ / ⌘] on empty-title buttons | same, inside its own window, buttons named | [GAP] | `Views/Onboarding/FirstRun/FirstRunWindow+Pager.swift:83-84` |
| Focused pane | Leave Focus | Esc on an `opacity(0)` button | Esc, and View › Pane ▸ Leave Focus | [GAP] | `Views/Shell/ContentView/Layout/ContentView+RootLayout.swift:152-153` |
| Reader order list | move rows | ⌥⌘↑ ↓ ⇞ ⇟ | same, while the list has focus | [OK] | `Views/Components/ReadingOrderList.swift` |

The 114 `onKeyPress` / `onMoveCommand` / `onDeleteCommand` handlers in views (arrow keys, ⌫, Return, Space on a focused
list or canvas) are not chords and are not in this table; they follow the platform's meaning of the key.

## Behaviors

- `shortcuts.one-table` — **[GAP]** (#8203) every chord the app answers, in a menu or on a control, is one row of this
  table: menu, command, chord, home file. A chord added in code without a row, or a row whose chord the code does not
  mint, fails the test. Acceptance: the table's chords equal the chords the source mints. *Test:* `ShortcutTableTests.swift`
  (not yet written; reads the command table of `menus.one-command-table` once it exists).
- `shortcuts.minted-once` — **[BROKEN]** (#8203) a chord is minted by one command. Today ⌃⌘H is both View › Source ›
  Hidden and Edit › Segments › Hand › Attribute to Last Hand, and ⌘⌫ is minted twice for Delete. The uniqueness scan
  misses the first because it reads the View menu's ⌃⌘ chords from two named files and the Source chords moved to a
  third, and it reads the `PreviewModeButton`, `SidebarModeButton`, `LibraryLayoutButton` and `toolButton` indirections
  and the data-minted chords (`SidebarMode.shortcutNumber`, `KGSurfaceTab.representationShortcut`,
  `BuiltInWorkspaceLayout.defaultSlot`, `ModelsWindowModel.menuShortcutKey`) wrongly or not at all. Acceptance: the
  scan reads every file under `App/` and `Views/`, resolves the four button types and the data-minted chords, and fails
  on ⌃⌘H until Attribute to Last Hand loses it. *Test:* `ShortcutScanCoverageTests.swift` (not yet written; inline
  sources for each indirection, a chord minted in an unlisted file is found, the scan count above a floor).
- `shortcuts.standard-chords-reserved` — **[GAP]** (#8203) the uniqueness test's reserved list is the table "Reserved:
  Apple's standard chords" above, each entry naming the one command allowed to hold it or none. Offenders today:
  ⌥⌘M, ⌥⌘W, ⇧⌘W, ⌘G, ⇧⌘G, ⇧⌘A, ⌘I, ⌥⌘I (held by Copy Files…, not the Inspector), ⌥⌘V, ⌘L, ⌘R. Acceptance: none of
  them is held by anything but its named holder. *Test:* `ReservedChordTableTests.swift` (not yet written; the table as
  a value and the scan against it).
- `shortcuts.decided-chords-built` — **[GAP]** (#8203; 2026-11-08 audit) every [GAP] row of the menu-bar table is built
  in one commit (`ui/menus-and-commands.md` Step 2.3), and the two tests that pin the old chords follow the decision:
  `MenuShortcutUniquenessTests.pageMenuChordsAreUnique` (pins ⌘L / ⌘R) and `projectMenuChordsAreUnique` (pins ⇧⌘D).
  Acceptance: Rotate is ⌥⌘← / ⌥⌘→, the Inspector ⌥⌘I, Back ⌘[, Import and Find the Documents have no chord. *Test:*
  `DecidedChordsTests.swift` (not yet written; one case per changed row).
- `shortcuts.find-submenu` — **[GAP]** (#8203) Edit › Find ▸ holds Find… ⌘F (the focused pane: find in the page in
  Source and Reader, the filter field in Items), Find Next ⌘G, Find Previous ⇧⌘G, Use Selection for Find ⌘E and Search
  the Project ⌥⌘F; the hidden ⌘F button goes; Make Region from Lines leaves ⌘G and the Items pane leaves ⇧⌘G.
  Acceptance: ⌘F and ⌥⌘F are each minted once, on a menu item. *Test:* `FindMenuTests.swift` (not yet written).
- `shortcuts.pane-navigation-keys` — **[GAP]** (#8203) Next Pane and Previous Pane in View › Pane ▸ move keyboard focus
  to the next visible pane in reading order (sidebar, Items, Source, Reader, Inspector) and back; Tab is no longer
  taken by the shell outside text fields, so Full Keyboard Access traverses controls natively
  (`ContentView.swift:645-659` today takes Tab). The chords ⌥⌘` and ⌥⇧⌘` are proposed; the reserved table decides.
  Acceptance: Next Pane visits every visible pane once and returns to the first; Tab on a focused button moves to the
  next control. *Test:* `PaneFocusOrderTests.swift` (not yet written).
- `shortcuts.tools-free-or-none` — **[GAP]** (#8203) a markup tool's chord is a free ⌥⌘ chord or none; the Select,
  Select Words, Shape, Star, Check, Note and (g) tools and New Line lose theirs (they collide with ⌥⌘V Paste Style,
  ⌥⌘W Close All, and the decided ⌥⌘R, ⌥⌘S, ⌥⌘G); each keeps its single-letter tool key on the Editing bar.
  Acceptance: no tool chord is in the reserved table or held by a menu command. *Test:* `ToolChordTests.swift` (not yet
  written).
- `shortcuts.tooltip-from-command` — **[GAP]** (#8203) a tooltip that names a chord takes it from the command, written
  in Apple's modifier order (⌃ ⌥ ⇧ ⌘), never typed into the string; the Join button's tooltip (⌘J, "Page › Segments")
  and the Select tool's ("⌘⌥V") are the known wrong ones, and `App/ViewModeTypes.swift:70` types ⌘ for a ⌃⌘ chord.
  Acceptance: no `.help(` literal contains ⌘ ⌥ ⌃ or ⇧. *Test:* `test_check_tooltip_chords.py` (not yet written).
- `shortcuts.one-spelling` — **[GAP]** (#8203) Zoom In is ⌘+ in every window (Correct This Line mints ⌘=; AppKit matches
  ⌘= for ⌘⇧= as well, #4693). Acceptance: no `keyboardShortcut("=")` in the app. *Test:* `ShortcutTableTests.swift`
  (not yet written).
- `shortcuts.manual-appendix-is-the-table` — **[GAP]** (#8203) the reference manual's appendix is generated from the
  table and a check fails on drift. Rewritten by hand to the chords as built on 2026-12-20. *Test:*
  `test_shortcut_appendix_current.py` (not yet written).

## What the person sees

- **Where it opens:** a chord shows beside its item in the menu bar and in a control's tooltip, from the same table;
  the reference manual's appendix C lists the whole table, and Help › Keyboard Shortcuts will (decided in
  `ui/menus-and-commands.md`, "The menu bar"; not built). There is no window of its own.
- **Empty:** a command with no chord shows no chord and no empty parentheses in its menu item or tooltip.
- **Loading:** none: the table is a value compiled into the app; no chord waits on the engine.
- **Error:** a chord whose command is disabled does nothing and the menu item is dimmed with the reason under it; the
  app never answers one chord with two commands (`shortcuts.minted-once`).
- **Acceptance:** each chord in the menu bar, in every tooltip and in the manual's appendix C is the table's "Decided"
  column, and pressing it runs that one command in the focused pane.

## Build order

The steps are cut in the build order (the GitHub Project's milestones; snapshot `milestones.txt`), section "Mac interface quality (#8203)"; the chord steps are its steps 1 to 5.

## Open questions

- View › Sidebar numbers: close the ⌃⌘2 hole (Chat ⌃⌘2, Workflows ⌃⌘3, Automation ⌃⌘4) or keep today's numbers for
  muscle memory?
- ⌘1 to ⌘6: Columns third, as the Finder, or keep today's order?
