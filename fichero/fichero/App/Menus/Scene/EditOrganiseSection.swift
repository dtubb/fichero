import SwiftUI

/// The Edit menu's item, trash, grouping, segments and find rows: what follows Delete in the text-editing group. Rename and
/// Delete stay in `FicheroApp.body` beside Select All, so the action-surface matrix finds them there (#8515).
struct EditOrganiseSection: View {
    var body: some View {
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
