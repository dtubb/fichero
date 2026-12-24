# Icons: one SF Symbol per command — Design Spec (#8203)

> Milestone: menus-and-commands
> Manual: TBD — the user manual needs no icon page; the facts it shows (the toolbar and menu glyphs in screenshots)
> follow this table.
>
> **Status: DRAFT.** Written 2026-12-20 from the owner's ruling in #8203 ("one icon per command from one table, the
> same everywhere, a group never mixed") and two read-only reviews of the code (2026-12-19), checked against the code.
> The wording rules (titles, the ellipsis) stay in `ui/menus-and-commands.md` (`menus.wording-and-icons-one-rule`);
> this file is the symbol table that rule names.

Legend: **[OK]** built · **[GAP]** decided, not built · **[BROKEN]** the code contradicts the rule ·
**[PROPOSED]** not yet ruled. Paths are under `fichero/fichero/`.

## Intent

A command looks the same wherever it appears: the menu bar, a context menu, a pane bar, the toolbar and a sheet show
one symbol for it, and that symbol means nothing else in a menu. The code home is `ToolbarSymbols`
(`Views/Shell/Toolbar/ToolbarSymbols.swift`, 26 meanings, `allByMeaning`, asserted unique by `ToolbarSymbolsTests`). It
covers the window toolbar only; menus, context menus and pane bars pass string literals. It grows into the one table.

## The owner's rules (#8203)

1. One icon per command, from one table, the same everywhere.
2. A group of menu items (between two dividers, or one submenu) is all icons or no icons, never mixed.
3. A symbol in a menu has one meaning. Two commands that are one verb on two objects (Open in New Tab, New Tab) may
   share it; two different verbs may not.
4. State is shown by a checkmark from `Toggle` or `Picker` for modes, and by Show / Hide titles for panes and bars
   (`ui/menus-and-commands.md`, "The menu bar"); a checkmark never replaces a command's icon.

## The table

"Today" lists the symbols the code uses for the command; the first column is the one to keep. Rows that cite a file or a
`ToolbarSymbols` constant were read in the code on 2026-12-20; a "same" with no citation comes from the reviews' symbol
lists and is not yet checked site by site (`icons.one-symbol-per-command`'s scan will check it). Rows marked
[PROPOSED] choose between symbols the two reviews named differently, or move a symbol that means two things.

| Command or meaning | Symbol | Today | State |
|---|---|---|---|
| Sidebar (Show / Hide) | `sidebar.left` | none (no menu item) | [GAP] |
| Inspector (Show / Hide) | `sidebar.right` | `sidebar.right`; `sidebar.trailing` (`Views/Activity/Pane/ActivityPaneView.swift:294`) | [BROKEN] |
| Items pane | `rectangle.leadinghalf.inset.filled` | same (`ToolbarSymbols.libraryPane`) | [OK] |
| Source pane | `rectangle.center.inset.filled` | same (`ToolbarSymbols.previewPane`) | [OK] |
| Reader pane | `text.book.closed` | same (`ToolbarSymbols.readingPane`) | [OK] |
| Chat | `bubble.left.and.bubble.right` | same (`SidebarMode.icon`); `sparkles` (`ToolbarSymbols.chatPane`); `bubble.left.and.text.bubble.right` (`+RunAndChatVerbs.swift:78`) | [BROKEN] |
| Workflows, Run Workflow | `bolt` | same (`SidebarMode.icon`, `ToolbarSymbols.runWorkflow`); `flowchart` (`+RunAndChatVerbs.swift:67`) | [BROKEN] |
| Workflow Bar (Show / Hide) | `arrow.triangle.branch` | same (toolbar, `ContentView+Toolbar.swift:470`); `square.grid.2x2` (`ViewMenuPaneSections.swift:337`) | [BROKEN] |
| Activity | `waveform.path.ecg` | same (`ToolbarSymbols.activityIdle`); `clock` (`SidebarMode.icon`) | [BROKEN] |
| Automation | `gearshape.2` | same | [OK] |
| Items (sidebar mode) | `folder` | same | [OK] |
| Workspaces, Add to Workspace… | `rectangle.3.group` | `square.grid.2x2` for Add to Workspace… (`+ItemVerbs.swift:254`) | [BROKEN] |
| as Icons | `square.grid.2x2` | same (and two other commands use it) | [BROKEN] |
| as List / as Table / as Columns / as Space | `list.bullet` / `tablecells` / `rectangle.split.3x1` / `cube.transparent` | same | [OK] |
| as Canvas | `square.on.square.dashed` | `rectangle.3.group` (Workspaces takes it) | [PROPOSED] |
| Split Right / Split Below | `square.split.2x1` / `square.split.1x2` | same in the Workspaces menu; `rectangle.split.2x1` / `rectangle.split.1x2` (`ToolbarSymbols.splitVertical`, `.splitHorizontal`) | [BROKEN] |
| Source at the Side / at the Bottom / Hidden | `rectangle.split.2x1` / `rectangle.split.1x2` / `square` | same (`ViewMenuSortAndModeSections.swift:120`, `:132`, `:144`) | [OK] once the toolbar split moves |
| Focus on Pane / Leave Focus | `rectangle.inset.filled` | `viewfinder` (`ViewMenuPaneSections.swift:76`); `rectangle.inset.filled` (`PaneChromeMenu.swift:238`) | [PROPOSED] |
| View Full Screen (Source head) | `viewfinder` | same (`Views/Shell/PaneHead/PreviewHeadControls.swift:123`) | [OK] once Focus moves |
| Pin Pane | `pin` (`pin.fill` when pinned) | `pin` | [OK] |
| Close Pane | `xmark` | same | [OK] |
| Find…, Search the Project | `magnifyingglass` | same; also Locate Originals…, Search Options, Zoom, Include in Search | [BROKEN] |
| Locate Originals… | `questionmark.folder` | `magnifyingglass` | [GAP] |
| Include in Search | `text.magnifyingglass` | `magnifyingglass` (`+ItemVerbs.swift:138`) | [PROPOSED] |
| Zoom ▸, Zoom In, Zoom Out | `magnifyingglass` → `plus.magnifyingglass`, `minus.magnifyingglass` | `magnifyingglass` for the submenu | [PROPOSED] |
| Filter | `line.3.horizontal.decrease.circle` | same (`ToolbarSymbols.filter`) | [OK] |
| Metadata (what is displayed) | `list.bullet.rectangle` | mixed | [GAP] |
| Sort By | `arrow.up.arrow.down` | same (`ToolbarSymbols.sortMenu`) | [OK] |
| More | `ellipsis.circle` | same (`ToolbarSymbols.overflowMenu`) | [OK] |
| Import ▸ | `square.and.arrow.down` | same | [OK] |
| Export ▸, Share ▸ | `square.and.arrow.up` | same | [OK] |
| New Window / New Tab, Open in New Tab | `macwindow.badge.plus` / `plus.rectangle.on.rectangle` | `plus.rectangle.on.rectangle` for both tab items (`WorkspacesMenuBody.swift:105`, `+OpenVerbs.swift:90`) | [OK] |
| New Folder | `folder.badge.plus` | same | [OK] |
| Rename | `pencil` | same | [OK] |
| Duplicate | `plus.square.on.square` | same (`+OpenVerbs.swift:112`); `doc.on.doc` at other `Label("Duplicate", …)` sites | [BROKEN] |
| Find the Documents | `doc.on.doc` | same (`FocusedCommandButtons+Recipe.swift:306`) | [OK] once Duplicate leaves it |
| Delete / Move to Trash | `trash` | same | [OK] |
| Put Back | `arrow.uturn.backward` | same | [OK] |
| Start, Run | `play.fill` | same, and `play.fill` on Compare Models (`ModelComparisonView+Sidebar.swift:129`) | [BROKEN] |
| Run Step…, Run the Recipe on This Item | `play.rectangle` | same (`FocusedCommandButtons+Recipe.swift:178`) | [OK] |
| Run Again | `arrow.clockwise` | same | [OK] |
| Stop / Pause | `stop.fill` / `pause.fill` | same | [OK] |
| Compare Models | `square.split.2x2` | `square.split.2x2` (`Views/Workflow/WorkflowToolbar.swift:199`); `play.fill` | [BROKEN] |
| Back / Forward | `chevron.backward` / `chevron.forward` | same (`ToolbarSymbols.navigateBack`, `.navigateForward`) | [OK] |
| Enclosing Folder (Go Up) | `arrow.up` | `arrow.up.to.line.compact` (`ViewMenuPaneSections.swift:204`) | [PROPOSED] |
| Rotate Left / Right | `rotate.left` / `rotate.right` | same | [OK] |
| Settings | `gearshape` | system | [OK] |

## Behaviors

- `icons.one-table` — **[GAP]** (#8203) every command's symbol is a row of one table (`ToolbarSymbols` grown, or the
  icon column of the command table in `menus.one-command-table` once it exists); the menu bar, context menus, pane bars
  and the toolbar read the symbol from it, never a string literal. Acceptance: no `systemImage: "…"` literal in a
  `Commands` body, a `.contextMenu` closure or a pane bar names a command's symbol. *Test:*
  `test_check_symbol_meanings.py` (not yet written; collects `Label("T", systemImage: "S")` and the constant tables).
- `icons.one-symbol-per-command` — **[BROKEN]** (#8203) a command has one symbol app-wide. Today the Inspector, Chat,
  Workflows, the Workflow Bar, Activity, Duplicate, Focus on Pane, Split and Compare Models each have two or three
  (the table's [BROKEN] rows). Acceptance: no title is drawn with two symbols. *Test:* `test_check_symbol_meanings.py`
  (not yet written).
- `icons.one-meaning-per-symbol` — **[BROKEN]** (#8203) a symbol in a menu means one thing. Today `square.grid.2x2` is
  as Icons, Add to Workspace… and Show Workflow Bar; `magnifyingglass` is Find in Page, Locate Originals…, Search
  Options, Zoom and Include in Search; `viewfinder` is Focus on Pane and View Full Screen; `doc.on.doc` is Duplicate
  and Find the Documents; `play.fill` is Run and Compare Models. Acceptance: each symbol in the table has one row.
  *Test:* `CommandSymbolTableTests.swift` (not yet written; the table as a value, symbols unique, as
  `ToolbarSymbolsTests` asserts for the toolbar today).
- `icons.group-never-mixed` — **[GAP]** (#8203) between two dividers, and inside one submenu, every item has an icon or
  none has; a checkmark never takes an icon's place (today `WorkspacesMenuBody.swift:67-68` swaps the active
  workspace's icon for `checkmark`). Acceptance: the rendered menu groups pass the rule. *Test:* `MenuGroupIconTests.swift`
  (not yet written).
- `icons.symbols-available` — **[GAP]** (#8203) every symbol in the table exists on the oldest macOS and iOS the app
  supports. Acceptance: each name resolves with `NSImage(systemSymbolName:)` / `UIImage(systemName:)` in a unit test.
  *Test:* `CommandSymbolTableTests.swift` (not yet written).

## What the person sees

- **Where it opens:** the symbol shows beside a command wherever the command appears: the menu bar, context menus, the
  pane menu, the toolbar and the Inspector's buttons. There is no window of its own.
- **Empty:** a menu group in which no item has a symbol shows none; a group never mixes items with and without one
  (`icons.group-never-mixed`).
- **Loading:** none: the table is a value compiled into the app.
- **Error:** a symbol that does not exist on the running macOS is an error caught by `icons.symbols-available` before a
  release, never a blank space in a menu.
- **Acceptance:** one command shows one symbol on every surface, and one symbol in a menu means one command.

## Build order

The icon step is step 6 of the build order (the GitHub Project's milestones; snapshot `milestones.txt`), section "Mac interface quality (#8203)".
