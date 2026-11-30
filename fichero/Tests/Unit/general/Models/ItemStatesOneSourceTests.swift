@testable import Fichero
import FicheroAPIClient
import Foundation
import Testing

/// #7119 (`activity.indicators.one-source`): a run over a folder of 5 pages, one failing. Every surface that shows a
/// working indicator (the sidebar's row box, the Items rows, the page strip and the Source badge through
/// `isDocumentBusy`) reads the one state the engine reported.
@MainActor
@Suite("working indicators read one engine state")
struct ItemStatesOneSourceTests {
    private func store() -> DocumentStore {
        let store = DocumentStore(apiClient: APIClient(client: FicheroClient(libraryPath: nil)))
        store.childrenCache["folder"] = (1...5).map {
            Document(id: "p\($0)", parentId: "folder", name: "p\($0)", status: .pending)
        }
        return store
    }

    private func page(_ store: DocumentStore, _ id: String) -> Document {
        store.childrenCache["folder"]!.first { $0.id == id }!
    }

    /// What each surface shows for `id`: the sidebar box, the Items row, and the busy test the page strip and Source
    /// badge ask.
    private struct Seen {
        var sidebar: ContainerActivity
        var items: ContainerActivity
        var busy: Bool
    }

    private func surfaces(_ store: DocumentStore, _ id: String, _ document: Document) -> Seen {
        let box = store.rowActivity(for: id)
        store.refreshRowActivity()
        let sidebar = ContainerActivity.resolve(
            isSelfProcessing: box.inputs.isSelfProcessing, busyChildren: box.inputs.busyChildren,
            totalChildren: box.inputs.totalChildren)
        return Seen(sidebar: sidebar, items: LibraryActivityIndicator.activity(for: document, in: store),
                    busy: store.isDocumentBusy(id))
    }

    @Test("four pages running and one failed: the working ones spin on every surface, the failed one is red")
    func runWithOneFailing() {
        let store = store()
        let folder = Document(id: "folder", docType: .folder, name: "folder", status: .pending)
        store.applyEngineItemStates(["p1": "running", "p2": "running", "p3": "running", "p4": "running",
                                     "p5": "failed", "folder": "running"])
        for id in ["p1", "p2", "p3", "p4"] {
            let seen = surfaces(store, id, page(store, id))
            #expect(seen.sidebar == .own && seen.items == .own && seen.busy, "\(id) spins everywhere")
        }
        let failed = surfaces(store, "p5", page(store, "p5"))
        #expect(failed.sidebar == .idle && failed.items == .idle && !failed.busy)
        #expect(store.workflowStatusOverrides["p5"] == .failed, "the failed page shows the red mark")
        let rolled = surfaces(store, "folder", folder)
        #expect(rolled.sidebar == .children(busy: 4, total: 5) && rolled.items == rolled.sidebar)
    }

    @Test("the folder stops with its last page and shows red; a finished page stops at once")
    func endOfRun() {
        let store = store()
        let folder = Document(id: "folder", docType: .folder, name: "folder", status: .pending)
        store.applyEngineItemStates(["p1": "running", "p5": "failed", "folder": "running"])
        store.applyEngineItemStates(["p5": "failed", "folder": "failed"])
        #expect(!surfaces(store, "p1", page(store, "p1")).busy)
        let rolled = surfaces(store, "folder", folder)
        #expect(rolled.sidebar == .idle && rolled.items == .idle && !rolled.busy)
        #expect(store.workflowStatusOverrides["folder"] == .failed)
        #expect(store.workflowStatusOverrides["p1"] == nil)
    }

    @Test("an older answer arriving after a newer request is dropped")
    func olderAnswerIsDropped() {
        let store = store()
        store.itemStatesTicket = 2
        store.applyEngineItemStates(["p1": "running"], ticket: 1)
        #expect(!store.isDocumentBusy("p1"))
        store.applyEngineItemStates(["p1": "running"], ticket: 2)
        #expect(store.isDocumentBusy("p1"))
    }

    @Test("a poll with unchanged states makes no assignment")
    func unchangedPollWritesNothing() {
        let store = store()
        store.applyEngineItemStates(["p1": "running", "p5": "failed"])
        let writes = store.childActivityMemoToken  // bumped by every write to the overrides or the engine states
        store.applyEngineItemStates(["p1": "running", "p5": "failed"])
        #expect(store.childActivityMemoToken == writes)
        store.applyEngineItemStates(["p5": "failed"])
        #expect(store.childActivityMemoToken != writes)
        #expect(!store.isDocumentBusy("p1"))
    }
}
