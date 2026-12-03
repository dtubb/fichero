@testable import Fichero
import SwiftUI
import Testing

/// `panes.head.one-menu-button` (#6741): Pane Options ▸ holds only what the pane's kind has -- Font ▸ for a Reader,
/// Order ▸ for Layout Order. Source's overlays are the bottom bar's Metadata (owner 2026-11-28: "Metadata is where you
/// choose what to show").
@MainActor
struct PaneOptionsTests {
    @Test("a Reader's Font is Font ▸; Layout Order's picker is Order ▸; a pane with neither has none")
    func optionsFollowTheKind() {
        #expect(PaneMenuEntries.paneOptions(offersFont: true, offersOrder: false) == [.font])
        #expect(PaneMenuEntries.paneOptions(offersFont: false, offersOrder: true) == [.order])
        #expect(PaneMenuEntries.paneOptions(offersFont: false, offersOrder: false).isEmpty)
        #expect(PaneMenuEntries.paneOptions(offersFont: true, offersOrder: true) == [.font, .order])
    }

    /// #6010: a page still loading has no switches; the bar's Metadata is still there, saying so.
    @Test("the Source bar's Metadata says when there is nothing to display yet")
    func nothingToDisplayYet() {
        #expect(!SourceShowSwitches().hasSwitches)
        #expect(SourceShowSwitches(image: .constant(true)).hasSwitches)
        #expect(SourceShowSwitches(wordBoxes: .constant(true)).hasSwitches)
    }
}
