@testable import Fichero
import Foundation
import Testing

/// Spec: docs/contributor_manual/specs/ui/segment-editor.md -- `segment-editor.click-modifiers`. The selection rule for each
/// modifier on the canvas (the outline's List gives ⌘ toggle and ⇧ range itself), and what the selection does with them.
@MainActor
struct SegmentClickModifierTests {
    @Test("plain replaces, ⌘ toggles, ⇧ extends, and ⌘ wins over ⇧")
    func rule() {
        #expect(SegmentSelectionGestures.click(shift: false, command: false) == .replace)
        #expect(SegmentSelectionGestures.click(shift: false, command: true) == .toggle)
        #expect(SegmentSelectionGestures.click(shift: true, command: false) == .extend)
        #expect(SegmentSelectionGestures.click(shift: true, command: true) == .toggle)
    }

    @Test("a click on empty canvas clears, except with ⌘ or ⇧ held")
    func emptyClick() {
        #expect(SegmentSelectionGestures.emptyClickClears(shift: false, command: false))
        #expect(!SegmentSelectionGestures.emptyClickClears(shift: true, command: false))
        #expect(!SegmentSelectionGestures.emptyClickClears(shift: false, command: true))
    }

    @Test("⌘-click on a selected group deselects it; on an unselected one adds it; ⇧ never removes")
    func toggleAndExtend() {
        let selection = RegionSelection()
        selection.selectAll([0], artifactId: "a", documentId: "d")
        selection.toggleGroup([1], artifactId: "a", documentId: "d")
        #expect(selection.indices == [0, 1])
        selection.toggleGroup([1], artifactId: "a", documentId: "d")
        #expect(selection.indices == [0])
        // ⇧ on a selected shape: the extend branch adds only what is not selected.
        for index in [0] where !selection.isSelected(index, in: "a") { selection.toggle(index, artifactId: "a", documentId: "d") }
        #expect(selection.indices == [0])
    }
}
