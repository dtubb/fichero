@testable import Fichero
import Testing

/// The owner, 2026-11-28: Pane ▸ holds each kind as a submenu of its views, so a pane becomes Items as a List, or Source
/// in Segments, in one choice (`panes.head.one-menu-button`).
@MainActor
struct PaneKindViewsTests {
    @Test("Pane ▸ Items ▸ lists the Items views a person can pick")
    func itemsViews() {
        #expect(PaneSpec.Kind.library.viewChoices.map(\.id) == ViewDisplayMode.selectableCases.map(\.rawValue))
        #expect(PaneSpec.Kind.library.viewChoices.map(\.title) == ViewDisplayMode.selectableCases.map(\.label))
    }

    @Test("Pane ▸ Source ▸ lists Read, Segments and Image")
    func sourceViews() {
        #expect(PaneSpec.Kind.preview.viewChoices.map(\.id) == PreviewWorkMode.allCases.map(\.rawValue))
    }

    @Test("a kind whose view cannot be set from the menu yet stays one choice under Pane ▸")
    func otherKindsAreOneChoice() {
        for kind in [PaneSpec.Kind.reading, .segments, .activity] {
            #expect(kind.viewChoices.isEmpty)
        }
    }
}
