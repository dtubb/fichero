@testable import Fichero
import Foundation
import Testing

/// Spec: docs/contributor_manual/specs/ui/segment-editor.md -- `segment-editor.expand-one-axis` (#6735, owner ruling
/// 2026-12-15). Expand Vertically (V) and Expand Horizontally (H) are tools: chosen, a drag over the selection moves one
/// edge along that axis and nothing else. What breaks without this: the tool moves the other axis, or picks the far edge.
@MainActor
@Suite(.tags(.paleography))
struct ExpandToolsTests {
    private let box = [0.2, 0.3, 0.4, 0.2]

    @Test("each Expand tool is the one active tool and names its axis")
    func choice() {
        let window = WindowState(libraryId: UUID())
        window.chooseSegmentTool(.expandVertical)
        #expect(window.activeSegmentTool == .expandVertical)
        #expect(window.expandAxis == .vertical)
        #expect(window.activeMarkupTool == nil)
        window.chooseSegmentTool(.expandHorizontal)
        #expect(window.activeSegmentTool == .expandHorizontal)
        #expect(window.expandAxis == .horizontal)
        #expect(!window.expandVerticalArmed)
        window.chooseSegmentTool(.paint)
        #expect(window.expandAxis == nil)
        window.chooseSegmentTool(.expandVertical)
        window.chooseSegmentTool(nil)
        #expect(window.expandAxis == nil)
    }

    @Test("the edge moved is the one nearest the press on the tool's axis")
    func handle() {
        #expect(BoxResize.expandHandle(at: [0.4, 0.32], of: box, axis: .vertical) == 3)
        #expect(BoxResize.expandHandle(at: [0.4, 0.48], of: box, axis: .vertical) == 4)
        #expect(BoxResize.expandHandle(at: [0.25, 0.4], of: box, axis: .horizontal) == 1)
        #expect(BoxResize.expandHandle(at: [0.55, 0.4], of: box, axis: .horizontal) == 6)
    }

    @Test("a vertical drag moves the bottom edge only, however far it strays sideways")
    func verticalDrag() {
        let handle = BoxResize.expandHandle(at: [0.4, 0.48], of: box, axis: .vertical)
        let out = BoxResize.resizedTogether([box], handle: handle, by: [0, 0.1])[0]
        #expect(abs(out[0] - 0.2) < 1e-9 && abs(out[2] - 0.4) < 1e-9 && abs(out[1] - 0.3) < 1e-9)
        #expect(abs(out[3] - 0.3) < 1e-9)
    }

    @Test("V and H are among the keys the segment editor forwards to its tool handler")
    func keysReachHandler() {
        #expect(ZoomableImagePreview.segmentToolKeys.contains("v"))
        #expect(ZoomableImagePreview.segmentToolKeys.contains("h"))
    }

    @Test("a horizontal drag moves the left edge only")
    func horizontalDrag() {
        let handle = BoxResize.expandHandle(at: [0.25, 0.4], of: box, axis: .horizontal)
        let out = BoxResize.resizedTogether([box], handle: handle, by: [-0.1, 0])[0]
        #expect(abs(out[1] - 0.3) < 1e-9 && abs(out[3] - 0.2) < 1e-9)
        #expect(abs(out[0] - 0.1) < 1e-9 && abs(out[2] - 0.5) < 1e-9)
    }
}
