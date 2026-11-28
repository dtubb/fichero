@testable import Fichero
import SwiftUI
import Testing

/// `panes.head.one-menu-button` / `panes.chrome.one-filter-pattern` (#6741): what a Segments row shows is chosen in the
/// bottom bar's Metadata, not in the head's view menu; the head keeps nothing of it.
@MainActor
struct SegmentsRowChoicesTests {
    @Test("the Segments head's view chooser carries no row choices")
    func headHasNoRowChoices() {
        let chooser = SegmentsPaneView.headSelector(lens: .constant(.list))
        #expect(chooser.extraLensMenu == nil, "Show in Rows or Other Readings is back in the head's view menu")
        #expect(chooser.lenses == SegmentsPane.Lens.allCases)
    }

    @Test("the bottom bar's Metadata holds the row choices it is given, and says so when it has none")
    func metadataHoldsTheRowChoices() {
        #expect(SegmentsFilterBar.metadataSaysNothing(nil))
        #expect(!SegmentsFilterBar.metadataSaysNothing(AnyView(Text("Show in Rows"))))
    }
}
