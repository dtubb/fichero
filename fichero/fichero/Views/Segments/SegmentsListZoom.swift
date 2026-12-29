import SwiftUI

/// The Segments list's zoom (#8410): the Reader's range, one value per pane, scaling the rows' text. A pinch, ⌘+ ⌘− ⌘0
/// and the View menu all move it.
enum SegmentsListZoom {
    static let step = 0.1
    /// The rows' text at 100%, the size `.body` has on the Mac.
    static let bodyPoints: CGFloat = 13

    /// One step in (`+1`) or out (`-1`), kept in the Reader's range.
    static func stepped(_ zoom: Double, by direction: Int) -> Double {
        min(ReaderZoom.range.upperBound, max(ReaderZoom.range.lowerBound, zoom + Double(direction) * step))
    }

    static func bodySize(zoom: Double) -> CGFloat {
        bodyPoints * CGFloat(min(ReaderZoom.range.upperBound, max(ReaderZoom.range.lowerBound, zoom)))
    }

    /// What the View menu's Zoom items act on while the list has focus (the same shape the Reader publishes).
    static func actions(zoom: Binding<Double>) -> ImageZoomActions {
        ImageZoomActions(
            zoomIn: { zoom.wrappedValue = stepped(zoom.wrappedValue, by: 1) },
            zoomOut: { zoom.wrappedValue = stepped(zoom.wrappedValue, by: -1) },
            actualSize: { zoom.wrappedValue = 1.0 },
            zoomToFit: { zoom.wrappedValue = 1.0 },
            canZoomIn: zoom.wrappedValue < ReaderZoom.range.upperBound,
            canZoomOut: zoom.wrappedValue > ReaderZoom.range.lowerBound
        )
    }
}

private struct SegmentsListZoomKey: EnvironmentKey {
    static let defaultValue = 1.0
}

extension EnvironmentValues {
    /// The Segments list's zoom, read by the rows to size their text.
    var segmentsListZoom: Double {
        get { self[SegmentsListZoomKey.self] }
        set { self[SegmentsListZoomKey.self] = newValue }
    }
}

/// Zooms what it wraps by a pinch, ⌘+ ⌘− ⌘0 (while it has focus) and the View menu, and tells the rows the zoom.
private struct SegmentsListZoomModifier: ViewModifier {
    @Binding var zoom: Double
    @State private var pinchStart: Double?

    func body(content: Content) -> some View {
        content
            .environment(\.segmentsListZoom, zoom)
            .focusedValue(\.readerZoomActions, SegmentsListZoom.actions(zoom: $zoom))
            #if os(macOS)
            .simultaneousGesture(MagnifyGesture()
                .onChanged { value in
                    let start = pinchStart ?? zoom
                    pinchStart = start
                    zoom = ReaderZoom.scaled(from: start, by: value.magnification)
                }
                .onEnded { _ in pinchStart = nil })
            #endif
    }
}

extension View {
    func segmentsListZoom(_ zoom: Binding<Double>) -> some View {
        modifier(SegmentsListZoomModifier(zoom: zoom))
    }
}
