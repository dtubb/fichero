//
//  SidebarDeleteTests.swift
//  FicheroTests
//
//  delete.after-delete-selection-is-never-a-delete-target (#6175): after a delete the app selects a neighbour or the
//  parent, and that selection is only a place to look; no delete gesture acts on it until the person selects again.
//

@testable import Fichero
import Foundation
import Testing

struct SidebarDeleteTests {
    private func item(_ id: String, _ name: String) -> SidebarItem {
        SidebarItem.fromDocument(Document(id: id, docType: .folder, name: name), libraryId: UUID())
    }

    @Test func deletingAnOnlyChildNeverMakesTheParentTheNextDeleteTarget() {
        let parent = item("p", "Parent")
        let child = item("c", "Child")
        // The delete of the only child leaves the PARENT selected (Finder rule: no sibling, so the parent), in the row ids
        // the sidebar uses ("doc:<id>", as `item.id` and `selectedItemId` have them) ...
        let inherited = selectionAfterDelete(deleted: child.id, siblings: [child.id], parent: parent.id)
        #expect(inherited == parent.id)
        // ... and the next Backspace, "-" or Edit > Delete finds nothing to delete.
        #expect(sidebarDeleteTargets([parent], inheritedSelectionId: inherited).isEmpty)
    }

    @Test func aRowThePersonSelectsIsTheirsToDelete() {
        let parent = item("p", "Parent")
        #expect(sidebarDeleteTargets([parent], inheritedSelectionId: nil).map(\.id) == [parent.id])
        #expect(sidebarDeleteTargets([parent], inheritedSelectionId: "doc:other").map(\.id) == [parent.id])
    }

    @Test func aMultiSelectionKeepsEveryRowButTheInheritedOne() {
        let rows = [item("a", "A"), item("b", "B")]
        #expect(sidebarDeleteTargets(rows, inheritedSelectionId: rows[0].id).map(\.id) == [rows[1].id])
    }

    @Test func theRowIdsTheSelectionRuleGetsAreTheSidebarsOwn() {
        #expect(item("c", "Child").id == SidebarDestination.document("c").serializedID)
    }

    @Test func theInheritedRowSurvivesOnlyTheListEchoingItAndClearsOnAnyOtherSelection() {
        #expect(inheritedSelection(afterProposing: ["p"], inherited: "p") == "p")
        #expect(inheritedSelection(afterProposing: ["other"], inherited: "p") == nil)
        #expect(inheritedSelection(afterProposing: ["p", "other"], inherited: "p") == nil)
        #expect(inheritedSelection(afterProposing: [], inherited: "p") == nil)
        #expect(inheritedSelection(afterProposing: ["p"], inherited: nil) == nil)
    }
}

extension SidebarDeleteTests {
    @Test func theBatchStepIsNamedByHowManyItemsItHolds() {
        let name = UndoableChange.named("Move", count: 3, one: "Item to Trash", many: "Items to Trash")
        #expect(name == "Move 3 Items to Trash")
    }
}

extension SidebarDeleteTests {
    /// The owner's case (2026-10-26): the sidebar showed the child selected while Edit > Delete acted on the Items list's
    /// selection (the parent). Whatever the menu will take is NAMED in its title before it is pressed.
    @Test func theDeleteMenuAndItsConfirmationNameWhatTheyWillTake() {
        #expect(ItemVerbs.deleteTitle(1, name: "Parent") == "Delete “Parent”")
        #expect(ItemVerbs.deleteTitle(1) == "Delete")
        #expect(ItemVerbs.deleteTitle(3, name: "Parent") == "Delete 3 Items")
    }
}

extension SidebarDeleteTests {
    private func doc(_ id: String, parent: String? = nil, in library: UUID) -> SidebarItem {
        SidebarItem.fromDocument(Document(id: id, parentId: parent, docType: .folder, name: id), libraryId: library)
    }

    /// `delete.multi-is-one-undo-step` (#6175): each library's documents are one step, in selection order; a saved
    /// search (no audit row to undo) goes on its own.
    @Test func aMixedSelectionAcrossTwoLibrariesIsOneStepPerLibraryAndTheRestOneByOne() {
        let first = UUID(), second = UUID()
        let search = SidebarItem.fromSearch(SavedSearch(id: "s", name: "S", query: ""), libraryId: first)
        let items = [doc("a", in: first), search, doc("x", in: second), doc("b", in: first)]
        let batches = sidebarDeleteBatches(items, parentOf: { _ in nil })
        #expect(batches.documents.map { $0.libraryId } == [first, second])
        #expect(batches.documents.map { $0.documents.map(\.id) } == [["a", "b"], ["x"]])
        #expect(batches.others.map(\.id) == [search.id])
    }

    /// A folder and something inside it: the folder takes it, so it is not deleted again (a second delete of a row
    /// already in the Trash failed part-way through the step).
    @Test func aRowInsideAFolderThatIsAlsoGoingIsLeftToTheFolder() {
        let library = UUID()
        let items = [doc("child", parent: "p", in: library), doc("grandparent", in: library), doc("other", in: library)]
        let parents = ["p": "grandparent"]
        let batches = sidebarDeleteBatches(items, parentOf: { parents[$0] })
        #expect(batches.documents.flatMap { $0.documents.map(\.id) } == ["grandparent", "other"])
    }

    @Test func aParentCycleInTheCacheEndsTheWalk() {
        let library = UUID()
        let parents = ["p": "q", "q": "p"]
        let batches = sidebarDeleteBatches([doc("c", parent: "p", in: library)], parentOf: { parents[$0] })
        #expect(batches.documents.flatMap { $0.documents.map(\.id) } == ["c"])
    }

    // MARK: - safety.trash.drop-to-trash (#5243)

    @Test func aDropOnTheTrashTakesDocumentsOnlyAndLeavesAFolderChildToTheFolder() {
        let parents = ["child": "folder", "folder": "root"]
        let roots = sidebarTrashDropRoots(
            ["doc:folder", "doc:child", "search:s1", "doc:other"], parentOf: { parents[$0] })
        #expect(roots == ["folder", "other"])
    }

    @Test func aDropOnTheTrashSurvivesAParentCycleWithoutHanging() {
        let parents = ["a": "b", "b": "a"]
        #expect(sidebarTrashDropRoots(["doc:a"], parentOf: { parents[$0] }) == ["a"])
    }
}

/// `delete.multi-selection-goes-together` (#6535)
@MainActor
extension SidebarDeleteTests {
    @Test func aMultiSelectionLeavesTheStoreTogetherBeforeTheEngineIsAsked() {
        let store = DocumentStore(apiClient: APIClient())
        let first = Document(id: "first", parentId: "parent", docType: .folder, name: "First")
        let second = Document(id: "second", parentId: "parent", docType: .folder, name: "Second")
        let kept = Document(id: "kept", parentId: "parent", docType: .folder, name: "Kept")
        store.childrenCache["parent"] = [first, second, kept]
        sidebarRemoveRowsBeforeDelete([first, second], from: store)
        #expect(store.childrenCache["parent"]?.map(\.id) == ["kept"])
        #expect(store.recentlyDeletedDocumentIds.isSuperset(of: ["first", "second"]))
    }

    @Test func theStoreIsReadAgainOnlyWhenTheEngineKeptSomething() {
        #expect(!sidebarDeleteNeedsRefresh(deleted: 2, asked: 2))
        #expect(sidebarDeleteNeedsRefresh(deleted: 1, asked: 2))
        #expect(sidebarDeleteNeedsRefresh(deleted: 0, asked: 1))
    }

    /// The bottom bar's Trash button calls `handleDeleteSelection`, which acts on `sidebarDeleteTargets` and does
    /// nothing when there are none. The button is enabled by the same rule, so it is never a button that does nothing
    /// (it was enabled for any selected row: a project header, a comparison, the row inherited after a delete).
    @Test func theTrashButtonIsEnabledOnlyForWhatDeleteWillTake() throws {
        let source = try AppSource.code("Views/Sidebar/Sections/SidebarView+ViewComponents.swift")
        let call = try #require(source.range(of: "SidebarBottomToolbar("))
        let arguments = source[call.upperBound...].prefix(900)
        let enabled = try #require(arguments.range(of: "hasSelection:"))
        let rule = arguments[enabled.upperBound...].prefix(300)
        #expect(rule.contains("sidebarDeleteTargets("), "\(rule)")
        #expect(rule.contains("deleteState.inheritedSelectionId"), "\(rule)")
        #expect(!arguments.contains("hasSelection: selectedItem != nil"))

        let header = SidebarItem.fromDocument(Document(id: "h", docType: .folder, name: "Kept"), libraryId: UUID())
        #expect(sidebarDeleteTargets([header], inheritedSelectionId: header.id).isEmpty)
    }
}
