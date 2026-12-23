@testable import Fichero
import Foundation
import XCTest

/// #7116: the app asked again and again to grant access to the same folder. A stale bookmark (each Xcode build
/// has a new signature) must be refreshed, not re-asked; a path under a granted parent needs no new grant; and
/// the panel names the exact folder and why.
#if os(macOS)
@MainActor
final class FolderAccessGrantKeptTests: XCTestCase {
    private struct Refused: Error {}

    func testStaleBookmarkIsRefreshedWithoutAPrompt() {
        let old = Data("old".utf8)
        let fresh = Data("fresh".utf8)
        let url = URL(fileURLWithPath: "/Users/Shared/x/Originals")
        var refreshed: [URL] = []
        let result = FolderAccessManager.restoredBookmarks(
            ["/Users/Shared/x/Originals": old],
            resolve: { _ in FolderAccessManager.ResolvedBookmark(url: url, isStale: true, didStart: true) },
            refresh: { refreshed.append($0); return fresh }
        )
        XCTAssertEqual(refreshed, [url], "the stale bookmark is minted again from the resolved folder")
        XCTAssertEqual(result.bookmarks, ["/Users/Shared/x/Originals": fresh], "the refreshed bookmark replaces the stale one")
        XCTAssertEqual(result.folders, [url], "the folder stays granted: nothing is asked")
    }

    func testStaleBookmarkThatMovedIsStoredUnderItsNewPath() {
        let moved = URL(fileURLWithPath: "/Users/Shared/x/Moved")
        let result = FolderAccessManager.restoredBookmarks(
            ["/Users/Shared/x/Was": Data("old".utf8)],
            resolve: { _ in FolderAccessManager.ResolvedBookmark(url: moved, isStale: true, didStart: true) },
            refresh: { _ in Data("fresh".utf8) }
        )
        XCTAssertEqual(Set(result.bookmarks.keys), ["/Users/Shared/x/Moved"])
    }

    /// #6307, ruled 2026-12-23: a lost folder grant is kept and named, not removed.
    func testUnresolvableBookmarkIsKeptAndNamed() {
        let result = FolderAccessManager.restoredBookmarks(
            ["/a": Data("1".utf8)],
            resolve: { _ in throw Refused() },
            refresh: { _ in Data() }
        )
        XCTAssertEqual(result.bookmarks, ["/a": Data("1".utf8)], "the stored bookmark stays until reconnected or removed")
        XCTAssertEqual(result.lost, ["/a"], "it is named as lost")
        XCTAssertTrue(result.folders.isEmpty)
        XCTAssertEqual(result.dropped.count, 1)
        XCTAssertTrue(result.dropped[0].hasPrefix("/a:"), result.dropped[0])
    }

    func testAFailedRefreshKeepsTheStoredEntryAndNamesIt() {
        let old = Data("old".utf8)
        let url = URL(fileURLWithPath: "/b")
        let result = FolderAccessManager.restoredBookmarks(
            ["/b": old],
            resolve: { _ in FolderAccessManager.ResolvedBookmark(url: url, isStale: true, didStart: true) },
            refresh: { _ in throw Refused() }
        )
        XCTAssertEqual(result.bookmarks, ["/b": old])
        XCTAssertEqual(result.folders, [url])
        XCTAssertEqual(result.dropped.count, 1)
    }

    func testABookmarkResolvingIntoTheTrashIsKeptAndNamed() {
        let result = FolderAccessManager.restoredBookmarks(
            ["/c": Data("1".utf8)],
            resolve: { _ in
                FolderAccessManager.ResolvedBookmark(
                    url: URL(fileURLWithPath: "/Users/Shared/x/.Trash/c"), isStale: true, didStart: true)
            },
            refresh: { _ in Data("fresh".utf8) }
        )
        XCTAssertEqual(result.bookmarks, ["/c": Data("1".utf8)], "never followed into the Trash, and not removed")
        XCTAssertEqual(result.lost, ["/c"])
        XCTAssertTrue(result.folders.isEmpty)
        XCTAssertEqual(result.dropped.count, 1)
    }

    func testAGrantWhoseAccessDidNotOpenIsNotCounted() {
        let url = URL(fileURLWithPath: "/Users/Shared/x/Closed")
        let result = FolderAccessManager.restoredBookmarks(
            ["/Users/Shared/x/Closed": Data("1".utf8)],
            resolve: { _ in FolderAccessManager.ResolvedBookmark(url: url, isStale: false, didStart: false) },
            refresh: { _ in Data() }
        )
        XCTAssertTrue(result.folders.isEmpty, "no coverage is claimed for a folder that cannot be read")
        XCTAssertEqual(result.dropped.count, 1, "the failure is named")
    }

    func testPathUnderAGrantedParentNeedsNoNewGrant() {
        let grants = ["/Users/Shared/x/Documents"]
        XCTAssertNotNil(FolderAccessManager.coveringGrant(for: "/Users/Shared/x/Documents/a/b.pdf", in: grants))
        XCTAssertNotNil(FolderAccessManager.coveringGrant(for: "/Users/Shared/x/Documents", in: grants))
    }

    func testSiblingWithTheSamePrefixIsNotCovered() {
        XCTAssertNil(FolderAccessManager.coveringGrant(for: "/Users/Shared/x/Documents2/a.pdf", in: ["/Users/Shared/x/Documents"]))
    }

    func testASymlinkSpellingOfAGrantedFolderIsCovered() throws {
        let root = FileManager.default.temporaryDirectory
            .appendingPathComponent("FicheroTests-grant-\(UUID().uuidString)", isDirectory: true)
        let real = root.appendingPathComponent("real", isDirectory: true)
        let link = root.appendingPathComponent("link")
        try FileManager.default.createDirectory(at: real, withIntermediateDirectories: true)
        try FileManager.default.createSymbolicLink(at: link, withDestinationURL: real)
        defer { try? FileManager.default.removeItem(at: root) }
        let grants = [FolderAccessManager.resolvedPath(real.path)]
        XCTAssertNotNil(FolderAccessManager.coveringGrant(for: link.appendingPathComponent("a.pdf").path, in: grants))
    }

    func testTheAlertNamesTheFolderAndWhy() {
        let request = LibraryAccessGrant.Request(sourceFolder: URL(fileURLWithPath: "/Users/Shared/x/Box/Letters"))
        XCTAssertTrue(request.message.contains("/Users/Shared/x/Box/Letters"), request.message)
        XCTAssertTrue(request.message.contains("originals"), "it says why: \(request.message)")
        XCTAssertEqual(request.directoryURL.path, "/Users/Shared/x/Box/Letters")
    }
}
#endif
