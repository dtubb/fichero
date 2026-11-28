@testable import Fichero
import Foundation
import SwiftUI
import Testing

/// #7102: one filter field everywhere. The sidebar, the item list, Source, the Reader and Segments mount the one
/// `PaneFilterField`: the same glyph, the same font, in the pane's bottom bar. No pane keeps a field of its own.
@MainActor
struct OneFilterFieldEverywhereTests {
    @Test func theFieldSetsItsOwnFontSoEveryHostShowsTheSameSize() throws {
        let field = try AppSource.text("Views/Components/PaneFilterField.swift")
        #expect(field.contains(".font(Self.font)"))
        #expect(PaneFilterField<EmptyView>.font == Font.body)
    }

    @Test func aPaneWithNoFilterTogglesShowsTheGlyphAloneNeverAnEmptyMenu() {
        #expect(!PaneFilterField<EmptyView>.hasMenu)
        #expect(PaneFilterField<Text>.hasMenu)
    }

    @Test func theReaderFindsThroughTheSharedField() throws {
        let reader = try AppSource.text("Views/Reader/Page/ReadingPaneView+Tabs.swift")
        #expect(reader.contains("PaneFilterField("))
        #expect(reader.contains("accessibilityID: \"readerFindField\""))
        #expect(!reader.contains("TextField("), "the Reader has a field of its own again")
        #expect(!reader.contains("ToolbarSymbols.findField"), "the search loupe is back in the Reader's bar")
        #expect(!reader.contains("ToolbarSymbols.clearField"), "a second clear button beside the field's own")
    }

    @Test func theSegmentsBarIsTheSharedFieldWithItsFacetsInTheFieldsMenu() throws {
        let bar = try AppSource.text("Views/Segments/SegmentsFilterBar.swift")
        #expect(bar.contains("PaneFilterField(text: $filter.query, accessibilityID: \"segments.filter.field\") { facets }"))
        #expect(!bar.contains("TextField("), "the Segments bar has a field of its own again")
        #expect(!bar.contains("slider.horizontal.3"), "a second filter menu beside the field's own")
    }

    @Test func theSourceBarMountsTheSameFieldAndThePageDrawsOnlyWhatTheFilterLeaves() throws {
        let bar = try AppSource.text("Views/Reader/ReaderToolbar.swift")
        #expect(bar.contains("SegmentsFilterBar(filter: segmentsFilter"))
        #expect(!bar.contains("TextField("))
        let source = try AppSource.text("Views/Preview/ImageViewer/ZoomableImagePreviewMac+Overlays.swift")
        #expect(source.contains("segmentsFilter: $sourceFilter"))
        #expect(!source.contains("SegmentsFilter.options(in:"), "the filter's options are worked out on every bar redraw")
        let boxes = try AppSource.text("Views/Preview/ImageViewer/Regions/Zoomable/ZoomableImagePreviewMac+Regions.swift")
        #expect(boxes.contains("SegmentsFilter.draws(segmentId: $0.box.segmentId, shown: filterShown)"))

        #expect(SegmentsFilter.draws(segmentId: "l1", shown: nil))
        #expect(SegmentsFilter.draws(segmentId: nil, shown: nil))
        #expect(SegmentsFilter.draws(segmentId: "l1", shown: ["l1", "r1"]))
        #expect(!SegmentsFilter.draws(segmentId: "l2", shown: ["l1", "r1"]))
        #expect(!SegmentsFilter.draws(segmentId: nil, shown: ["l1"]))
    }

    @Test func noPaneKeepsAFilterFieldOfItsOwn() throws {
        for host in ["Views/Sidebar/Sections/SidebarBottomToolbar.swift", "Views/Library/LibraryView+MiniToolbar.swift",
                     "Views/Reader/ReaderToolbar.swift", "Views/Reader/Page/ReadingPaneView+Tabs.swift",
                     "Views/Segments/SegmentsFilterBar.swift"] {
            let text = try AppSource.text(host)
            #expect(!text.contains("TextField("), "\(host) draws a text field of its own")
            #expect(text.contains("PaneFilterField(") || text.contains("SegmentsFilterBar("), "\(host) lost the shared field")
        }
    }
}
