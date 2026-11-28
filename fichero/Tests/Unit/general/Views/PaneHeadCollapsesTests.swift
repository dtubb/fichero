@testable import Fichero
import SwiftUI
import XCTest

#if os(macOS)
/// A narrow window's pane head (#5213, Daniel): its icons did not collapse, so the head could not fit one
/// row and its width stopped the window narrowing. What breaks without this: the controls go back to one
/// fixed row, and the pane's minimum width is the sum of every control again.
///
/// The test host's in-process accessibility tree is empty, so the head reports where its parts landed through
/// its test-only `onPartFrame` probe (nil in the app), as the region band does with `onBandFrame`.
@MainActor
final class PaneHeadCollapsesTests: XCTestCase {
    /// The frames the head reported, by part.
    private final class Probe {
        var frames: [String: CGRect] = [:]
    }

    private func host(width: CGFloat, probe: Probe, showsControls: Bool = true) -> NSHostingView<some View> {
        let head = PaneHead<EmptyView, AnyView, EmptyView>(
            crumbs: [
                PaneCrumb(id: "a", title: "Acceptance 2026-09-27b", icon: "books.vertical.fill"),
                PaneCrumb(id: "b", title: "syriac-rtl", icon: "folder.fill"),
                PaneCrumb(id: "c", title: "onb-syr1-0001", icon: "photo.fill")
            ],
            onClose: {},
            onPartFrame: { probe.frames[$0] = $1 },
            selector: { EmptyView() },
            controls: {
                AnyView(HStack {
                    Button("Lens") {}.accessibilityIdentifier("lensControl")
                    Button("Regions") {}.accessibilityIdentifier("regionsControl")
                    Button("Renditions") {}.accessibilityIdentifier("renditionsControl")
                })
            },
            tools: { EmptyView() },
            showsControls: showsControls
        )
        let window = NSWindow(contentRect: CGRect(x: 0, y: 0, width: width, height: 60),
                              styleMask: [.borderless], backing: .buffered, defer: false)
        let view = NSHostingView(rootView: head.frame(width: width, height: 60))
        window.contentView = view
        return view
    }

    func testANarrowHeadFitsOneRowWithItsControlsInTheOverflowMenu() async throws {
        let probe = Probe()
        let narrow = host(width: 240, probe: probe)
        defer { narrow.window?.contentView = nil }
        let overflow = try await frame(PaneHeadMetrics.overflowIdentifier, in: probe, under: narrow)
        let inWindow = try XCTUnwrap(overflow, "the controls fold into the … menu")
        XCTAssertLessThanOrEqual(inWindow.maxX, 240, "the head fits the pane: nothing runs past its edge")
        let lens = try await frame(PaneHeadMetrics.controlsIdentifier, in: probe, under: narrow, waiting: false)
        XCTAssertNil(lens, "a folded control is in the menu, not in the row")
    }

    func testAWideHeadShowsItsControlsAndNoOverflow() async throws {
        let probe = Probe()
        let wide = host(width: 900, probe: probe)
        defer { wide.window?.contentView = nil }
        let lens = try await frame(PaneHeadMetrics.controlsIdentifier, in: probe, under: wide)
        XCTAssertNotNil(lens, "with room, the controls sit in the row")
        let overflow = try await frame(PaneHeadMetrics.overflowIdentifier, in: probe, under: wide, waiting: false)
        XCTAssertNil(overflow, "and nothing is folded away")
    }

    /// `panes.head.one-menu-button` (#6741): a pane's own tools (the Source pane's zoom) sit in an island of their
    /// own, apart from the pane menu's island, not inside the menu's glass; the menu is at the head's left (owner
    /// 2026-11-28). What breaks without this: the tools and the menu share one capsule again.
    func testAWideHeadPutsItsToolsInAnIslandApartFromTheMenusIsland() async throws {
        let probe = Probe()
        let wide = host(width: 900, probe: probe)
        defer { wide.window?.contentView = nil }
        // The awaits sit outside XCTUnwrap: its autoclosure does not support concurrency (a test build error).
        let toolsFrame = try await frame(PaneHeadMetrics.controlsIdentifier, in: probe, under: wide)
        let tools = try XCTUnwrap(toolsFrame)
        let menuFrame = try await frame(PaneHeadMetrics.menuIslandIdentifier, in: probe, under: wide)
        let menuIsland = try XCTUnwrap(menuFrame, "the pane menu has an island")
        XCTAssertLessThanOrEqual(menuIsland.maxX + PaneHeadMetrics.capsuleSpacing, tools.minX + 0.5,
                                 "the tools sit right of the menu's island, outside its glass")
    }

    /// `panes.chrome.head-keeps-only-what-moves` (#6741): the head's centre holds the current view's own tools; the
    /// one menu opens the head at its left (owner 2026-11-28). What breaks without this: the menu drifts back right.
    func testAWideHeadPutsTheMenuAtTheLeftAndItsToolsAtTheFarRight() async throws {
        let probe = Probe()
        let wide = host(width: 900, probe: probe)
        defer { wide.window?.contentView = nil }
        let toolsFrame = try await frame(PaneHeadMetrics.controlsIdentifier, in: probe, under: wide)
        let tools = try XCTUnwrap(toolsFrame)
        let menuFrame = try await frame(PaneHeadMetrics.menuIslandIdentifier, in: probe, under: wide)
        let menuIsland = try XCTUnwrap(menuFrame)
        XCTAssertLessThan(menuIsland.minX, 40, "the pane menu opens the head, at its left (owner 2026-11-28)")
        XCTAssertGreaterThan(tools.minX - menuIsland.maxX, 100, "the tools sit apart from the menu")
        // The owner, 2026-11-28: the ⊕ that opens the other buttons sits at the far right, not inset from it.
        XCTAssertGreaterThanOrEqual(tools.maxX, 900 - PaneHeadMetrics.inset - PaneHeadMetrics.capsulePadding - 1,
                                    "the tools end at the head's right edge")
    }

    /// The owner, 2026-11-28: the head's buttons were not all one height, some a little taller; all one, and shorter.
    func testEveryCapsuleIsTheOneShortHeight() async throws {
        let probe = Probe()
        let wide = host(width: 900, probe: probe)
        defer { wide.window?.contentView = nil }
        let menuFrame = try await frame(PaneHeadMetrics.menuIslandIdentifier, in: probe, under: wide)
        let menuIsland = try XCTUnwrap(menuFrame)
        XCTAssertEqual(menuIsland.height, PaneHeadMetrics.capsuleHeight, accuracy: 0.5)
        XCTAssertLessThanOrEqual(PaneHeadMetrics.capsuleHeight, 22, "shorter again: room above the buttons (owner 2026-11-28)")
        // The row sits below the head's top edge with space above it, inside the head's one fixed height.
        XCTAssertGreaterThanOrEqual(PaneHeadMetrics.rowTopInset, 6)
        XCTAssertLessThanOrEqual(PaneHeadMetrics.rowTopInset + PaneHeadMetrics.capsuleHeight, PaneHeadMetrics.barHeight)
    }

    /// The owner, 2026-11-28: the Segments head showed an empty island when it had no counts to show.
    func testAHeadWithNothingToShowDrawsNoToolsIsland() async throws {
        let probe = Probe()
        let wide = host(width: 900, probe: probe, showsControls: false)
        defer { wide.window?.contentView = nil }
        _ = try await frame(PaneHeadMetrics.menuIslandIdentifier, in: probe, under: wide)
        let tools = try await frame(PaneHeadMetrics.controlsIdentifier, in: probe, under: wide, waiting: false)
        XCTAssertNil(tools, "no island for controls that show nothing")
    }

    /// The frame the head reported for this part (in the hosting view's space); waits for SwiftUI's layout
    /// unless told not to.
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
