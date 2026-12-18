@testable import Fichero
import XCTest

/// `panes.chrome.one-pane-menu` (#5435), first slice: the head's + and its right-click list the same
/// entries (split, pin, close) from one view, and the menu's Close and the right-click run one close path.
/// Source-shape guard.
@MainActor
final class PaneMenuEntriesShapeTests: XCTestCase {
    func testPlusAndRightClickShareTheEntries() throws {
        let menu = try AppSource.code("Views/Shell/PaneHead/PaneChromeMenu.swift")
        let head = try AppSource.code("Views/Shell/PaneHead/PaneHead.swift")
        XCTAssertTrue(menu.contains("struct PaneMenuEntries: View"))
        XCTAssertTrue(
            menu.contains("viewAs: viewAs, currentViewTitle: viewTitle, splitActions: splitActions"),
            "the + no longer renders the shared entries")
        XCTAssertTrue(head.contains(".contextMenu {\n                PaneMenuEntries("), "the head lost its right-click menu")
        XCTAssertEqual(PaneMenuItem.pin.title, "Pin Pane", "pane menu lost Pin Pane")
    }

    func testCloseIsOnePath() throws {
        let head = try AppSource.code("Views/Shell/PaneHead/PaneHead.swift")
        XCTAssertEqual(head.components(separatedBy: "closePane()").count - 1, 2,
                       "the definition, and the one context the menu button and the right-click share (#7103)")
    }

    /// #6741: the forbidden leftovers of the old head and menu stay gone (an absence check).
    func testNoPinButtonNoSecondPinTitleNoOneStepSplit() throws {
        let menu = try AppSource.code("Views/Shell/PaneHead/PaneChromeMenu.swift")
        let head = try AppSource.code("Views/Shell/PaneHead/PaneHead.swift")
        XCTAssertFalse(head.contains("pinToggle"), "the head still places its own pin button")
        XCTAssertFalse(head.contains("paneHeadPinToggle"))
        XCTAssertFalse(menu.contains("\"Unpin Pane\""), "a checked toggle needs no second title")
        XCTAssertFalse(menu.contains("\"Split Vertical\""), "the one-step duplicate entry is replaced by the submenu")
        XCTAssertFalse(menu.contains("\"Split Horizontal\""))
        // #7103: a menu Toggle or a destructive button drew no icon; one pane menu per head, at its far left.
        XCTAssertFalse(menu.contains("Toggle(isOn: isPinned)"))
        XCTAssertFalse(menu.contains("role: .destructive"))
        XCTAssertEqual(head.components(separatedBy: "PaneChromeMenu(").count - 1, 1, "a second pane menu on the head")
    }
}
