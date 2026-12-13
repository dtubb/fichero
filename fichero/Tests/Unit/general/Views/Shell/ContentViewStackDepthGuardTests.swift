import XCTest

/// #7750: the Debug app overflowed the main thread's stack building ContentView's body, because the sidebar, split
/// column, decorations and request buses ran as one chain of computed getters on one frame. Each segment is now a
/// ViewModifier node. A forbidden-pattern scan, like `ShellLayoutGuardTests`.
final class ContentViewStackDepthGuardTests: XCTestCase {
    private static func source(_ name: String) throws -> String {
        try String(
            contentsOf: AppSource.root().appendingPathComponent("Views/Shell/ContentView/Layout/" + name), encoding: .utf8)
    }

    func testRootChainSegmentsMountAsModifierNodes() throws {
        let root = try Self.source("ContentView+RootLayout.swift")
        for mount in [".modifier(DecoratedColumnModifier(host: self))", ".modifier(RequestBusesModifier(host: self))"] {
            XCTAssertTrue(root.contains(mount), "mainContentView must mount \(mount)")
        }
        let sidebar = try Self.source("ContentView+SidebarLayout.swift")
        XCTAssertTrue(sidebar.contains(".modifier(SidebarColumnModifier(host: self))"))
    }

    func testRootLayoutErasesNothing() throws {
        XCTAssertFalse(try Self.source("ContentView+RootLayout.swift").contains("AnyView("),
            "break the chain into modifier nodes, never erase it with AnyView")
    }
}
