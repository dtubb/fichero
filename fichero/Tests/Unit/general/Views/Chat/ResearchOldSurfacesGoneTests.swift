@testable import Fichero
import Foundation
import Testing

/// `research.ux.old-surfaces-deleted` (#6952): the Research sidebar mode, its project
/// list, its three-pane view, its chat pane and `ChatViewToolbar` are deleted, not hidden.
struct ResearchOldSurfacesGoneTests {

    private static let deletedIdentifiers = [
        "ResearchWorkspaceView", "ResearchChatPane", "ResearchProjectListView",
        "ChatViewToolbar", "ChatConversationMenu",
    ]

    @Test("no app source names a deleted Research surface")
    func deletedTypesAppearNowhere() throws {
        let root = try AppSource.root()
        let files = try #require(FileManager.default.enumerator(at: root, includingPropertiesForKeys: nil))
        var offenders: [String] = []
        for case let url as URL in files where url.pathExtension == "swift" {
            let source = AppSource.codeOnly(try String(contentsOf: url, encoding: .utf8))
            for identifier in Self.deletedIdentifiers where source.contains(identifier) {
                offenders.append("\(AppSource.relativePath(of: url, under: root)): \(identifier)")
            }
        }
        #expect(offenders.isEmpty, "\(offenders.joined(separator: ", "))")
    }

    @Test("there is no Research sidebar mode and no View menu entry for it")
    func noResearchSidebarMode() {
        #expect(SidebarMode.allCases.map(\.rawValue).contains("research") == false)
        #expect(SidebarMode.restored(from: "research") == .library)
    }

    @Test("a saved research-browser selection no longer parses, so it restores to the library")
    func researchBrowserSelectionDoesNotParse() {
        #expect(SidebarDestination(serializedID: "research-browser") == nil)
    }
}
