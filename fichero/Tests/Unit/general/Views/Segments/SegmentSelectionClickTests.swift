@testable import Fichero
import FicheroCore
import Foundation
import Testing

/// The click half of `SegmentSelectionGesturesTests` (which runs host-less in FicheroCore): spec
/// docs/contributor_manual/specs/ui/segment-editor.md -- `segment-editor.select-shift-toggles`. These name
/// `RegionSelection` and `SegmentEditingMode`, which live in the app target, so they run hosted (#8548).
@Suite(.tags(.paleography))
struct SegmentSelectionClickTests {
    typealias Gestures = SegmentSelectionGestures
    private let nested: [Gestures.Box] = [
        .init(index: 0, bbox: [0.1, 0.1, 0.4, 0.2], level: "region", segmentId: "R"),
        .init(index: 1, bbox: [0.12, 0.12, 0.3, 0.05], level: "line", segmentId: "L1", parentId: "R"),
        .init(index: 2, bbox: [0.12, 0.2, 0.3, 0.05], level: "line", segmentId: "L2", parentId: "R"),
        .init(index: 3, bbox: [0.7, 0.7, 0.2, 0.05], level: "line", segmentId: "L3")
    ]

    @Test("⇧-click adds a region with its lines; ⌘-click on it again removes them all")
    func clickAddsAndRemovesGroup() {
        let selection = RegionSelection()
        selection.select(3, artifactId: "a", documentId: "d")
        let group = Gestures.group(of: 0, boxes: nested)
        selection.toggleGroup(group, artifactId: "a", documentId: "d")
        #expect(Set(selection.indices) == [0, 1, 2, 3])
        selection.toggleGroup(group, artifactId: "a", documentId: "d")
        #expect(selection.indices == [3])
    }

    @Test("⇧-click on a selected segment does not start a move, so it removes it from the selection")
    func shiftClickRemoves() {
        #expect(SegmentEditingMode.pressStartsMove(isEditing: true, onSelectedBox: true, shift: false))
        #expect(!SegmentEditingMode.pressStartsMove(isEditing: true, onSelectedBox: true, shift: true))
        let selection = RegionSelection()
        selection.select(1, artifactId: "a", documentId: "p")
        selection.toggle(2, artifactId: "a", documentId: "p")
        selection.toggle(1, artifactId: "a", documentId: "p")
        #expect(!selection.isSelected(1, in: "a"))
        #expect(selection.isSelected(2, in: "a"))
    }
}
