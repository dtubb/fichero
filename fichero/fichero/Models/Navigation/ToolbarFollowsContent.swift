import Foundation

/// Which bars and menus are drawn, and why a dimmed control is dimmed, as pure rules
/// (`affordances.toolbar.*`, `affordances.look.disabled-says-why`, #7133, #7135, #7136). The views read these and draw nothing of
/// their own accord.
enum ToolbarFollowsContent {
    // MARK: - The Markup toolbar

    /// The bar needs the person's choice AND a page. The choice is kept while there is no page and returns with the next one.
    static func markupBarShown(chosen: Bool, sourceShowsPage: Bool) -> Bool { chosen && sourceShowsPage }

    /// What Source shows: a page is one document that is not a folder, with nothing else selected beside it.
    static func sourceShowsPage(selectionCount: Int, shownIsFolder: Bool?) -> Bool {
        guard selectionCount <= 1, let shownIsFolder else { return false }
        return !shownIsFolder
    }

    // MARK: - A menu with nothing to offer

    /// The Items bar's overflow lists Sort and Row Attributes only over documents; Entities and Claims have neither.
    static func itemsOverflowShowsDocumentControls(contentKind: LibraryContentKind) -> Bool { contentKind == .documents }

    /// The Activity filter filters rows, so it is drawn only where the centre shows rows: the Table, the Visual timeline (it draws the
    /// filtered rows) or a pane's own table. Graph and Recipes' Visual have none, and nor has the graphs made full size.
    static func centreShowsRows(_ view: ActivityCentreView, onRecipes: Bool) -> Bool {
        view == .table || (view == .visual && !onRecipes)
    }

    static func activityFilterShown(showsHead: Bool, offersCentreViews: Bool, graphsFull: Bool, centreShowsRows: Bool) -> Bool {
        if showsHead { return true }
        if offersCentreViews && !graphsFull { return centreShowsRows }
        return !graphsFull
    }

    // MARK: - A disabled control says why

    /// The Reader's What to Show menu with no switch to flip (a page still loading, or whose original did not load).
    static func whatToShowReason(hasSwitches: Bool) -> String? {
        hasSwitches ? nil : "Nothing to show or hide yet: the page is still loading"
    }

    /// The segment filter's Clear Filter.
    static func clearFilterReason(isActive: Bool) -> String? {
        isActive ? nil : "No filter is set"
    }

    /// The Items bar's trash: nothing selected, or a view whose rows are not items.
    static func trashReason(selectionCount: Int, showingEntities: Bool) -> String? {
        if showingEntities { return "Entities are deleted from their own list, not moved to the Trash" }
        if selectionCount == 0 { return "Select an item to move it to the Trash" }
        return nil
    }

    /// The head's Show Folder As section.
    static func showFolderAsReason(selectionIsFolder: Bool) -> String? {
        selectionIsFolder ? nil : "Select a folder to choose how it is shown"
    }
}
