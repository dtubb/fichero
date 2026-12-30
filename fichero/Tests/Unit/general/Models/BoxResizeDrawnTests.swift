import CoreGraphics
@testable import Fichero
import FicheroCore
import Testing

/// The drawing half of `BoxResizeTests` (which runs host-less in FicheroCore), Preview.app's selection (#5215): the
/// handles sit where `SelectionStyle` draws them, and a move or resize carries the shapes (`SegmentEdit`). Both types
/// live in the app target, so these run hosted (#8548).
struct BoxResizeDrawnTests {
    private let box = [0.2, 0.3, 0.4, 0.2]  // x 0.2...0.6, y 0.3...0.5

    #if os(macOS)
    @Test("the handles are where SelectionStyle draws them, in the same order")
    func sameHandlesAsDrawn() {
        let drawn = SelectionStyle.handleRects(around: CGRect(x: 0.2, y: 0.3, width: 0.4, height: 0.2), side: 0)
        for (index, rect) in drawn.enumerated() {
            let place = BoxResize.position(of: index, on: box)
            #expect(abs(place[0] - rect.midX) < 1e-9 && abs(place[1] - rect.midY) < 1e-9, "handle \(index)")
        }
    }
    #endif

    @Test("a move shifts the shapes; a resize scales them with the frame")
    func shapesCarried() {
        let point = [0.4, 0.4]  // the middle of the box
        let shifted = SegmentEdit.mapped(point, from: box, to: [0.3, 0.3, 0.4, 0.2])
        #expect(abs(shifted[0] - 0.5) < 1e-9 && abs(shifted[1] - 0.4) < 1e-9, "same size: a pure shift")
        let scaled = SegmentEdit.mapped(point, from: box, to: [0.2, 0.3, 0.8, 0.4])
        #expect(abs(scaled[0] - 0.6) < 1e-9 && abs(scaled[1] - 0.5) < 1e-9, "still the middle of the bigger box")
    }
}
