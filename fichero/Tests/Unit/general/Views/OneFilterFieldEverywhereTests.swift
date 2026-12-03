@testable import Fichero
import Foundation
import SwiftUI
import Testing

/// #7102: one filter field everywhere. The sidebar, the item list, Source, the Reader and Segments mount the one
/// `PaneFilterField`: the same glyph, the same font, in the pane's bottom bar. No pane keeps a field of its own.
@MainActor
struct OneFilterFieldEverywhereTests {
    @Test func theFieldHasOneFontForEveryHost() {
        #expect(PaneFilterField<EmptyView>.font == Font.body)
        #expect(PaneFilterField<Text>.font == PaneFilterField<EmptyView>.font)
    }

    @Test func aPaneWithNoFilterTogglesShowsTheGlyphAloneNeverAnEmptyMenu() {
        #expect(!PaneFilterField<EmptyView>.hasMenu)
        #expect(PaneFilterField<Text>.hasMenu)
    }

    /// The Reader's find runs through the shared field: its one clear button (or deleting the text) ends the find.
    @Test func emptyingTheReadersFieldEndsTheFind() {
        let find = ReaderSearchState()
        find.isActive = true
        find.setQuery("capilla")
        #expect(find.query == "capilla")
        #expect(find.isActive)
        find.recordMatches(3)
        find.setQuery("")
        #expect(find.query.isEmpty)
        #expect(!find.isActive)
        #expect(find.matchCount == 0)
        #expect(find.currentIndex == 0)
    }

    /// The Source page under the bar's filter: every box while it is off; the boxes of what it leaves while on.
    @Test func theSourcePageDrawsOnlyWhatTheFilterLeaves() {
        #expect(SegmentsFilter.draws(segmentId: "l1", shown: nil))
        #expect(SegmentsFilter.draws(segmentId: nil, shown: nil))
        #expect(SegmentsFilter.draws(segmentId: "l1", shown: ["l1", "r1"]))
        #expect(!SegmentsFilter.draws(segmentId: "l2", shown: ["l1", "r1"]))
        #expect(!SegmentsFilter.draws(segmentId: nil, shown: ["l1"]))
    }

    /// The bar's "N of M" comes from the kept result and the kept total, not from a walk of the page per redraw.
    @Test func theSourceBarsCountIsReadFromWhatWasKept() throws {
        #expect(SegmentsFilter.count(of: nil, total: 34) == nil)
        let kept = SegmentsFilter.Result(matched: ["l1", "l2"], shown: ["l1", "l2", "r1"])
        let count = try #require(SegmentsFilter.count(of: kept, total: 34))
        #expect(count.matched == 2)
        #expect(count.total == 34)
    }
}
