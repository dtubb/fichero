@testable import Fichero
import Foundation
import Testing

#if os(macOS)

/// `engine.silent.originals-access-restored-after-update` (#6307, ruled 2026-12-23): a stored folder grant that no
/// longer resolves is kept and named ("Access to “/Volumes/Archive” was lost.") until the person reconnects or
/// removes it; a grant made again ends its naming.
@MainActor
@Suite(.serialized)
struct LostFolderGrantTests {
    @Test("a lost folder grant is named by its folder")
    func theLostFolderIsNamed() {
        #expect(FolderAccessManager.lostSentence("/Volumes/Archive") == "Access to \u{201C}/Volumes/Archive\u{201D} was lost.")
    }

    @Test("a lost folder reconnected is no longer named; the others still are")
    func aReconnectedFolderIsNoLongerNamed() {
        let manager = FolderAccessManager.shared
        let saved = manager.lostFolders
        defer { manager.lostFolders = saved }
        manager.lostFolders = ["/Volumes/Archive", "/Volumes/Old Drive/Box 12"]
        manager.reconnected("/Volumes/Archive")
        #expect(manager.lostFolders == ["/Volumes/Old Drive/Box 12"])
    }

    @Test("the restore lists each lost folder once, in order, and keeps its bookmark")
    func theRestoreListsTheLostFolders() {
        struct Refused: Error {}
        let stored = ["/Volumes/Old Drive/Box 12": Data("2".utf8), "/Volumes/Archive": Data("1".utf8)]
        let result = FolderAccessManager.restoredBookmarks(stored, resolve: { _ in throw Refused() }, refresh: { _ in Data() })
        #expect(result.lost == ["/Volumes/Archive", "/Volumes/Old Drive/Box 12"])
        #expect(result.bookmarks == stored)
    }
}

#endif
