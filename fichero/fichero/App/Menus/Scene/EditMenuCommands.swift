import SwiftUI

/// The Edit menu's undo/redo and text-editing groups, as one `Commands` element so the scene's `body` stays small
/// (#8515). Moved from `FicheroApp.body`'s `.commands` block unchanged.
struct EditMenuCommands: Commands {
    @CommandsBuilder
    var body: some Commands {
        // Edit menu — ⌘Z drives the audited-action undo (#2015), replacing
        // SwiftUI's view-local UndoManager items so there's exactly one Undo.
        // ⌘⇧Z Redo added (menu audit 2026-09-17): this group previously
        // supplied Undo only, so text editors had no way back once undone.
        CommandGroup(replacing: .undoRedo) {
            UndoLastActionButton()
            RedoLastActionButton()
        }

        // Edit menu
        // REPLACING, not after: `after: .pasteboard` left the system's own
        // Select All in place, so the Edit menu showed TWO rows — ours with
        // the shortcut and the system's disabled beneath it (Daniel, live
        // 2026-08-23). One chord, one row, one owner. `.textEditing` is the
        // group that carries Select All; the app has no menu-driven Find
        // (its search surfaces own ⌘F themselves), so nothing else in the
        // group is being displaced.
        CommandGroup(replacing: .textEditing) {
            // ⌘A, routed by focus (#4376). It disables itself whenever the
            // app has no business claiming ⌘A — so the reader's WebKit
            // surface still gets its own select-all through the responder
            // chain.
            SelectAllButton()

            Divider()

            FocusedRenameButton()

            FocusedDeleteButton()
                .keyboardShortcut(.delete, modifiers: [.command])

            // Exclude / Include, Bookmark…, Add to Workspace…: the context menus' own items (#5652).
            FocusedItemOrganiseButtons()
            // Proposed Document ▸ and Direction ▸: the Items list's own menus (#5652).
            FocusedProposalAndDirectionMenus()

            // The Trash's verbs (#5243): the same components the Trash pane's context menu shows.
            FocusedPutBackButton()
            FocusedEmptyTrashButton()

            GroupItemsMenuSection()

            // Edit › Segments ▸ (#6413; was Page › Segments).
            SegmentsEditMenu()

            Divider()

            // Find section (CD 2026-09-16): ⌘F "Search" is the native library
            // search field (`.searchable` owns ⌘F — no menu twin, so no second
            // owner of the chord); ⌘⌥F "Find in Page" finds within the focused
            // document. Two distinct finds, both here where macOS users expect them.
            ShowFindBarButton()
        }
    }
}
