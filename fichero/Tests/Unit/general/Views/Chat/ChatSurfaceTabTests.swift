@testable import Fichero
import XCTest

/// Locks the chat's two views, Conversation and Scope (`research.ux.chat-has-two-views`). A regression
/// here means a view was added, dropped or reordered — the surface's shape is a product
/// decision, so guard it.
final class ChatSurfaceTabTests: XCTestCase {
    func testTabOrderIsTheConvergedSurface() {
        XCTAssertEqual(
            ChatSurfaceTab.allCases,
            [.conversation, .scope]
        )
    }

    func testEveryTabHasTitleIconHelp() {
        for tab in ChatSurfaceTab.allCases {
            XCTAssertFalse(tab.title.isEmpty)
            XCTAssertFalse(tab.icon.isEmpty)
            XCTAssertFalse(tab.help.isEmpty)
        }
    }

    func testNoViewNamesPlanCompareKnowledgeOrSources() {
        XCTAssertEqual(ChatSurfaceTab.allCases.map(\.rawValue), ["conversation", "scope"])
        XCTAssertEqual(ChatSurfaceTab.allCases.map(\.title), ["Conversation", "Scope"])
    }
}
