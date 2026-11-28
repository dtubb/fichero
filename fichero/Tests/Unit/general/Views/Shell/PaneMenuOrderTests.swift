@testable import Fichero
import Foundation
import Testing

/// `panes.head.one-menu-button` / `panes.chrome.one-pane-menu` (#6741): every pane's menu is the same menu in the same
/// order; an entry a kind lacks is shown disabled, never a different menu.
@MainActor
struct PaneMenuOrderTests {
    private let everything = PaneMenuEntries.Has(
        kindSwitcher: true, viewAs: true, paneOptions: true, split: true, focus: true, fullScreen: true, pin: true, link: true,
        close: true
    )

    @Test("the menu's entries are one list, in the spec's order")
    func oneOrder() {
        // The owner, 2026-11-28: Focus on Pane, Full Screen, Pin Pane, Close Pane; Link is Follow Focus, a submenu.
        #expect(PaneMenuItem.allCases == [
            .pane, .viewAs, .paneOptions, .splitRight, .splitBelow, .focus, .fullScreen, .pin, .link, .close
        ])
        #expect(PaneMenuItem.allCases.map(\.title) == [
            "Pane", "View As", "Pane Options", "Split Right", "Split Below", "Focus on Pane", "Full Screen", "Pin Pane",
            "Follow Focus", "Close Pane"
        ])
    }

    @Test("every pane lists every entry in that order; what it lacks is disabled, not missing")
    func sameMenuInEveryPane() {
        let sole = PaneMenuEntries.Has(kindSwitcher: true, viewAs: false, paneOptions: false, split: true, focus: true,
                                       fullScreen: true, pin: false, link: false, close: false)
        for has in [everything, sole, PaneMenuEntries.Has()] {
            #expect(PaneMenuEntries.rows(has).map(\.item) == PaneMenuItem.allCases)
        }
        let rows = PaneMenuEntries.rows(sole)
        #expect(rows.first { $0.item == .viewAs }?.enabled == false)
        #expect(rows.first { $0.item == .close }?.enabled == false)
        #expect(rows.first { $0.item == .pane }?.enabled == true)
    }

    @Test("Follow Focus is there in every pane, disabled until panes can be linked (panes.link.from-the-pane-menu)")
    func linkIsDisabledUntilBuilt() {
        #expect(PaneMenuEntries.rows(everything).first { $0.item == .link }?.enabled == PaneMenuEntries.linkingIsBuilt)
        #expect(!PaneMenuEntries.linkingIsBuilt)
    }

    @Test("Pin Pane is a checked toggle; the rest are submenus or buttons")
    func pinIsAToggle() {
        #expect(PaneMenuItem.pin.control == .toggle)
        #expect([PaneMenuItem.pane, .viewAs, .paneOptions, .splitRight, .splitBelow, .link].allSatisfy { $0.control == .submenu })
        #expect([PaneMenuItem.focus, .fullScreen, .close].allSatisfy { $0.control == .button })
    }

    @Test("Font sits under Pane Options, never at the menu's top level")
    func fontIsAPaneOption() {
        #expect(!PaneMenuItem.allCases.map(\.title).contains("Font"))
        #expect(PaneMenuEntries.paneOptions(offersFont: true, offersOrder: false) == [.font])
    }

    @Test("Focus on Pane acts on the pane it is chosen in, and Leave Focus on that same pane")
    func focusActsOnItsOwnPane() {
        let mine = UUID(), other = UUID()
        #expect(PaneMenuEntries.focusing(leaf: mine, focused: nil) == mine)
        #expect(PaneMenuEntries.focusing(leaf: mine, focused: other) == mine)
        #expect(PaneMenuEntries.focusing(leaf: mine, focused: mine) == nil)
    }
}
