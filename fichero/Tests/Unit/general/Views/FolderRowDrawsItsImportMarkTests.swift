@testable import Fichero
import SwiftUI
import XCTest

#if os(macOS)
/// `import.folder-shows-at-once` (#4182): the folder row's label, rendered, draws what the import's tracker says: the
/// spinner in place of the icon while the import runs, the error mark on the icon once it failed, the plain icon after.
/// What breaks without this: the tracker's `rowMark` is right and the row draws something else.
///
/// The test host's in-process accessibility tree is empty, so the label reports where its parts landed through its
/// test-only `onPartFrame` probe (nil in the app), as the pane head does.
@MainActor
final class FolderRowDrawsItsImportMarkTests: XCTestCase {
    private final class Probe {
        var frames: [String: CGRect] = [:]
    }

    /// The label the sidebar row builds for a folder whose import mark is `mark` (`SidebarItemRow.labelCore`).
    private func host(mark: FolderImportTracker.RowMark?, probe: Probe) -> NSHostingView<some View> {
        let label = SidebarRowLabelCore(
            iconOnly: false, name: "vol1", icon: "folder", contentColor: .primary, weight: nil, isAlias: false,
            iconTint: .accentColor, badgeSymbol: mark?.badgeSymbol, badgeColor: mark?.badgeSymbol == nil ? nil : .orange,
            childrenLoading: false, workflowRunning: false, documentProcessing: mark == .spinner,
            containerProgress: nil, containerSummary: nil, isDefaultWorkflowFolder: false, iiifHelp: nil,
            iiifImporting: nil, onPartFrame: { probe.frames[$0] = $1 }
        )
        let window = NSWindow(contentRect: CGRect(x: 0, y: 0, width: 240, height: 30),
                              styleMask: [.borderless], backing: .buffered, defer: false)
        let view = NSHostingView(rootView: HStack { label }.frame(width: 240, height: 30))
        window.contentView = view
        return view
    }

    func testARunningImportDrawsTheSpinnerAndNoErrorMark() async throws {
        let tracker = FolderImportTracker()
        tracker.begin(folderId: "f1")
        let probe = Probe()
        let row = host(mark: tracker.rowMark(for: "f1"), probe: probe)
        defer { row.window?.contentView = nil }
        let spinner = try await frame(SidebarRowLabelCore.spinnerPart, in: probe, under: row)
        XCTAssertNotNil(spinner, "the spinner is drawn while the import runs")
        let badge = try await frame(SidebarRowLabelCore.badgePart, in: probe, under: row, waiting: false)
        XCTAssertNil(badge, "no error mark while it runs")
    }

    func testAFailedImportDrawsTheErrorMarkAndNoSpinner() async throws {
        let tracker = FolderImportTracker()
        tracker.begin(folderId: "f1")
        tracker.fail(folderId: "f1", reason: "No canvases found")
        let probe = Probe()
        let row = host(mark: tracker.rowMark(for: "f1"), probe: probe)
        defer { row.window?.contentView = nil }
        let badge = try await frame(SidebarRowLabelCore.badgePart, in: probe, under: row)
        XCTAssertNotNil(badge, "the error mark is drawn on the icon once the import failed")
        let spinner = try await frame(SidebarRowLabelCore.spinnerPart, in: probe, under: row, waiting: false)
        XCTAssertNil(spinner, "a failed import no longer spins")
    }

    func testAFinishedImportDrawsThePlainIcon() async throws {
        let tracker = FolderImportTracker()
        tracker.begin(folderId: "f1")
        tracker.finish(folderId: "f1")
        let probe = Probe()
        let row = host(mark: tracker.rowMark(for: "f1"), probe: probe)
        defer { row.window?.contentView = nil }
        let icon = try await frame(SidebarRowLabelCore.plainIconPart, in: probe, under: row)
        XCTAssertNotNil(icon, "the folder's own icon is back")
        XCTAssertNil(probe.frames[SidebarRowLabelCore.spinnerPart], "no spinner after the finish")
        XCTAssertNil(probe.frames[SidebarRowLabelCore.badgePart], "no error mark after the finish")
    }

    /// The frame the label reported for this part; waits for SwiftUI's layout unless told not to.
    private func frame(_ part: String, in probe: Probe, under root: NSView, waiting: Bool = true) async throws -> CGRect? {
        for _ in 0..<(waiting ? 100 : 5) {
            root.layoutSubtreeIfNeeded()
            if let found = probe.frames[part] { return found }
            try await Task.sleep(nanoseconds: 10_000_000)
        }
        return nil
    }
}
#endif
