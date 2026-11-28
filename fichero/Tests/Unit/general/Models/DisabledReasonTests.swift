@testable import Fichero
import Testing

/// `affordances.look.disabled-says-why` (#7136): a control is dimmed only with a reason, and has none while it is enabled.
@Suite("Disabled says why")
struct DisabledReasonTests {
    @Test("What to Show")
    func whatToShow() {
        #expect(ToolbarFollowsContent.whatToShowReason(hasSwitches: true) == nil)
        #expect(ToolbarFollowsContent.whatToShowReason(hasSwitches: false)?.isEmpty == false)
    }

    @Test("Clear Filter")
    func clearFilter() {
        #expect(ToolbarFollowsContent.clearFilterReason(isActive: true) == nil)
        #expect(ToolbarFollowsContent.clearFilterReason(isActive: false) == "No filter is set")
    }

    @Test("the trash names which of its two reasons applies")
    func trash() {
        #expect(ToolbarFollowsContent.trashReason(selectionCount: 2, showingEntities: false) == nil)
        let none = ToolbarFollowsContent.trashReason(selectionCount: 0, showingEntities: false)
        let entities = ToolbarFollowsContent.trashReason(selectionCount: 2, showingEntities: true)
        #expect(none?.isEmpty == false)
        #expect(entities?.isEmpty == false)
        #expect(none != entities)
    }

    @Test("Show Folder As")
    func showFolderAs() {
        #expect(ToolbarFollowsContent.showFolderAsReason(selectionIsFolder: true) == nil)
        #expect(ToolbarFollowsContent.showFolderAsReason(selectionIsFolder: false)?.isEmpty == false)
    }
}
