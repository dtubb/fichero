@testable import Fichero
import SwiftUI
import Testing

/// `panes.head.one-menu-button` (#6741, #7041): Pane Options ▸ holds only what the pane's kind has -- Order ▸ for Layout
/// Order; Font is the material's, not the pane's. Source's overlays are the bottom bar's Metadata (owner 2026-11-28: "Metadata is where you
/// choose what to show").
@MainActor
struct PaneOptionsTests {
    @Test("Layout Order's picker is Order ▸; a pane without one has no options")
    func optionsFollowTheKind() {
        #expect(PaneMenuEntries.paneOptions(offersOrder: true) == [.order])
        #expect(PaneMenuEntries.paneOptions(offersOrder: false).isEmpty)
    }

    /// #6010: a page still loading has no switches; the bar's Metadata is still there, saying so.
    @Test("the Source bar's Metadata says when there is nothing to display yet")
    func nothingToDisplayYet() {
        #expect(!SourceShowSwitches().hasSwitches)
        #expect(SourceShowSwitches(image: .constant(true)).hasSwitches)
        #expect(SourceShowSwitches(wordBoxes: .constant(true)).hasSwitches)
    }
}
