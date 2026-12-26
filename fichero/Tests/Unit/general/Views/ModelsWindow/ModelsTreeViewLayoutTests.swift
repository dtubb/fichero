#if os(macOS)
import AppKit
@testable import Fichero
import SwiftUI
import XCTest

/// The models tree, with its row button under `#if os(macOS)` (`.link`) / `#else` (`.borderless`, #8549: `.link` does not
/// exist on iOS), still lays out on the Mac: hosted with one row, the table it backs shows that row's provider group.
/// The iOS side is proved by the builder's Swift rung, which builds the iOS target.
@MainActor
final class ModelsTreeViewLayoutTests: XCTestCase {
    func testTheTreeWithOneRowLaysOutAndShowsItsGroup() {
        var selection: Set<ModelsTreeNode.ID> = []
        var expansion = ModelsProviderTree.Expansion()
        let view = ModelsTreeView(
            item: .allModels,
            rows: [ActivityModelEntry(id: "s", name: "small", place: .thisMac, provider: "MLX", memoryBytes: 1_000_000_000)],
            selection: Binding(get: { selection }, set: { selection = $0 }),
            expansion: Binding(get: { expansion }, set: { expansion = $0 }),
            openProvider: { _ in }, press: { _, _ in })
        let host = NSHostingView(rootView: view.frame(width: 600, height: 300))
        let window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 600, height: 300), styleMask: [.titled],
                              backing: .buffered, defer: false)
        window.contentView = host
        host.layoutSubtreeIfNeeded()
        XCTAssertEqual(host.fittingSize, NSSize(width: 600, height: 300))
        let tables = Self.tables(in: host)
        XCTAssertFalse(tables.isEmpty, "the tree is backed by a table")
        XCTAssertGreaterThanOrEqual(tables.map(\.numberOfRows).max() ?? 0, 1, "its one row's group is shown")
        window.contentView = nil
    }

    private static func tables(in view: NSView) -> [NSTableView] {
        let own: [NSTableView] = (view as? NSTableView).map { [$0] } ?? []
        return own + view.subviews.flatMap { tables(in: $0) }
    }
}
#endif
