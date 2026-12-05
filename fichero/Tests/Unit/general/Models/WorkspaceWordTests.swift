@testable import Fichero
import XCTest

/// `research.words.workspace-means-a-layout` (#6961): the phrases that named a
/// research folder as a workspace or a project appear in no app source file.
final class WorkspaceWordTests: XCTestCase {
    private let retiredPhrases = [
        "Save as Workspace",
        "New Workspace",
        "Research Workspace",
        "Research Project",
    ]

    func testNoAppSourceNamesAResearchFolderAWorkspaceOrProject() throws {
        let root = try AppSource.root(from: #filePath, environment: [:])
        let files = try XCTUnwrap(FileManager.default.enumerator(at: root, includingPropertiesForKeys: nil))
        var scanned = 0
        var hits: [String] = []
        for case let url as URL in files where url.pathExtension == "swift" {
            let text = try String(contentsOf: url, encoding: .utf8)
            scanned += 1
            for phrase in retiredPhrases where text.contains(phrase) {
                hits.append("\(url.lastPathComponent): \(phrase)")
            }
        }
        XCTAssertGreaterThan(scanned, 100, "the sweep must find the app's sources")
        XCTAssertEqual(hits, [], "a research folder is never called a workspace or a project in the app")
    }

    func testTheCreationNamesSayResearchFolder() throws {
        let definition = ItemTypeRegistry().definitions.first { $0.id == "workspace" }
        XCTAssertNil(definition, "the workspace type is offered only when its handler is injected")

        let registry = ItemTypeRegistry()
        registry.createWorkspace = {}
        XCTAssertEqual(registry.definitions.first { $0.id == "workspace" }?.name, "Research Folder")
    }
}
