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

    @Test("the Markup bar is removed over a folder view; the choice survives and returns with a page")
    func markupOnlyOnAPage() {
        #expect(!ToolbarFollowsContent.markupBarShown(chosen: true, sourceShowsPage: false))
        #expect(!ToolbarFollowsContent.markupBarShown(chosen: false, sourceShowsPage: true))
        // page, then folder, then page: the same choice draws the bar again
        let chosen = true
        #expect(ToolbarFollowsContent.markupBarShown(chosen: chosen, sourceShowsPage: true))
        #expect(!ToolbarFollowsContent.markupBarShown(chosen: chosen, sourceShowsPage: false))
        #expect(ToolbarFollowsContent.markupBarShown(chosen: chosen, sourceShowsPage: true))
    }

    @Test("the Items overflow offers Sort and Row Attributes over documents only, not Entities or Claims")
    func itemsOverflow() {
        for kind in LibraryContentKind.allCases {
            #expect(ToolbarFollowsContent.itemsOverflowShowsDocumentControls(contentKind: kind) == (kind == .documents))
        }
    }

    @Test("the centre shows filtered rows in the Table and in the Visual timeline, not in Graph or Recipes' Visual")
    func centreShowsRows() {
        #expect(ToolbarFollowsContent.centreShowsRows(.table, onRecipes: false))
        #expect(ToolbarFollowsContent.centreShowsRows(.visual, onRecipes: false))
        #expect(!ToolbarFollowsContent.centreShowsRows(.visual, onRecipes: true))
        #expect(!ToolbarFollowsContent.centreShowsRows(.graph, onRecipes: false))
    }

    @Test("the Activity filter is drawn where the centre shows rows, not over Graph, Recipes' Visual or the full-size graphs")
    func activityFilter() {
        #expect(ToolbarFollowsContent.activityFilterShown(
            showsHead: true, offersCentreViews: true, graphsFull: false, centreShowsRows: false
        ))
        #expect(ToolbarFollowsContent.activityFilterShown(
            showsHead: false, offersCentreViews: true, graphsFull: false, centreShowsRows: true
        ))
        #expect(!ToolbarFollowsContent.activityFilterShown(
            showsHead: false, offersCentreViews: true, graphsFull: false, centreShowsRows: false
        ))
        #expect(!ToolbarFollowsContent.activityFilterShown(
            showsHead: false, offersCentreViews: true, graphsFull: true, centreShowsRows: true
        ))
        #expect(ToolbarFollowsContent.activityFilterShown(
            showsHead: false, offersCentreViews: false, graphsFull: false, centreShowsRows: false
        ))
        #expect(!ToolbarFollowsContent.activityFilterShown(
            showsHead: false, offersCentreViews: false, graphsFull: true, centreShowsRows: false
        ))
    }
}
