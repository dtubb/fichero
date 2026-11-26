import SwiftUI

#if os(macOS)  // RegionInteractionLayer is Mac-only (an AppKit event layer)

/// A drag of Expand Vertically or Expand Horizontally in progress: the boxes it changes, as they were and as the drag has them.
struct ExpandDrag {
    var axis: BoxResize.Axis
    var start: [Double]
    var indices: [Int]
    var origins: [[Double]]
    var live: [[Double]]
}

/// The Expand tools (`segment-editor.expand-one-axis`): pressing on a segment and dragging grows it along the tool's one axis,
/// the other edges locked; ⇧ does the same to every selected segment. Letting go is one commit (`onResizeCommit`), one ⌘Z.
extension RegionInteractionLayer {
    func handleExpandAxis(_ event: PreviewPointerEvent, at viewPoint: CGPoint, in size: CGSize) -> Bool {
        guard let windowState, onResizeCommit != nil, drawsSegments else { return false }
        let tool = windowState.activeSegmentTool
        guard tool == .expandVertical || tool == .expandHorizontal || expandDrag != nil else { return false }
        let point = [Double(event.point.x), Double(event.point.y)]
        switch event.phase {
        case .pressed:
            guard event.clickCount == 1,
                  let picked = RegionHitTesting.pick(at: viewPoint, boxes: boxes.map { $0.box.bbox }, in: size, visible: visible)
            else { return true }
            let indices = AxisExpand.targets(
                pressed: boxes[picked].index, selected: selectedBoxIndices() ?? [], shift: event.shift
            ).filter(allBoxes.indices.contains)
            let origins = indices.map { allBoxes[$0].bbox }
            expandDrag = ExpandDrag(
                axis: tool == .expandVertical ? .vertical : .horizontal, start: point, indices: indices, origins: origins, live: origins
            )
        case .dragged:
            guard let drag = expandDrag else { return true }
            expandDrag?.live = drag.origins.map { AxisExpand.expanded($0, axis: drag.axis, from: drag.start, to: point) }
        case .released:
            guard let drag = expandDrag else { return true }
            expandDrag = nil
            if drag.live != drag.origins { onResizeCommit?(Array(zip(drag.indices, drag.live)).map { (index: $0, bbox: $1) }) }
        }
        return true
    }
}

#endif
