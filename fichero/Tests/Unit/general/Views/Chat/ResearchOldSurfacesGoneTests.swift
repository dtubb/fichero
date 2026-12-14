@testable import Fichero
import Testing

/// `research.ux.old-surfaces-deleted` (#6952): the Research sidebar mode, its project
/// list, its three-pane view, its chat pane and `ChatViewToolbar` are deleted, not hidden.
struct ResearchOldSurfacesGoneTests {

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
