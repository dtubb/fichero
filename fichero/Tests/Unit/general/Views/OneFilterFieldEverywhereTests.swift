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
}
