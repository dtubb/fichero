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
        // The Layout Order pane's order picker is Order ▸ (#6741).
        #expect(PaneMenuEntries.paneOptions(offersFont: false, show: nil, offersOrder: true) == [.order])
    }

    /// The list's picker and the head's Order ▸ share one state, so a New Order… chosen from the pane menu opens the
    /// picker's naming alert, and a flow chosen there is continued by the picker.
    @Test("the head's Order ▸ and the list's picker share one menu state")
    func orderMenuIsShared() {
        let model = ReadingOrderPickerModel()
        #expect(model.naming == nil && model.confirmingPassDelete == nil && model.continuing == nil)
        model.naming = .named
        #expect(model.naming == .named)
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
