#if canImport(AppKit)
import AppKit
import Testing

@testable import Fichero

/// The cursor report rewrites a `@State` on the preview host, so it must fire only while the magnifier reads it (#8285).
@MainActor
struct TrackingImageViewCursorTests {
    private func movedReports(reportsCursor: Bool, moves: Int) -> Int {
        let view = TrackingImageView(frame: NSRect(x: 0, y: 0, width: 32, height: 32))
        view.imageScaling = .scaleNone
        view.image = NSImage(size: NSSize(width: 32, height: 32))
        view.reportsCursor = reportsCursor
        var reports = 0
        view.onCursorMoved = { _ in reports += 1 }
        for step in 0..<moves {
            guard
                let event = NSEvent.mouseEvent(
                    with: .mouseMoved, location: NSPoint(x: step % 32, y: 5), modifierFlags: [],
                    timestamp: 0, windowNumber: 0, context: nil, eventNumber: step, clickCount: 0, pressure: 0)
            else { return -1 }
            view.mouseMoved(with: event)
        }
        return reports
    }

    @Test func noReportsWhileTheMagnifierIsOff() {
        #expect(movedReports(reportsCursor: false, moves: 120) == 0)
    }

    @Test func everyMoveReportsWhileTheMagnifierIsOn() {
        #expect(movedReports(reportsCursor: true, moves: 120) == 120)
    }
}
#endif
