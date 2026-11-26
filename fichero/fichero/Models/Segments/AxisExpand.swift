import Foundation

/// The Expand Vertically and Expand Horizontally tools (`segment-editor.expand-one-axis`, #6735): a drag over a segment
/// grows it along one axis only, the other edges locked. Boxes are `[x, y, w, h]` in page fractions.
nonisolated enum AxisExpand {
    /// `box` grown along `axis` to cover the stretch the drag went over, from `start` to `point` on that axis, held to the
    /// page. A drag inside the box leaves it as it was: this tool only expands.
    static func expanded(_ box: [Double], axis: BoxResize.Axis, from start: [Double], to point: [Double]) -> [Double] {
        guard box.count >= 4, start.count >= 2, point.count >= 2 else { return box }
        let (low, high, first, last) = axis == .vertical
            ? (box[1], box[1] + box[3], start[1], point[1])
            : (box[0], box[0] + box[2], start[0], point[0])
        let newLow = min(max(min(low, first, last), 0), 1)
        let newHigh = min(max(max(high, first, last), 0), 1)
        return axis == .vertical ? [box[0], newLow, box[2], newHigh - newLow] : [newLow, box[1], newHigh - newLow, box[3]]
    }

    /// The boxes a drag changes: every selected one with ⇧, else the one pressed on.
    static func targets(pressed: Int, selected: [Int], shift: Bool) -> [Int] {
        shift && !selected.isEmpty ? selected : [pressed]
    }
}
