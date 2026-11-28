@testable import Fichero
import SwiftUI
import Testing

/// `panes.head.one-menu-button` (#6741): Pane Options ▸ holds only what the pane's kind has -- Font ▸ for a Reader,
/// Show ▸ (the page's overlays) for Source, Order ▸ for Layout Order -- in that order.
@MainActor
struct PaneOptionsTests {
    private let some = SourceShowSwitches(image: .constant(true))

    @Test("Source's overlays are Pane Options ▸ Show ▸; a Reader's Font is Font ▸; a pane with neither has none")
    func optionsFollowTheKind() {
        #expect(PaneMenuEntries.paneOptions(offersFont: false, show: some, offersOrder: false) == [.show])
        #expect(PaneMenuEntries.paneOptions(offersFont: true, show: nil, offersOrder: false) == [.font])
        #expect(PaneMenuEntries.paneOptions(offersFont: false, show: nil, offersOrder: false).isEmpty)
    }

    @Test("the options keep one order: Font, Show, Order")
    func optionsKeepOneOrder() {
        #expect(PaneMenuEntries.paneOptions(offersFont: true, show: some, offersOrder: true) == [.font, .show, .order])
    }

    /// #6010: a page still loading publishes no switches; Show ▸ is still there, saying so, never a menu that vanishes.
    @Test("Show ▸ says when there is nothing to display yet")
    func nothingToDisplayYet() {
        #expect(!SourceShowSwitches().hasSwitches)
        #expect(SourceShowSwitches(image: .constant(true)).hasSwitches)
        #expect(SourceShowSwitches(wordBoxes: .constant(true)).hasSwitches)
    }
}
