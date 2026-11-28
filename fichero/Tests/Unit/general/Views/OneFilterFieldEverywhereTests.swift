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
}
