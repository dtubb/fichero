@testable import Fichero
import Testing

/// `affordances.toolbar.*` (#7133, #7135): which bars and menus are drawn, as a function of what the pane shows.
@Suite("Toolbar follows content")
struct ToolbarFollowsContentTests {
    @Test("what Source shows is a page only for one document that is not a folder")
    func sourceShowsPage() {
        #expect(ToolbarFollowsContent.sourceShowsPage(selectionCount: 1, shownIsFolder: false))
        #expect(!ToolbarFollowsContent.sourceShowsPage(selectionCount: 1, shownIsFolder: true))
        #expect(!ToolbarFollowsContent.sourceShowsPage(selectionCount: 0, shownIsFolder: nil))
        #expect(!ToolbarFollowsContent.sourceShowsPage(selectionCount: 3, shownIsFolder: false))
    }

    @Test("the Markup toggle and bar are removed over a folder view; the choice survives and returns with a page")
    func markupOnlyOnAPage() {
        #expect(!ToolbarFollowsContent.markupToggleShown(sourceShowsPage: false))
        #expect(ToolbarFollowsContent.markupToggleShown(sourceShowsPage: true))
        #expect(!ToolbarFollowsContent.markupBarShown(chosen: true, sourceShowsPage: false))
        #expect(!ToolbarFollowsContent.markupBarShown(chosen: false, sourceShowsPage: true))
        // page, then folder, then page: the same choice draws the bar again
        let chosen = true
        #expect(ToolbarFollowsContent.markupBarShown(chosen: chosen, sourceShowsPage: true))
        #expect(!ToolbarFollowsContent.markupBarShown(chosen: chosen, sourceShowsPage: false))
        #expect(ToolbarFollowsContent.markupBarShown(chosen: chosen, sourceShowsPage: true))
    }

    @Test("the menu item names why it is disabled over a folder, and has no reason on a page")
    func markupMenuReason() {
        #expect(ToolbarFollowsContent.markupMenuReason(sourceShowsPage: false) == "Markup needs a page: open one in Source")
        #expect(ToolbarFollowsContent.markupMenuReason(sourceShowsPage: true) == nil)
    }

    @Test("a menu with no item that acts is not shown: the Reader's Filter holds none yet")
    func noEmptyMenu() {
        #expect(!ToolbarFollowsContent.menuShown(actionableItems: 0))
        #expect(ToolbarFollowsContent.menuShown(actionableItems: 2))
        #expect(!ToolbarFollowsContent.menuShown(actionableItems: ToolbarFollowsContent.readerFilterItems))
    }

    @Test("the Items overflow offers Sort and Row Attributes over documents only, not Entities or Claims")
    func itemsOverflow() {
        for kind in LibraryContentKind.allCases {
            #expect(ToolbarFollowsContent.itemsOverflowShowsDocumentControls(contentKind: kind) == (kind == .documents))
        }
    }

    @Test("the Activity bar is drawn where the centre shows rows, not over Graph, Visual or the full-size graphs")
    func activityBar() {
        #expect(ToolbarFollowsContent.activityBarShown(showsHead: true, offersCentreViews: true, graphsFull: false, centreIsTable: false))
        #expect(ToolbarFollowsContent.activityBarShown(showsHead: false, offersCentreViews: true, graphsFull: false, centreIsTable: true))
        #expect(!ToolbarFollowsContent.activityBarShown(showsHead: false, offersCentreViews: true, graphsFull: false, centreIsTable: false))
        #expect(!ToolbarFollowsContent.activityBarShown(showsHead: false, offersCentreViews: true, graphsFull: true, centreIsTable: true))
        #expect(ToolbarFollowsContent.activityBarShown(showsHead: false, offersCentreViews: false, graphsFull: false, centreIsTable: false))
        #expect(!ToolbarFollowsContent.activityBarShown(showsHead: false, offersCentreViews: false, graphsFull: true, centreIsTable: false))
    }
}
