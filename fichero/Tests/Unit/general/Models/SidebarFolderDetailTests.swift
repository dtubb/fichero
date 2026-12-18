@testable import Fichero
import Testing

/// A sidebar folder click changes the detail document once (#4228, `read.a-click-shows-its-folder-at-once`): the old
/// clear-then-set ran the whole detail cascade twice per click (seen in the NAVTRACE log, 2026-11-12).
struct SidebarFolderDetailTests {
    private func plan(_ current: String?, _ folder: String, inHand: Bool) -> SidebarFolderDetail {
        SidebarFolderDetail.plan(currentDetailId: current, folderId: folder, inHand: inHand, isPageOfRootedPDF: false)
    }

    @Test("a folder in hand is one write; one to fetch clears first (#795); the same folder writes nothing")
    func oneWritePerClick() {
        #expect(plan("a", "b", inHand: true) == .apply)
        #expect(plan(nil, "b", inHand: true) == .apply)
        #expect(plan("a", "b", inHand: false) == .clearThenFetch)
        #expect(plan("b", "b", inHand: false) == .keep)
    }
}
