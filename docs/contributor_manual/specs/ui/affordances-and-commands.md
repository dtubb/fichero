# Affordances and Command Coverage — every action findable, every control legible — Design Spec (#TBD)

> Milestone: affordances-and-commands (GitHub #TBD)
> Manual: TBD — a section of "Finding your way around": that every action is in the menu bar and in the
> menu of the thing it acts on; what a right-click on empty space and on a path component does; how to
> reorder an outline by drag and by key; what the small icons in the Reader, the segment outline and the
> canvas say; and that a failed action always says so in an alert.
>
> Design-led (Testing Constitution). The creative director owns this intent; tests enforce it; code
> makes them pass. **Status: DRAFT — awaiting approval before tests/code.**
> Direction given by the owner 2026-11-28 (paraphrased throughout), after the article "Obvious
> Affordances Are Due for a Comeback" (<https://daringfireball.net/2026/11/obvious_affordances_are_due_for_a_comeback>,
> 2026-11-26; cited, not quoted). This file is the APP-WIDE rule and the audit behind it. It restates no
> other spec: `menus-and-commands.md` stays the owner of the menu bar's structure, the one command table
> and the chords; `panes-workspaces.md` of the pane heads and bars; `segment-editor.md` and
> `../source/segment-editor-crud.md` of the segment tools and the Order list; `reader-view.md` of the
> Reader; `canvas-organize.md` and `library-view-modes.md` of the canvas; `sidebar-crud.md` of the
> sidebar's verbs; `undo-everywhere.md` of undo. Ids here are `affordances.*`; the lines this step adds
> to the Reader and the segment editor are `reader.density.*` and `segment-editor.outline.*` /
> `segment-editor.density.*` in their own files.
> Tags: [OK] built · [PARTIAL] exists in part / not wired · [GAP] not built · [BROKEN] seen fail.
> A [GAP] here cites the nearest tracked issue; "file: A<n>" names the issue the manager still has to
> file (the list is "Issues to file", near the end).

## Questions for the owner (design choices, each with a recommendation)

These are the owner's to settle. Until one is answered, the behaviours below hold its recommendation
as the default.

**Q1. Where do the Reader's density icons live?** The Reader's Options were ruled into its bottom bar
(`reader.content.options-in-the-bottom-bar`, a menu). The owner now asks for small visible icons.
*Recommendation:* keep ONE bar, the bottom bar. Its left end is a group of small show/hide toggles
(regions, lines, words, and one "more kinds" pop-up); its right end is four value buttons that show
the page's current direction, orientation, script and language and open a menu to change them. The
Options menu keeps what is rare (Neighbouring Pages, Notes, Readings). Nothing is added to the head.

```
┌─ Reader ─────────────────────────────────────────────────────────────────────────┐
│ ⌂ Library › ▤ Box 3 › ▢ Letter 12 › ▯ p. 2                                    ⋯ │  head: the path, the pane menu
├──────────────────────────────────────────────────────────────────────────────────┤
│  1 ▍Dear Sir,                                                                    │
│  2 ▍I have received yours of the 4th inst. and                                   │
│  3 ▍beg to say that the goods were shipped                                       │
│                                                                                  │
├──────────────────────────────────────────────────────────────────────────────────┤
│ [▣ Regions][☰ Lines][▭ Words][⋯ Kinds ▾]  │  Order: As written ▾  │              │
│                               [⇥ LTR ▾][⟳ 0° ▾][✎ Latin · cursive ▾][◍ en ▾] [☰▾]│  bottom bar
└──────────────────────────────────────────────────────────────────────────────────┘
   on = filled glyph, off = outline glyph; each has a tooltip naming the state ("Hide Regions")
   a value button always shows its value; "Mixed" when the lines differ; dimmed with a reason when no page
```

**Q2. How dense is a row of the segment outline?** *Recommendation:* a row shows a value glyph only
where the segment DIFFERS from its parent (a right-to-left line in a left-to-right region, a region
turned 90°, a line in another script or language); an inherited value is not repeated. Each glyph is a
small menu button. The page's own values are in the outline's head row. The show/hide toggles are the
same group as the Reader's, in the outline's bottom bar beside its filter. No move buttons anywhere
(settled, #7111).

```
┌─ Segments ───────────────────────────────────────────────────────┐
│ ▯ p. 2   Order: As written ▾        [⇥ LTR ▾][⟳ 0° ▾][✎ Latin ▾][◍ en ▾] │  head row: the page and its values
├──────────────────────────────────────────────────────────────────┤
│ ▾ ▣ 1  Region · Heading                                          │
│      ☰ 1.1  Dear Sir,                                            │
│ ▾ ▣ 2  Region · Paragraph                              [⟳ 90°]   │  only what differs from the parent
│      ☰ 2.1  I have received yours of the 4th                     │
│      ☰ 2.2  שלום רב                          [⇤ RTL][◍ he]      │
│      ☰ 2.3  beg to say that the goods                            │
│ ▸ ▣ 3  Region · Marginal note                          (hidden)  │  a hidden kind is dimmed, never removed
│                                                                  │
│            (right-click here: the page's menu)                   │  empty space is the page
├──────────────────────────────────────────────────────────────────┤
│ [▣ Regions][☰ Lines][▭ Words][⋯ Kinds ▾]        ⌕ Filter         │  bottom bar: show/hide and the filter
└──────────────────────────────────────────────────────────────────┘
   drag a row: reorder; drop on a region: it becomes that region's; drop on empty space: out to the page
   ⌘↑ ⌘↓ move · Tab ⇧Tab in and out of a region · ↑ ↓ select · Return rename (Q3)
```

**Q3. Which keys move a row when the outline has focus?** The owner leans to ⌘↑ / ⌘↓ (move) and
Tab / ⇧Tab (in and out of a region). Three things already hold those keys: `segment-editor.md`'s key
map gives ⌘↑ / ⌘↓ to "up to parent / down to first child" and Tab / ⇧Tab to "next / previous in
reading order" on the page; the 2026-11-08 chord audit gives ⌘↑ to Go › Enclosing Folder; and the
built Order list moves rows with ⌥⌘↑ / ⌥⌘↓ / ⌥⌘⇞ / ⌥⌘⇟. *Recommendation:* scope by focus, and keep one
chord in the menu. With the OUTLINE focused: ⌘↑ / ⌘↓ move, Tab / ⇧Tab indent and outdent, arrows
select, Return renames (the owner's set). With the PAGE focused the existing map is untouched. The menu
items Move Up / Move Down show ⌥⌘↑ / ⌥⌘↓ (unique app-wide, already built) and those keep working in
both places; ⌘↑ / ⌘↓ are the outline's focus-only keys, the way the list's own `onKeyPress` handlers scope
its keys to the focused list. The alternative is one chord only (⌥⌘↑ / ⌥⌘↓) and no ⌘↑ / ⌘↓.

**Q4. A Segment menu, or Edit › Segments ▸?** The brief allows either; `menus.edit.segments-submenu`
was ruled on 2026-11-08 (Edit › Segments ▸), while `segment-editor.md`'s key map says "a Segment menu".
*Recommendation:* keep Edit › Segments ▸. One more top-level menu would make ten, and the verbs act on a
selection, which is Edit's rule (`menus-and-commands.md`, Review 2026-11-08, grouping rule 1).

**Q5. An action that cannot apply: greyed or absent?**
`source.editor.segment-verbs-are-the-same-everywhere` says absent; `menus.disabled-says-why` says
disabled with a reason. *Recommendation:* both, by place. The MENU BAR never drops an item: it is
disabled and says why, so the menu is a stable map and Help › Search finds it. A CONTEXT MENU shows
only what applies to what was clicked, except a verb the person would expect there (Paste, Delete, Run
Recipe…), which stays, disabled, with its reason.

**Q6. Is a command palette built?** *Recommendation:* not now. On macOS, Help › Search already finds
and runs every menu-bar item by name; a complete menu bar is the palette. Revisit when a command has
no sensible menu home.

**Q7. A run that fails minutes after it started: an alert?** The rule (settled) is that a failed or
refused action shows an alert. *Recommendation:* a refusal or failure the person is waiting on (the
click's own answer: Start refused, a delete failed) is an alert on that window. A run that fails later
shows an alert on the window that started it when that window is still open; when it is closed, a
system notification that opens Activity at the failed row. Activity's red row is the record in both
cases, never the only sign.

**Q8. A control with three or more states: a cycler or a pop-up?** *Recommendation:* two states is a
toggle whose label or tooltip names the state it is in; three or more is a pop-up menu button that
shows the current value and lists every state. A click-to-cycle control stays only where each state
is labelled on the control itself and the last click returns to the first state.

**Q9. The canvas's density group.** *Recommendation:* the same idiom as the Reader's bottom bar: a
left group of show/hide toggles (Links, Sets, Proposals, Labels), a right group of value buttons
(Arrange By ▾, zoom percentage ▾ with Zoom to Fit), and the tools of `canvas-organize.md` in the head.

```
┌─ Items · Canvas ─────────────────────────────────────────────────────────────────┐
│ ⌂ Library › ▤ Box 3                    [↖ Select][⤳ Link][▦ Set][# Order]     ⋯ │  head: the path, the tools
├──────────────────────────────────────────────────────────────────────────────────┤
│        ▢ Letter 12 ──reply to──▶ ▢ Letter 9                                      │
│                    ▢ Receipt                                                     │
│                              (right-click here: the folder's menu)               │
├──────────────────────────────────────────────────────────────────────────────────┤
│ [⤳ Links][▦ Sets][✦ Proposals][A Labels]   │   Arrange By: As Filed ▾   [⤢ Fit] 85% ▾ │
└──────────────────────────────────────────────────────────────────────────────────┘
   a folder opens with every card in view (#7110); "3 cards off-screen ▸" appears when a pan hides any
```

**Q10. Previous / Next in Order, at the top of the outline.** The audit found the outline's second
up-and-down pair is not a second Move pair: it steps the SELECTION through the order
(`Views/Components/ReadingOrderPicker.swift:62-67`), and reads as Move Up / Move Down. *Recommendation:*
remove it with the move buttons (settled, #7111): ↑ and ↓ already select the previous and next row. The
alternative keeps the pair with a label ("Select Next") and adds the two to the menu bar, where
neither is today (no "Next in Order" under `App/Menus`).

**Q11. Does an unpinned pane show its path?** `panes.chrome.breadcrumb-only-when-pinned` ([OK]) shows
the path on the Mac only when the pane is pinned; the rulings of 2026-11-28 make the path a place to
act on a container. *Recommendation:* show the path in every pane head that shows a container or a
thing inside one (Items, Source, Reader, Segments), pinned or not; the pin keeps its own glyph. This
changes an [OK] line's acceptance, so it is the owner's to rule; until then the path's new behaviours
apply wherever the path is shown.

**Q12. Does a path component take a drop?** The Finder's path bar does: a drop on a component moves the
dragged items into that folder. A comment in the code already says "droppable"
(`Views/Shell/PaneHead/PaneHead.swift:43-45`) and nothing does it. *Recommendation:* yes, with the
sidebar's grammar (plain is move, ⌥ is copy, ⌘⌥ is alias) and its highlight; not specced as a behaviour
until ruled.

**Q13. One name for deleting an order.** "Delete This Order…" (the picker) and "Delete Pass" (the
Inspector's Making section) run the same deletion. *Recommendation:* "Delete This Order…" in both, and
the Making section says which pass the order came from in its confirmation.

## Intent

Fichero is a complex tool for people who use it all day. It favours DENSITY with visible affordances
over a clean look that hides what can be done. Ten rules hold everything below.

1. **Every action has an entry point a person can find.** The menu bar is complete and logical: it
   holds every command. The context menu of a thing holds that thing's commands. A frequent command has
   a keyboard shortcut. A rare one may also sit in a palette, never only there.
2. **What can be clicked looks like it.** What is inert looks inert. What cannot be used right now
   still looks like a control, dimmed, and says why: disabled is not the same as inert, and not the
   same as hidden.
3. **Every state has a label.** A control that steps through states names each one, the first
   included, and comes back to where it started.
4. **Dense, with visible affordances.** Small labelled icons for what is changed often (direction,
   orientation, hand and script, language; show and hide of regions, lines, words and the other segment
   kinds) beat a menu three levels down.
5. **A failed or refused action shows an alert** (settled 2026-11-28). On the window, naming what
   failed and why, with a fix button where one exists ("Grant Access…", "Show in Finder"). Never
   silent; never only a strip, a log or a status line.
6. **The Reader, the segment outline and the canvas share one density idiom** (settled 2026-11-28):
   the same toggle group, the same value buttons, the same place in the bar.
7. **One home per control in a pane.** No control is shown twice in one pane. The segment outline has
   no move buttons (settled 2026-11-28, #7111): drag, the keyboard and the menus.
8. **A tool bar shows only when its content is shown** (settled 2026-11-28). The Markup toolbar appears
   when Source shows a page; in Source's folder views it is removed, not disabled, and Markup stays in
   the menu bar, disabled, with its reason.
9. **Empty space is the container** (settled 2026-11-28, the Finder convention). A right-click on empty
   space in a list or a canvas shows the menu of what is being shown: the folder, the page, the library.
10. **The path is a place to act** (settled 2026-11-28). Each component of a pane head's breadcrumb
    shows its icon and its name, navigates on a click, and on a right-click shows that container's
    menu, the same menu as empty space in a view of it.

## Old work read (2026-11-28; the notes are in git history, `git show <sha>^:<path>`)

`agent-work/` was removed on 2026-11-28. Each note is cited as path@sha, the sha being the commit that
deleted it. What still matters from each:

- `agent-work/status/2026-08-02-drop-path-table.md@aba41bfb0c` — a drop's meaning was inferred by the
  destination from the types it saw; eight drop paths; the Finder grammar on the sidebar (plain move,
  ⌥ copy, ⌘⌥ alias). Left open: no test proves a drop delivers anything.
- `agent-work/status/2026-08-03-drag-payload-and-modifier-inventory.md@aba41bfb0c` — eight drag sources,
  seven targets, one modifier grammar (`sidebarDropOperation`). Left open: a failed drop on a folder
  cell is only logged (now an alert, `LibraryView+CellDrop.swift:346`); no drop at a sidebar insertion
  offset from the library.
- `agent-work/status/2026-08-03-external-drop-surface-table.md@aba41bfb0c` — five external-drop
  surfaces, all through `ExternalFileDropLoader`. Left open: a dropped web link is reported, not
  fetched; delivery is untested for a real Finder drop.
- `agent-work/superpowers/specs/2026-07-13-drag-drop-engine-audit.md@836cfbfcbc` — which drops the
  engine can already serve (entity onto entity, item onto folder). Left open: entity onto a page or
  region, a per-entity file for a drag to the Desktop, what a citation drop means.
- `agent-work/status/2026-08-03-workflow-menu-vs-engine-audit.md@e134485743` — dead controls in the Run
  Workflow menu (a model submenu that changed nothing on 14 of 39 presets). The lesson kept here: a
  control that cannot act is removed or disabled with a reason (`affordances.look.disabled-says-why`).
- `agent-work/reviews/2026-08-09-sidebar-toolbars-review.md@6328192648` — the drop highlight that
  sticks (#4568); a rename that fails silently on an empty or over-long name
  (`affordances.failure.alert-names-what-and-why`); recorded as healthy: ⌥-click expands a subtree
  (a hidden gesture, `affordances.gestures.have-a-visible-twin`).
- `agent-work/superpowers/specs/2026-07-24-context-menu-run-workflow-targets-design.md@7bb7f4de76` and
  `agent-work/plans/2026-07-24-context-menu-run-workflow-targets.md@b6e91e7476` — the clicked-target
  rule (a click inside the selection acts on the selection; outside it, on that row). Kept:
  `affordances.context.empty-space-is-the-container` is its third case (a click on no row).
- `agent-work/design/preview-toolbars-and-regions.md@772a64cbb2` — the owner's rulings of 2026-08-29:
  two floating mini-toolbars, no "…" overflow for zoom or annotation tools, the Annotate and Edit tools
  slide out under the pane head, the region show/hide toggle sits by the breadcrumb, the bottom bar
  goes quiet. The density rule here builds on it: visible tools, no overflow.
- `agent-work/handoff/handoff-2309-toolbar.md@56e03f75b2` — the window toolbar's zones; mostly
  superseded by `panes-workspaces.md`.
- `agent-work/status/2026-08-03-inspector-list-inventory.md@aba41bfb0c` — 2 of 11 inspector lists used
  the shared drag payload; ⇧-arrow, ⌘A, Return and Escape were built nowhere; the bibliography's
  actions were context-menu only.
- `agent-work/reviews/2026-08-09-preview-reader-inspector-review.md@6328192648` — ⌘⌫ went to the
  sidebar with the focus in the library grid: destructive commands route by focus and disable
  themselves (`affordances.commands.menu-bar-follows-the-focus`).

Specs read (at `176e8c0d40`), and what this file takes from each without restating it:

- `menus-and-commands.md@176e8c0d40` — the bar is `Fichero · File · Edit · View · Go · Page · Project ·
  Window · Help` (RULED 2026-10-10: Project is one menu; every context-menu verb is also in the menu
  bar through one shared component); the Review of 2026-11-08: one command table
  (`menus.one-command-table`), context menus mirror it (`menus.context-menus-mirror-the-table`), the
  chord audit accepted in full (`menus.chords-are-standard-mac`), one home per tool
  (`menus.toolbars-one-home-per-tool`), asks are alerts (`menus.asks-are-alerts-not-strips`). The code
  comments `menu-label-drops-frame-modifiers` (`App/Menus/WorkspacesMenuBody.swift:36`,
  `Views/Shell/Toolbar/WorkflowBar+ChainRail.swift:182`) record that AppKit re-hosts a Menu's label and
  drops SwiftUI frame modifiers on its images: a value button of this spec that is a Menu sizes its
  glyph by symbol configuration, never by `.frame`.
- `panes-workspaces.md@176e8c0d40` — `panes.chrome.one-pane-menu`,
  `panes.chrome.breadcrumb-only-when-pinned`, `panes.chrome.breadcrumb-opens-like-the-sidebar`,
  `panes.chrome.bar-buttons-hover-bezel`, `panes.chrome.one-filter-pattern`,
  `panes.bar.one-filter-and-options-component`, `panes.toolbar.breadcrumb-is-a-real-path`.
- `segment-editor.md@176e8c0d40` and `../source/segment-editor-crud.md@176e8c0d40` — the key map;
  `segment-editor.list-drag-reorder`, `segment-editor.layers`;
  `source.editor.order-list-moves-with-command-arrows`, `source.editor.order-list-indents-with-tab`,
  `source.editor.order-list-drag-reorders-and-reparents`, `source.editor.order-list-edits-like-finder`,
  `source.editor.order-list-context-menu-and-menu-commands`,
  `source.editor.segment-verbs-are-the-same-everywhere`,
  `source.editor.segment-row-shows-its-facts-as-icons`, `source.editor.rotate-a-segment-as-one-action`.
- `reader-view.md@176e8c0d40` — `reader.content.options-in-the-bottom-bar`, `reader.order.switchable`,
  `reader.lines.follow-direction`; `layers-on-the-source.md@176e8c0d40` —
  `layers.toggle.one-menu-per-surface`, `layers.toggle.remembered-per-pane`.
- `sidebar-crud.md@176e8c0d40` — `sidebar.top-section.empty-area-menu`, `rename.rejects-empty`,
  `move.cross-library-rejected-not-silently-dropped`, `sidebar.drop-on-content-pane-silent`.
- `library-view-modes.md@176e8c0d40` — `library.canvas.context-menus`,
  `library.chrome.every-mode-menu-matches-the-menu-bar`, `library.drag.move-from-and-to-every-mode`;
  `canvas-organize.md@176e8c0d40` — `canvas-organize.toolbar`.
- `undo-everywhere.md@176e8c0d40` — `undo.refusal`, `undo.refusal.in-words`.

Three places where the older text and the rulings of 2026-11-28 pull apart; none is reworded here,
each is a question above or a note on the new line:

1. The outline's move keys (Q3): `segment-editor.md`'s key map, the command table's ⌘↑ and
   `source.editor.order-list-moves-with-command-arrows`.
2. "A Segment menu" in `segment-editor.md`'s key map against `menus.edit.segments-submenu` (Q4).
3. `sidebar.drop-on-content-pane-silent` asks for a silent no-op on one refused drop; rule 5 says a
   refused action shows an alert. Read together: a drop the app does not OFFER (no highlight, the
   system's "no" cursor) is not an action and stays silent; a drop that was offered (highlighted) and
   then fails or is refused is an alert (`affordances.failure.offered-drop-that-fails-alerts`).

## Audit (read on disk 2026-11-28, at `176e8c0d40`)

Paths are under `fichero/fichero/` unless they start with another top-level folder. A cell says where
the verb is reachable; "—" is absent. **GAP** marks a cell the rules above require.

### The command matrix

Surfaces: **MB** menu bar · **CM** context menu · **KS** keyboard shortcut · **DD** drag and drop ·
**IN** Inspector · **BAR** toolbar or bottom bar · **MCP** · **CLI**. The MCP server and the CLI are
generated from the engine's contract (`fichero-server/tests/contracts/openapi.json`: 1,018 operations,
1,011 with an MCP tool, 1,012 with a CLI command), so a verb the engine has is on both; the MCP and
CLI columns below say "yes" for that and name the verb's own gap otherwise. One caveat holds for every
row: the MCP server registers by default only the tool sets named in `DEFAULT_TOOLSETS`
(`fichero-mcp/src/fichero_mcp/server.py:54`); library, project, note, workflow, entity, statement,
reading-order writes and export need `--toolsets`.

File abbreviations: `FMC` `App/Menus/FileMenuCommands.swift` · `PPM`
`App/Menus/PageAndProjectMenuCommands.swift` · `REC` `App/Menus/ReaderExportCommands.swift` · `IV`,
`OV`, `PV`, `PrV` `App/Menus/FocusedCommands/ItemVerbs/FocusedCommandButtons+{ItemVerbs,OpenVerbs,ProjectVerbs,ProposalVerbs}.swift`
· `SA` `App/Menus/FocusedCommands/FocusedCommandButtons+SidebarActions.swift` · `Rot`
`App/Menus/FocusedCommands/RotateImageCommands.swift` · `LCM`, `BAB`
`Views/Library/LibraryView+{ContextMenu,BottomActionBar}.swift` · `SRP`, `SCM`
`Views/Sidebar/ItemRow/{SidebarItemRow+Presentation,SidebarItemContextMenu}.swift` · `LHR`
`Views/Sidebar/Sections/LibraryHeaderRow.swift` · `NLV` `Views/Library/Notes/NoteListView.swift` ·
`PH` `Views/Shell/PaneHead/PaneHead.swift`.

**Library and project** (one object: the code says Library, the person reads Project). 5 gaps.

| Verb | MB | CM | KS | DD | IN | BAR | MCP · CLI |
|---|---|---|---|---|---|---|---|
| create | File › Set Up New Project… `FMC:49` | — | — | — | — | — | yes |
| open | File › Open…, Open Recent ▸, Connect… `FMC:58-75` | — | ⌘O | — | — | — | yes |
| switch | **GAP** no list of open projects | crumb roots `PH:245` | — | — | — | sidebar head `LHR:178` | yes |
| rename | File › Rename Project… `PV:152` | `LHR:111` | — | — | — | — | yes |
| close | File › Close Project `FMC:124` | `LHR:142` | ⌃⌘W | — | — | — | yes |
| delete | File › Delete Project… `PV:158` | `LHR:148` | — | — | — | — | yes |
| duplicate | File › Save Project As… `FMC:211` | **GAP** | ⇧⌘S | — | — | — | no engine verb (CLI `library clone`) |
| move | — (the Finder's) | — | — | — | — | — | — |
| export | File › Export ▸ `FMC:231-243` | **GAP** | — | — | kept exports | — | yes |
| reveal | File › Show in Finder `PV:156` | `LHR:126` | — | — | — | — | — |
| share | File › Share Project… `PV:154` | `LHR:120` | — | — | yes | — | yes |
| set up, start | Project › Set Up…, Start `PPM:45-46` | **GAP** | ⇧⌘⏎ | — | Set Up… | — | yes |
| import into | File › Import ▸ `FMC:202` | `LHR:133` | ⌘I | file drop `LHR:173` | — | — | yes |

**Folder, smart folder.** 8 gaps.

| Verb | MB | CM | KS | DD | IN | BAR | MCP · CLI |
|---|---|---|---|---|---|---|---|
| create | File › New Folder `SA:17` | rows `SRP:29`, `LCM:70`; **GAP** Items empty space (`LCM:121-128` has Import only) | ⇧⌘N | — | — | "+" `BAB:177` | yes |
| open | File › Open, in New Tab / Window | `LCM:237`, `SRP:14` | Return, ⌥⌘O | — | — | — | yes |
| rename | Edit › Rename `FicheroApp.swift:506` | `LCM:245`, `SCM:40` | Return (sidebar) | — | — | — | yes |
| delete | Edit › Delete `FicheroApp.swift:508` | `LCM:167`, `SCM:53` | ⌘⌫ | onto Trash | — | trash | yes |
| duplicate | File › Duplicate `OV:163`; **GAP** disabled with the sidebar focused (`IV:273-285`) | `LCM:153`, `SCM:44` | — | ⌥-drag | — | — | yes |
| move | **GAP** no Move To… | **GAP** (`SRP:317-334` is compact-only) | — | sidebar, Items, canvas | — | — | yes |
| export | — (refused in words, `IV:171`) | — | — | — | — | — | — |
| import into | File › Import ▸ | Items row `LCM:99`; **GAP** sidebar row | ⌘I | file drop | — | `BAB:178` | yes |
| run recipe | Project › Reading ▸ `PPM:76` | `LCM:283`, `SRP:94` | — | — | — | — | yes |
| share | **GAP** | sidebar row `SRP:44`; **GAP** Items row | — | — | — | — | yes |
| reveal | File › Show Original in Finder `OV:167` | `LCM:255`, `SRP:70` | — | — | — | — | — |
| smart: create | **GAP** Save Search is in the search field only (`Views/Library/Search/SearchFieldOptionsMenu.swift:94`) | — | — | — | — | search field | yes |
| smart: edit the query | **GAP** no verb found | — | — | — | — | — | yes (`folders` routes) |

**Item, document.** 10 gaps.

| Verb | MB | CM | KS | DD | IN | BAR | MCP · CLI |
|---|---|---|---|---|---|---|---|
| import | File › Import ▸ `SA:37` | `LCM:99,127` | ⌘I ⌥⌘I ⇧⌘I | file drop | — | "+" | yes |
| open, Quick Look | File › Open, Quick Look `OV:161,169` | `LCM:237,250`; **GAP** Quick Look on a sidebar row | Return, Space | — | — | — | yes |
| rename | Edit › Rename | `LCM:245`, `SCM:40` | Return (sidebar only) | — | — | — | yes |
| delete, put back | Edit › Delete, Put Back, Empty Trash | `LCM:167`, `SCM:53`, Trash rows | ⌘⌫ | onto Trash | — | trash | yes |
| duplicate, alias | File › Duplicate, Make Alias `OV:163-165` | `LCM:153-154`, `SCM:44-48` | **GAP** no ⌘D (`OV:152`) | ⌥-drag, ⌘⌥-drag | — | — | yes |
| move | **GAP** | **GAP** | — | sidebar, Items, canvas, across projects | — | — | yes |
| reorder | **GAP** | **GAP** | — | sidebar rows only | — | — | yes |
| copy, paste | **GAP** the verb does not exist (no `onCopyCommand` / `onPasteCommand` under `Views/Library`, `Views/Sidebar`) | **GAP** | — | — | — | — | — |
| export | File › Export a Copy…, Export ▸ `FMC:218`, `REC:86-100` | `LCM:158`, `SRP:112` | — | drag out | — | — | yes |
| group, ungroup | Edit › Group, Ungroup `FicheroApp.swift:520` | `LCM:309,313`; **GAP** sidebar row | — | — | — | — | yes |
| run a step | **GAP** (the folder form only, `PPM:75-77`) | `LCM:288`, `SRP:98` | — | — | — | — | yes |
| run workflow | Project › Workflows ▸ `PPM:127-129` | `LCM:340`, `SRP:132` | — | — | — | — | yes |
| get info | View › Inspector | **GAP** no Get Info on any row | ⌃⌘I | — | — | — | yes |
| set type, language, date | **GAP** Inspector only | **GAP** | — | — | yes | — | yes |
| transfer: upload an object | — | — | — | — | — | — | no tool, no command (raw bytes, by design) |

**Page.** 6 gaps. A page row is a document, so open, rename, delete, duplicate and export are the
item's.

| Verb | MB | CM | KS | DD | IN | BAR | MCP · CLI |
|---|---|---|---|---|---|---|---|
| open, pop out | File › Open | Preview `Views/Preview/PDFViewer/PDFPageWithToolbar.swift:404`; Reader head `Views/Reader/Page/ReadingPaneView.swift:516` | — | — | — | — | yes |
| rotate (images) | Page › Rotate Left / Right `Rot:29-33` | **GAP** on a row, a card, the Preview | ⌘L ⌘R (to change, the chord audit) | — | yes | image editor | yes |
| rotate a PDF page | **GAP** the verb does not exist (`Rot:5-7`) | — | — | — | — | — | — |
| reorder | **GAP** | **GAP** | — | sidebar rows only | — | — | yes |
| split, move a page | Edit › Proposed Document ▸ (proposals only) `PrV:54` | proposed rows | — | — | — | — | yes |
| export | File › Export ▸ Export Page As ▸ `REC:86-122` | Reader head; **GAP** the Preview's menu | — | drag out | — | — | yes |
| import a page's layout | File › Export ▸ "Import Page From..." `REC:128` (**GAP**: an import inside Export) | Reader head | — | — | — | — | yes |

**Tag.** 5 gaps. There is no tag object: the engine has no tag route, and a tag is a field on a note,
an annotation, a reference and an action. The app tags only "the next highlight"
(`Views/Shell/Toolbar/AnnotationBar.swift:58-60`) and shows tag chips
(`Views/Inspector/Notes/NoteDetailView.swift:110`).

| Verb | App | MCP · CLI |
|---|---|---|
| assign to an existing note or annotation | **GAP** (`Services/AnnotationService+Update.swift:6` takes tags; no control calls it) | through `notes_patch` |
| unassign | **GAP** | through `notes_patch` |
| rename, delete, recolour a tag | **GAP** no verb anywhere | — |
| tag a document or a folder | **GAP** no verb anywhere (`DocumentUpdate` has no tags) | — |
| any tag verb in the menu bar or a context menu | **GAP** | — |

**Note.** 7 gaps.

| Verb | MB | CM | KS | DD | IN | BAR | MCP · CLI |
|---|---|---|---|---|---|---|---|
| create on a document, page, folder | **GAP** | **GAP** no Add Note on a row | — | — | field, `Views/Inspector/Notes/DocumentNotesTab.swift:45` | — | yes |
| create a free note | **GAP** (`Models/NoteStore.swift:172` `createFree` has no caller under `Views`) | — | — | — | — | — | yes |
| open | **GAP** | Open in Window `NLV:30` | — | — | yes | yes | yes |
| update | — | — | — | — | the editor | — | yes |
| delete | **GAP** Edit › Delete does not reach a focused note list (`IV:316-331`) | `NLV:35` | ⌫ | — | yes | yes | yes |
| re-attach, move | **GAP** (the engine links and unlinks) | — | — | — | — | — | yes |
| duplicate | **GAP** | — | — | — | — | — | — |
| export | **GAP** | — | — | drag out as text | — | — | — |

More abbreviations: `ROL` `Views/Components/ReadingOrderList.swift` · `ROM`
`Views/Components/ReadingOrder/ReadingOrderList+Moving.swift` · `ROP`
`Views/Components/ReadingOrderPicker.swift` · `SMC` `App/Menus/FocusedCommands/SegmentMenuCommands.swift`
· `LV` `App/Menus/FocusedCommands/ItemVerbs/FocusedCommandButtons+LineVerbs.swift` · `SVM`, `SAM`
`Views/Components/{SegmentVerbMenu,SegmentAttributeMenu}.swift` · `ZR`
`Views/Preview/ImageViewer/Regions/Zoomable/ZoomableImagePreviewMac+Regions.swift` · `TBS`
`Views/Shell/PaneHead/PreviewMarkupToolsRow+Shapes.swift` · `IMS`
`Views/Inspector/Source/Sections/InspectorMakingSection.swift` · `WLV`
`Views/Workflow/Library/WorkflowListView+Views.swift` · `WT` `Views/Workflow/WorkflowToolbar.swift` ·
`APT` `Views/Activity/Pane/ActivityPaneView+Table.swift` · `FA`
`App/Menus/FocusedCommands/FocusedCommandButtons+Activity.swift` · `MPV`
`Views/ModelsWindow/ModelsPaneView.swift` · `EM`
`Views/Inspector/Knowledge/Entities/DocumentInspectorEntitiesTab+Menus.swift` · `ETV`, `CTV`
`Views/Library/ViewModes/Table/{EntitiesTableView,ClaimsTableView}.swift`.

**Region.** 10 gaps. The segment verbs' menu-bar home is Edit › Segments ▸ (`FicheroApp.swift:523`,
`SMC:181-188`); there is no top-level Segment menu.

| Verb | MB (Edit › Segments ▸) | CM | KS | DD | IN | BAR | MCP · CLI |
|---|---|---|---|---|---|---|---|
| create | Make Region from Lines `SMC:119`, Convert to Region `SMC:117`; **GAP** no Add Region | Preview `ZR:219,229` | ⌘G, ⌥⌘R | — | — | tools `TBS:10-12` | yes |
| reveal | Show in Preview `LV:106` | outline `ROL:208` | double-click | — | — | — | yes |
| rename | **GAP** | **GAP** | Return renames a line only (`Models/OrderRename.swift:10`) | — | — | — | yes (`segments_update`) |
| delete | Delete Segment `SMC:85`, Edit › Delete | Preview `ZR:280`, outline `ROL:211` | ⌫, ⌘⌫ | — | trash | — | yes |
| duplicate | **GAP** the verb does not exist | — | — | — | — | — | — |
| move in the order | Move ▸ `LV:117-127` | **GAP** not in the row's menu (`ROL:205-213`) | ⌥⌘↑↓⇞⇟ (list focused) | row drag `ROM:66-84` | Order list | four buttons under the list `ROL:336-348` (to go, #7111) | yes |
| into, out of a region | **GAP** no Indent / Outdent / Move Into | Move Into ▸, Lift Out `SVM:26-37`; **GAP** the Preview's menu | Tab, ⇧Tab `ROL:112` | drop on a region `ROM:55-62` | — | — | yes |
| join | Join `SMC:87` | `ZR:245`, `SVM:39` | ⌥⌘J | — | — | — | yes |
| split | Ungroup Region only `SMC:122` | `ZR:279`, `SVM:63` | — | — | — | — | yes |
| kind, type | Change Kind, Kind ▸ `SMC:110,140` | `ZR:256`, `SVM:53` | ⌃⌥1–9 | — | form | — | yes |
| direction | Direction ▸ `SAM:42` | same mounts | — | — | — | — | yes |
| orientation | **GAP** no verb (`Models/SegmentEdit.swift:78-88` has no such attribute; #7108) | **GAP** | — | — | — | — | yes (the anchor's `rotation`) |
| hand | Hand ▸ `SMC:133` | `SVM:49`; **GAP** the Preview's menu | ⌃⌘H | — | Hands section | — | yes |
| script, language | **GAP** Language… and Script… need `askForCode`, which no mount passes (`SAM:49-53`; `SMC:140`, `SVM:53`, `ZR:256`) | **GAP** | — | — | — | — | yes |
| show, hide | **GAP** no per-kind verb; the What-to-show menu only | — | — | — | — | — | — |

**Line and word.** 6 gaps. Delete, move and re-parent are the region's rows.

| Verb | MB | CM | KS | DD | IN | BAR | MCP · CLI |
|---|---|---|---|---|---|---|---|
| create | Add Line / Word `SMC:108`, Cut Words, Cut Characters `SMC:126-129` | Preview `ZR:261`; **GAP** Cut Words, Cut Characters, Join Broken Words in no context menu | ⇧⌘W, ⌥⇧⌘L | — | yes | New Line, Line Brush | yes |
| edit the text | Correct This Line… `LV:77` | outline `ROL:207`, Reader lines; **GAP** the Preview's menu | Return | — | reading editor | — | yes |
| edit a word's text | **GAP** refused ("Only a line can be corrected", `LV:57`) | — | — | — | — | — | — |
| join | Join, Join Lines in the Same Row, Join Broken Words `SMC:87-131` | `SVM:39-42`, `ZR:276-278` | ⌥⌘J, ⌥⇧⌘J | — | — | — | yes |
| split | Split Line at Point `SMC:99` | **GAP** in no context menu | ⇧⌘K, K | — | — | Knife | yes |
| duplicate | **GAP** the verb does not exist | — | — | — | — | — | — |

**Segment version (a pass, a layout order, a named order).** 8 gaps.

| Verb | MB | CM | KS | DD | IN | BAR (the list's head) | MCP · CLI |
|---|---|---|---|---|---|---|---|
| create | Create Named Order `LV:134` | — | — | — | — | New Order…, New Flow… `ROP:50-51` | yes |
| switch | **GAP** | **GAP** | — | — | — | the picker `ROP:43-48` | yes |
| make working | **GAP** | **GAP** | — | — | Make Working `IMS:43` | — | yes |
| compare | **GAP** nothing found | — | — | — | — | — | yes (list versions) |
| restore | — (Undo) | — | ⌘Z | — | per segment | — | yes |
| rename | **GAP** no verb | — | — | — | — | — | — (no engine verb) |
| delete a pass's order | **GAP** | **GAP** | — | — | Delete Pass `IMS:56` | Delete This Order… `ROP:53-56` | yes |
| delete a named order or a flow | **GAP** no verb (no `reading_order.delete` call in the app) | — | — | — | — | — | — (no engine verb) |
| export | **GAP** | — | — | — | Export ▸ `IMS:92-109` | — | yes |

**Workflow and recipe.** 8 gaps. The Recipes window is not built (`recipes-window.md` is a draft), so
a recipe is not yet an object with verbs.

| Verb | MB | CM | KS | DD | IN | BAR | MCP · CLI |
|---|---|---|---|---|---|---|---|
| create | Project › Workflows ▸ New Workflow | — | ⌃⇧⌘N | — | — | `WLV:176` | yes |
| open, edit | **GAP** no Edit Workflow | `WLV:195-199` | click | — | — | — | yes |
| rename | Edit › Rename (sidebar rows) | `WLV:201-206` | Return | — | — | — | yes |
| delete | Edit › Delete | `WLV:224-228` | ⌫ | — | — | trash | yes |
| duplicate | **GAP** (File › Duplicate targets documents only, `LCM:505`) | `WLV:189,208`, `SRP:197` | — | — | — | `WT:51` | yes |
| move, reorder | **GAP** no verb in the app (sorted by name, `WLV:48`) | — | — | sidebar rows of one kind | — | — | yes |
| export | **GAP** | `WLV:214-219` | — | — | — | `WT:105,183` | yes |
| import | **GAP** | **GAP** | — | — | — | `Views/Workflow/Library/WorkflowLibraryView.swift:178-186` | yes |
| run | Project › Workflows ▸, Start, Run the Recipe on This Folder… | **GAP** no Run on a workflow's own row (`WLV:187-230`) | ⇧⌘R, ⇧⌘⏎ | — | — | `WT:161-172` | yes |
| a recipe: list, rename, duplicate, delete, share | **GAP** no surface | — | — | — | — | — | assemble and check only |

**Run.** 6 gaps in the app, 2 in MCP (following a run live:
`GET /api/workflow-execution/stream/{thread_id}` and `GET /api/activity/stream` have no MCP tool; the
CLI has `workflow stream` and `activity-stream`).

| Verb | MB (Project › Activity ▸) | CM | KS | DD | IN | BAR | MCP · CLI |
|---|---|---|---|---|---|---|---|
| open, show details | **GAP** | **GAP** (`APT:268-275`) | double-click | — | Open the Page | — | yes |
| stop | `FA:76-85` | `APT:268-275` | **GAP** none ("No chords", `FA:107`) | — | — | Stop All | yes |
| pause, continue, retry, archive | `FA:144-150` | `APT:268-275` | — | — | — | row button | yes |
| delete | `FA:144`, Edit › Delete | `APT:268` | ⌫, ⌘⌫ | — | — | — | yes |
| reveal the output | **GAP** | **GAP** | — | — | `Views/Activity/Detail/ActivityDetailsSections.swift:195-196` | — | yes |
| show the log, the trace | **GAP** | **GAP** | — | — | Copy Log, Show the Trace | — | yes |
| export the log | **GAP** Copy only | — | — | — | — | — | yes (the log route) |
| run again (a finished run) | **GAP** no verb (#6437) | — | — | — | — | — | yes (retry) |
| follow live | — | — | — | — | — | — | **GAP** MCP · CLI yes |

**Model.** 7 gaps.

| Verb | MB | CM | KS | DD | IN | In the pane | MCP · CLI |
|---|---|---|---|---|---|---|---|
| open the Models window | **GAP** no menu command (the opener is in Settings, `Views/Settings/AI/AISettingsView+Tabs.swift:275`) | — | — | — | — | — | — |
| add, download | **GAP** | **GAP** no context menu under `Views/ModelsWindow/` | — | **GAP** no drop of a model file | — | `MPV:53-58`, row button | yes |
| delete | **GAP** | **GAP** | **GAP** no ⌫ | — | — | row button `MPV:187-188` | yes |
| cancel a download | **GAP** not found | — | — | — | — | — | — (no engine verb found) |
| set as default | **GAP** no row verb | — | — | — | — | Use for This Step | yes |
| train | Project › Train a Model… | Models node `Views/Sidebar/Sections/SidebarModelsNode.swift:32-37` | — | — | Make Available | — | yes |
| reveal, export | **GAP** no verb | — | — | — | — | — | — |

**KG entity.** 6 gaps.

| Verb | MB | CM | KS | DD | IN | BAR | MCP · CLI |
|---|---|---|---|---|---|---|---|
| create | **GAP** | **GAP** | — | — | — | New Entity `BAB:136` | yes |
| open | **GAP** | `EM:77` | select | — | — | — | yes |
| rename | **GAP** | `EM:78`, `ETV:256` | — | — | — | — | yes |
| delete | **GAP** | `EM:270`, `ETV:243` | **GAP** no ⌫ in the Entities table | — | — | trash | yes |
| merge, split | **GAP** | `EM:144`, `ETV:238,278` | — | entity onto entity | — | — | yes |
| accept, reject | **GAP** | `EM:118-136` "Approve"; `ETV:221-229` "Bless (verified)" (**GAP**: two words for one verb) | **GAP** | — | — | — | yes |
| export | **GAP** no verb in the app | — | — | — | — | — | yes |

**KG statement.** 6 gaps.

| Verb | MB | CM | KS | DD | IN | BAR | MCP · CLI |
|---|---|---|---|---|---|---|---|
| create | **GAP** | — | — | — | — | New Claim `BAB:137` | yes |
| open the source | **GAP** | `CTV:179`, `Views/Inspector/Knowledge/EntityKindRow+ClaimBlock.swift:403` | select | — | — | — | yes |
| edit | **GAP** | `CTV:186` | — | — | Change Date… | — | yes |
| accept, reject | **GAP** | `Views/Inspector/Knowledge/EntityKindRow+Actions.swift:120-136`; **GAP** the Claims table's menu (`CTV:171-198`) | — | — | Not True only (**GAP**: no Accept, `Views/Inspector/Source/Sections/InspectorStatementsSection.swift:131-141`) | — | yes |
| delete | **GAP** | `CTV:190-197` | **GAP** no ⌫ | — | — | — | yes |
| merge | **GAP** | `EntityKindRow+Actions.swift:94` | — | — | — | — | yes |
| cite, copy a citation | **GAP** no verb | — | — | — | — | — | — |

**Gap count by object type** (app surfaces; the MCP and CLI gaps are the three named above):

| Library / project | Folder | Item | Page | Region | Line / word | Segment version | Tag | Note | Workflow / recipe | Run | Model | KG entity | KG statement | Total |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 5 | 8 | 10 | 6 | 10 | 6 | 8 | 5 | 7 | 8 | 6 | 7 | 6 | 6 | 98 |

Verbs that are in a context menu and not in the menu bar (each breaks the ruling of 2026-10-10 that
every context-menu verb is also in the menu bar): folder Share… `SRP:44`; Run Step ▸ on items
`LCM:288`, `SRP:98`; Import Files Here… on a clicked folder `LCM:99`; Duplicate of a saved search, a
workflow, a conversation `SRP:195-209`; a note's Open in Window and Delete `NLV:30,35`; Move Into ▸ and
Lift Out `SVM:26-37`; a workflow's Edit, Duplicate, Export `WLV:189-219`; every entity verb (`EM`,
`ETV`) and every statement verb (`CTV`, `EntityKindRow+Actions.swift`); a remote host's Disconnect
`Views/Sidebar/Sections/SidebarView+ViewComponents.swift:103`; a paired machine's Forget
`Views/Sidebar/Sharing/HostGoneRowView.swift:17`.

### Controls that act and do not look clickable

No shared affordance style exists. The app's one custom `ButtonStyle` is the private
`SidebarPairButtonStyle` (`Views/Shell/ContentView/ContentView+SidebarButtons.swift:64`), whose comment
says the default borderless style has no hover at all. `.paneBarButtonStyle()` is the nearest shared
modifier; `.readerIconTarget()` (`Views/Reader/ReaderToolbar.swift:5`) and `.inspectorListRowTarget()`
set a hit area and draw nothing. There are 231 `.buttonStyle(.plain)` uses in 123 files and 135
`.borderless`; `onHover` appears in 13 files. By a scan of the 231: about 139 carry a visual cue (a
tint, a chevron, a background), 5 a hover state, about 67 a tooltip and nothing else, about 25 nothing.
`scripts/check_accessibility.py` asks an icon-only button for an accessibility label and
`scripts/check_tooltips.py` asks an icon-only button inside a `.toolbar` or a `*Toolbar.swift` for a
tooltip; neither looks at a pane head, a pill, a popover, an inspector row, a hover state or a toggle's
states. Paths in the lists below are under `fichero/fichero/Views/`.

Status text, captions and prose that act:

- `Library/HiddenPagesLine.swift:66-73`, `Library/BlankProposalsLine.swift:45-52`,
  `Library/ShowThroughOnlyLine.swift:48-55` — a secondary-coloured count line ("N hidden pages") that
  opens a list; no chevron, no tooltip.
- `Sidebar/Trash/SidebarTrashNode.swift:57-62` — the caption "N more in the Trash" opens the Trash
  pane on a tap gesture.
- `Shell/Toolbar/ActivityStatusToolbarItem.swift:88-101` — a spinner and a count that open the Activity
  popover.
- `Activity/ActivityPopoverRunView.swift:112-123` — an error line that opens the details; its tooltip
  is the error text.
- `Activity/Detail/ActivityPageGridView.swift:17-21` — 10 pt status dots that open a page.
- `Shell/Toolbar/WorkflowBar+ChainRail.swift:202-207` — a model's name as plain text that opens the
  model picker; no chevron, no tooltip. `:251-256` — a chain chip that opens on a tap.
- `Inspector/Knowledge/EntityDigestView.swift:335-345` — an entity's name as a bold heading that runs a
  search (`Library/ViewModes/Graph/Ontology/Entity/EntityDetailView.swift:243-249` does the same job
  with the accent colour and an underline).
- `Inspector/Knowledge/EntityKindRow+ClaimBlock.swift:343-366`,
  `Library/ViewModes/Graph/Ontology/Claim/ClaimSummaryCardView+Navigation.swift:140-149`,
  `Library/ViewModes/Graph/Ontology/Claim/ClaimSummaryCard+Details.swift:284-294` — an excerpt or a
  quotation that opens its source.
- `Inspector/Source/Info/DocumentInspectorInfoTab+Bibliography.swift:120-131` — "Copy all BibTeX" as a
  secondary caption.
- `Chat/Inspector/ChatInspector+Header.swift:13-18,39-44` — "Select All" and "Clear" as bare caption
  text.
- `Segments/SegmentsGatheredList.swift:30-37` — a row's title and detail open the page; tooltip only.
- `Reader/Disagreement/ReaderDisagreementView.swift:182,230` — a word, and a tinted rectangle on the
  image, open the variants popover on a tap gesture; not buttons.
- `Preview/ImageViewer/AnnotationMarkRendering.swift:254,261` — a note's text and glyph on the image
  open the editor; the tooltip is the note, not the action.

Rows and cards with no disclosure cue: `Library/Bookmarks/BookmarksView.swift:43-48`,
`Sidebar/Sharing/PairedMachineRowView.swift:17-34`,
`Inspector/Source/DocumentInspectorContentV2.swift:305`,
`Inspector/Source/Info/DocumentInspectorInfoTab.swift:405`,
`Inspector/Source/DocumentInspectorMetadataTab.swift:54-65`,
`Inspector/Notes/DocumentInterpretationsSection.swift:76-84`,
`Workflow/Library/WorkflowPickerSheet.swift:100-106`, `Preview/EditorView.swift:92-98` (a bare folder
glyph: Reveal in Finder).

Clickable and inert drawn alike: `Inspector/Notes/NoteDetailView.swift:280-286` (the same `linkLabel`
is a button in one branch and inert in the other).

A path component: `Shell/PaneHead/PaneHead.swift:403-417` — a crumb is a plain menu button with its
indicator hidden; a click goes there and a press-and-hold lists its children, said only in a tooltip.

### Unlabelled toggles and cyclers

- `Chat/Research/ResearchTasksPane+Views.swift:181-195` — a task's status glyph cycles pending → in
  progress → completed → pending (`ResearchTasksPane+Actions.swift:77-84`); blocked and cancelled can
  be left by a click and never reached by one; no tooltip says the next state.
- `Models/AnnotationCheckCycle.swift:9-14`, used at
  `Preview/ImageViewer/Regions/RegionInteractionLayer.swift:667` — a check mark cycles none → ✓ → ✓✓ →
  ✓✓✓ → cleared; nothing at the call sites says what the next click does or that the fourth clears.
- `Preview/ImageViewer/PreviewZoomMapCluster.swift:116-130` (loupe `:68`, magnifier bar `:77`) — one
  tooltip for both states; the magnifier bar's glyph is the same on and off, so the tint is the only
  difference.
- `Reader/ReaderToolbar+Controls.swift:209-221` (Magnifier Panel: same glyph, same tooltip, tint only)
  and `:229-243` (the loupe: "Toggle loupe").
- `Reader/ReaderToolbarCluster.swift:43-58` — the cluster's expand and collapse share one glyph.
- `Chat/Research/ResearchTasksPane+Tabs.swift:47-57` — a checklist box with no tooltip and no
  accessibility value.
- `Inspector/Knowledge/EntityKindRow+ClaimBlock.swift:234-240` — a star whose on-state tooltip says the
  state and not what a click does.

Done as the rule asks, to copy: the loupe lock (`Reader/ReaderToolbar+Controls.swift:246-255`), Edit
(`:278-300`), Pin (`:333-340`), the magnifier lock (`Preview/ImageViewer/MagnifierPanel.swift:167-176`).

### Hidden gestures

With no menu item, context-menu item or visible control that does the same:

- `Sidebar/ItemRow/SidebarItemRow.swift:258,288` — ⌥-click on a disclosure chevron expands or collapses
  the whole subtree; no "Expand All" or "Collapse All" exists anywhere in the app.
- `Preview/ImageViewer/ZoomableImagePreviewMac.swift:528-575` — ⌥-arrow grows and ⌃⌥-arrow shrinks the
  selected boxes' edges; plain arrows nudge a selected point.
- `Preview/PDFViewer/PDFPageView+Reshape.swift:147` — ⌥-click removes a shape's point (Delete on a
  pressed point does too); no "Remove Point" item.
- `Preview/ImageViewer/TrackingImageView.swift:171` — ⌥-click parks the loupe; named only in the pill's
  tooltip.
- `Library/ViewModes/Canvas/3D/CanvasSpaceView+Gestures.swift:14,131,145` — ⇧⌥-drag is the marquee and
  ⌥-drag moves a card in depth.
- `Shell/Toolbar/WorkflowBar+ChainRail.swift:251` — a double-click on a finished chain chip opens the
  step; the chip's menu (`:244-246`) has only Choose Model….
- `Workflow/Canvas/WorkflowCanvasView+NodesLayer.swift:55` — a double-click on a node opens its
  editor; a node has no context menu (an edge has one, `+EdgesLayer.swift:45`).
- `Shell/PaneHead/PaneHead.swift:417` — press-and-hold on a crumb lists its children.
- `Inspector/Knowledge/EntityKindRow+ClaimBlock.swift:285-296` — hover opens a statement's provenance;
  no click and no menu does.

Shown only on hover, with a menu twin: the sidebar row's open-in-a-new-tab button
(`Sidebar/ItemRow/SidebarItemRow+Label.swift:168-176`; File › Open in New Tab); an Activity row's Play,
Pause and Stop (`Activity/Pane/ActivityPaneView+Table.swift:239-246`; also shown on the selected row).

Icon-only buttons with no tooltip, outside what `check_tooltips.py` reads:
`Reader/Disagreement/ReaderDisagreementView.swift:270-272`,
`Reader/Page/Immersive/ImmersiveReaderView+Controls.swift:77,92`, `Segments/CorrectThisLine.swift:156,159`
(zoom; ⌘− and ⌘= are shown nowhere), `Preview/ImageViewer/MagnifierPanel.swift:429-438`,
`Library/LibraryView+BottomActionBar.swift:179-187` (a "+" whose meaning changes with the content
kind), `Library/ViewModes/Dataset/Calendar/DatasetCalendarView.swift:91,103`,
`Workflow/Nodes/NodePopover.swift:213-221` (also no accessibility label),
`Workflow/Execution/WorkflowOutputLog+ErrorCell.swift:41-48`, `Settings/Snapshots/SnapshotsView.swift:145-153`.

Hidden where the rule says disabled-with-a-reason: `Preview/EditorView.swift:91` (Reveal in Finder, gone
for a remote engine); `Preview/ImageViewer/PreviewZoomMapCluster.swift:68,77` (the loupe and magnifier
toggles vanish, while the Reader's bar disables the same two with a reason,
`Reader/ReaderToolbar+Controls.swift:219-220,241-242`); `Reader/ReaderToolbar+Controls.swift:329` (Pin);
`Chat/Inspector/ChatInspector+Header.swift:12`. Disabled with no reason:
`Settings/Snapshots/SnapshotsView.swift:143,154`,
`Reader/Page/Immersive/ImmersiveReaderView+Controls.swift:82,97`,
`Library/ViewModes/Dataset/Calendar/DatasetCalendarView.swift:97,109`,
`Preview/ImageViewer/MagnifierPanel.swift:205,223`. `Library/LibraryView+BottomActionBar.swift:170-173`
records hide-or-grey as undecided (#4856); Q5 settles it.

### Drag and drop, pane by pane

One grammar for library items: plain is move, ⌥ is copy, ⌘⌥ is alias
(`Sidebar/ItemRow/SidebarDropOperation.swift:74-81`), with the cursor's badge following the key
(`Sidebar/ItemRow/LibraryItemDropDelegate.swift:120-129`). Three payloads: `LibraryItemDrag`
(`Models/Document.swift:10-97`), `SidebarDragID` (`Views/Sidebar/ItemRow/SidebarDragID.swift:25-134`),
`SegmentDrag` (`Models/SegmentMover.swift:81-105`).

| Pane | Drag from | Drop on, and what it does | Not possible today |
|---|---|---|---|
| Sidebar rows | rows (`Sidebar/Sections/SidebarView+UnifiedRows.swift:235`); not the Inbox | containers: move, copy, alias; across projects a transfer; Finder files import; between rows insert and reorder (`Sidebar/ItemRow/SidebarItemRow+Drop.swift:250-258`) | spring-loaded folders; a drop on a saved search |
| Sidebar project head | — | files import, items move to the root (`Sidebar/Sections/SidebarSectionHeader.swift:101-108`) | reordering projects |
| Sidebar Trash | — | items go to the Trash (`Sidebar/Trash/SidebarTrashRow.swift:39-45`) | dragging out of the Trash to put back |
| Items: List, Icons, Columns | rows and tiles (`Library/ViewModes/List/LibraryView+ListView.swift:87`, `Icon/LibraryView+IconMode.swift:211`, `Columns/LibraryView+ColumnsView.swift:191`) | a folder cell: move, copy, alias, or import into it (`Library/ViewModes/LibraryView+CellDrop.swift:88-130`) | reordering by hand |
| Items: Table | the whole row (`Table/LibraryView+TableView.swift:73-99`) | a folder's NAME cell only (`Table/LibraryView+TableColumns.swift:229`) | the whole row as a target; a drop between rows |
| Items: Canvas | no system drag (cards move by the canvas's own gesture) | a card on a container moves in; ⌥ links (`Canvas/Engine/CanvasDropOutcome.swift:50-72`) | a card out to the sidebar, the Finder or a chat; a sidebar or Finder item dropped at a place on the board |
| Items: empty space | — | import or move into the folder shown (`Library/ViewModes/LibraryView+PaneDrop.swift:76-128`) | — |
| Source: page, thumbnails | none | none of its own (the window's file drop imports) | a page thumbnail out; reordering pages; a page into another document; the image out to the Finder |
| Reader | the table export button; selected text | none | an entity or a note onto text |
| Segment editor: the page | no system drag; selected lines onto a region re-parent, ⌘ moves the shapes (`Models/SegmentMover.swift:37-44`) | — | a region out as a crop or as text |
| Segment editor: the outline | each row (`ROM:99`) | a region row: into it; any other row: before it (`ROM:100-104`) | out to the page on empty space; after the last row; a row of another level (refused with no word, `ROM:67-70`); reordering the regions themselves is unverified |
| Inspector: Source, Document | none | none | — |
| Inspector: Artifacts, Annotations; Notes list | rows as items or text | none | reordering notes; a document or text dropped to make a note |
| Inspector: Entities, Citations | entity rows, citations, BibTeX | entity onto entity; a citation onto the pane (`Inspector/Knowledge/Citations/CitationsInspectorPane.swift:99`, no highlight, a silent false at `:104`) | the sidebar's KG rows, the Reader's Knowledge modes and the Graph take and give nothing |
| Chat | none | a document joins the chat's scope (`Chat/ChatView.swift:144`); every other payload is accepted and dropped silently (`Chat/ChatView+Extensions.swift:152-168`) | Finder files |
| Workflow bar | step chips | reorder (`Shell/Toolbar/WorkflowBar+ChainRail.swift:276-281`) | a document onto the bar as the run's input |
| Workflow canvas | tools, actions | a tool makes a node (`Workflow/Canvas/WorkflowCanvasView.swift:177`); a document onto a Files node (`Workflow/Nodes/NodeConfigs/FilesNodeConfig.swift:93`); neither lights up | the recipe list: no reorder, no drag out |
| Activity | none | none | a run's output or log dragged out |
| Models window | none | none | a model file dropped to install it |
| Pane head: the path | crumbs drag their item (`PH:358-360`); the Reader's leaf drags Markdown | **none** (the comment at `PH:43-45` says "droppable"; nothing does it) | a drop on a path component to move into that folder; tab reorder |
| Dock icon | — | `.library` bundles only (`Info.plist:5-19`) | a PDF or an image dropped to import |

### Failures that do not reach an alert

The presenter that matches the rule exists: `FailureAlertPrompt` (`Models/FailureAlertPrompt.swift:6`:
a title, one message of why and what to do, fix buttons, a dismiss) shown by `.failureAlert($prompt)`
(`Views/Shell/Alert/FailureAlert.swift:6,27`). It is mounted for sharing and pairing
(`FicheroApp.swift:408`) and the credit pause only. Four other families present errors:
`ErrorService.shared.reportError` (`Services/ErrorService.swift:33`, shown at
`Views/Shell/ContentView/ContentView.swift:929`; four call sites; its Retry button only clears the
alert); `ExportPresentation.showError` (`App/Menus/ExportPresentation.swift:50`, an `NSAlert`, 13
calls) with `RunRefusalAlert.show`; `CloudRefusalAlert`; and about 25 `.alert(` modifiers each bound
to its own optional string. By a brace-matched scan of the `catch` blocks in functions named for an
action (about 282): about 72 reach an alert, 12 rethrow, 4 are empty, about 69 only log, about 77
write a state that is not an alert, about 48 hand a message to their caller; about 35 action calls are
`try?`.

Where a failure goes instead of an alert: `windowState.segmentNotice`, a strip on the page that
dismisses itself (`Views/Preview/ImageViewer/Regions/RegionInteractionLayer+Knife.swift:95`, about 17
writers); the caption lines `note`, `createNote` and `store.lastRefusal` under the Order list; inline
text (`actionMessage`, `claimActionMessage`, `statusMessage`, `actionError`, `loadError`, `errorText`);
`documentStore.error` (`Models/DocumentStore.swift:104`), which no view reads; `DragDropLog.refused`, a
log.

**The known case, #7109: deleting a layout order.** Delete This Order… (`ROP:55`) confirms (`ROP:79-86`)
and calls `deletePass` (`ROP:113-123`), which runs `PassDeletion.run`
(`Models/WorkingPassChoice.swift:41`) and the audited `segment.pass_delete`. Three branches fail and
none shows an alert: `ROP:114` returns with no word when a service is missing; `ROP:119-121` writes
"The order could not be deleted: …" to `note`, a secondary caption under the picker (`ROP:72-74`) that
the next step overwrites and a short list clips; `ROP:117` discards a failed re-read with `try?`, so a
deleted order stays listed. The Inspector's Delete Pass (`IMS:139-149`) has the same silent return and
writes an inline string.

By action (paths under `fichero/fichero/`):

- **Delete.** Log only: Delete Project `Views/Sidebar/Sections/LibraryHeaderRow.swift:159`; workflows
  `Views/Workflow/Library/WorkflowListView+Actions.swift:80`; chains
  `Views/Workflow/Library/WorkflowChainListView.swift:133,148`; a run thread
  `Views/Workflow/Execution/WorkflowExecutionView.swift:127`; a provider, an MCP server
  `Views/Settings/AI/AIProviders/ProvidersView.swift:146`, `Views/Settings/MCP/MCPServersView.swift:108`.
  Empty `catch`: notes `Views/Library/Notes/NoteListView.swift:150`; statements
  `Views/Library/ViewModes/Graph/Ontology/Entity/EntityDetailView+Claims.swift:218`. `try?`: entities
  `Views/Library/ViewModes/Table/EntitiesLibraryContent.swift:382`; an action
  `Views/Library/Actions/ActionDetailView.swift:105`. Inline text: an artifact
  `Views/Inspector/Artifacts/ArtifactsInspectorPane.swift:309`; entities
  `Views/Inspector/Knowledge/EntityDigestView.swift:219`.
- **Rename.** `try?`: an entity `EntitiesLibraryContent.swift:350`; reverts with no word
  `Views/Library/ViewModes/Graph/Ontology/Entity/EntityDetailView.swift:282`; inline `EM:46`; a caption
  `ROL:282`.
- **Move, duplicate, reorder, group.** Log only: Duplicate `LCM:182`; Move to Folder
  `Views/Sidebar/ItemRow/SidebarItemRow+Helpers.swift:362`. `try?`: a canvas move into a container
  `Views/Library/ViewModes/Canvas/Engine/Opening/CanvasBoard.swift:70`; reordering saved searches and
  workflows `Views/Sidebar/Sections/SidebarView+UnifiedRows.swift:170,182`. Written to
  `documentStore.error`, which nothing shows: Group as Stack and Ungroup `LCM:437,450`; Exclude
  `LCM:467`.
- **Create.** Log only: New Folder from the bottom bar `BAB:239`; a chat, a workflow, a chain
  `Views/Sidebar/Components/SidebarCreationHandlers.swift:37,125,174`; a note
  `Views/Inspector/Notes/DocumentNotesTab.swift:78`. `try?`: New Folder from the context menu `LCM:80`;
  an action `Views/Library/Actions/ActionLibraryView.swift:232`; ten research-plan writes
  `Models/ResearchStore.swift:112-216`. A caption: New Order, New Flow `ROP:144`.
- **Attributes.** Empty `catch`: a node's class `Views/Components/NodeClassPicker.swift:177`. Log only:
  direction `Views/Components/SourceDirectionMenu.swift:35`. `try?`: hands
  `Views/Components/Menus/HandMenu.swift:65,82`,
  `Views/Inspector/Source/Sections/InspectorHandsSection.swift:95,107`; the Inspector's audited actions
  `Views/Inspector/Source/Sections/InspectorEditorialSection.swift:87`, `InspectorLinksSection.swift:98`,
  `InspectorNoReadingSection.swift:45`.
- **Segment edits.** Log only: Delete Segments
  `Views/Preview/ImageViewer/Regions/Zoomable/ZoomableImagePreviewMac+SegmentEdits.swift:291`; move and
  delete a region `ZR:323,354`; a region from a marquee
  `Views/Preview/ImageViewer/Regions/Zoomable/ZoomableImagePreview+RegionPromotion.swift:84,141`. The
  strip: every `runSegmentEdit` (split, knife, re-parent, create) `…+SegmentEdits.swift:368`. A
  caption: make a region, join rows `SVM:102,156`; a move in the order
  `Models/ReadingOrderStore.swift:161,189,198` shown at `ROL:115`; a reorder `ROM:78`. `try?`: Set
  Segment, choose a reading `Views/Inspector/Source/SegmentInspectorView.swift:242,304`; choose an order
  `ROP:103`.
- **Run, stop, retry.** Log only: a batch run `Views/Library/DocumentPickerSheet.swift:183`; resume
  `Views/Workflow/Execution/WorkflowExecutionView.swift:115`; pause and resume a schedule or a trigger
  `Views/Library/Automation/ScheduleDetailView.swift:228`. `try?`: Stop
  `Views/Workflow/Editor/WorkflowEditor+Actions.swift:164`,
  `Views/Library/LibraryView+BatchWorkflow.swift:166`. Inline text: Activity's pause, resume, retry
  `Views/Activity/Detail/ActivityDetailsView.swift:211-261`; a discarded Stop result
  `Views/Activity/Pane/ActivityPaneView+Actions.swift:197`.
- **Models.** A row state: a failed download `Models/ModelDownloads.swift:95-107`. Inline: provision,
  remove, delete `Models/LocalInferenceStore.swift:94,110,152,189`.
- **Knowledge graph.** Inline text: accept, reject, merge, reclassify, delete
  `Views/Inspector/Knowledge/Entities/DocumentInspectorEntitiesTab+Actions.swift:128,151,180,213`,
  `Views/Inspector/Knowledge/KnowledgeGraph/KnowledgeGraphInspectorSection+Actions.swift:143,184,212,281`.
  `try?`: set curation `EntitiesLibraryContent.swift:355`.
- **Drag and drop.** `DragDropLog.refused` only: an entity onto a workspace, an artifact promoted
  `Views/Sidebar/ItemRow/SidebarItemRow+Drop.swift:135,182`,
  `Views/Library/ViewModes/LibraryView+CellDrop.swift:172,211`. File and document drops reach "Drop
  Failed".
- **Save, import, export.** Log only: Save Project `App/LibraryWindow+Actions.swift:244`; export and
  import a workflow `Models/WorkflowExporter.swift:43`, `WorkflowListView+Actions.swift:105`; save a
  search `Views/Shell/ContentView/ContentView+SearchResults.swift:330`. `try?` then return: download a
  copy `Views/Preview/EditorView.swift:329,336`.

### Right-click on empty space, list by list

The rule (settled 2026-11-28): empty space is the container being shown. Today:

| Surface | Empty-space menu today | Against the rule |
|---|---|---|
| Sidebar | New Folder, Import Files…, Edit Document Types…, Show in Finder (`Views/Sidebar/Sections/SidebarView+ViewComponents.swift:169`, items at `SidebarView+LibraryHeaderHelpers.swift:77-89`) | no Paste, Run Recipe…, Sort ▸, Get Info |
| Items: an empty folder, an empty project, the Icons grid's gutter | Import Files… only (`LCM:121-129`; mounted at `Views/Library/LibraryView+EmptyFolder.swift:48`, `LibraryView+FilterAndBatch.swift:446-450`, `ViewModes/Icon/LibraryView+IconMode.swift:292`) | **GAP** seven of the eight items |
| Items: List, Columns | none; the row menu only (`ViewModes/List/LibraryView+ListView.swift:108`, `ViewModes/Columns/LibraryView+ColumnsView.swift:203`) | **GAP** |
| Items: Table | none: the menu builds nothing with no row clicked (`ViewModes/Table/LibraryView+TableView.swift:27`) | **GAP** |
| Items: Canvas (2D, 3D) | New Note, Arrange By ▸, Zoom to Fit, Actual Size (`ViewModes/Canvas/CanvasContextMenu.swift:59`; `2D/CanvasSceneView.swift:329`, `3D/CanvasSpaceView.swift:274`) | the board's verbs, not the folder's: **GAP** New Folder, Import…, Paste, Run Recipe…, View As ▸, Get Info |
| Items: the older SwiftUI canvas | one disabled item, "Select a card for its actions" (`Views/Library/LibraryView+CanvasModes.swift:75`) | **GAP** |
| Source: an image page | Add Region… (and, with marquees drawn, New Region from Selection…, Clear Selections) (`ZR:199,218-285`); with a loupe parked the right-click removes the loupe and shows no menu (`Views/Preview/ImageViewer/TrackingImageView.swift:252-260`) | **GAP** the page's own verbs (Rotate, Export, Run Recipe…, Show ▸, Get Info) |
| Source: a PDF page | none (no `menu(for:)` and no `PDFView` subclass under `Views/Preview/PDFViewer`) | **GAP** |
| Segment outline, Segments list | the ROW menu, drawn with no row: Join Lines in the Same Row and Run Step ▸ always, Delete disabled (`ROL:101,206-213`; `SVM:40-41`) | **GAP** a row's menu where the page's belongs |
| Reader text | the system text menu only (per-line menus at `Views/Reader/Page/Lines/ReaderLinesView.swift:166`) | **GAP** |
| Workflow list; workflow canvas | none (row menus `WLV:27,90`; node and edge menus only) | **GAP** New Workflow, Import…, Paste; New Node ▸ on the canvas |
| Activity table | the seven run verbs, all disabled (`APT:105,268-275`) | **GAP** a row's menu, disabled, where the list's belongs (Stop All, Clear Finished, Show ▸) |
| Notes list | none (`NLV:28`) | **GAP** New Note |
| Entities table, Claims table | empty menus (`ETV:187,215`; `CTV:142,176`) | **GAP** New Entity, New Claim |
| Models window | none (no `contextMenu` under `Views/ModelsWindow`) | **GAP** Add a Model… |
| Trash pane | Put Back (disabled), Empty Trash… (`Views/Library/TrashPane.swift:79`) | the container's verb is there; the disabled row verb is not the container's |

2 of 16 surfaces show a container's menu (the sidebar, the Trash); 14 do not.

### The path in the pane head

Read at `PH` and `Views/Shell/PaneHead/PaneCrumb.swift`:

- **Shown** on the Mac only when the pane is pinned (`PH:113-119`, `panes.chrome.breadcrumb-only-when-pinned`).
  An unpinned pane has no path to act on.
- **Icons: built.** Every component draws its icon, tinted, before its name (`PH:374-381`); the icons are
  the kind's (`PaneCrumb.swift:23-30`: folder, workspace, group, page, PDF, text; the library at `:50-55`;
  a segment at `:93-98`). Not checked against the sidebar's icon for the same node by any test.
- **Narrow: built, in six steps** (`PH:214-227`): the full path; the folders above as icons only; first
  icon › … › the last component; the last component alone; its name cut at 140 pt; its icon alone. The
  icon-only form drops the hold menu and the drag (`PH:284-295`). The comment at `PH:17-19` says the
  path is cut from the leading edge; the code does the steps above.
- **Click** navigates through the sidebar's reveal (`PaneCrumb.swift:72-75`).
- **Right-click: ONE menu for the whole path** (`PH:230-238`), listing the other open projects and every
  component (`PH:244-260`): a way to navigate, not the clicked folder's menu. **GAP.**
- **Press-and-hold** lists a component's children (`PH:391-417`); said only in its tooltip.
- **Drag** out: built (`PH:355-363`). **Drop** on a component: none (no `onDrop` or `dropDestination`
  under `Views/Shell/PaneHead`). **GAP.**

### One control drawn twice in a pane

- **The segment outline.** The four move buttons are drawn once, under the list (`ROL:336-341`). The pair
  at the top is Previous / Next in Order (`ROP:62-67`, `chevron.up` / `chevron.down`): they move the
  SELECTION, not the row, and read as a second Move Up / Move Down. So the pane shows two up-and-down
  pairs, one that moves and one that selects, with nothing but a tooltip to tell them apart. The list is
  mounted in the Segments pane (`Views/Segments/SegmentsPaneView.swift:129`), the Inspector's Order tab
  (`Views/Inspector/Source/SourceSectionView.swift:79`) and the Inspector's segment view
  (`Views/Inspector/Source/SegmentInspectorView.swift:181`). Settled: the move buttons go (#7111). The
  select pair is Q10.
- **Orders.** In the Inspector at page level, Delete This Order… (`ROP:53`) and Delete Pass (`IMS:56`)
  are both shown (`SegmentInspectorView.swift:170,181`) and both run `PassDeletion`: one verb, two
  names, one pane.
- **Sidebar.** None: the one "+" is in the bottom bar
  (`Views/Sidebar/Sections/SidebarBottomToolbar.swift:74`); section heads carry no button.
- **Workflows.** `WT`: Import and Export are icons (`:98,105`) and again items of the "…" menu
  (`:180,183`); Run Workflow is a button (`:161`) and an item of the same menu (`:202`); Duplicate to
  Edit (`:52`) and Run on Documents (`:138`) share one glyph (`doc.on.doc`) for two verbs. New Workflow
  is in the toolbar and in the empty state (`Views/Workflow/Library/WorkflowLibraryView.swift:155`,
  `WLV:176`), which the rule allows: an empty state may repeat the one verb that fills it.
- **Workflow bar.** Remove Context is the token's ✕ and a menu item
  (`Views/Shell/Toolbar/WorkflowBar+Context.swift:54,104`); a control and its own menu twin, allowed.
- **Pane head.** The view-mode picker (`PH:198`) is repeated as View As ▸ in the pane menu
  (`PH:202,469`): a control and its menu twin, allowed.

### Tool bars shown where they cannot act

The rule (settled 2026-11-28): a tool bar for a content kind shows only when that content is shown.

| Tools | Mounted by | With nothing to act on |
|---|---|---|
| Markup bar | the window-wide flag `showAnnotationBar` (`Views/Shell/ContentView/Layout/ContentView+WorkflowBar.swift:23`); its toggle is in the window toolbar with no condition (`Views/Shell/ContentView/ContentView+Toolbar.swift:409-413,442-456`) | **shown and inert** in Source's folder views: the Read tools post notifications that only the image page, the PDF page and the Reader listen to (`Views/Shell/Toolbar/AnnotationBar.swift:45`). **GAP** |
| Preview head: page arrows | always (`Views/Shell/PaneHead/PreviewHeadControls.swift:45`) | enabled on a folder; they fall back to a sibling swipe (`:56-57`). **GAP** |
| Preview head: the loupe and magnifier toggle | always (`PreviewHeadControls.swift:108,171-190`) | shown and inert on a folder (the cluster itself is mounted only on a page). **GAP** |
| Preview head: the modes a page publishes | `canEditSegments` is set by a page (`Views/Preview/ImageViewer/ZoomableImagePreviewMac.swift:594`, `Views/Preview/PDFViewer/PDFPageWithToolbar+HeadChrome.swift:31`) and cleared only on a multi-selection (`ContentView+PreviewPaneHead.swift:44`) | a folder shown after a page keeps the page's modes (read from the code, not seen in the app). **GAP** |
| Segment tools on a PDF page | `.pdfPage = [.reshape]` (`Views/Shell/PaneHead/PreviewPaneChrome.swift:65`) | the Shape button shows (`PreviewMarkupToolsRow.swift:97`) though a PDF page draws no shape yet. **GAP** |
| Segment tools: Delete, Join | on a page in edit | disabled until a selection, with a tooltip that does not say why (`PreviewMarkupToolsRow.swift:211-233`). **GAP** |
| "Show Folder As" | always | disabled with no reason when the selection is not a folder (`Views/Preview/PreviewFolderViewMenuSection.swift:33`). **GAP** |
| Reader bar | only on a page | Magnifier, Loupe, Edit, Annotate disabled WITH a reason (`Views/Reader/ReaderToolbar+Controls.swift:218-320`); What to Show disabled with no reason (`ReaderToolbar.swift:298-300`); the Filter menu holds one row, "No filters yet" (`:308-310`). **GAP** the last two |
| Items bottom bar | always (`Views/Library/LibraryView+Insets.swift:156`) | the overflow menu lists Sort and Row Attributes for Entities and Claims, where they do nothing (`BAB:80-81`); Sort shows on the Canvas (`Views/Library/LibraryView+MiniToolbar.swift:130`); the trash is disabled with one fixed tooltip (`BAB:205-206`). **GAP** |
| Workflow bar | `showWorkflowBar` | with nothing selected the tools are removed and the bar says "Nothing selected"; Run is disabled with a reason (`Views/Shell/Toolbar/WorkflowBar+ChainRow.swift:158-160`). As the rule asks |
| Segments filter bar | only on a page (`Views/Segments/SegmentsPaneView.swift:81`) | removed otherwise; Clear Filter disabled with no reason (`Views/Segments/SegmentsFilterBar.swift:62`) |
| Activity bar | unless graphs-only (`Views/Activity/Pane/ActivityPaneView.swift:208`) | still shown over Graph and Visual, which have no rows to filter (`:190-204`); the More menu's Archive items are never disabled (`ActivityPaneView+Chrome.swift:232-240`). **GAP** |

### The canvas

Paths under `fichero/fichero/Views/Library/ViewModes/Canvas/` unless longer.

- **Bar.** Arrange and Colour By show in Canvas mode only (`Views/Library/LibraryView+MiniToolbar.swift:51-53`,
  `CanvasArrangePicker.swift:65-72`, `CanvasColourPicker.swift:97`). Picking the CURRENT arrangement in the
  bar does nothing, while the same item in the board's context menu lays the board out again
  (`2D/CanvasSceneView.swift:676-680`): one item, two behaviours.
- **Menus.** A card: Zoom to Card, Make Bigger, Make Smaller, Normal Size, then the document's menu
  (`CanvasContextMenu.swift:98-100`). The board: New Note, Arrange By ▸, Zoom to Fit, Actual Size
  (`:58-60`). The 3D board adds a floating stack: Add, Push, Pull, Delete (`3D/CanvasSpaceView.swift:309-342`).
- **Menu bar.** View holds Zoom to Fit (⌘9), Jump Back (⌘[), Jump Forward (⌘])
  (`App/Menus/CanvasMenuCommands.swift:33-49`). No other canvas verb is in the menu bar: not New Note,
  Arrange By, Make Bigger or Smaller, Normal Size, Zoom to Card, Actual Size. Two comments still name ⌘=
  for Zoom to Fit (`CanvasContextMenu.swift:17`, `2D/CanvasOrtho2DRenderer.swift:212`).
- **Zoom.** No zoom control and no percentage on the canvas (no `scalePercent` under the folder).
- **Show and hide.** No toggle for links, sets, labels or proposals exists (`git grep -iE
  'show(Links|Sets|Labels|Proposals)'` under the folder returns nothing).
- **Hidden gestures** (`2D/CanvasSceneView.swift`, `2D/CanvasSceneView+Gestures.swift`): resize by a corner
  handle (`:257`); double-click zooms to a card (`+Gestures.swift:68-74`); a drag on the board is a
  marquee and Space-drag pans (`:273`, `CanvasModifierTracker.swift:32`); pinch, two-finger scroll and
  ⌘-scroll zoom (`:275-311`); ⌥ while dragging makes a link (`:597`); arrows move the selection
  (`CanvasKeyboardNav.swift:24`). Space-drag, ⌥-drag and ⌘-scroll have no visible twin.
- **Opening (#7110).** On a folder the view takes the remembered camera and asks for one fit
  (`2D/CanvasSceneView.swift:366-373`). The first layout that has any card restores the remembered camera
  when `CanvasCameraFit.shows` accepts it, else fits (`2D/CanvasOrtho2DRenderer.swift:213-225`). `shows`
  accepts a camera when SOME card overlaps the view and covers a tenth of it (`Engine/Cards/CanvasCameraFit.swift:45-55`),
  and nothing fits again unasked (`CanvasOrtho2DRenderer.swift:209-212`): cards that arrive or move after
  that first pass (page shapes still loading, `:253-254`; loading that gives up, `:717-740`) can all sit
  outside the view. 3D is the same (`3D/CanvasSpaceView.swift:293`, `3D/CanvasScene3DRenderer.swift:162`).
  Nothing says cards are off-screen. Read from the code; not reproduced in the app.

### The command list

There is no one command list today. `menus.one-command-table` is [GAP] (#6435); no type named for a
command table exists under `App/Menus` or `Models`. The nearest are the verb tables each rendered by
both the menu bar and context menus: `ItemVerbs` with `ItemVerbsTarget`
(`App/Menus/FocusedCommands/ItemVerbs/FocusedCommandButtons+ItemVerbs.swift:15,73`; 13 verbs),
`LineVerbsTarget`, `ActivityPaneVerbs`. The checks that exist: `scripts/check_action_surface_matrix.py`
(a ratchet over named actions on four surfaces: menu, context menu, toolbar, shortcut, with a baseline
of known gaps), `fichero/Tests/Unit/general/Views/Library/LibraryMenuParityTests.swift` (a parity table
for the Items menus), `MenuVerbsOneCodePathGuardTests`, `ItemVerbsMenuTests`,
`MenuShortcutUniquenessTests`, `scripts/check_tooltips.py`, `scripts/check_accessibility.py`. None
asks that every command is in the menu bar, and none knows the object types of the matrix above.

## What the person sees

- **Where it opens.** Nothing here is a new window or pane. The rules show in every pane head, bottom
  bar, list, canvas and context menu, and in the menu bar: a right-click on empty space or on a path
  component opens the container's menu; the density icons sit in the Reader's, the outline's and the
  canvas's bottom bar; an alert opens on the window whose action failed.
- **Empty.** An empty list or an empty canvas still answers a right-click with its container's menu,
  and an empty state shows the one button that fills it. A density toggle for a kind the page does not
  hold is dimmed and says "This page has no words". A value button with nothing selected shows the
  page's value.
- **Loading.** While a page or a board is loading, its bar's controls are in place, dimmed, each saying
  "Loading…" as its reason; nothing appears or moves in the bar when the content arrives. The canvas
  fits its cards once they have arrived.
- **Error.** A failed or refused action is an alert on the window: what failed, on what, why, and a fix
  button where one exists. A control that cannot act says why in its tooltip. A drop that was offered
  and then fails is an alert; a drop that is not offered lights nothing.
- **Acceptance.** In the test project, on the Mac: (1) every row of the command matrix marked built is
  found in the menu bar by Help › Search and in the object's context menu; (2) a right-click on empty
  space in Items, in each of its five views, shows New Folder, New Item / Import…, Paste, Run Recipe…,
  Sort ▸, View As ▸, Show Metadata, Get Info, and the same menu comes from that folder's path
  component; (3) the segment outline shows no move button, and a row moves by drag, by ⌘↑ / ⌘↓ and by
  Edit › Segments ▸ Move ▸; (4) with Source showing a folder the Markup toolbar is gone and View ›
  Markup Toolbar is disabled with its reason; (5) deleting a layout order while the engine refuses
  shows an alert that names the order and the reason; (6) a folder opened on the canvas shows its
  cards; (7) every toggle in the Reader's, the outline's and the canvas's bar names its state in its
  tooltip.

## Behaviors

Each line is new; none rewords another spec's acceptance. "file: A<n>" is the issue still to file. A
line whose design is a question above holds that question's recommendation.

### A. Every action has an entry point

- `affordances.commands.every-command-in-the-menu-bar` — **[PARTIAL]** (#6435, #7111; owner 2026-11-28; the ruling of 2026-10-10) app. Every command the app can run on an object is an item of the menu bar, under the menu `menus-and-commands.md` assigns it, enabled when it applies to the focused selection and otherwise disabled with its reason. A command that exists only in a context menu, a bar, the Inspector or a gesture is a defect. *Built:* the item, proposal, line, segment and run verbs. *Not built:* the context-only verbs listed under the gap count, the 98 cells of the matrix, every canvas verb but Zoom to Fit. *Tests:* `CommandMatrixTests` (to write: the matrix file's MB column is never empty for a verb the app has), `check_command_matrix`, a guard script (`affordances.guard.matrix-does-not-regress`).
- `affordances.commands.context-menu-holds-the-objects-commands` — **[PARTIAL]** (#6435, #7111; owner 2026-11-28) app. Wherever an object is shown (a sidebar row, an Items row, tile or card, a path component, a page, an outline row, a Reader line, a table row), a right-click on it offers that object's commands: the same set on every surface that shows it. What to do with a command that does not apply is Q5. *Not built:* the CM cells marked in the matrix (Move To…, Get Info, Quick Look and Group on a sidebar row; rotate on a row, a card and the Preview; the Models window; an entity's and a statement's Accept in the tables). *Tests:* `CommandMatrixTests` (to write: for each object type, the CM cell lists every surface that shows the type).
- `affordances.commands.frequent-has-a-chord` — **[PARTIAL]** (#6435, #7111; owner 2026-11-28) app. A command a person runs many times in a sitting has a keyboard shortcut, shown beside its menu item; the set is `menus.chords-are-standard-mac`'s. From the matrix, without one today: Duplicate (⌘D), Stop a run, Accept and Reject of an entity or a statement, Delete in the Entities, Claims and Models tables. *Tests:* `MenuShortcutUniquenessTests` (existing), `CommandMatrixTests` (to write: the KS cell of each command the matrix marks frequent is not empty).
- `affordances.commands.menu-bar-follows-the-focus` — **[PARTIAL]** (#7111; owner 2026-11-28) app. Edit › Delete, Rename and File › Duplicate act on the focused list's selection whatever the list is: Items, the sidebar, notes, workflows, entities, statements, models, runs. Where the focused list cannot take the verb the item is disabled and says why; it never acts on another pane's selection. *Built:* Items, the sidebar, runs. *Not built:* a focused note list (`IV:316-331`), the Entities and Claims tables, the Models window, a workflow's Duplicate (`LCM:505`), a folder's Duplicate with the sidebar focused (`IV:273-285`). *Tests:* `FocusedVerbRoutingTests` (to write: the target of each verb as a pure function of the focused list).
- `affordances.commands.one-word-per-verb` — **[GAP]** (#7111; owner 2026-11-28) app. One verb has one name in every menu, button and tooltip. Today: "Approve" and "Bless (verified)" for accepting an entity (`EM:118-136`, `ETV:221-229`); "Delete This Order…" and "Delete Pass" for one deletion (`ROP:53`, `IMS:56`); "Import Page From..." filed under Export (`REC:128`). *Tests:* `VerbNamesTests` (to write: a table of verb to title; each title string appears for one verb only).
- `affordances.commands.matrix-is-kept` — **[GAP]** (#7111; owner 2026-11-28) repo. The command matrix of this spec is a checked-in data file (`command-matrix.json`, beside this spec: object type, verb, and per surface the file that mounts it, or the word "absent" with its issue), and the tables above are generated from it. A new verb, a new object type or a moved mount changes the file in the same commit. *Tests:* `check_command_matrix`, a guard script (to write).

### B. What can be clicked looks like it

- `affordances.look.clickable-looks-clickable` — **[GAP]** (#5435, #7111; owner 2026-11-28) app. Anything that acts on a click is drawn as a control: a button's bezel or hover bezel (`panes.chrome.bar-buttons-hover-bezel`), a link's colour, a disclosure chevron on a row that opens something, a pop-up's chevron on a value that opens a menu. Text in the secondary colour with no other cue is never a control. A tooltip is not a cue: it is read only after the pointer has found the control. *Not built:* the lists under "Controls that act and do not look clickable". *Tests:* `check_plain_button_affordance`, a guard script (`affordances.guard.plain-button-has-an-affordance`).
- `affordances.look.one-affordance-style` — **[GAP]** (#5435, #7111; owner 2026-11-28) app. There are three shared looks and no fourth: the bar button (`PaneBarButtonStyle`), the inline link (accent colour, underlined on hover) and the row that opens (a trailing chevron, a hover background). A `.buttonStyle(.plain)` is followed by one of the three, or by a comment naming why the control needs none (it sits inside a control that already has one). *Built:* none of the three as a shared style; `.paneBarButtonStyle()` is the start of the first. *Tests:* `AffordanceStyleTests` (to write: rest, hover, pressed and disabled of each look as a pure table).
- `affordances.look.inert-is-not-drawn-as-a-control` — **[GAP]** (#7111; owner 2026-11-28) app. Text or a glyph that does nothing on a click is not drawn in a control's look: no accent colour, no chevron, no hover. One view never draws the same label as a button in one state and as inert text in another (`Views/Inspector/Notes/NoteDetailView.swift:280-286`). *Tests:* `AffordanceStyleTests` (to write: the note's link label is a link only when it has a target).
- `affordances.look.disabled-says-why` — **[PARTIAL]** (#4856, #7111; owner 2026-11-28; extends `menus.disabled-says-why` from menus to every control) app. A control that cannot be used now stays where it is, dimmed, and its tooltip gives the reason and what would enable it ("Select a line to join"). It is not hidden and not left enabled to do nothing. The one exception is a whole tool bar whose content is not shown (`affordances.toolbar.shown-only-with-its-content`). *Built:* the Reader bar's Magnifier, Loupe, Edit, Annotate; the Workflow bar's Run. *Not built:* the lists "Hidden where the rule says disabled-with-a-reason" and "Disabled with no reason"; the segment tools' Delete and Join; Clear Filter; the Items trash. *Tests:* `DisabledReasonTests` (to write: each listed control's reason as a pure function of its state; never empty while disabled). *Built (tests written, not yet run):* What to Show, Clear Filter, the Items trash and Show Folder As give a reason. *Not built:* the segment tools' Delete and Join (the pane head).
- `affordances.look.icon-only-has-a-tooltip-everywhere` — **[PARTIAL]** (#1954, #7111; owner 2026-11-28) app. An icon-only control has a tooltip and an accessibility label in every surface, not only in a toolbar: a pane head, a bar, a pill, a popover, an Inspector row, a sheet. *Built:* toolbars (`scripts/check_tooltips.py`). *Not built:* the nine sites under "Icon-only buttons with no tooltip". *Tests:* `scripts/check_tooltips.py` widened to every file under `Views/` with a shrink-only baseline (to write).

### C. Every state has a label

- `affordances.states.every-state-is-labelled` — **[GAP]** (#7111; owner 2026-11-28) app. A toggle or a control with states shows which state it is in by its glyph or its text, never by tint alone, and its tooltip and accessibility value name that state and what a click does. The first state has a label like the rest. *Not built:* the seven sites under "Unlabelled toggles and cyclers". *Tests:* `check_toggle_state_labels`, a guard script (`affordances.guard.every-state-has-a-label`), `StateLabelTests` (to write: for each control in the list, a distinct glyph or title and a distinct tooltip per state).
- `affordances.states.cycle-returns-to-start` — **[GAP]** (#7111; owner 2026-11-28) app. A control that steps through states on a click reaches every state it can show and returns to its first state after the last; no state can be shown that a click cannot reach, and none is a dead end. Today a research task's status can be blocked or cancelled and no click reaches either (`Views/Chat/Research/ResearchTasksPane+Actions.swift:77-84`). *Tests:* `CyclerTests` (to write: for each cycler, the click table visits every case of its enum once and returns to the first).
- `affordances.states.three-or-more-is-a-pop-up` — **[GAP]** (#7111; owner 2026-11-28; Q8) app. A control with three or more states is a pop-up menu button that shows the current value and lists every state; click-to-cycle stays only where every state is labelled on the control and the cycle returns to its start. The annotation check mark (`Models/AnnotationCheckCycle.swift:9-14`) and the research task status become pop-ups. *Tests:* `CyclerTests` (to write: no cycler has three or more cases without the per-state label).

### D. No gesture without a twin

- `affordances.gestures.have-a-visible-twin` — **[GAP]** (#7111; owner 2026-11-28) app. Every gesture with a modifier, every double-click, every press-and-hold and every hover that does something has a visible twin: a menu-bar item, a context-menu item or a control that does the same and, where the gesture is a chord or a modifier, shows it. The gesture stays as the fast path. *Not built:* the nine under "Hidden gestures" (Expand All and Collapse All for the ⌥-click on a chevron; Grow and Shrink Edges; Remove Point; Park the Loupe; the canvas's marquee, link-drag and pan; Open Step on a chain chip; a node's context menu; a component's children; a statement's provenance). *Tests:* `GestureTwinTests` (to write: a table of gesture to menu title; each title is mounted), `scripts/check_touch_reachable_actions.py` (existing: a double-click has another route).

### E. Density, one idiom in three panes

- `affordances.density.one-component` — **[GAP]** (#4856, #7111; owner 2026-11-28, settled: the Reader and the canvas get the same density and affordances) app. One component (`DensityBar`) draws the toggle group and the value buttons for the Reader (`reader.density.*`), the segment outline (`segment-editor.density.*`) and the canvas (`affordances.density.canvas-bar`). A toggle is a small glyph button, filled when on and outlined when off; a value button shows its value and opens a menu; both follow `panes.chrome.bar-buttons-hover-bezel`. A value button that is a `Menu` sizes its glyph by symbol configuration, never by `.frame` (the code comments `menu-label-drops-frame-modifiers`). *Tests:* `DensityBarInventoryTests` (to write).
- `affordances.density.canvas-bar` — **[GAP]** (#7110, #7111; owner 2026-11-28; Q9) app. The canvas's bottom bar has, on the left, show/hide toggles for **Links**, **Sets**, **Proposals** and **Labels** (the things `canvas-organize.md` draws on a board), and on the right **Arrange By** as a value button, **Zoom to Fit** and the zoom percentage as a value button whose menu holds Zoom In, Zoom Out, Actual Size and the fixed steps. The tools of `canvas-organize.toolbar` are in the head. Picking the current arrangement lays the board out again from the bar as it does from the board's menu. *Built:* Arrange By and Colour By as pickers. *Tests:* `CanvasDensityBarTests` (to write: the inventory; each toggle's states; the percentage follows the camera; re-picking the current arrangement lays out again).
- `affordances.canvas.opens-with-every-card-in-view` — **[BROKEN]** (#7110; owner 2026-11-28) app. A folder opened on the canvas shows its cards: the remembered camera is kept only when it shows at least one card WHOLE and the board's cards are laid out; otherwise the canvas fits all cards. When cards finish arriving after the first layout and none is in view, it fits once more. It never opens on empty space while the folder has cards. *Broken:* a folder opened with every icon off-screen (#7110); `CanvasCameraFit.shows` accepts any overlap covering a tenth of the view, and the fit runs once (`2D/CanvasOrtho2DRenderer.swift:209-225`). *Tests:* `CanvasCameraFitTests` (to write or extend: `shows` over cards wholly outside, partly inside, and arriving late; the opening camera as a pure function of the remembered camera and the cards' frames).
- `affordances.canvas.says-what-is-off-screen` — **[GAP]** (#7110; owner 2026-11-28) app. While any card of the board is outside the view, the bar shows "N cards off-screen" as a button that fits them; with every card in view it shows nothing. *Tests:* `CanvasCameraFitTests` (to write: the count as a pure function of the camera and the frames).
- `affordances.canvas.verbs-in-the-menu-bar` — **[GAP]** (#7111; owner 2026-11-28) app. The canvas's verbs are in the menu bar: New Note (File › New), Arrange By ▸, Zoom In, Zoom Out, Actual Size, Zoom to Card (View), Make Bigger, Make Smaller, Normal Size (Edit, on the selected cards), each disabled with its reason off the canvas. *Built:* Zoom to Fit, Jump Back, Jump Forward. *Tests:* `CanvasMenuCommandsTests` (to write: every `CanvasMenuItem` case is mounted in the menu bar).

### F. A failed or refused action shows an alert (settled 2026-11-28)

- `affordances.failure.alert-names-what-and-why` — **[PARTIAL]** (#7109; owner 2026-11-28, settled) app. When an action a person started (delete, rename, move, duplicate, create, import, export, run, stop, retry, an attribute change, a drop) fails or the engine refuses it, an alert on that window says what failed, on what, and why, in the engine's words where it gave any, with a fix button where a fix exists ("Grant Access…", "Show in Finder", "Try Again" only when it retries) and a dismiss. Never silent; never only a strip that dismisses itself, a caption, an inline string, a status line or a log. The strip, the caption and Activity's row may ALSO carry it. *Built:* `FailureAlertPrompt` and `.failureAlert` for sharing, pairing and the credit pause; "Drop Failed"; the export and run-refusal alerts. *Not built:* every path under "Failures that do not reach an alert". *Tests:* `FailureAlertCoverageTests` (to write: each action's failure branch sets a `FailureAlertPrompt` naming the action and the object), `check_action_failure_reaches_alert`, a guard script (`affordances.guard.failure-reaches-an-alert`).
- `affordances.failure.one-presenter` — **[GAP]** (#7109; owner 2026-11-28) app. One presenter shows every action failure: `FailureAlertPrompt` through `.failureAlert`, mounted once per window, reachable from every view and store by the window's state. `ErrorService.reportError`, `ExportPresentation.showError`, `RunRefusalAlert`, `CloudRefusalAlert` and the per-view `.alert(` strings route to it. A Retry button retries or is not shown (`ErrorService`'s only clears the alert). `documentStore.error`, which no view reads, goes. *Tests:* `FailureAlertCoverageTests` (to write: one `.failureAlert` per window scene; no second presenter type mounted).
- `affordances.failure.delete-order-alerts` — **[PARTIAL]** (#7109; owner 2026-11-28) app. Deleting a layout order that fails shows the alert: "The order could not be deleted", the engine's reason, and the order's name; a missing service is a failure too, not a silent return; after a delete the list is re-read and a failed re-read is reported, so a deleted order is never left listed. The same for the Inspector's Delete Pass. *Broken:* `ROP:114` returns with no word, `ROP:119-121` writes a caption under the picker, `ROP:117` discards the re-read's failure; `IMS:139-149` the same. *Tests:* `DeleteOrderFailureTests` (to write: each of the three branches sets the prompt; the list after a failed re-read). *Built (2026-11-28, `OrderDeletion.run`; its test is written and not yet run):* the three branches and the Inspector's Delete Pass return the alert.
- `affordances.failure.offered-drop-that-fails-alerts` — **[PARTIAL]** (#4568, #7109; owner 2026-11-28) app. A drop the app OFFERED (the target lit, the cursor showed move, copy or link) and then could not carry out is an alert naming what was dropped, where, and why. A drop the app does not offer shows the system's "no" cursor, lights nothing and says nothing (`sidebar.drop-on-content-pane-silent` is this case). No target accepts a payload and then drops it without a word. *Built:* file and document drops reach "Drop Failed". *Not built:* an entity onto a workspace and an artifact promoted (log only, `Views/Sidebar/ItemRow/SidebarItemRow+Drop.swift:135,182`, `Views/Library/ViewModes/LibraryView+CellDrop.swift:172,211`); the chat accepts every payload and keeps documents only (`Views/Chat/ChatView+Extensions.swift:152-168`); a citation drop returns false with no highlight (`Views/Inspector/Knowledge/Citations/CitationsInspectorPane.swift:99-104`); a refused outline drop of another level (`ROM:67-70`). *Tests:* `OfferedDropTests` (to write: for each target, the payloads it validates equal the payloads it performs; a failed perform sets the prompt).
- `affordances.failure.late-run-failure-is-told` — **[GAP]** (#6437, #7109; owner 2026-11-28; Q7) app. A run that fails after it started is told to the person: an alert on the window that started it while that window is open, otherwise a system notification that opens Activity at the failed row. Activity's red row is the record, never the only sign. *Tests:* `RunFailureNoticeTests` (to write: the notice's route as a pure function of whether the starting window is open).
- `affordances.failure.no-silent-catch` — **[OK]** (#7109; owner 2026-11-28) repo. No `catch` block in a view is empty or holds a comment only. *Built:* `scripts/check_no_silent_catch_in_views.py`, whose per-file allowance is empty: the six (a node's class, a note's delete, a statement's delete, an entity digest's search, the Items outline's rollup, a workflow diagram) each set a `FailureAlertPrompt` shown by `.failureAlert`. *Tests:* `fichero-server/tests/unit/scripts/test_check_no_silent_catch_in_views_7109.py`.

### G. One home per control; a tool bar only with its content

- `affordances.one-home.no-control-twice-in-a-pane` — **[GAP]** (#7111; owner 2026-11-28) app. A pane draws a control once. Two exceptions, and no other: a control and its own twin inside a menu (the pane menu's View As ▸ beside the head's picker), and an empty state's one button for the verb that fills it. A second button for the same verb at the other end of a list, and two names for one verb in one pane, are defects: the Inspector's Delete This Order… beside Delete Pass; the workflow toolbar's Import, Export and Run beside the same three in its "…" menu when both are visible. Two different verbs never share a glyph in one bar (`doc.on.doc` for Duplicate to Edit and Run on Documents, `WT:52,138`). *Tests:* `OneHomePerControlTests` (to write: per pane, the titles of its mounted buttons are unique outside menus; per bar, a glyph names one verb).
- `affordances.one-home.select-is-not-drawn-as-move` — **[GAP]** (#7111; owner 2026-11-28; Q10) app. The order picker's Previous and Next in Order (`ROP:62-67`) step the SELECTION through the order. With the move buttons gone they are the outline's only up-and-down pair; they are removed with them, since ↑ and ↓ already select (`source.editor.order-list-selection-shows-everywhere`), or, if kept, they carry a label and a glyph that cannot be read as moving a row. *Tests:* `OrderListHasNoMoveButtonsTests` (to write, shared with `segment-editor.outline.no-move-buttons`).
- `affordances.toolbar.shown-only-with-its-content` — **[PARTIAL]** (#7111; owner 2026-11-28, settled) app. A tool bar, a tool group in a pane head and a head's tool toggle exist only while their pane shows the content they act on; otherwise they are REMOVED, not disabled, and the bar's other groups close up. Their commands stay in the menu bar, disabled, with the reason. What the pane shows decides, never a window-wide flag: a page's tools go when the pane turns to a folder, and what a page published to the head (`canEditSegments`, the modes) is cleared when the pane stops showing that page. *Built:* the Markup bar (see `affordances.toolbar.markup-only-on-a-page`). *Not built:* the Preview head's page arrows, loupe, magnifier, published modes and Shape button (the pane head, `PaneHead/**`, is not in this step); the other rows marked GAP under "Tool bars shown where they cannot act". *Tests:* `ToolbarFollowsContentTests` (to write: the head's tool groups as a pure function of the pane's content kind: folder view, image page, PDF page, text, nothing; a page then a folder leaves no page tool).
- `affordances.toolbar.markup-only-on-a-page` — **[PARTIAL]** (#7111; owner 2026-11-28, settled) app. The Markup toolbar appears only when Source shows a page. In Source's folder views (Canvas, List, Icons, Table) the bar and its toggle are removed, and View › Markup Toolbar stays in the menu bar, disabled, saying "Markup needs a page: open one in Source". The person's choice to show it is kept and returns with the next page. *Built:* the bar and its toggle are drawn only while Source shows a page (`ToolbarFollowsContent`; `showAnnotationBar` is kept as the choice). *Not built:* the View › Markup Toolbar menu item and its disabled reason (the reason string is in `ToolbarFollowsContent.markupMenuReason`); the tests are written and not yet run. *Tests:* `ToolbarFollowsContentTests` (to write: Markup's presence per content kind; the menu item's reason; the choice survives a folder).
- `affordances.toolbar.no-empty-menu` — **[PARTIAL]** (#4856, #7111; owner 2026-11-28) app. A menu button whose menu has nothing to offer is not shown: the Reader's Filter with its one row "No filters yet", the Items overflow's Sort and Row Attributes on Entities and Claims, the Activity bar's filter over Graph and Visual. *Tests:* `ToolbarFollowsContentTests` (to write: no bar mounts a menu whose item list is empty or inert for the content kind). *Built (tests written, not yet run):* the Reader's Filter is not drawn, the Items overflow's Sort and Row Attributes are drawn over documents only, the Activity bar is drawn only where the centre shows rows.

### H. Empty space is the container; the path is a place to act (settled 2026-11-28)

- `affordances.context.empty-space-is-the-container` — **[GAP]** (#7111; owner 2026-11-28, settled: the Finder convention) app. A right-click on empty space in a list or a canvas shows the context menu of the CONTAINER being shown, never nothing, never a row's menu with its items disabled, and never a stand-in: Items → the current folder; Source's canvas → the page; the segment outline → the page, or the region opened as its root (`segment-editor.outline.empty-space-is-the-page`); the sidebar → the project; the workflow list → the workflows of the project; the Activity table → the run list; Notes, Entities, Claims → that list; the Models window → the models; the Trash → the Trash. A click inside the selection acts on the selection and a click on an unselected row on that row (the clicked-target rule); empty space is the third case. *Built:* the sidebar and the Trash. *Not built:* 14 of 16 surfaces ("Right-click on empty space, list by list"). *Tests:* `EmptySpaceMenuTests` (to write: for each surface, the menu for "no row clicked" is the container's table and is not empty; the outline's and the Activity table's are not the row's).
- `affordances.context.items-empty-space-menu` — **[GAP]** (#7111; owner 2026-11-28, settled) app. In the Items pane, in every view (List, Icons, Columns, Table, Canvas), empty space shows the current folder's menu, in this order: **New Folder**, **New Item / Import…**, **Paste**, **Run Recipe…**, **Sort ▸**, **View As ▸**, **Show Metadata**, **Get Info**. On the Canvas the board's own verbs (New Note, Arrange By ▸, Zoom to Fit, Actual Size) follow under a divider. Paste is disabled with its reason while the clipboard holds nothing the folder takes. A smart folder's empty space omits New Folder and Import and offers Edit Search…. *Built:* Import Files… in an empty folder and the Icons grid's gutter. *Tests:* `EmptySpaceMenuTests` (to write: the eight titles in order for each of the five views; the canvas's additions; the smart folder's variant).
- `affordances.path.component-has-the-containers-menu` — **[GAP]** (#5633, #7111; owner 2026-11-28, settled) app. A right-click on a component of a pane head's path shows THAT container's context menu: the same menu as empty space in a view of it and as its sidebar row (a folder's, a project's, a document's, a page's). A click still navigates (`panes.chrome.breadcrumb-opens-like-the-sidebar`). The list of other open projects moves to the first component's own menu, under Switch Project ▸. *Built:* one menu for the whole path that lists places to go (`PH:230-260`). *Tests:* `PathComponentMenuTests` (to write: the menu of component i equals the container menu of node i; the click's action is unchanged).
- `affordances.path.component-shows-icon-and-name` — **[PARTIAL]** (#5633, #7111; owner 2026-11-28, settled) app. Each path component shows its icon before its name: the SAME icon the sidebar shows for that node (project, folder, smart folder, document, page), so each level says what it is and reads as clickable. *Built:* an icon per kind (`PH:374-381`, `PaneCrumb.swift:23-30`). *Not built:* a smart folder's own icon; a test that the icon is the sidebar's for the same node. *Tests:* `PathComponentIconTests` (to write: for every node kind, the crumb's symbol equals the sidebar row's).
- `affordances.path.narrow-collapses-middle-to-icons` — **[PARTIAL]** (#5633, #7111; owner 2026-11-28, settled) app. When the head is too narrow for the full path the MIDDLE components collapse to their icons first, the first and the last keeping their names; then the steps the code already takes. A component shown as an icon alone keeps its click, its right-click menu, its tooltip (its name) and its drag. *Built:* six steps (`PH:214-227`), of which the second turns every folder above the last into an icon, the first included, and the icon-only form drops the hold menu and the drag (`PH:284-295`). *Tests:* `PathCollapseTests` (to write: the form chosen as a pure function of the width and the names; an icon-only component keeps its four behaviours).
- `affordances.path.hold-menu-has-a-twin` — **[GAP]** (#7111; owner 2026-11-28) app. A component's children, today a press-and-hold said only in a tooltip (`PH:391-417`), are also the last item group of its context menu (Go To ▸), so the gesture has a twin (`affordances.gestures.have-a-visible-twin`). *Tests:* `PathComponentMenuTests` (to write).

### I. Drag and drop says what it will do

- `affordances.drag.offered-drop-lights-and-delivers` — **[PARTIAL]** (#4568, #7111; owner 2026-11-28) app. Every drop target lights while a payload it takes is over it and shows the operation in the cursor (move, copy, alias, link); it lights for nothing it will not carry out. *Not built:* a tool or a document over the workflow canvas (`Views/Workflow/Canvas/WorkflowCanvasView.swift:177`, `Views/Workflow/Nodes/NodeConfigs/FilesNodeConfig.swift:93`), a citation over its pane; the highlight that sticks (#4568). *Tests:* `OfferedDropTests` (to write).
- `affordances.drag.table-row-is-the-target` — **[GAP]** (#7111; owner 2026-11-28) app. In the Items Table a folder's whole ROW takes a drop, as its row does in List; today only its Name cell does (`Views/Library/ViewModes/Table/LibraryView+TableColumns.swift:229`). *Tests:* `LibraryDropTargetTests` (to write: the drop frame per view mode).
- `affordances.drag.every-drag-has-a-command` — **[GAP]** (#7111; owner 2026-11-28) app. Nothing can be done only by dragging: Move To… (items, folders, pages), Move Into ▸ and Lift Out (segments, already in the row's menu) and Link To… (canvas cards) are commands with the same effect as the drag, in the menu bar and the context menu. *Not built:* Move To… and a page's reorder (the matrix's move and reorder rows). *Tests:* `CommandMatrixTests` (to write: a verb whose DD cell is filled has a filled MB cell).

## Guards (what a script or a test can enforce)

Each is a ratchet in the repo's idiom: it passes today against a recorded baseline that only shrinks,
and fails on a new offender. Ordered by cost.

- `affordances.guard.failure-reaches-an-alert` — **[PARTIAL]** (#7109; owner 2026-11-28) repo. An action call whose error branch neither throws to an alert presenter nor sets one fails a check, in three rungs: an empty or comment-only `catch` under `Views/`; then, in a function named for an action (delete, rename, move, duplicate, create, import, export, run, stop, retry, a `perform…`, a drop's `performDrop`), a `catch` whose body neither rethrows, nor assigns a `FailureAlertPrompt`, nor calls the presenter, and a `try?` on a service call in such a function; then a Swift test that drives each store action with a failing service and asserts the prompt. *Built:* the first rung, `scripts/check_no_silent_catch_in_views.py` (`affordances.failure.no-silent-catch`), at a count of 0. *Not built:* the second rung, a guard script `check_action_failure_reaches_alert` whose baseline is the count per file from "Failures that do not reach an alert" (about 69 log-only, 77 state-only, 35 `try?`), and the third, `FailureAlertCoverageTests`. *Tests:* `fichero-server/tests/unit/scripts/test_check_no_silent_catch_in_views_7109.py` (the first rung).
- `affordances.guard.plain-button-has-an-affordance` — **[GAP]** (#5435, #7111; owner 2026-11-28) repo. `check_plain_button_affordance`, a guard script (to write): every `.buttonStyle(.plain)` and every `.onTapGesture` on a non-control under `Views/` is followed, within the same modifier chain, by one of the affordance modifiers (`.paneBarButtonStyle()`, the link style, the row-opens style of `affordances.look.one-affordance-style`) or carries a `// affordance:` comment naming the enclosing control. Baseline: the 231 plain styles in 123 files, per file, shrink-only. It cannot run usefully before the three styles exist; until then it counts and refuses growth. *Tests:* `test_check_plain_button_affordance` (to write: a bare plain button fails, one with a style passes, a stale baseline entry fails).
- `affordances.guard.every-state-has-a-label` — **[GAP]** (#7111; owner 2026-11-28) repo. `check_toggle_state_labels`, a guard script (to write): a `Button` or `Toggle` whose label picks its glyph or tint by a ternary on a Bool has a `.help(` that depends on the same Bool (two strings), and an `.accessibilityValue` or a state-dependent `.accessibilityLabel`; a `switch` that advances an enum on a tap (a cycler) covers every case of the enum and has a per-case title. Baseline: the seven sites listed. The Swift twin, `CyclerTests`, checks the cycle itself. *Tests:* `test_check_toggle_state_labels` (to write).
- `affordances.guard.commands-are-in-the-menu-bar` — **[GAP]** (#6435, #7111; owner 2026-11-28) repo and app. Every command registered in the app's command list appears in the main menu, and in a context menu where its object is shown. Blocked on the list: `menus.one-command-table` is [GAP], and there is no one list to read. Until it exists the guard is `affordances.guard.matrix-does-not-regress`, over the verb tables that do exist (`ItemVerbs`, `LineVerbsTarget`, `ActivityPaneVerbs`, `CanvasMenuItem`): a Swift test, `VerbTablesAreMountedTests` (to write), asserts that each case of each table is rendered by a menu-bar `Commands` body and by the context menu of each surface that shows its object. When the one table lands the test reads it instead. *Tests:* `VerbTablesAreMountedTests` (to write).
- `affordances.guard.matrix-does-not-regress` — **[GAP]** (#1925, #7111; owner 2026-11-28) repo. `check_command_matrix`, a guard script (to write) reads `command-matrix.json` (`affordances.commands.matrix-is-kept`) and fails when: a cell names a file that no longer holds the title it claims (the verb left that surface: a CRUD cell regressed); a cell marked absent has no issue; an object type or a create, open, rename, delete, duplicate, move or export row is missing; the tables in this spec differ from the file. It extends the idea of `scripts/check_action_surface_matrix.py` (named actions on four surfaces) to object types and to eight surfaces; that script stays until this one covers its rows. *Tests:* `test_check_command_matrix` (to write: a removed mount fails, an absent cell without an issue fails, a filled cell passes).
- `affordances.guard.empty-space-and-path-menus` — **[GAP]** (#7111; owner 2026-11-28) app. A Swift test, `EmptySpaceMenuTests`, holds the table of surfaces (the 16 above) and asserts each one's menu for "no row clicked" is its container's and is not empty; `PathComponentMenuTests` asserts the path's. A new list or canvas is added to the table by `scripts/check_native_row_containers.py`'s inventory, so one cannot be added without a row. *Tests:* `EmptySpaceMenuTests`, `PathComponentMenuTests` (to write).

## Issues to file

The manager files these; each cites its spec line. file:line is under `fichero/fichero/`.

| # | Title | Where | Spec line |
|---|---|---|---|
| A1 | The six silent `catch` blocks in views show an alert | `Views/Components/NodeClassPicker.swift:177`, `Views/Library/Notes/NoteListView.swift:150`, `Views/Library/ViewModes/Graph/Ontology/Entity/EntityDetailView+Claims.swift:218`, `Views/Inspector/Knowledge/EntityDigestView.swift:188`, `Views/Library/LibraryOutlineModel.swift:63`, `Views/Workflow/Canvas/WorkflowDiagramPreview.swift:152` | `affordances.failure.no-silent-catch` |
| A2 | Deleting a layout order that fails shows an alert (#7109) | `Views/Components/ReadingOrderPicker.swift:113-123`, `Views/Inspector/Source/Sections/InspectorMakingSection.swift:139-149` | `affordances.failure.delete-order-alerts` |
| A3 | One failure presenter per window; the four other presenters route to it | `Views/Shell/Alert/FailureAlert.swift:6`, `Services/ErrorService.swift:33`, `App/Menus/ExportPresentation.swift:50`, `Models/DocumentStore.swift:104` | `affordances.failure.one-presenter` |
| A4 | Delete, rename, move, duplicate and create failures that only log or `try?` show an alert | the lists Delete, Rename, Move, Create under "Failures that do not reach an alert" | `affordances.failure.alert-names-what-and-why` |
| A5 | Segment-edit failures show an alert, not the self-dismissing strip | `Views/Preview/ImageViewer/Regions/Zoomable/ZoomableImagePreviewMac+SegmentEdits.swift:291,368`, `ZoomableImagePreviewMac+Regions.swift:323,354` | `affordances.failure.alert-names-what-and-why` |
| A6 | Run, stop, retry, model and knowledge-graph failures show an alert | the lists Run, Models, Knowledge graph, Save | `affordances.failure.alert-names-what-and-why` |
| A7 | A run that fails later is told to the person (after Q7) | `Views/Activity/Detail/ActivityDetailsView.swift:211-261` | `affordances.failure.late-run-failure-is-told` |
| A8 | An offered drop that fails alerts; no target accepts and drops silently | `Views/Chat/ChatView+Extensions.swift:152-168`, `Views/Inspector/Knowledge/Citations/CitationsInspectorPane.swift:99-104`, `Views/Sidebar/ItemRow/SidebarItemRow+Drop.swift:135,182` | `affordances.failure.offered-drop-that-fails-alerts` |
| A9 | The segment outline has no move buttons; the four moves are in the row's menu (#7111 part 13) | `Views/Components/ReadingOrderList.swift:205-213,336-348` | `segment-editor.outline.no-move-buttons` |
| A10 | Previous / Next in Order is not drawn as a second move pair (after Q10) | `Views/Components/ReadingOrderPicker.swift:62-67` | `affordances.one-home.select-is-not-drawn-as-move` |
| A11 | One name for deleting an order; no second button for it in the Inspector | `Views/Components/ReadingOrderPicker.swift:53`, `Views/Inspector/Source/Sections/InspectorMakingSection.swift:56` | `affordances.one-home.no-control-twice-in-a-pane`, `affordances.commands.one-word-per-verb` |
| A12 | The workflow toolbar draws Import, Export and Run once; two verbs do not share a glyph | `Views/Workflow/WorkflowToolbar.swift:52,98,105,138,161,180,183,202` | `affordances.one-home.no-control-twice-in-a-pane` |
| A13 | The Markup toolbar and its toggle show only when Source shows a page | `Views/Shell/ContentView/Layout/ContentView+WorkflowBar.swift:23`, `Views/Shell/ContentView/ContentView+Toolbar.swift:409-413` | `affordances.toolbar.markup-only-on-a-page` |
| A14 | The Preview head drops a page's tools when the pane turns to a folder | `Views/Shell/PaneHead/PreviewHeadControls.swift:45,108`, `Views/Shell/ContentView/Layout/ContentView+PreviewPaneHead.swift:44` | `affordances.toolbar.shown-only-with-its-content` |
| A15 | No empty or inert menu in a bar (Reader Filter, Items overflow, Activity) | `Views/Reader/ReaderToolbar.swift:308-310`, `Views/Library/LibraryView+BottomActionBar.swift:80-81`, `Views/Activity/Pane/ActivityPaneView.swift:190-208` | `affordances.toolbar.no-empty-menu` |
| A16 | Disabled controls say why (segment Delete and Join, Clear Filter, the trash, Show Folder As, and the listed sites) | `Views/Shell/PaneHead/PreviewMarkupToolsRow.swift:211-233`, `Views/Segments/SegmentsFilterBar.swift:62`, `Views/Library/LibraryView+BottomActionBar.swift:205-206` | `affordances.look.disabled-says-why` |
| A17 | Items: empty space shows the folder's eight-item menu in every view | `Views/Library/LibraryView+ContextMenu.swift:121-129`, `ViewModes/Table/LibraryView+TableView.swift:27`, `ViewModes/Canvas/CanvasContextMenu.swift:59` | `affordances.context.items-empty-space-menu` |
| A18 | Empty space is the container in the outline, Source, Reader, workflows, Activity, Notes, Entities, Claims, Models | "Right-click on empty space, list by list" | `affordances.context.empty-space-is-the-container`, `segment-editor.outline.empty-space-is-the-page` |
| A19 | A path component's right-click is that container's menu | `Views/Shell/PaneHead/PaneHead.swift:230-260` | `affordances.path.component-has-the-containers-menu`, `affordances.path.hold-menu-has-a-twin` |
| A20 | Path icons equal the sidebar's; the middle collapses to icons first and icon-only components keep their behaviours | `Views/Shell/PaneHead/PaneHead.swift:214-227,284-295,374-381` | `affordances.path.component-shows-icon-and-name`, `affordances.path.narrow-collapses-middle-to-icons` |
| A21 | A folder opens on the canvas with its cards in view; off-screen cards are counted (#7110) | `Views/Library/ViewModes/Canvas/Engine/Cards/CanvasCameraFit.swift:45-55`, `2D/CanvasOrtho2DRenderer.swift:209-225` | `affordances.canvas.opens-with-every-card-in-view`, `affordances.canvas.says-what-is-off-screen` |
| A22 | The canvas's verbs are in the menu bar | `App/Menus/CanvasMenuCommands.swift:33-49`, `Views/Library/ViewModes/Canvas/CanvasContextMenu.swift:58-100` | `affordances.canvas.verbs-in-the-menu-bar` |
| A23 | The density bar: one component; the Reader's toggles and value buttons | `Views/Reader/ReaderToolbar.swift` | `affordances.density.one-component`, `reader.density.*` |
| A24 | The outline's density: what differs on a row, the page's values in the head row, the toggles | `Views/Components/ReadingOrderList.swift`, `Views/Segments/SegmentsPaneView.swift:129` | `segment-editor.density.*` |
| A25 | The canvas's density bar: Links, Sets, Proposals, Labels; zoom percentage | `Views/Library/LibraryView+MiniToolbar.swift:51-53` | `affordances.density.canvas-bar` |
| A26 | Orientation of a region or a line is a verb with a visible value (#7108) | `Models/SegmentEdit.swift:78-88` | `reader.density.value-buttons-show-and-change`, `segment-editor.density.row-shows-what-differs` |
| A27 | Script and language can be set from the attribute menu | `Views/Components/SegmentAttributeMenu.swift:49-53` | `reader.density.value-buttons-show-and-change` |
| A28 | Three shared affordance looks; status text and captions that act are drawn as controls | "Controls that act and do not look clickable" | `affordances.look.one-affordance-style`, `affordances.look.clickable-looks-clickable`, `affordances.look.inert-is-not-drawn-as-a-control` |
| A29 | Every toggle and cycler labels each state; cyclers return to their start | "Unlabelled toggles and cyclers" | `affordances.states.every-state-is-labelled`, `affordances.states.cycle-returns-to-start`, `affordances.states.three-or-more-is-a-pop-up` |
| A30 | Hidden gestures get a menu twin (Expand All, Collapse All, Remove Point, Grow and Shrink Edges, and the rest) | "Hidden gestures" | `affordances.gestures.have-a-visible-twin` |
| A31 | Icon-only buttons outside toolbars have tooltips; the tooltip guard reads every view | "Icon-only buttons with no tooltip" | `affordances.look.icon-only-has-a-tooltip-everywhere` |
| A32 | Edit › Delete, Rename and File › Duplicate reach the focused note, entity, statement, model and workflow lists | `App/Menus/FocusedCommands/ItemVerbs/FocusedCommandButtons+ItemVerbs.swift:273-331` | `affordances.commands.menu-bar-follows-the-focus` |
| A33 | Context-only verbs join the menu bar (folder Share…, Run Step ▸, a note's and a workflow's verbs, entity and statement verbs, Models) | the list under the gap count | `affordances.commands.every-command-in-the-menu-bar` |
| A34 | Move To… for items, folders and pages; a page's reorder as a command; ⌘D | the matrix's move, reorder and duplicate rows | `affordances.drag.every-drag-has-a-command`, `affordances.commands.frequent-has-a-chord` |
| A35 | Copy and Paste of items | the Item matrix's copy, paste row | `affordances.context.items-empty-space-menu`, `affordances.commands.every-command-in-the-menu-bar` |
| A36 | Tags: assign, unassign, rename and delete a tag | the Tag matrix | `affordances.commands.every-command-in-the-menu-bar` |
| A37 | Notes: New Note on a row and in the menu bar; a free note; export | the Note matrix | `affordances.commands.context-menu-holds-the-objects-commands` |
| A38 | One word for accepting an entity; Accept for a statement in the table and the Inspector | `Views/Inspector/Knowledge/Entities/DocumentInspectorEntitiesTab+Menus.swift:118-136`, `Views/Library/ViewModes/Table/EntitiesTableView.swift:221-229` | `affordances.commands.one-word-per-verb` |
| A39 | The Items Table takes a drop on a folder's whole row; drop targets light for what they take | `Views/Library/ViewModes/Table/LibraryView+TableColumns.swift:229`, `Views/Workflow/Canvas/WorkflowCanvasView.swift:177` | `affordances.drag.table-row-is-the-target`, `affordances.drag.offered-drop-lights-and-delivers` |
| A40 | The command matrix as a data file, and its guard | this spec's matrix | `affordances.commands.matrix-is-kept`, `affordances.guard.matrix-does-not-regress` |
| A41 | Guards: plain buttons, state labels, action failures, verb tables mounted, empty-space menus | `scripts/` | `affordances.guard.*` |

## Build order

Smallest first; each step is three to five related lines, one reviewable commit with its tests. Steps
1.x need no answer from the owner. A step marked "after Q<n>" waits for that answer.

### Stage 1 — Say it when it fails, and stop drawing what cannot act

#### Step 1.1 — The silent catches and the order delete
- Behaviours: `affordances.failure.no-silent-catch`, `affordances.failure.delete-order-alerts`, `affordances.guard.failure-reaches-an-alert`
- Tests: fichero-server/tests/unit/scripts/test_check_no_silent_catch_in_views_7109.py, DeleteOrderFailureTests
- Size: S

#### Step 1.2 — The outline loses its buttons
- Behaviours: `segment-editor.outline.no-move-buttons`, `affordances.one-home.select-is-not-drawn-as-move`, `affordances.one-home.no-control-twice-in-a-pane`
- Tests: OrderListHasNoMoveButtonsTests, OneHomePerControlTests
- Size: S

#### Step 1.3 — Tool bars follow the content
- Behaviours: `affordances.toolbar.markup-only-on-a-page`, `affordances.toolbar.shown-only-with-its-content`, `affordances.toolbar.no-empty-menu`, `affordances.look.disabled-says-why`
- Tests: ToolbarFollowsContentTests, DisabledReasonTests
- Size: M

#### Step 1.4 — The canvas opens on its cards
- Behaviours: `affordances.canvas.opens-with-every-card-in-view`, `affordances.canvas.says-what-is-off-screen`, `affordances.canvas.verbs-in-the-menu-bar`
- Tests: CanvasCameraFitTests, CanvasMenuCommandsTests
- Size: M

### Stage 2 — Empty space and the path

#### Step 2.1 — The Items pane's empty space
- Behaviours: `affordances.context.items-empty-space-menu`, `affordances.drag.table-row-is-the-target`
- Tests: EmptySpaceMenuTests, LibraryDropTargetTests
- Size: M

#### Step 2.2 — Every other list and canvas
- Behaviours: `affordances.context.empty-space-is-the-container`, `segment-editor.outline.empty-space-is-the-page`, `affordances.guard.empty-space-and-path-menus`
- Tests: EmptySpaceMenuTests, OutlineEmptySpaceMenuTests
- Depends on: 2.1
- Size: M

#### Step 2.3 — The path
- Behaviours: `affordances.path.component-has-the-containers-menu`, `affordances.path.component-shows-icon-and-name`, `affordances.path.narrow-collapses-middle-to-icons`, `affordances.path.hold-menu-has-a-twin`
- Tests: PathComponentMenuTests, PathComponentIconTests, PathCollapseTests
- Depends on: 2.1
- Size: M

### Stage 3 — Failures reach one alert

#### Step 3.1 — One presenter
- Behaviours: `affordances.failure.one-presenter`, `affordances.failure.alert-names-what-and-why`
- Tests: FailureAlertCoverageTests
- Size: M

#### Step 3.2 — Drops and late runs (after Q7)
- Behaviours: `affordances.failure.offered-drop-that-fails-alerts`, `affordances.failure.late-run-failure-is-told`, `affordances.drag.offered-drop-lights-and-delivers`
- Tests: OfferedDropTests, RunFailureNoticeTests
- Depends on: 3.1
- Size: M

### Stage 4 — Looks and states

#### Step 4.1 — Three looks, and the guard that counts
- Behaviours: `affordances.look.one-affordance-style`, `affordances.look.clickable-looks-clickable`, `affordances.look.inert-is-not-drawn-as-a-control`, `affordances.guard.plain-button-has-an-affordance`
- Tests: AffordanceStyleTests, test_check_plain_button_affordance
- Size: M

#### Step 4.2 — States and tooltips (after Q8)
- Behaviours: `affordances.states.every-state-is-labelled`, `affordances.states.cycle-returns-to-start`, `affordances.states.three-or-more-is-a-pop-up`, `affordances.guard.every-state-has-a-label`, `affordances.look.icon-only-has-a-tooltip-everywhere`
- Tests: StateLabelTests, CyclerTests, test_check_toggle_state_labels
- Size: M

#### Step 4.3 — Gestures get twins
- Behaviours: `affordances.gestures.have-a-visible-twin`
- Tests: GestureTwinTests
- Size: M

### Stage 5 — Density (after Q1, Q2, Q9)

#### Step 5.1 — The component and the Reader
- Behaviours: `affordances.density.one-component`, `reader.density.show-hide-toggles-in-the-bar`, `reader.density.value-buttons-show-and-change`, `reader.density.same-idiom-as-outline-and-canvas`
- Tests: DensityBarInventoryTests, ReaderDensityBarTests, ReaderValueButtonsTests
- Size: M

#### Step 5.2 — The outline
- Behaviours: `segment-editor.density.row-shows-what-differs`, `segment-editor.density.head-row-shows-the-pages-values`, `segment-editor.density.show-hide-toggles`
- Tests: OutlineRowDensityTests, OutlineHiddenKindTests
- Depends on: 5.1
- Size: M

#### Step 5.3 — The canvas
- Behaviours: `affordances.density.canvas-bar`
- Tests: CanvasDensityBarTests
- Depends on: 5.1
- Size: M

### Stage 6 — The matrix closes

#### Step 6.1 — The matrix as data, and its guard
- Behaviours: `affordances.commands.matrix-is-kept`, `affordances.guard.matrix-does-not-regress`, `affordances.guard.commands-are-in-the-menu-bar`
- Tests: test_check_command_matrix, VerbTablesAreMountedTests
- Size: M

#### Step 6.2 — The menu bar reaches every list
- Behaviours: `affordances.commands.menu-bar-follows-the-focus`, `affordances.commands.one-word-per-verb`, `affordances.commands.frequent-has-a-chord`
- Tests: FocusedVerbRoutingTests, VerbNamesTests
- Depends on: 6.1
- Size: M

#### Step 6.3 — The missing cells, one object type per commit
- Behaviours: `affordances.commands.every-command-in-the-menu-bar`, `affordances.commands.context-menu-holds-the-objects-commands`, `affordances.drag.every-drag-has-a-command`
- Tests: CommandMatrixTests
- Depends on: 6.1
- Size: L

Step 6.3 is Size L on purpose: it is fourteen object types and is cut into one step per type (issues
A32 to A38) when the matrix file exists and the owner has ordered the types.

## Test matrix

| Leg | This surface? | Pins | File |
|-----|---------------|------|------|
| Pure rule (Swift) | y | menus per surface, the path's forms, the camera on open, cyclers, reasons | `fichero/Tests/Unit/general/…` (the test names above) |
| Availability (Swift) | y | every verb table case is mounted in the menu bar and its context menus | `VerbTablesAreMountedTests` |
| Backend (pytest) | n | no engine change | — |
| Guard scripts (pytest) | y | the five guards | `fichero-server/tests/unit/scripts/test_check_*.py` |
| MCP | n | the three MCP gaps of the matrix are the engine contract's, not this spec's | — |
| CLI | n | — | — |
| Click-around (XCUITest, Mac) | y | right-click on empty space and on a path component; a failed delete shows an alert | `fichero/Tests/UI/…` (to write) |
| iPhone, iPad | n | Mac first; long-press on empty space is a later slice | — |
| Load | n | — | — |
