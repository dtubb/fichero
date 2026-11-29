import Foundation

/// Which bars and menus are drawn, and why a dimmed control is dimmed, as pure rules
/// (`affordances.toolbar.*`, `affordances.look.disabled-says-why`, #7133, #7135, #7136). The views read these and draw nothing of
/// their own accord.
enum ToolbarFollowsContent {
    // MARK: - The Markup toolbar

    /// The Markup toolbar and its toggle exist only while Source shows a page: the Read tools post notifications that only the
    /// image page, the PDF page and the Reader listen to, so over a folder view the bar is inert.
    static func markupToggleShown(sourceShowsPage: Bool) -> Bool { sourceShowsPage }

    /// The bar needs the person's choice AND a page. The choice is kept while there is no page and returns with the next one.
    static func markupBarShown(chosen: Bool, sourceShowsPage: Bool) -> Bool { chosen && sourceShowsPage }

    /// The menu item's disabled reason (View › Markup Toolbar), nil while a page is shown.
    static func markupMenuReason(sourceShowsPage: Bool) -> String? {
        sourceShowsPage ? nil : "Markup needs a page: open one in Source"
    }

    /// What Source shows: a page is one document that is not a folder, with nothing else selected beside it.
    static func sourceShowsPage(selectionCount: Int, shownIsFolder: Bool?) -> Bool {
        guard selectionCount <= 1, let shownIsFolder else { return false }
        return !shownIsFolder
    }

    // MARK: - A menu with nothing to offer

    /// A menu button is mounted only when its menu has an item that does something.
    static func menuShown(actionableItems: Int) -> Bool { actionableItems > 0 }

    /// The Reader's Filter menu holds no filter yet, so it is not drawn.
    static let readerFilterItems = 0

    /// The Items bar's overflow lists Sort and Row Attributes only over documents; Entities and Claims have neither.
    static func itemsOverflowShowsDocumentControls(contentKind: LibraryContentKind) -> Bool { contentKind == .documents }

    /// The Activity bar filters rows, so it is drawn only where the centre shows rows: the Table, or a pane's own table. Graph
    /// and Visual have none, and nor has the graphs made full size.
    static func activityBarShown(showsHead: Bool, offersCentreViews: Bool, graphsFull: Bool, centreIsTable: Bool) -> Bool {
        if showsHead { return true }
        if offersCentreViews && !graphsFull { return centreIsTable }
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
