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

    @Test("the sidebar modes are exactly the five that remain, and none switches to a research view mode")
    func sidebarModesExcludeResearchAndNormalizationNeverProducesIt() {
        #expect(SidebarMode.allCases.map(\.rawValue) == ["library", "chat", "workflows", "automation", "activity"])
        for mode in SidebarMode.allCases {
            let normalized = ViewModeNormalization.normalizedViewMode(current: .chat(nil), forNewSidebarMode: mode)
            #expect(ViewModeNormalization.belongs(normalized, to: mode))
        }
    }

    @Test("the sidebar modes are exactly the five that remain, and none normalizes to a foreign view mode")
    func sidebarModesExcludeResearchAndNormalizationStaysInFamily() {
        #expect(SidebarMode.allCases.map(\.rawValue) == ["library", "chat", "workflows", "automation", "activity"])
        for mode in SidebarMode.allCases {
            let normalized = ViewModeNormalization.normalizedViewMode(current: .chat(nil), forNewSidebarMode: mode)
            #expect(ViewModeNormalization.belongs(normalized, to: mode))
        }
    }
}
