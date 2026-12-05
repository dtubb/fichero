@testable import Fichero
import XCTest

/// `research.words.workspace-means-a-layout` (#6961): the research folder's creation name.
final class WorkspaceWordTests: XCTestCase {
    func testTheCreationNamesSayResearchFolder() throws {
        let definition = ItemTypeRegistry().definitions.first { $0.id == "workspace" }
        XCTAssertNil(definition, "the workspace type is offered only when its handler is injected")

        let registry = ItemTypeRegistry()
        registry.createWorkspace = {}
        XCTAssertEqual(registry.definitions.first { $0.id == "workspace" }?.name, "Research Folder")
    }
}
