@testable import Fichero
import Testing

/// Two targets minted on different body passes compare equal, or the focus system is handed a new value every pass
/// ("FocusedValue update tried to update multiple times per frame").
struct SegmentMenuTargetEqualityTests {
    private func target(identity: String = "d1#3", count: Int = 0) -> SegmentMenuTarget {
        SegmentMenuTarget(
            identity: identity, isEditing: false, selectionCount: count, toggleEditing: {}, canSelectAll: true,
            selectAll: {}, delete: {}, join: {}, selectionHasBaselines: false, redraw: {}, apply: { _ in }
        )
    }

    @Test("equal across body passes, different when the page or the selection changes")
    func equalityFollowsWhatTheMenuShows() {
        #expect(target() == target())
        #expect(target() != target(identity: "d2#3"))
        #expect(target() != target(count: 2))
    }
}
