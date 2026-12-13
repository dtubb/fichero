@testable import Fichero
import SwiftUI
import XCTest

/// #7750: the Debug app overflowed the main thread's stack building ContentView's body, because the sidebar, split
/// column, decorations and request buses were one chain of computed `some View` getters on one frame. Each is now its
/// own View struct, so no body getter carries the whole modifier stack. Source-surface, like `ShellLayoutGuardTests`.
final class ContentViewStackDepthGuardTests: XCTestCase {
    private static func source(_ relativePath: String) throws -> String {
        try String(contentsOf: AppSource.root().appendingPathComponent(relativePath), encoding: .utf8)
    }

    private static let layout = "Views/Shell/ContentView/Layout/"

    /// Each segment of the chain mounts the next as a View struct, outermost first.
    func testEachSegmentMountsTheNextAsItsOwnViewStruct() throws {
        let root = try Self.source(Self.layout + "ContentView+RootLayout.swift")
        let hops: [(getter: String, mounts: String)] = [
            ("var mainContentView", "ContentViewRequestBusesPart(host: self)"),
            ("var requestBusesAndAppleScript", "ContentViewDecoratedPart(host: self)"),
            ("var decoratedNavigationSplitColumn", "ContentViewSplitColumnPart(host: self)"),
            ("var navigationSplitColumn", "ContentViewSidebarPart(host: self)"),
        ]
        for hop in hops {
            let start = try XCTUnwrap(root.range(of: hop.getter), hop.getter)
            let rest = root[start.upperBound...]
            let next = rest.range(of: "    var ") ?? rest.range(of: "\n    private var ")
            let body = next.map { String(rest[..<$0.lowerBound]) } ?? String(rest)
            XCTAssertTrue(body.contains(hop.mounts), "\(hop.getter) must mount \(hop.mounts), not inline the next segment")
        }
        XCTAssertEqual(hops.count, ContentViewRootParts.chain.count, "the chain's depth is the number of parts")
    }

    /// An `AnyView` stopgap or a recombined chain would hide the depth again.
    func testRootLayoutErasesNothingAndNamesNoInlineChain() throws {
        let root = try Self.source(Self.layout + "ContentView+RootLayout.swift")
        XCTAssertFalse(root.contains("AnyView("), "break the chain into View structs, never erase it with AnyView")
        for inlined in ["= requestBusesAndAppleScript\n", "        decoratedNavigationSplitColumn\n", "        sidebarContent\n"] {
            XCTAssertFalse(root.contains(inlined), "\(inlined) must be mounted through its part struct")
        }
    }

    /// The parts are real Views that compile against ContentView (the Debug test host builds the type, not the window).
    func testPartsAreViewsOverContentView() {
        func isView<V: View>(_: V.Type) -> Bool { true }
        XCTAssertTrue(isView(ContentViewSidebarPart.self))
        XCTAssertTrue(isView(ContentViewSplitColumnPart.self))
        XCTAssertTrue(isView(ContentViewDecoratedPart.self))
        XCTAssertTrue(isView(ContentViewRequestBusesPart.self))
    }
}
