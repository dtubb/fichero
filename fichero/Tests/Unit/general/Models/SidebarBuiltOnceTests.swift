@testable import Fichero
import Foundation
import Testing

/// `engine.launch.sidebar-built-once-and-no-focus-churn` (#7249): the sidebar group reads no workflow store, so a
/// workflow change leaves the group's items as they were, and each build is counted per library.
@MainActor
@Suite(.serialized)
struct SidebarBuiltOnceTests {
    private func library() -> LibraryManager.LibraryReference {
        LibraryManager.LibraryReference(
            url: URL(fileURLWithPath: "/tmp/SidebarBuiltOnceTests.fichero"), document: FicheroDocument(),
            displayName: "Letters", session: URLSession(configuration: .ephemeral))
    }

    @Test("a workflow change leaves the built group unchanged, and each build is counted once")
    func aWorkflowChangeDoesNotChangeTheGroup() {
        let library = library()
        let before = SidebarItemBuilder.buildCounts[library.id, default: 0]
        let first = SidebarItemBuilder.buildLibraryGroup(library: library)
        library.workflowStore.workflows = [WorkflowSidebarItem(id: "wf-1", name: "Transcribe")]
        let second = SidebarItemBuilder.buildLibraryGroup(library: library)
        #expect(first == second)
        #expect(SidebarItemBuilder.buildCounts[library.id] == before + 2)
    }
}
