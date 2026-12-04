@testable import Fichero
import CoreGraphics
import Testing

/// The Source page's overlays must leave the writing readable: Show ▸ Baselines and Show ▸ Selection are switches over
/// the drawn overlay, the selection is an outline with at most a very light tint, and a stroke keeps its on-screen width
/// as the page zooms.
@MainActor
struct SourceOverlayReadabilityTests {
    private func overlay(editing: Bool = false) -> DocumentOverlay {
        let box = DocumentOverlay.Box(
            bbox: [0.1, 0.1, 0.5, 0.1], confidence: nil,
            shapes: [.polygon([[0.1, 0.1], [0.6, 0.1], [0.6, 0.2]]), .baseline([[0.1, 0.18], [0.6, 0.18]])],
            segmentId: "line-1", kind: "line"
        )
        return DocumentOverlay(
            boxes: [box], selected: [[0.1, 0.1, 0.5, 0.1]], selectedSegmentIds: ["line-1"],
            selectedShapes: [box.shapes], selectedPoint: [0.1, 0.1], linkedWashes: [[0.1, 0.1, 0.1, 0.1]],
            isEditing: editing
        )
    }

    private func hasBaseline(_ shapes: [SegmentShapes.Drawn]) -> Bool {
        shapes.contains { if case .baseline = $0 { true } else { false } }
    }

    @Test("Show Baselines off drops every baseline, the outline stays")
    func baselinesCanBeHidden() {
        var hidden = overlay()
        hidden.show(baselines: false, selection: true)
        #expect(!hasBaseline(hidden.boxes[0].shapes))
        #expect(hidden.boxes[0].shapes.count == 1)
        #expect(!hasBaseline(hidden.selectedShapes[0]))
        var shown = overlay()
        shown.show(baselines: true, selection: true)
        #expect(shown == overlay(), "both on is the page as it was")
    }

    @Test("Show Selection off draws no selection, and its children are not dimmed either")
    func selectionCanBeHidden() {
        var hidden = overlay()
        hidden.show(baselines: true, selection: false)
        #expect(hidden.selected.isEmpty && hidden.selectedShapes.isEmpty && hidden.linkedWashes.isEmpty)
        #expect(hidden.selectedSegmentIds.isEmpty && hidden.selectedPoint == nil)
        #expect(hidden.emphasis.isEmpty)
    }

    @Test("Edit Segments keeps the selection whatever the switch says: its handles are the editing")
    func editingKeepsTheSelection() {
        var editing = overlay(editing: true)
        editing.show(baselines: true, selection: false)
        #expect(editing.selected.count == 1)
    }

    #if os(macOS)
    @Test("the selection is an outline: a very light tint, a heavier stroke")
    func selectionIsAnOutline() {
        #expect(SelectionStyle.washAlpha(emphasized: true) <= 0.1)
        #expect(SelectionStyle.washAlpha(emphasized: false) <= 0.1)
        #expect(SelectionStyle.linkedWashAlpha <= 0.15)
        #expect(SelectionStyle.selectionLineFactor > 1)
    }
    #endif

    @Test("a stroke keeps its on-screen width at any zoom")
    func strokeIsNonScaling() {
        for zoom in [0.25, 1, 4, 16] as [CGFloat] {
            #expect(abs(SegmentHierarchy.onScreenWidth(2, zoom: zoom) * zoom - 2) < 1e-9)
        }
        #expect(SegmentHierarchy.onScreenWidth(2, zoom: 0) < .infinity, "a zero zoom never divides by zero")
    }
}
