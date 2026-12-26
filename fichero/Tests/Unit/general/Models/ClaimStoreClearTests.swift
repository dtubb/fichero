@testable import Fichero
import XCTest

/// `kg.clear` (#8582): the Clear graph menu clears through the store, as one step on the window's stack.
final class ClaimStoreClearTests: XCTestCase {
    func testClearGraphRunsThroughTheStoreAndRegistersOneNamedStep() throws {
        let view = try AppSource.text("Views/Inspector/Knowledge/KnowledgeGraph/KnowledgeGraphInspectorSection+Actions.swift")
        XCTAssertTrue(view.contains("claimStore.clearGraph("))
        XCTAssertTrue(view.contains("steps: windowSteps"))
        XCTAssertFalse(view.contains("kgCurationService.clearGraph("))

        let store = try AppSource.text("Models/ClaimStore+Clear.swift")
        XCTAssertTrue(store.contains("UndoableChange.run("))
        XCTAssertTrue(store.contains("\"Clear Graph\""))
    }

    func testClearGraphShowsTheCountsBeforeItClears() throws {
        let view = try AppSource.text("Views/Inspector/Knowledge/KnowledgeGraph/KnowledgeGraphInspectorSection+Actions.swift")
        XCTAssertTrue(view.contains("claimStore.clearPreview("))
        XCTAssertTrue(view.contains("Couldn't count the graph to clear"))
        XCTAssertTrue(view.contains("Couldn't clear the graph"))
    }
}
