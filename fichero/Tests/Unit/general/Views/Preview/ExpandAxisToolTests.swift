@testable import Fichero
import Foundation
import Testing

/// Spec: docs/contributor_manual/specs/ui/segment-editor.md -- `segment-editor.expand-one-axis` (#6735, owner-confirmed
/// 2026-11-26). Expand Vertically (V) and Expand Horizontally (H) are tools; a drag over a segment grows only that axis,
/// the other edges locked; ⇧ applies it to every selected segment. What breaks without this: a drag on a line box
/// moves the edge on the axis that was not meant, or the keys choose nothing.
@MainActor
@Suite(.tags(.paleography))
struct ExpandAxisToolTests {
    private let box = [0.2, 0.3, 0.4, 0.1]

    private func same(_ a: [Double], _ b: [Double]) -> Bool {
        a.count == b.count && zip(a, b).allSatisfy { abs($0 - $1) < 1e-9 }
    }

    @Test("a vertical drag grows height to the stretch dragged and leaves x and width")
    func verticalOnly() {
        let grown = AxisExpand.expanded(box, axis: .vertical, from: [0.3, 0.2], to: [0.9, 0.6])
        #expect(same(grown, [0.2, 0.2, 0.4, 0.4]))
    }

    @Test("a horizontal drag grows width to the stretch dragged and leaves y and height")
    func horizontalOnly() {
        let grown = AxisExpand.expanded(box, axis: .horizontal, from: [0.1, 0.9], to: [0.7, 0.0])
        #expect(same(grown, [0.1, 0.3, 0.6, 0.1]))
    }

    @Test("a drag inside the box does not shrink it; the page holds the result")
    func neverShrinksAndHeldToPage() {
        #expect(same(AxisExpand.expanded(box, axis: .vertical, from: [0, 0.32], to: [0, 0.35]), box))
        let held = AxisExpand.expanded(box, axis: .vertical, from: [0, -0.5], to: [0, 1.5])
        #expect(same(held, [0.2, 0.0, 0.4, 1.0]))
    }

    @Test("⇧ changes every selected segment, else only the one pressed on")
    func targets() {
        #expect(AxisExpand.targets(pressed: 4, selected: [1, 2], shift: true) == [1, 2])
        #expect(AxisExpand.targets(pressed: 4, selected: [1, 2], shift: false) == [4])
        #expect(AxisExpand.targets(pressed: 4, selected: [], shift: true) == [4])
    }

    @Test("each Expand tool, chosen alone, is the one active tool and puts the others down")
    func choosing() {
        let window = WindowState(libraryId: UUID())
        window.chooseSegmentTool(.knife)
        window.chooseSegmentTool(.expandVertical)
        #expect(window.activeSegmentTool == .expandVertical)
        #expect(window.expandVerticalArmed && !window.expandHorizontalArmed && !window.knifeArmed)
        #expect(window.activeMarkupTool == nil)
        window.chooseSegmentTool(.expandHorizontal)
        #expect(window.activeSegmentTool == .expandHorizontal)
        #expect(!window.expandVerticalArmed)
        window.chooseSegmentTool(nil)
        #expect(window.activeSegmentTool == nil)
        window.chooseSegmentTool(.expandVertical)
        window.activeMarkupTool = .drawRegion
        #expect(window.activeSegmentTool == nil, "a drawing tool puts the Expand tool down")
    }
}
