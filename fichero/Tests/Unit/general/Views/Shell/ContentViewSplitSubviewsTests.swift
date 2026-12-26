@testable import Fichero
import Foundation
import XCTest

/// #8515: the window's top-level bodies delegate to small named types, so a Debug launch's first window does not
/// evaluate one very large body on the main thread's stack. A stack cannot be measured without a launch, so this
/// reads the sources (the pattern of `DocumentStoreAndSidebarTypesTests`) and holds each body under a bound.
final class ContentViewSplitSubviewsTests: XCTestCase {
    /// The most code lines (blank lines and comments excluded) one of these bodies may hold.
    private static let mainContentViewMaxCodeLines = 45
    private static let sceneBodyMaxCodeLines = 45

    private func source(_ relativePath: String) throws -> String {
        let root = try AppSource.root(from: #filePath, environment: [:])
        return try String(contentsOf: root.appendingPathComponent(relativePath), encoding: .utf8)
    }

    /// The text from `start` up to the next `end` after it.
    private func region(_ text: String, from start: String, to end: String) throws -> String {
        let lower = try XCTUnwrap(text.range(of: start), "no \(start)")
        let upper = try XCTUnwrap(text.range(of: end, range: lower.upperBound..<text.endIndex), "no \(end)")
        return String(text[lower.lowerBound..<upper.lowerBound])
    }

    private func codeLines(_ text: String) -> Int {
        text.split(separator: "\n").filter {
            let line = $0.trimmingCharacters(in: .whitespaces)
            return !line.isEmpty && !line.hasPrefix("//")
        }.count
    }

    func testMainContentViewMountsTheInspectorColumnAsItsOwnView() throws {
        let layout = try source("Views/Shell/ContentView/Layout/ContentView+RootLayout.swift")
        let body = try region(layout, from: "var mainContentView: some View {", to: "/// What ⌃⌘R would do now.")
        XCTAssertTrue(body.contains("ContentViewColumnInspector(host: self)"))
        XCTAssertFalse(body.contains("libraryServiceEnvironment"), "the inspector's body is back inside mainContentView")
        XCTAssertLessThanOrEqual(codeLines(body), Self.mainContentViewMaxCodeLines)
        let column = try source("Views/Shell/ContentView/Layout/Compact/ContentViewColumnInspector.swift")
        XCTAssertTrue(column.contains("struct ContentViewColumnInspector: View"))
        XCTAssertTrue(column.contains("#Preview"))
    }

    func testTheMainSceneBodyDelegatesItsMenusToNamedCommands() throws {
        let app = try source("FicheroApp.swift")
        let body = try region(app, from: "    var body: some Scene {", to: "// Duplicate Window (#2262")
        XCTAssertTrue(body.contains("AppAndWindowMenuCommands("))
        XCTAssertTrue(body.contains("EditMenuCommands()"))
        XCTAssertLessThanOrEqual(codeLines(body), Self.sceneBodyMaxCodeLines)
        XCTAssertTrue(try source("App/Menus/AppAndWindowMenuCommands.swift").contains("struct AppAndWindowMenuCommands: Commands"))
        XCTAssertTrue(try source("App/Menus/EditMenuCommands.swift").contains("struct EditMenuCommands: Commands"))
    }
}
