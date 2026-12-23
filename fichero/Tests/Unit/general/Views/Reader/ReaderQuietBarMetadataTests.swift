import AppKit
@testable import Fichero
import SwiftUI
import XCTest

/// The quiet Reader bar (`panes.chrome.one-filter-pattern`, #8334): exactly one Metadata button, and the Filter is the
/// last control at the far right, as in every pane's bottom bar. Driven through the real `ReaderToolbar` in a hosting
/// view, reading the accessibility tree it draws.
@MainActor
final class ReaderQuietBarMetadataTests: XCTestCase {
    private struct Control { let id: String; let frame: CGRect }

    private static func controls(in element: Any, into found: inout [Control]) {
        if let object = element as? NSObject {
            let id = (object as? NSAccessibilityProtocol)?.accessibilityIdentifier?() ?? ""
            if !id.isEmpty {
                found.append(Control(id: id, frame: (object as? NSAccessibilityProtocol)?.accessibilityFrame?() ?? .zero))
            }
        }
        let children = (element as? NSAccessibilityProtocol)?.accessibilityChildren?() ?? []
        for child in children { controls(in: child, into: &found) }
    }

    private func drawnControls(hasSegments: Bool) -> [Control] {
        var filter = SegmentsFilter()
        let bar = ReaderToolbar(
            style: .quiet, pageNav: nil, scalePercent: 100,
            zoomIn: {}, zoomOut: {}, fitToWindow: {}, actualSize: {},
            imageEnabled: .constant(true),
            isPinned: .constant(true), onTogglePin: {},
            segmentsFilter: hasSegments ? Binding(get: { filter }, set: { filter = $0 }) : nil,
            filterText: hasSegments ? nil : .constant("")
        )
        let window = NSWindow(contentRect: CGRect(x: 0, y: 0, width: 1100, height: 60),
                              styleMask: [.borderless], backing: .buffered, defer: false)
        let host = NSHostingView(rootView: bar.frame(width: 1100, height: 60))
        window.contentView = host
        host.layoutSubtreeIfNeeded()
        RunLoop.main.run(until: Date().addingTimeInterval(0.3))
        var found: [Control] = []
        Self.controls(in: host, into: &found)
        window.contentView = nil
        return found
    }

    func testQuietBarHasOneMetadataButtonWithAndWithoutSegments() {
        for hasSegments in [true, false] {
            let metadata = drawnControls(hasSegments: hasSegments).filter { $0.id == "previewWhatToShow" }
            XCTAssertEqual(metadata.count, 1, "one Metadata button (segments: \(hasSegments))")
        }
    }

    func testTheFilterIsTheLastControlEvenWithAPin() throws {
        for hasSegments in [true, false] {
            let all = drawnControls(hasSegments: hasSegments)
            let filterID = hasSegments ? "segments.filter.field" : "previewFilterField"
            let filter = try XCTUnwrap(all.first { $0.id == filterID }, "the Filter is drawn (segments: \(hasSegments))")
            let metadata = try XCTUnwrap(all.first { $0.id == "previewWhatToShow" })
            XCTAssertLessThan(metadata.frame.minX, filter.frame.minX, "Metadata comes before the Filter")
            let others = all.filter { $0.id != filterID && !$0.id.hasPrefix(filterID) && $0.frame.width > 0 }
            XCTAssertTrue(others.contains { $0.id == "readerPin" }, "the pin is drawn (segments: \(hasSegments))")
            for other in others {
                XCTAssertLessThanOrEqual(other.frame.maxX, filter.frame.minX + 0.5,
                                         "\(other.id) sits right of the Filter (segments: \(hasSegments))")
            }
        }
    }
}
