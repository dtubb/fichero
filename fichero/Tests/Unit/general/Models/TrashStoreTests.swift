//
//  TrashStoreTests.swift
//  FicheroTests
//
//  The app half of the Trash (`docs/contributor_manual/specs/safety/undo-trash-rollback.md`, #2077, #5243):
//  `safety.trash.a-place-in-the-sidebar`, `safety.trash.lists-what-and-why`, `safety.trash.put-back`,
//  `safety.trash.empty-names-moved-items`. Driven through the real store and the generated client
//  against a stub scoped to /api/documents/trash, /restore and /api/actions/invoke, replying with the shapes the engine's
//  own `api/routes/document/trash.py` answers, so no other suite's requests race it.
//

@testable import Fichero
import FicheroAPIClient
import Foundation
import Testing

private final class TrashMockURLProtocol: URLProtocol {
    nonisolated(unsafe) static var requestHandler: ((URLRequest) throws -> (HTTPURLResponse, Data))?
    nonisolated(unsafe) static var requests: [String] = []
    /// Each request's body as text, in the order of `requests` (a URLProtocol sees the body as a stream).
    nonisolated(unsafe) static var bodies: [String] = []
    private static func body(of request: URLRequest) -> String {
        guard let stream = request.httpBodyStream else { return String(bytes: request.httpBody ?? Data(), encoding: .utf8) ?? "" }
        stream.open()
        defer { stream.close() }
        var buffer = [UInt8](repeating: 0, count: 65_536)  // ponytail: one read; these bodies are under 1 KB
        let read = stream.read(&buffer, maxLength: buffer.count)
        return String(bytes: buffer.prefix(max(read, 0)), encoding: .utf8) ?? ""
    }
    override static func canInit(with request: URLRequest) -> Bool {
        let path = request.url?.path ?? ""
        return path.hasPrefix("/api/documents/trash") || path.hasSuffix("/restore") || path == "/api/actions/invoke"
    }
    override static func canonicalRequest(for request: URLRequest) -> URLRequest { request }
    override func startLoading() {
        guard let handler = TrashMockURLProtocol.requestHandler else {
            client?.urlProtocol(self, didFailWithError: URLError(.notConnectedToInternet)); return }
        TrashMockURLProtocol.requests.append("\(request.httpMethod ?? "") \(request.url?.path ?? "")")
        TrashMockURLProtocol.bodies.append(Self.body(of: request))
        do { let (response, data) = try handler(request)
            client?.urlProtocol(self, didReceive: response, cacheStoragePolicy: .notAllowed)
            client?.urlProtocol(self, didLoad: data); client?.urlProtocolDidFinishLoading(self)
        } catch { client?.urlProtocol(self, didFailWithError: error) }
    }
    override func stopLoading() {}
}

/// Engine-shaped JSON for the Trash routes.
private enum TrashJSON {
    static func item(
        _ id: String, _ name: String, docType: String = "file", itemCount: Int = 0,
        fromWhere: String = "Box 3", reason: String = "deleted", why: String = "Deleted by ana"
    ) -> String {
        """
        {"id": "\(id)", "name": "\(name)", "doc_type": "\(docType)",
         "deleted_at": "2026-10-10T14:02:00Z", "deleted_by": "ana", "item_count": \(itemCount),
         "from_folder_path": "Box 3", "from_folder_state": "live",
         "from_where": "\(fromWhere)", "reason": "\(reason)",
         "moved_to_project": \(reason == "moved" ? "\"Istmina\"" : "null"), "moved_on": null,
         "transfer_id": null, "why": "\(why)",
         "expected_thumbnail_path": "t", "expected_display_path": "d"}
        """
    }

    static func list(_ items: [String]) -> String {
        #"{"items": ["# + items.joined(separator: ",") + #"], "count": \#(items.count), "total": \#(items.count), "withheld": 0}"#
    }

    static let folder = item("folder", "Letters", docType: "folder", itemCount: 40)
    static let moved = item(
        "page", "page-12.jpg", fromWhere: "Box 3 / Letters", reason: "moved", why: "Moved to Istmina on 10 Oct 2026"
    )

    /// What `POST /api/actions/invoke` answers for `document.restore`: the audit row and the put-back sentence.
    static let putBack = """
    {"ok": true, "audit_id": "audit-1", "changed_domains": ["document"],
     "result": {"restored_document_ids": ["page"],
                "put_back": {"restored_document_ids": ["page"], "folder_id": "sources", "folder_name": "Sources",
                             "into_sources": true, "folder_in_trash_id": "folder",
                             "message": "Put back in Sources: its folder is in the Trash."}}}
    """

    static let preview = """
    {"items": 2, "documents": 42, "statements": 3,
     "moved": [{"project": "Istmina", "count": 1, "moved_on": "2026-10-10T14:02:00Z",
                "sentence": "1 of these was moved to Istmina on 10 Oct 2026; emptying makes that move permanent."}],
     "sentence": "Delete 2 items for good? This cannot be undone."}
    """

    static let emptied = """
    {"items": 2, "documents": 42, "statements": 3, "moved": [], "sentence": "Delete 2 items for good? This cannot be undone.",
     "deleted_document_ids": ["folder", "page"], "entities_pruned": 0}
    """
}

@MainActor
@Suite(.serialized, .tags(.sidebar))
struct TrashStoreTests {
    private let projectId = UUID(uuidString: "6F2A0A6E-2C2B-4B49-9E9B-000000005243")!

    /// `listing` is what GET /api/documents/trash answers, each time it is asked.
    private func makeStore(listing: @escaping () -> String) -> TrashStore {
        TrashMockURLProtocol.requests = []
        TrashMockURLProtocol.bodies = []
        TrashMockURLProtocol.requestHandler = { request in
            let path = request.url?.path ?? ""
            switch (request.httpMethod ?? "GET", path) {
            case ("GET", "/api/documents/trash"): return Self.reply(request, 200, listing())
            case ("GET", "/api/documents/trash/empty"): return Self.reply(request, 200, TrashJSON.preview)
            case ("POST", "/api/documents/trash/empty"): return Self.reply(request, 200, TrashJSON.emptied)
            default: return Self.reply(request, 200, TrashJSON.putBack)
            }
        }
        let configuration = URLSessionConfiguration.ephemeral
        configuration.protocolClasses = [TrashMockURLProtocol.self]
        let client = FicheroClient(
            baseURL: URL(string: "https://test.fichero")!,
            libraryPath: "/tmp/test.fichero",
            session: URLSession(configuration: configuration)
        )
        return TrashStore(client: client)
    }

    private static func reply(_ request: URLRequest, _ status: Int, _ json: String) -> (HTTPURLResponse, Data) {
        let response = HTTPURLResponse(
            url: request.url!, statusCode: status, httpVersion: nil,
            headerFields: ["Content-Type": "application/json"]
        )!
        return (response, Data(json.utf8))
    }

    @Test("safety.trash.lists-what-and-why: the Trash lists what, when, who, where it was, and why")
    func listsWhatAndWhy() async {
        // WHY: the Trash is where a person decides what to bring back; without where a thing was and
        // why it is here, a page a move sent here reads as one someone deleted.
        let store = makeStore { TrashJSON.list([TrashJSON.folder, TrashJSON.moved]) }
        await store.load()

        #expect(TrashMockURLProtocol.requests == ["GET /api/documents/trash"])
        #expect(store.entries.map(\.name) == ["Letters", "page-12.jpg"])
        let folder = store.entries[0]
        #expect(folder.isFolder && folder.itemCount == 40 && folder.contentsText == "40 items inside")
        #expect(folder.deletedBy == "ana" && folder.deletedAt != nil)
        #expect(folder.why == "Deleted by ana" && !folder.wasMoved)
        #expect(folder.whereAndWhenText.hasPrefix("From Box 3 · "))
        let moved = store.entries[1]
        #expect(moved.why == "Moved to Istmina on 10 Oct 2026" && moved.wasMoved)
        #expect(moved.contentsText == nil)
        #expect(!store.isEmpty && store.errorMessage == nil)
    }

    @Test("safety.trash.opens-like-any-folder: the listing also feeds the folder view's documents, in the engine's order")
    func theListingFeedsTheFolderViewsDocuments() async {
        // WHY: the folder list view draws `Document`s; the Trash opens in it only if the same rows reach it as
        // documents, one per entry, under the entry's own id.
        let store = makeStore { TrashJSON.list([TrashJSON.folder, TrashJSON.moved]) }
        await store.load()

        #expect(store.documents.map(\.id) == ["folder", "page"])
        #expect(store.documents.map(\.name) == ["Letters", "page-12.jpg"])
        #expect(store.documents[0].docType == .folder)
        #expect(store.documents.map(\.id) == store.entries.map(\.id))
        // A reload that drops an item drops its document with it.
        TrashMockURLProtocol.requestHandler = { request in Self.reply(request, 200, TrashJSON.list([TrashJSON.moved])) }
        await store.load()
        #expect(store.documents.map(\.id) == ["page"])
    }

    @Test("safety.trash.opens-like-any-folder: a Trash selection lists the Trash's documents, any other selection its folder")
    func aTrashSelectionListsTheTrashsDocuments() async {
        // WHY: the Library pane, Reader and Inspector read one list of documents; opening the Trash is that list
        // being the Trash's rows, with nothing else drawn.
        let store = makeStore { TrashJSON.list([TrashJSON.folder, TrashJSON.moved]) }
        await store.load()
        let folderRows = [store.documents[1]]

        #expect(TrashActionsTarget.browsed(trash: store, folder: folderRows).map(\.id) == ["folder", "page"])
        #expect(TrashActionsTarget.browsed(trash: nil, folder: folderRows).map(\.id) == ["page"])
    }

    @Test("safety.trash.opens-like-any-folder: Put Back acts on the selection when the clicked row is in it, else on the row")
    func putBackFollowsTheFinderRule() async {
        // WHY: right-click on one of several selected rows acts on all of them; right-click on another row acts on
        // that row alone, as in any folder.
        let store = makeStore { TrashJSON.list([TrashJSON.folder, TrashJSON.moved]) }
        await store.load()

        let inside = TrashActionsTarget.target(rightClicked: "folder", selection: ["folder", "page"], store: store, steps: nil)
        #expect(inside.selectedIds == ["folder", "page"])
        let outside = TrashActionsTarget.target(rightClicked: "page", selection: ["folder"], store: store, steps: nil)
        #expect(outside.selectedIds == ["page"])
        #expect(PutBackButton.isEnabled(outside))
    }

    @Test("safety.trash.opens-like-any-folder: Put Back from the folder view's target calls the store and the row leaves")
    func putBackFromTheTargetCallsTheStore() async {
        // WHY: the folder view has no Trash code of its own; its Put Back is the store's.
        let store = makeStore { TrashJSON.list([TrashJSON.folder, TrashJSON.moved]) }
        await store.load()
        let target = TrashActionsTarget.target(rightClicked: "page", selection: [], store: store, steps: nil)

        await store.putBack(target.selectedIds)

        #expect(TrashMockURLProtocol.requests.contains("POST /api/actions/invoke"))
        #expect(store.documents.map(\.id) == ["folder"])
    }

    @Test("safety.trash.opens-like-any-folder: Empty Trash… from the folder view asks through the store and removes nothing")
    func emptyTrashFromTheFolderViewAsksFirst() async {
        // WHY: the folder view's Empty Trash… is the store's two-step ask-then-confirm, so nothing goes before the
        // person says yes.
        let store = makeStore { TrashJSON.list([TrashJSON.folder, TrashJSON.moved]) }
        await store.load()

        await store.askToEmpty()

        #expect(store.emptyQuestion != nil)
        #expect(store.documents.count == 2)
        #expect(!TrashMockURLProtocol.requests.contains("POST /api/documents/trash/empty"))
    }

    @Test("a reload merges by id: the unchanged entry stays, a gone one leaves, a new one arrives in place")
    func reloadMergesOneEntryAtATime() async {
        // WHY: a delete elsewhere reloads the Trash; a wholesale replace would reset the person's
        // selection and scroll (no wholesale re-render).
        var listing = TrashJSON.list([TrashJSON.folder, TrashJSON.moved])
        let store = makeStore { listing }
        await store.load()
        let folderBefore = store.entries[0]

        listing = TrashJSON.list([TrashJSON.item("new", "new.jpg"), TrashJSON.folder])
        await store.load()

        #expect(store.entries.map(\.id) == ["new", "folder"])
        #expect(store.entries[1] == folderBefore)
    }

    @Test("safety.trash.put-back: Put Back removes that entry and shows the engine's sentence")
    func putBackRemovesTheEntryAndSaysWhere() async {
        // WHY: the person must be told when a thing went to Sources rather than its own folder, or
        // they would look for it where it was.
        let store = makeStore { TrashJSON.list([TrashJSON.folder, TrashJSON.moved]) }
        await store.load()

        let said = await store.putBack(["page"])

        #expect(TrashMockURLProtocol.requests.last == "POST /api/actions/invoke")
        #expect(said == "Put back in Sources: its folder is in the Trash.")
        #expect(store.notice == "Put back in Sources: its folder is in the Trash.")
        #expect(store.entries.map(\.id) == ["folder"])
    }

    @Test("safety.trash.put-back: Put Back of a selection is ONE named step on the window's stack")
    func putBackOfASelectionIsOneStep() async {
        // WHY: ⌘Z must take the whole selection back to the Trash in one press, not item by item.
        let store = makeStore { TrashJSON.list([TrashJSON.folder, TrashJSON.moved]) }
        await store.load()
        let steps = WindowSteps()

        await store.putBack(["folder", "page"], steps: steps)

        #expect(TrashMockURLProtocol.requests.filter { $0 == "POST /api/actions/invoke" }.count == 2)
        #expect(steps.canUndo)
        #expect(steps.undoName == "Put Back 2 Items")
        #expect(store.entries.isEmpty)
    }

    @Test("safety.trash.put-back: one item is a step named for one item")
    func putBackOfOneItemIsNamedForOne() async {
        let store = makeStore { TrashJSON.list([TrashJSON.moved]) }
        await store.load()
        let steps = WindowSteps()

        await store.putBack(["page"], steps: steps)

        #expect(steps.undoName == "Put Back Item")
        #expect(!TrashMockURLProtocol.bodies.contains { $0.contains("to_folder_id") })  // the engine picks the place
    }

    @Test("safety.trash.put-back: dragged out of the Trash onto a folder is the same step, with that folder as the place")
    func putBackOntoAFolderIsTheSameStepWithThatFolder() async {
        // WHY: a drag out of the Trash says where the item goes; the engine must be told, and ⌘Z must take
        // the whole drag back in one press like any Put Back.
        let store = makeStore { TrashJSON.list([TrashJSON.folder, TrashJSON.moved]) }
        await store.load()
        let steps = WindowSteps()

        await store.putBack(store.draggedOut(["doc:page", "doc:folder"]), into: "maps", steps: steps)

        let sent = zip(TrashMockURLProtocol.requests, TrashMockURLProtocol.bodies)
            .filter { $0.0 == "POST /api/actions/invoke" }.map(\.1)
        #expect(sent.count == 2)
        #expect(sent.allSatisfy { $0.contains("\"to_folder_id\":\"maps\"") })
        #expect(steps.undoName == "Put Back 2 Items")
        #expect(store.entries.isEmpty)
    }

    @Test("safety.trash.put-back: only this Trash's own items count as dragged out of it, in the Trash's order")
    func onlyThisTrashsItemsAreDraggedOut() async {
        // WHY: the same drop on a folder moves a live document; it is a Put Back only for what this Trash lists.
        let store = makeStore { TrashJSON.list([TrashJSON.folder, TrashJSON.moved]) }
        await store.load()

        #expect(store.draggedOut(["page", "doc:live", "note:page", "doc:folder"]) == ["folder", "page"])
        #expect(store.draggedOut(["doc:live"]).isEmpty)
    }

    @Test("safety.trash.empty-names-moved-items: Empty Trash asks first, naming the moved items, then empties")
    func emptyTrashAsksFirstThenEmpties() async {
        // WHY: emptying cannot be undone and makes a move permanent; nothing may go before the person
        // has read that and said yes.
        let store = makeStore { TrashJSON.list([TrashJSON.folder, TrashJSON.moved]) }
        await store.load()

        await store.askToEmpty()
        let question = store.emptyQuestion
        #expect(question?.question == "Delete 2 items for good? This cannot be undone.")
        #expect(question?.movedSentences == [
            "1 of these was moved to Istmina on 10 Oct 2026; emptying makes that move permanent."
        ])
        #expect(!TrashMockURLProtocol.requests.contains("POST /api/documents/trash/empty"))
        #expect(store.entries.count == 2)

        store.cancelEmpty()
        #expect(store.emptyQuestion == nil && store.entries.count == 2)

        await store.askToEmpty()
        await store.confirmEmpty()
        #expect(TrashMockURLProtocol.requests.last == "POST /api/documents/trash/empty")
        #expect(store.isEmpty && store.emptyQuestion == nil)
        #expect(store.notice == "Deleted 42 items for good.")
    }

    @Test("Put Back and Empty Trash… are enabled only when they can act")
    func verbsEnableWhenTheyCanAct() {
        // WHY: the Edit menu and the context menu render the same components; a verb that could not
        // act must read as disabled in both.
        let empty = TrashStore(client: FicheroClient(baseURL: URL(string: "https://test.fichero")!, libraryPath: "/tmp/test.fichero"))
        let full = TrashStore(
            client: FicheroClient(baseURL: URL(string: "https://test.fichero")!, libraryPath: "/tmp/test.fichero"),
            entries: [TrashEntry(id: "a", name: "a.jpg", fromWhere: "Box 3", why: "Deleted by ana")]
        )
        #expect(!PutBackButton.isEnabled(nil))
        #expect(!PutBackButton.isEnabled(TrashActionsTarget(store: full, selection: [])))
        #expect(PutBackButton.isEnabled(TrashActionsTarget(store: full, selection: ["a"])))
        #expect(!PutBackButton.isEnabled(TrashActionsTarget(store: full, selection: ["not-in-the-trash"])))
        #expect(!EmptyTrashButton.isEnabled(nil))
        #expect(!EmptyTrashButton.isEnabled(empty))
        #expect(EmptyTrashButton.isEnabled(full))
    }

    @Test("safety.trash.a-place-in-the-sidebar: each project's Trash row has its own destination")
    func eachProjectHasItsOwnTrashRow() {
        // WHY: a project's Trash lists only that project's deleted items; two projects' rows sharing a
        // selection identity would open the wrong Trash.
        let other = UUID()
        let mine = SidebarDestination.trash(libraryId: projectId)
        #expect(SidebarDestination(serializedID: mine.serializedID) == mine)
        #expect(mine != SidebarDestination.trash(libraryId: other))
        #expect(SidebarDestination.trashLibraryId(forSerializedID: mine.serializedID) == projectId)
        #expect(SidebarDestination.trashLibraryId(forSerializedID: "library:\(projectId.uuidString)") == nil)
        #expect(SidebarDestination.trashLibraryId(forSerializedID: nil) == nil)
        // The Library pane lists the project, never an outline fetched for "trash:<uuid>".
        #expect(
            SidebarSourceOpen.libraryPaneFolderId(
                selectedItemId: mine.serializedID, viewMode: .library(nil), libraryId: other
            ) == SidebarDestination.library(projectId).serializedID
        )
        #expect(!SidebarView.droppedRowIsMomentarilyMissing(mine, cachedItemMissing: true, wasRecentlyDeleted: false))
        #expect(SidebarTrashRow.name == "Trash")
        #expect(SidebarTrashRow.systemImage(isEmpty: true) == "trash")
        #expect(SidebarTrashRow.systemImage(isEmpty: false) == "trash.fill")
    }

    @Test("VoiceOver reads the Trash row's count in the singular for one item")
    func trashRowCountIsSingularForOne() {
        #expect(SidebarTrashRow.accessibilityValue(count: 0) == "Empty")
        #expect(SidebarTrashRow.accessibilityValue(count: 1) == "1 item")
        #expect(SidebarTrashRow.accessibilityValue(count: 2) == "2 items")
    }

    @Test("the Trash row ends every project's section, the always-there project's too")
    func trashRowEndsEveryProjectSection() {
        // WHY: ruled 2026-10-10: the Trash is the last row of each project's section and of the top section.
        // Both draw `unifiedLibrarySections`, which draws a project's own nodes from this one list, in order.
        #expect(SidebarProjectNode.order == [.knowledge, .models, .trash])
        #expect(SidebarProjectNode.order.last == .trash)
        #expect(Set(SidebarProjectNode.order) == Set(SidebarProjectNode.allCases), "every node is drawn")
    }

    @Test("Empty Trash's confirm says what else goes, then that it cannot be undone")
    func theEmptyQuestionNamesWhatElseGoes() {
        let withFiles = EmptyTrashQuestion(
            question: "Delete 3 items for good? This cannot be undone.", movedSentences: ["1 of these was moved to Istmina."],
            itemCount: 3, detail: "It also removes 2 stored files (4.2 MB) and 1 note.")
        #expect(withFiles.message == "It also removes 2 stored files (4.2 MB) and 1 note.\n\n1 of these was moved to Istmina.\n\nThis cannot be undone.")
        let plain = EmptyTrashQuestion(question: "q", movedSentences: [], itemCount: 1)
        #expect(plain.message == "This cannot be undone.")
    }
}
