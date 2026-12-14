@testable import Fichero
import Foundation
import Testing

/// Move To ▸ and Copy To ▸ (#6543): the picker's folders, the words of a refusal, and that the menu, the drop and
/// the Library cell drop all go through the one executor.
@MainActor
struct MoveCopyToTests {
    private func doc(_ id: String, parent: String? = nil, folder: Bool = false, name: String? = nil) -> Document {
        Document(id: id, parentId: parent, docType: folder ? .folder : .file, name: name ?? id)
    }

    @Test("the picker lists recent folders first, then the tree, folders only")
    func pickerFolders() {
        let documents = [
            doc("b", folder: true), doc("a", folder: true), doc("a1", parent: "a", folder: true), doc("pdf")
        ]
        let folders = MoveCopyFolders.make(documents: documents, recentIds: ["b", "gone"])
        #expect(folders.recent.map(\.id) == ["b"])
        #expect(folders.tree.map(\.id) == ["a", "b"])
        #expect(folders.tree.first?.children.map(\.id) == ["a1"])
    }

    @Test("recent folders keep the newest first, once each, five at most")
    func recents() {
        let defaults = UserDefaults(suiteName: "MoveCopyToTests.\(UUID().uuidString)")!
        for id in ["1", "2", "3", "4", "5", "6", "3"] { RecentMoveFolders.record(id, libraryId: "L", defaults: defaults) }
        #expect(RecentMoveFolders.ids(libraryId: "L", defaults: defaults) == ["3", "6", "5", "4", "2"])
        #expect(RecentMoveFolders.ids(libraryId: "other", defaults: defaults).isEmpty)
    }

    @Test("a folder and a PDF chosen in the menu are one batch, as the drop plans them")
    func folderAndPdf() {
        let documents = [doc("folder", folder: true), doc("pdf"), doc("target", folder: true)]
        let plan = libraryMovePlan(draggedIds: ["folder", "pdf"], intoFolderId: "target", documents: documents)
        #expect(plan.ids == ["folder", "pdf"])
        #expect(moveCopyOutcomeMessage(.move, result: LibraryDropResult(ids: plan.ids, skips: plan.skips)) == nil)
    }

    @Test("a move into itself is refused and says why")
    func moveIntoItself() {
        let documents = [doc("a", folder: true)]
        let plan = libraryMovePlan(draggedIds: ["a"], intoFolderId: "a", documents: documents)
        let result = LibraryDropResult(ids: plan.ids, skips: plan.skips)
        #expect(moveCopyOutcomeMessage(.move, result: result) == "Nothing was moved (1 item: 1 can’t be moved into itself).")
    }

    @Test("a refused batch landed nothing, so a New Folder… made for it is taken away again")
    func appliedCount() {
        let documents = [doc("a", folder: true)]
        let plan = libraryMovePlan(draggedIds: ["a"], intoFolderId: "a", documents: documents)
        #expect(moveCopyAppliedCount(LibraryDropResult(ids: plan.ids, skips: plan.skips)) == 0)
        #expect(moveCopyAppliedCount(LibraryDropResult(ids: ["a", "b"])) == 2)
        #expect(moveCopyAppliedCount(LibraryDropResult(ids: ["a", "b"], failures: ["Locked."])) == 0)
        #expect(moveCopyAppliedCount(LibraryDropResult(ids: ["a", "b", "c"], failures: ["Locked."], copied: 1)) == 1)
    }

    @Test("the pane drop of a folder onto its own child names the refusal and the true counts")
    func paneDropMessage() {
        let documents = [doc("a", folder: true), doc("b", parent: "a", folder: true)]
        let plan = libraryMovePlan(draggedIds: ["a"], intoFolderId: "b", documents: documents)
        let refused = LibraryDropResult(ids: plan.ids, skips: plan.skips)
        #expect(libraryDropOutcomeMessage(.move, result: refused)?.hasPrefix("Nothing was moved") == true)
        let failedMove = LibraryDropResult(ids: ["a", "b", "c", "d"], failures: ["Locked."])
        #expect(
            libraryDropOutcomeMessage(.move, result: failedMove)
                == "Nothing was moved (4 items: 4 failed). Locked."
        )
        let stopped = LibraryDropResult(ids: ["a", "b", "c", "d"], failures: ["Locked."], copied: 2)
        #expect(
            libraryDropOutcomeMessage(.copy, result: stopped) == "Copied 2 of 4 items (1 failed, 1 not tried). Locked."
        )
    }

    @Test("a folder-cell copy that stops partway counts what was copied, not only the failures")
    func cellDropCopyCounts() {
        let stopped = LibraryDropResult(ids: ["a", "b", "c", "d"], failures: ["Locked."], copied: 2)
        #expect(
            libraryCellDropMessage(.copy, result: stopped) == "Copied 2 of 4 items (1 failed, 1 not tried). Locked."
        )
        let plain = LibraryDropResult(ids: ["a"], failures: ["Locked."])
        #expect(libraryCellDropMessage(.move, result: plain) == libraryCellDropOutcomeMessage(attempted: 1, failures: ["Locked."]))
    }

    @Test("a partial copy says how many were copied and why the rest were not")
    func partialCopy() {
        var skips = SidebarDropSkipSummary()
        skips.selfDrop = 1
        let result = LibraryDropResult(ids: ["pdf"], skips: skips)
        #expect(
            moveCopyOutcomeMessage(.copy, result: result)
                == "Copied 1 of 2 items (1 can’t be moved into itself)."
        )
    }

    @Test("a failed batch names the engine's reason")
    func failure() {
        let result = LibraryDropResult(ids: ["x", "y"], failures: ["Locked."])
        #expect(moveCopyOutcomeMessage(.move, result: result)?.hasSuffix("Locked.") == true)
    }

    @Test("the drop wording is unchanged")
    func dropWording() {
        var skips = SidebarDropSkipSummary()
        skips.selfDrop = 1
        #expect(
            sidebarDropOutcomeMessage(applied: 0, failed: 0, skips: skips)
                == "Nothing was dropped (1 item: 1 can’t be moved into itself)."
        )
    }

    @Test("a copy batch that stops after 2 of 4 reports the 2 made, the failure and the 1 not tried")
    func partialCopyMessage() {
        let result = LibraryDropResult(ids: ["a", "b", "c", "d"], failures: ["Locked."], copied: 2)
        #expect(
            moveCopyOutcomeMessage(.copy, result: result)
                == "Copied 2 of 4 items (1 failed, 1 not tried). Locked."
        )
    }

    @Test("a copy batch that fails at the first item says nothing was copied")
    func nothingCopied() {
        let result = LibraryDropResult(ids: ["a", "b"], failures: ["Locked."], copied: 0)
        #expect(
            moveCopyOutcomeMessage(.copy, result: result)
                == "Nothing was copied (2 items: 1 failed, 1 not tried). Locked."
        )
    }

    private struct Refused: LocalizedError {
        var errorDescription: String? { "Locked." }
    }

    @Test("a copy of two items is one undo step named Copy 2 Items; a single one stays Copy")
    func copyIsOneStep() async {
        let steps = WindowSteps()
        var seen: [DocumentDuplicateActionParams] = []
        let outcome = await copyBatch(["a", "b"], folderId: "F", service: nil, steps: steps) { params in
            seen.append(params)
            return "audit-\(params.docId)"
        }
        #expect(outcome == LibraryCopyOutcome(copied: 2, failure: nil))
        #expect(seen.map(\.parentId) == ["F", "F"])
        let single = await copyBatch(["a"], folderId: nil, service: nil, steps: steps) { params in
            #expect(params.toRoot)
            return "audit"
        }
        #expect(single.copied == 1)
    }

    @Test("a copy that fails on the third of four keeps the two made and stops")
    func copyStopsAtFailure() async {
        var calls: [String] = []
        let outcome = await copyBatch(["a", "b", "c", "d"], folderId: "F", service: nil, steps: nil) { params in
            calls.append(params.docId)
            if params.docId == "c" { throw Refused() }
            return "audit"
        }
        #expect(calls == ["a", "b", "c"])
        #expect(outcome.copied == 2)
        #expect(outcome.failure == "Locked.")
    }
}
