import OSLog
import SwiftUI

// MARK: - Navigation write tracing (Debug diagnostic, 2026-08-10)
//
// Daniel's swipe/page-select bug shows a WRITE RACE ("shows the same page
// then changes"; "I select a page and it goes back to the first"). Every
// writer of detailDocument/browserSelection in the navigation family logs
// through here with a monotonically increasing sequence number, so ONE
// gesture in a live session prints the exact write order. Remove (or quiet)
// once the race is fixed.
enum NavTrace {
    nonisolated(unsafe) static var seq = 0
    static func log(_ site: String, _ detail: String) {
        #if DEBUG
        seq += 1
        // .notice, not .info: info-level os_log is memory-only on macOS — it
        // never reaches the log store, so `log show` after a repro finds
        // nothing. Notice persists, letting the trace be pulled after the
        // fact without Console.app streaming.
        // privacy: .public — without it the dynamic parts persist as
        // "<private>". The trace carries only sites and document IDs,
        // never archive content (log-privacy rule).
        navTraceLogger.notice(
            "NAVTRACE #\(seq) \(site, privacy: .public): \(detail, privacy: .public)"
        )
        // The Dev schemes run with OS_ACTIVITY_MODE=disable, which silences
        // os_log entirely (only print() reaches the Xcode console) — the
        // reason two days of swipe repros produced zero trace lines.
        print("NAVTRACE #\(seq) \(site): \(detail)")
        #endif
    }
}

private let navTraceLogger = Logger(subsystem: "app.fichero.fichero", category: "NavTrace")

// MARK: - Helper Functions

/// Returns the sibling set used for prev/next navigation. When `document` is an
/// image or page, navigation is scoped to image/page siblings only; otherwise all
/// folder siblings are navigable. Extracted so the filtering rule is unit-testable.
func navigableFolderSiblings(for document: Document, in documents: [Document]) -> [Document] {
    if document.fileType == .image || document.docType == .page {
        return documents.filter { $0.fileType == .image || $0.docType == .page }
    }
    return documents
}

// MARK: - Notification Names

extension Notification.Name {
    /// Posted when a page should be scrolled to in the PDF view
    static let scrollToPage = Notification.Name("scrollToPage")
}
