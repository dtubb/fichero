@testable import Fichero
import Foundation
import Testing

/// #5652 slice 2: the Read menu became Page with the Segment menu folded in, and Project › Read › Reading ▸ holds
/// Run the Recipe on This Folder…. The menus themselves cannot be mounted in a unit target; what they say and act on
/// can. What breaks without these: a Page › Segments item that greys out with no word, or a Reading ▸ item (or a
/// folder's context menu) that runs the recipe on the wrong folder. The bar's shape (no Read, no Segment menu; Page's
/// items) is `MenuTerminologyBoundaryTests.testPageMenuReplacesReadAndSegment`; the moved chords are
/// `MenuShortcutUniquenessTests.pageMenuChordsAreUnique`.
@MainActor
@Suite("Page › Segments and Project › Read › Reading ▸ (#5652 slice 2)")
struct PageMenuTests {
    @Test("Page › Segments says why its verbs cannot act, once, under Edit Segments")
    func segmentsSayWhy() {
        #expect(SegmentMenuContent.reason(hasPage: false, selected: 0)
            == "Show a page in \(SourcePane.name) to edit its segments")
        #expect(SegmentMenuContent.reason(hasPage: true, selected: 0) == "Select segments on the page")
        #expect(SegmentMenuContent.reason(hasPage: true, selected: 2) == nil, "a selection is the edit state: no mode is asked for")
        #expect(SegmentMenuContent.reason(hasPage: true, selected: 1) == nil)
    }

    @Test("Reading ▸ › Run the Recipe says why it cannot act")
    func readingSaysWhy() {
        #expect(FocusedRunRecipeOnFolderButton.disabledReason(hasProject: false, hasSelection: false).map { String(localized: $0) }
            == "Open a project to run its recipe")
        #expect(FocusedRunRecipeOnFolderButton.disabledReason(hasProject: true, hasSelection: false).map { String(localized: $0) }
            == "Select an item or a folder to run the recipe on")
        #expect(FocusedRunRecipeOnFolderButton.disabledReason(hasProject: true, hasSelection: true) == nil)
    }
}
