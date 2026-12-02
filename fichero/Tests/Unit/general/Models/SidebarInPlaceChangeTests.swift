@testable import Fichero
import Foundation
import Testing

/// The sidebar updates the one row in place and never reloads the tree (#4824, #4522, #6535).
@MainActor
@Suite("Sidebar changes go in place, with no full reload")
struct SidebarInPlaceChangeTests {
    private func store() -> DocumentStore { DocumentStore(apiClient: APIClient()) }

    private func folder(_ id: String, parent: String? = nil) -> Document {
        Document(id: id, parentId: parent, docType: .folder, name: id)
    }

    @Test("a new folder is one inserted row under its loaded parent")
    func newFolderInsertsUnderParent() {
        let store = store()
        store.collections = [folder("p")]
        store.childrenCache["p"] = [folder("a", parent: "p")]
        store.insertCreatedFolder(folder("new", parent: "p"))
        #expect(store.childrenCache["p"]?.map(\.id) == ["a", "new"])
        #expect(store.collections.map(\.id) == ["p"])
        #expect(store.fullReloadCount == 0)
    }

    @Test("a new root folder is one inserted root row")
    func newRootFolderInserts() {
        let store = store()
        store.collections = [folder("p")]
        store.insertCreatedFolder(folder("new"))
        #expect(store.collections.map(\.id) == ["p", "new"])
        #expect(store.fullReloadCount == 0)
    }

    @Test("a connected change stream skips the post-import reload; a down one runs it")
    func importReloadsOnlyWithoutLiveDelivery() async {
        let store = store()
        await store.refreshUnlessLiveDelivery(streamConnected: true)
        #expect(store.fullReloadCount == 0)
        await store.refreshUnlessLiveDelivery(streamConnected: false)
        #expect(store.fullReloadCount == 1)
    }

    @Test("the menu import path asks the store for the live-delivery refresh")
    func menuImportUsesLiveDeliveryRefresh() throws {
        let url = URL(fileURLWithPath: #filePath)
            .deletingLastPathComponent().deletingLastPathComponent().deletingLastPathComponent()
            .deletingLastPathComponent().appendingPathComponent("fichero/Views/Sidebar/Components/SidebarActions.swift")
        let source = try String(contentsOf: url, encoding: .utf8)
        #expect(source.contains("refreshUnlessLiveDelivery(streamConnected: library.changeStream.isConnected)"))
    }

    @Test("a change-stream delete batch removes every row in one pass with no reload")
    func deleteBatchApplyIsInPlace() {
        let store = store()
        store.childrenCache["p"] = [folder("a", parent: "p"), folder("b", parent: "p"), folder("c", parent: "p")]
        store.removeDocuments(ids: ["a", "b"])
        #expect(store.childrenCache["p"]?.map(\.id) == ["c"])
        #expect(store.fullReloadCount == 0)
    }

    @Test("deleting a folder removes its row in place and starts no reload")
    func deleteFolderStartsNoReload() {
        let store = store()
        let doomed = folder("f", parent: "p")
        store.childrenCache["p"] = [doomed]
        sidebarRemoveRowsBeforeDelete([doomed], from: store)
        #expect(store.childrenCache["p"]?.isEmpty == true)
        #expect(store.fullReloadCount == 0)
    }
}
