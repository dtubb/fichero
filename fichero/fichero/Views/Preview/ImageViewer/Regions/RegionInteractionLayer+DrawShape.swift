import SwiftUI

#if os(macOS)  // RegionInteractionLayer is Mac-only (an AppKit event layer)

/// The Shape tool's polygon and baseline in Edit Segments (`source.editor.draw-shapes`): each click adds
/// a point; for a polygon a click on the first point closes it, and for either a double-click finishes.
/// Return finishes it too (`ZoomableImagePreviewMac.finishShapeDrawingFromKey`). Escape abandons it
/// (`WindowState.abandonDrawing`). The finished points go to the host
/// (`onDrawShapeCommit`), which makes the segment with ⌘Z. A box is
/// still the band's drag, unchanged: this takes no event while the tool draws boxes. With the Makes picker at Line (the
/// New Line tool), a drag from a polygon's FIRST point is the band's too (#7083): let go, it is a line box
/// (`onDrawRegionBox`) and the point goes.
extension RegionInteractionLayer {
    /// The drawing so far, kept on the window so Escape can abandon it (`WindowState.abandonDrawing`).
    var drawingPoints: [[Double]] {
        get { windowState?.drawingPoints ?? [] }
        nonmutating set { windowState?.drawingPoints = newValue }
    }

    /// True when the event belongs to a polygon or baseline drawing (so nothing else acts on it).
    func handleDrawShape(_ event: PreviewPointerEvent, at viewPoint: CGPoint, in size: CGSize) -> Bool {
        guard onDrawShapeCommit != nil, drawsSegments, isAddingRegion, drawKind != .box else {
            // The tool changed mid-drawing: dropped. In Select the points are ⌥-clicked (`handleBoxDraw`): only a press without ⌥ drops them.
            let keptInSelect = isBandSelecting && !(event.phase == .pressed && !event.option)
            if !drawingPoints.isEmpty, !keptInSelect { drawingPoints = [] }
            return false
        }
        // Clicks, not drags, place points; the drag and release of a band begun at the first point go on to the band.
        guard event.phase == .pressed else { return bandStart == nil }
        let point = [Double(event.point.x), Double(event.point.y)]
        let reach = [Double(SelectionStyle.handleSide) / max(size.width, 1) * visible.width,
                     Double(SelectionStyle.handleSide) / max(size.height, 1) * visible.height]
        if event.clickCount >= 2 || (drawKind == .polygon && SegmentShapes.closes(drawingPoints, at: point, tolerance: reach)) {
            finishDrawing()
        } else {
            if SegmentShapes.firstPointStartsBox(
                kind: drawKind, level: windowState?.drawnLevel, placed: drawingPoints.count, savesBoxes: onDrawRegionBox != nil
            ) {
                bandStart = viewPoint
                bandCurrent = viewPoint
            }
            drawingPoints.append(point)
        }
        return true
    }

    /// Hand the points over when there are enough; too few makes nothing and says why (`WindowState.closeDrawing`).
    func finishDrawing() {
        guard let points = windowState?.closeDrawing() else { return }
        onDrawShapeCommit?(drawKind, points)
    }

    /// The drawing so far: its points joined, each marked.
    @ViewBuilder
    func liveDrawing(in size: CGSize) -> some View {
        if !drawingPoints.isEmpty, visible.width > 0, visible.height > 0 {
            let kind = isBandSelecting ? SegmentShapes.DrawKind.baseline : drawKind  // in Select the points are a baseline
            let points = drawingPoints.map {
                CGPoint(x: ($0[0] - visible.minX) / visible.width * size.width,
                        y: ($0[1] - visible.minY) / visible.height * size.height)
            }
            ZStack(alignment: .topLeading) {
                Path { path in
                    guard let first = points.first else { return }
                    path.move(to: first)
                    points.dropFirst().forEach { path.addLine(to: $0) }
                }
                .stroke(Color.accentColor, style: StrokeStyle(lineWidth: kind == .baseline ? 2 : 1.5, dash: [4]))
                // A polygon shows the edge that would close it, and its first point stands out: that is the one to click.
                let closable = kind == .polygon && points.count >= SegmentShapes.DrawKind.polygon.minimumPoints
                if closable, let first = points.first, let last = points.last {
                    Path { path in
                        path.move(to: last)
                        path.addLine(to: first)
                    }
                    .stroke(Color.accentColor.opacity(0.4), style: StrokeStyle(lineWidth: 1, dash: [2, 4]))
                }
                ForEach(points.indices, id: \.self) { index in
                    let isClosePoint = closable && index == 0
                    Rectangle()
                        .fill(isClosePoint ? Color.accentColor : Color(nsColor: .controlBackgroundColor))
                        .overlay(Rectangle().stroke(Color.accentColor, lineWidth: 1))
                        .frame(width: isClosePoint ? 10 : 6, height: isClosePoint ? 10 : 6)
                        .position(points[index])
                }
                if closable, let first = points.first {
                    Text("Click here, double-click or press Return to close")
                        .font(.caption)
                        .padding(.horizontal, 6).padding(.vertical, 2)
                        .background(.regularMaterial, in: Capsule())
                        .position(x: first.x + 110, y: first.y - 16)
                        .allowsHitTesting(false)
                }
            }
        }
    }
}
#endif
