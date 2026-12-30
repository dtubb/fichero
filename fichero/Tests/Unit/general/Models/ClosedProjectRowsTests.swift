@testable import Fichero
import Foundation
import XCTest

/// #9097 (owner 2026-12-30): a project Fichero knows about that is closed shows in the sidebar, dimmed; clicking opens it.
/// The rows are the engine's known list (`GET /api/registry`, what the CLI, MCP and AppleScript write) minus the projects the sidebar
/// already shows open, the always-there project, and packages gone from disk.
final class ClosedProjectRowsTests: XCTestCase {
    private func entry(_ path: String) -> KnownLibraryMenuEntry {
        KnownLibraryMenuEntry(id: path, path: path, name: nil, addedAt: nil, lastAccessed: nil)
    }

    func testAKnownProjectThatIsNotOpenIsAClosedRow() {
        let rows = ClosedProjectRows.rows(
            known: [entry("/p/A.fichero"), entry("/p/B.fichero")], openPaths: ["/p/A.fichero"], exists: { _ in true })
        XCTAssertEqual(rows.map(\.path), ["/p/B.fichero"])
    }

    func testAPackageGoneFromDiskIsNoRowHere() {
        let rows = ClosedProjectRows.rows(
            known: [entry("/p/A.fichero"), entry("/p/Gone.fichero")], openPaths: [], exists: { $0 != "/p/Gone.fichero" })
        XCTAssertEqual(rows.map(\.path), ["/p/A.fichero"])
    }

    func testAnOpenProjectIsMatchedByItsCanonicalPathNotItsSpelling() {
        let rows = ClosedProjectRows.rows(
            known: [entry("/p/A.fichero/")], openPaths: ["/p/A.fichero"], exists: { _ in true })
        XCTAssertTrue(rows.isEmpty)
    }

    func testTheSidebarDrawsClosedRowsDimmedAndOpensThemOnClick() throws {
        let root = try AppSource.root()
        let row = try String(contentsOf: root.appendingPathComponent("Views/Sidebar/Sections/ClosedProjectRow.swift"), encoding: .utf8)
        XCTAssertTrue(row.contains(".foregroundStyle(.secondary)") && row.contains("onTapGesture(perform: onOpen)"))
        let bar = try String(
            contentsOf: root.appendingPathComponent("Views/Sidebar/Sections/SidebarView+ViewComponents.swift"), encoding: .utf8)
        XCTAssertTrue(bar.contains("ClosedProjectRow("), "the Projects section lists the closed known projects")
        XCTAssertTrue(bar.contains("openLibrary(at:"), "a click opens the project")
    }
}
