@testable import Fichero
import SwiftUI
import Testing

#if os(macOS)
/// The Segments list zooms like the Reader (#8410): a pinch, ⌘+ ⌘− ⌘0 and the View menu move ONE value that scales
/// the rows' text, kept in the Reader's range. What breaks without these: a small script cannot be read in the
/// list, or a step runs past the range.
struct SegmentsListZoomTests {
    @Test("a step in or out moves the zoom by one step and stays in the Reader's range")
    func steps() {
        #expect(SegmentsListZoom.stepped(1.0, by: 1) == 1.0 + SegmentsListZoom.step)
        #expect(SegmentsListZoom.stepped(1.0, by: -1) == 1.0 - SegmentsListZoom.step)
        #expect(SegmentsListZoom.stepped(ReaderZoom.range.upperBound, by: 1) == ReaderZoom.range.upperBound)
        #expect(SegmentsListZoom.stepped(ReaderZoom.range.lowerBound, by: -1) == ReaderZoom.range.lowerBound)
    }

    @Test("the rows' text size scales with the zoom, and Actual Size is the body size")
    func size() {
        #expect(SegmentsListZoom.bodySize(zoom: 1.0) == SegmentsListZoom.bodyPoints)
        #expect(SegmentsListZoom.bodySize(zoom: 2.0) == CGFloat(2) * SegmentsListZoom.bodyPoints)
        #expect(SegmentsListZoom.bodySize(zoom: 99) == CGFloat(ReaderZoom.range.upperBound) * SegmentsListZoom.bodyPoints)
    }

    @Test("the menu's actions step, reset and say when they can no longer go")
    func actions() {
        var zoom = 1.0
        let actions = SegmentsListZoom.actions(zoom: Binding(get: { zoom }, set: { zoom = $0 }))
        actions.zoomIn()
        #expect(zoom > 1.0)
        actions.zoomOut()
        actions.zoomOut()
        #expect(zoom < 1.0)
        actions.actualSize()
        #expect(zoom == 1.0)
        #expect(actions.canZoomIn && actions.canZoomOut)
    }
}
#endif
