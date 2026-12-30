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

    func testTwoSpellingsOfOnePathAreOneProjectWhenTheyShareACanonicalKey() {
        let rows = ClosedProjectRows.rows(
            known: [entry("/p/A.fichero")], openPaths: ["/P/a.fichero"], exists: { _ in true },
            keys: ["/p/A.fichero": "/p/a.fichero", "/P/a.fichero": "/p/a.fichero"])
        XCTAssertTrue(rows.isEmpty)
    }

    func testASymlinkSpellingOfAnOpenProjectIsNotAClosedRow() throws {
        let real = FileManager.default.temporaryDirectory.appendingPathComponent("closed-rows-\(UUID().uuidString)")
        let link = real.deletingLastPathComponent().appendingPathComponent("link-\(UUID().uuidString)")
        try FileManager.default.createDirectory(at: real, withIntermediateDirectories: true)
        try FileManager.default.createSymbolicLink(at: link, withDestinationURL: real)
        defer { try? FileManager.default.removeItem(at: real); try? FileManager.default.removeItem(at: link) }
        let paths = [real.path, link.path]
        let keys = Dictionary(uniqueKeysWithValues: paths.map { ($0, LibraryManager.canonicalLibraryKey(URL(fileURLWithPath: $0))) })
        let rows = ClosedProjectRows.rows(known: [entry(link.path)], openPaths: [real.path], exists: { _ in true }, keys: keys)
        XCTAssertTrue(rows.isEmpty)
    }
}
