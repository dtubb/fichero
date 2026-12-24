# Drag and drop: one grammar for every pane — Design Spec (#8203)

> Milestone: menus-and-commands
> Manual: TBD — a "Drag and drop" page for the user manual's Part I (the modifier keys, what a drop between projects
> does, what the Dock icon takes) once the rulings below are built.
>
> **Status: DRAFT.** Written 2026-12-20 from the owner's rulings in #8203 (between projects a drop copies, within a
> project it moves and ⌥ copies; a PDF, image or folder dropped on the Dock imports into the front project after a
> Link / Copy / Move sheet) and two read-only reviews of the code at `origin/integration` (2026-12-19), checked against
> the code. This file is the home of drag and drop. The pane-by-pane table stays in `ui/affordances-and-commands.md`
> ("Drag and drop, pane by pane", written 2026-11-28 and rechecked by both reviews); the bullets other specs hold are
> listed under "Owned elsewhere" and stay where they are.

Legend: **[OK]** built · **[GAP]** decided, not built · **[BROKEN]** the code contradicts the rule ·
**[PROPOSED]** not yet ruled. Paths are under `fichero/fichero/` unless they start with `docs/`, `scripts/` or
`fichero/Tests/`. Line numbers are from 2026-12-20 and drift; the symbol is the anchor.

## Intent

A drag does what the Finder would do with the same keys: the cursor's badge says what will happen before the drop, a
target lights only for what it will carry out, a drop that fails says so, and nothing can be done only by dragging.

## The grammar

| Where the drop lands | Plain drag | ⌥ | ⌘⌥ | Today |
|---|---|---|---|---|
| A folder or the root, same project | move | copy | alias | built: `sidebarDropOperation` (`Views/Sidebar/ItemRow/SidebarDropOperation.swift`), the cursor badge from the drop delegate |
| Another project | **copy** (owner, #8203) | copy | refused (`transfer.alias.not-between-projects`) | plain drag MOVES through the transfer sheet (`transfer.app.drag-sidebar`, `ProjectTransferStore`) |
| Another project, with ⌘ | move | — | — | [PROPOSED]: the Finder's key for a move between volumes |
| The Trash | move to the Trash | — | — | built (`Views/Sidebar/Trash/SidebarTrashRow.swift`) |
| The Finder or the Desktop | export the original as a file; nothing in the project changes | — | — | built for items and sidebar rows (`Models/Document.swift`, `LibraryItemDrag`; `SidebarDragID`); `transfer.app.drag-to-finder` holds the file promises |
| The Dock icon (PDF, image, folder) | the Link / Copy / Move sheet, then import into the front project (owner, #8203) | — | — | a folder imports as Copy with no sheet; `Info.plist` declares only the `.library` bundle |

Three payloads carry library items: `LibraryItemDrag` (`Models/Document.swift`), `SidebarDragID`
(`Views/Sidebar/ItemRow/SidebarDragID.swift`) and `SegmentDrag` (`Models/SegmentMover.swift`). A new pane uses one of
them; it never adds a fourth for the same thing.

## Behaviors

- `dnd.between-projects-copies` — **[GAP]** (#8203, owner ruling) a plain drag of items onto another project copies
  them; the cursor shows the copy badge before the drop and the transfer sheet opens on Copy. Within a project a plain
  drag moves and ⌥ copies, as built. Supersedes the plain-drag move of `transfer.app.drag-sidebar` (a note there points
  here). Acceptance: the drop grammar returns copy for a plain drag whose source and target projects differ, and move
  for the same drag within one project. *Test:* `ProjectTransferDropGrammarTests` (the new case not yet written).
- `dnd.between-projects-command-moves` — **[PROPOSED]** (#8203) holding ⌘ while dragging onto another project moves
  (the Finder's key for a move between volumes); the cursor shows the move badge. Not ruled: the owner's ruling names
  the copy only. Acceptance: the grammar returns move for ⌘ across projects. *Test:* `ProjectTransferDropGrammarTests`
  (the new case not yet written).
- `dnd.dock-drop-asks-link-copy-move` — **[GAP]** (#8203, owner ruling) a PDF, an image or a folder dropped on the Dock
  icon, or opened with Open With, brings the app forward and opens a sheet in the front project's window: Link (keep
  the originals where they are), Copy, Move, and Cancel, then imports into that project's Inbox with the chosen
  `IngestMode` (`Services/ImportServiceTypes.swift`). Today `openOrImport` (`FicheroApp.swift`) imports a folder as Copy
  with no sheet into the current or global library, and `Info.plist` declares only the `.library` bundle, so the Dock
  should refuse a PDF or an image (to see on screen). Acceptance: `Info.plist` lists PDF, image and folder types as
  Viewer; a Dock-opened URL produces the sheet's request and the chosen mode reaches `importFiles`. *Test:*
  `DockDropImportTests.swift` (not yet written).
- `dnd.dock-drop-says-what-happened` — **[GAP]** (#8203) a Dock or Finder import ends with words a person sees: where
  it went and how many came in, the failed count beside the imported one, and with no project open a project chooser.
  Today a missing library and an import error go to the log only (`FicheroApp.swift`, `importAppOpenedURL`, the two
  `logger.error` lines). Acceptance: each of the four outcomes reaches the window's presenter
  (`affordances.failure.one-presenter`). *Test:* `DockDropImportTests.swift` (not yet written).
- `dnd.no-silent-swallow` — **[GAP]** (#8203) a target accepts only the payloads it will use, and returns true only when
  it used them. Today the chat accepts every payload and keeps only documents
  (`Views/Chat/ChatView+Extensions.swift`), and the Citations pane takes a drop with no highlight and returns false
  silently (`Views/Inspector/Knowledge/Citations/CitationsInspectorPane.swift`). The lighting half is
  `affordances.drag.offered-drop-lights-and-delivers`. Acceptance: each target's accepted types are the types its handler
  reads, and a refused drop gives the cursor's no badge. *Test:* `DropTargetTableTests.swift` (not yet written).
- `dnd.pane-head-path-takes-drops` — **[GAP]** (#8203) a folder in a pane head's path takes a drop of items and moves
  them into that folder by the grammar above, as the Finder's and Xcode's path bars do. Today crumbs are drag sources
  only and the comment above `crumbDragPayload` (`Views/Shell/PaneHead/PaneHead.swift`) says "drag and droppable".
  Acceptance: a drop on a crumb runs the same operation as a drop on that folder's sidebar row. *Test:*
  `DropTargetTableTests.swift` (not yet written).
- `dnd.spring-loaded-folders` — **[GAP]** (#8203) holding a drag over a closed folder in the sidebar or the Items list
  opens it after the system's spring-loading delay, so a drop can reach a folder several levels down. Acceptance: a held
  drag over a closed folder row expands it. *Test:* `SpringLoadedFolderUITests.swift` (not yet written).
- `dnd.content-drags-out-as-files` — **[GAP]** (#8203) the Source page and a page thumbnail drag out as the page's image,
  a region as its crop, an Activity run's output or log as its file; dropped on the Finder they write that file, dropped
  on another pane they act as the item they belong to. Today only items and sidebar rows export a file.
  Acceptance: each source offers a file representation of the right type. *Test:* `DragOutRepresentationTests.swift`
  (not yet written).
- `dnd.export-carries-the-right-file` — **[GAP]** (#8203) dragging out exports what was dragged and nothing internal: a
  PDF page gives that page, not the whole PDF; a group with no one source file, a missing or offline original and a
  deleted source give no file representation and say why on the drop; two files of one name both arrive. Today
  `LibraryItemDrag.exportsSourceFile` (`Models/Document.swift`) says yes for a document, page or group with an id,
  whatever is on disk. A text editor receives text, never an internal identifier or JSON. Acceptance: each case above
  gives the representation it names. *Test:* `DragOutRepresentationTests.swift` (not yet written).
- `dnd.between-panes` — **[GAP]** (#8203) the drops a researcher reaches for between panes exist: a document onto the
  Workflow bar as the run's input; a sidebar or Finder item onto the canvas at the drop point; a canvas card out to the
  sidebar, the Finder or a chat; a document or selected text onto the Notes list to make a note; an entity onto Reader
  text. Each is a row of the pane-by-pane table when built. Acceptance: each drop does what its words say, through the
  same action as its menu command. *Test:* `DropTargetTableTests.swift` (not yet written).
- `dnd.table-of-payloads-and-targets` — **[GAP]** (#8203) one table, as a value, says for each payload on each target
  what happens (the operation, or refused), and a test walks it, so a new pane cannot take or give a drag without a row.
  Today each grammar has its own test folder (`DragDropTests`, `LibraryDropPairingTests`, `SidebarDropReorderTests`) and
  nothing ties them. Acceptance: every `.onDrop`, `.dropDestination` and `.draggable` site is named in the table.
  *Test:* `DropTargetTableTests.swift` (not yet written).

## Every drag has a command

`affordances.drag.every-drag-has-a-command` owns the rule. The commands, from the second review:

| Drag | Command |
|---|---|
| Import files | File › Import |
| Export the original | File › Export a Copy |
| Move to a folder | Move To… (`Views/Sidebar/Move/MoveCopyToMenu.swift`) |
| Copy to another project | Copy to Project… |
| Reorder | Move Up / Move Down |
| Indent | Indent / Outdent (the outline, `Views/Components/ReadingOrderList.swift`) |
| Move a pane, make a split | Move Pane, Split Right / Split Below |
| Move to the Trash | Move to Trash ⌘⌫ |

## Owned elsewhere (not repeated here)

| Bullet | Spec | What it holds |
|---|---|---|
| the pane-by-pane table | `ui/affordances-and-commands.md` | what each pane gives and takes today |
| `affordances.drag.offered-drop-lights-and-delivers`, `affordances.drag.table-row-is-the-target`, `affordances.drag.every-drag-has-a-command` | `ui/affordances-and-commands.md` | lighting, the Table's whole row, a command per drag |
| `affordances.failure.offered-drop-that-fails-alerts` | `ui/affordances-and-commands.md` | a failed drop alerts |
| `transfer.app.drag-sidebar`, `transfer.app.drag-items-and-canvas`, `transfer.app.drop-checks-project`, `transfer.app.result-sheet`, `transfer.app.drag-to-finder`, `transfer.app.drag-to-another-mac` | `source/moving-between-projects.md` | the transfer between projects and its sheet |
| `library.drag.across-libraries-copies-and-out-to-finder` | `ui/library-view-modes.md` | between libraries a drag copies; out to the Finder exports |
| `move.drop-on-a-project-moves`, `move.cross-library-rejected-not-silently-dropped`, `create.drop.folder-or-image-imports-like-the-menu` | `ui/sidebar-crud.md` | sidebar drops |
| `import.dock-drop-folder-reliable` | `importer/importer.md` | a Dock folder imports like a window drop |
| `panes.head.drag-to-rearrange` | `ui/panes-workspaces.md` | dragging a pane by its head |
| `segment-editor.reassign-by-drag`, `source.editor.order-list-drag-reorders-and-reparents` | `ui/segment-editor.md`, `source/segment-editor-crud.md` | segment drags |

## What the person sees

- **Where it opens:** a drag starts in a pane (the sidebar, Items, Source, Reader), in the Finder or on the Dock icon;
  the drop lands on a pane, a folder row, a pane head's path or the Dock icon.
- **Empty:** a drag over a target that will not carry it out lights nothing, and the cursor shows no badge
  (`dnd.no-silent-swallow`).
- **Loading:** an import from a Dock or Finder drop shows its progress as a job in Activity, as any import does.
- **Error:** a drop that fails says so on screen, naming the file and the reason, not only in the log
  (`dnd.dock-drop-says-what-happened`).
- **Acceptance:** between projects a plain drag copies, within a project it moves and ⌥ copies; a PDF, image or folder
  dropped on the Dock asks Link, Copy or Move and imports into the front project.

## Build order

The drag and drop step is in the build order (the GitHub Project's milestones; snapshot `milestones.txt`), section "Mac interface quality (#8203)": the between-projects grammar
and the Dock sheet first (the owner's rulings), then the silent targets, then the path drops, spring loading and the
drags out, with the payload table test written first.
