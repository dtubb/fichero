@testable import Fichero
import Foundation
import Testing

/// What a drop onto a folder moves, and what it refuses (#6543). The plan is the part of the one move
/// path that decides; the audited `document.move` batch runs exactly the ids it returns.
@MainActor
struct LibraryMovePlanTests {
    private func doc(_ id: String, parent: String? = nil, folder: Bool = false) -> Document {
        Document(id: id, parentId: parent, docType: folder ? .folder : .file, name: id)
    }

    @Test("the owner's drop: a folder and a PDF onto a new folder are one batch")
    func folderAndPdfGoTogether() {
        let documents = [doc("folder", folder: true), doc("pdf"), doc("new", folder: true)]
        let plan = libraryMovePlan(draggedIds: ["folder", "pdf"], intoFolderId: "new", documents: documents)
        #expect(plan.ids == ["folder", "pdf"])
        #expect(plan.skips.total == 0)
    }

    @Test("a folder dropped onto itself is refused and counted")
    func selfDrop() {
        let documents = [doc("a", folder: true), doc("b")]
        let plan = libraryMovePlan(draggedIds: ["a", "b"], intoFolderId: "a", documents: documents)
        #expect(plan.ids == ["b"])
        #expect(plan.skips.selfDrop == 1)
    }

    @Test("a folder dropped into its own child is refused and counted")
    func ownChild() {
        let documents = [doc("a", folder: true), doc("child", parent: "a", folder: true)]
        let plan = libraryMovePlan(draggedIds: ["a"], intoFolderId: "child", documents: documents)
        #expect(plan.ids.isEmpty)
        #expect(plan.skips.circular == 1)
    }

    @Test("an item already in the folder writes nothing and is not a refusal")
    func alreadyThere() {
        let documents = [doc("f", folder: true), doc("x", parent: "f"), doc("y")]
        let plan = libraryMovePlan(draggedIds: ["x", "y"], intoFolderId: "f", documents: documents)
        #expect(plan.ids == ["y"])
        #expect(plan.skips.total == 0)
    }

    @Test("the Inbox sentinel and repeated ids are not moved twice")
    func emptyAndDuplicateIds() {
        let documents = [doc("f", folder: true), doc("y")]
        let plan = libraryMovePlan(draggedIds: ["", "y", "y"], intoFolderId: "f", documents: documents)
        #expect(plan.ids == ["y"])
    }

    @Test("a refused self-drop is said in words")
    func refusalIsInWords() {
        let documents = [doc("a", folder: true)]
        let plan = libraryMovePlan(draggedIds: ["a"], intoFolderId: "a", documents: documents)
        #expect(
            sidebarDropOutcomeMessage(applied: 0, failed: 0, skips: plan.skips)
                == "Nothing was dropped (1 item: 1 can’t be moved into itself)."
        )
    }

    @Test("a move shown without a reload re-parents the cached row in every cache")
    func applyMoveLocally() {
        let store = DocumentStore(apiClient: APIClient())
        store.collections = [doc("new", folder: true), doc("pdf")]
        #expect(store.applyMoveLocally("pdf", toParent: "new"))
        #expect(store.collections.first { $0.id == "pdf" }?.parentId == "new")
        #expect(!store.applyMoveLocally("unknown", toParent: "new"))
    }
}
