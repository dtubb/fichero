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
            doc("b", folder: true), doc("a", folder: true), doc("a1", parent: "a", folder: true), doc("pdf"),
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

    @Test("the menus, the sidebar drop and the cell drop reach the engine through the shared batch executors")
    func oneExecutor() throws {
        let root = try AppSource.root()
        func source(_ path: String) throws -> String {
            try String(contentsOf: root.appendingPathComponent("Views/\(path)"), encoding: .utf8)
        }
        #expect(try source("Sidebar/Move/MoveCopyTo.swift").contains("applyLibraryDrop("))
        #expect(try source("Library/ViewModes/LibraryView+CellDrop.swift").contains("applyLibraryDrop("))
        #expect(try source("Sidebar/ItemRow/SidebarItemRow+DropHandlers.swift").contains("moveLibraryItemsIntoFolder("))
        #expect(try source("Sidebar/Move/LibraryDropResult.swift").contains("copyLibraryItemsIntoFolder("))
    }
}
