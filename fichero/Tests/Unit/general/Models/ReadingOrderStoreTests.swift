@testable import Fichero
import FicheroAPIClient
import Foundation
import Testing

/// Q5 (ruled 2026-09-27): reorder in the Reader, the Inspector and the Segments pane, by drag and
/// by keys, with ONE implementation -- this store, through `ReadingOrderMove`, into the one
/// `POST /api/reading-orders/{id}/place`. What breaks without these: a key and a drag that move
/// differently, a no-op move written to the audit trail, or a list that shows a move the engine
/// refused.
@MainActor
struct ReadingOrderStoreTests {
    @MainActor
    final class FakeTransport: ReadingOrderTransport {
        var orderList: [ReadingOrderSummary] = [
            .init(id: "o-imposed", name: "commentary first", kind: "imposed"),
            .init(id: "o-written", name: "as-written", kind: "as-written")
        ]
        var entryList: [ReadingOrderMove.Entry] = [
            .init(entryId: "e-a", segmentId: "s-a", version: 1),
            .init(entryId: "e-b", segmentId: "s-b", version: 1),
            .init(entryId: "e-c", segmentId: "s-c", version: 1)
        ]
        /// Block `s-b`'s lines, the level below the top (entry `e-b`).
        var linesOfB: [ReadingOrderMove.Entry] = [
            .init(entryId: "e-l1", segmentId: "s-l1", version: 1, parentEntryId: "e-b"),
            .init(entryId: "e-l2", segmentId: "s-l2", version: 1, parentEntryId: "e-b"),
            .init(entryId: "e-l3", segmentId: "s-l3", version: 1, parentEntryId: "e-b")
        ]
        /// Line `s-l2`'s words (ruled 2026-09-27: words reorder under a line with the same verbs).
        var wordsOfL2: [ReadingOrderMove.Entry] = [
            .init(entryId: "e-w1", segmentId: "s-w1", version: 1, parentEntryId: "e-l2"),
            .init(entryId: "e-w2", segmentId: "s-w2", version: 1, parentEntryId: "e-l2")
        ]
        var sent: [ReadingOrderMove.Place] = []
        var failWith: Error?
        /// A failing read of the page's orders (a cancelled task, a dropped connection).
        var failReads: Error?
        /// How many levels were read, so a no-op can be seen to read nothing.
        var entriesCalls = 0

        func orders(documentId: String) async throws -> [ReadingOrderSummary] {
            if let failReads { throw failReads }
            return orderList
        }
        func entries(orderId: String, parentEntryId: String?) async throws -> [ReadingOrderMove.Entry] {
            entriesCalls += 1
            return switch parentEntryId {
            case nil: entryList
            case "e-b": linesOfB
            case "e-l2": wordsOfL2
            default: []
            }
        }
        func place(_ place: ReadingOrderMove.Place) async throws -> String? {
            if let failWith { throw failWith }
            sent.append(place)
            return "audit-\(sent.count)"
        }
    }

    private func loaded() async throws -> (ReadingOrderStore, FakeTransport) {
        let transport = FakeTransport()
        let store = ReadingOrderStore(transport: transport)
        try await store.load(documentId: "d1")
        return (store, transport)
    }

    /// Answers every request to the test host with a one-page segments answer, so a real `SegmentStore` loads.
    private final class RecordedPage: URLProtocol {
        // swiftlint:disable:next static_over_final_class
        override class func canInit(with request: URLRequest) -> Bool { request.url?.host == "127.0.0.1" }
        // swiftlint:disable:next static_over_final_class
        override class func canonicalRequest(for request: URLRequest) -> URLRequest { request }
        override func startLoading() {
            guard let url = request.url, let response = HTTPURLResponse(
                url: url, statusCode: 200, httpVersion: "HTTP/1.1", headerFields: ["Content-Type": "application/json"]
            ) else { return }
            client?.urlProtocol(self, didReceive: response, cacheStoragePolicy: .notAllowed)
            client?.urlProtocol(self, didLoad: Data(#"{"passes":[],"segments":[]}"#.utf8))
            client?.urlProtocolDidFinishLoading(self)
        }
        override func stopLoading() {}
    }

    private func segmentStore(loading documentIds: [String]) async throws -> SegmentStore {
        setenv("FICHERO_AUTH_TOKEN", "test-token", 1)
        let configuration = URLSessionConfiguration.ephemeral
        configuration.protocolClasses = [RecordedPage.self]
        let client = FicheroClient(
            baseURL: try #require(URL(string: "https://127.0.0.1:8765")),
            libraryPath: "/tmp/ReadingOrderStoreTests.fichero",
            session: URLSession(configuration: configuration)
        )
        let store = SegmentStore(service: SegmentService(ficheroClient: client))
        for documentId in documentIds { await store.load(documentId: documentId) }
        return store
    }

    /// #6423, observable.one-refresh-route (#7232): a segment deleted on the page (or its ⌘Z) reaches the list through
    /// `SegmentStore` alone -- the page's revision moves (here by `showOrder`, which bumps it without a network read) -- with no
    /// NotificationCenter post. The level shown is read again for THIS page only.
    @Test("the page's segment revision moving re-reads the level shown, so a deleted segment leaves the list")
    func aDeletedSegmentLeavesTheList() async throws {
        let (store, transport) = try await loaded()
        let segments = try await segmentStore(loading: ["d1", "another-page"])
        store.follow(segments)
        #expect(store.shown.count == 3)
        transport.entryList.remove(at: 1)
        segments.showOrder(["s-a", "s-c"], documentId: "d1")
        for _ in 0..<500 where store.shown.count != 2 { try await Task.sleep(for: .milliseconds(20)) }
        #expect(store.shown.map(\.segmentId) == ["s-a", "s-c"])
        // Another page's change leaves this one's list alone.
        let calls = transport.entriesCalls
        segments.showOrder(["s-a"], documentId: "another-page")
        try await Task.sleep(for: .milliseconds(100))
        #expect(transport.entriesCalls == calls)
    }

    /// The picker's choice (#5160; `check_store_wholesale_reload`): picking the order already shown
    /// must not re-read and replace the list -- that is the wholesale reload the guard forbids, and it
    /// would throw away the level the person opened. Another order does replace it: a new list.
    @Test("a read that fails leaves the page unmarked, so the next ask reads it (the list stayed empty on that page)")
    func aFailedReadIsRetried() async throws {
        let transport = FakeTransport()
        let store = ReadingOrderStore(transport: transport)
        transport.failReads = CancellationError()
        await #expect(throws: CancellationError.self) { try await store.loadFollowing(documentId: "d2", workingPassId: nil) }
        #expect(store.documentId != "d2")
        transport.failReads = nil
        try await store.loadFollowing(documentId: "d2", workingPassId: nil)
        #expect(store.documentId == "d2")
        #expect(store.shown.count == 3)
    }

    @Test("choosing the order already shown re-reads nothing and keeps the level; another order replaces the list")
    func choosingTheShownOrderIsANoOp() async throws {
        let (store, transport) = try await loaded()
        await store.show(childrenOf: "s-b")
        let calls = transport.entriesCalls
        try await store.choose("o-written")
        #expect(transport.entriesCalls == calls, "nothing re-read")
        #expect(store.shown.map(\.segmentId) == ["s-l1", "s-l2", "s-l3"], "the level opened stays")
        try await store.choose("o-imposed")
        #expect(store.orderId == "o-imposed")
        #expect(transport.entriesCalls == calls + 1)
        #expect(store.shown.map(\.segmentId) == ["s-a", "s-b", "s-c"], "another order shows its own top level")
    }

    @Test("the file's own order is shown first")
    func loadsAsWritten() async throws {
        let (store, _) = try await loaded()
        #expect(store.orderId == "o-written")
        #expect(store.entries.map(\.segmentId) == ["s-a", "s-b", "s-c"])
    }

    /// #5450: every pass has its own `as-written` order, and the Order tab listed whichever the
    /// engine listed first -- on SM_NPQ_C01_030 the Apple Vision pass's lines, while the text and
    /// Preview showed another pass. The engine now lists the WORKING pass's order first
    /// (`test_an_import_has_no_rank_of_its_own.py::TestTheOrderTabListsTheWorkingPass`); this pins
    /// the app's half: it shows the first `as-written` listed, never re-sorting by its own rule.
    @Test("source.pass.working: the Order tab shows the as-written order the engine lists first (the working pass's)")
    func showsTheWorkingPasssOrder() async throws {
        let transport = FakeTransport()
        transport.orderList = [
            .init(id: "o-working", name: "as-written", kind: "as-written", passId: "gemini-on-kraken"),
            .init(id: "o-apple", name: "as-written", kind: "as-written", passId: "apple-vision"),
            .init(id: "o-imposed", name: "commentary first", kind: "imposed", passId: "apple-vision")
        ]
        let store = ReadingOrderStore(transport: transport)
        try await store.load(documentId: "d1")
        #expect(store.orderId == "o-working")
    }

    @Test("a key sends ONE place, and the list shows the move with the row's new version")
    func keyMoveIsOneCallAppliedInPlace() async throws {
        let (store, transport) = try await loaded()
        let audit = await store.move("s-c", step: .upward)
        #expect(audit == "audit-1")
        #expect(transport.sent == [.init(orderId: "o-written", segmentId: "s-c", afterEntryId: "e-a", expectedVersion: 1)])
        #expect(store.entries.map(\.segmentId) == ["s-a", "s-c", "s-b"])
        #expect(store.entries[1].version == 2)
    }

    @Test("a drag and a key to the same place send the same request")
    func dragEqualsKey() async throws {
        let (byKey, keyTransport) = try await loaded()
        let (byDrag, dragTransport) = try await loaded()
        await byKey.move("s-a", step: .toEnd)
        await byDrag.move("s-a", to: 2)
        #expect(keyTransport.sent == dragTransport.sent)
        #expect(byKey.entries.map(\.segmentId) == byDrag.entries.map(\.segmentId))
    }

    @Test("a move to where it already is sends nothing")
    func noOpSendsNothing() async throws {
        let (store, transport) = try await loaded()
        #expect(await store.move("s-a", step: .upward) == nil)
        #expect(transport.sent.isEmpty)
        #expect(store.lastRefusal != nil)
    }

    @Test("a move the engine refuses leaves the list as it was, and says why")
    func refusedMoveChangesNothing() async throws {
        let (store, transport) = try await loaded()
        transport.failWith = ReadingOrderError.movedMeanwhile
        #expect(await store.move("s-c", step: .toStart) == nil)
        #expect(store.entries.map(\.segmentId) == ["s-a", "s-b", "s-c"])
        #expect(store.lastRefusal?.contains("movedMeanwhile") == true)
    }

    @Test("the Reader and the Inspector send the SAME place for the same move of a line")
    func readerAndInspectorSendTheSamePlace() async throws {
        // What breaks without it: a line moved from the Reader's text would be lifted out of its
        // block (no parent sent means the top level), or move differently from the Inspector's key.
        let (inspector, inspectorTransport) = try await loaded()
        await inspector.move("s-l2", step: .upward)

        let readerTransport = FakeTransport()
        let reader = ReadingOrderStore(transport: readerTransport)
        let body: [String: Any] = ["segmentId": "s-l2", "pageId": "d1", "step": "up"]
        let request = try #require(ReaderLineMove.request(from: body))
        await ReaderLineMove.perform(request, store: reader)

        let expected = ReadingOrderMove.Place(
            orderId: "o-written", segmentId: "s-l2", afterEntryId: nil, expectedVersion: 1, parentEntryId: "e-b"
        )
        #expect(inspectorTransport.sent == [expected])
        #expect(readerTransport.sent == inspectorTransport.sent)
    }

    @Test("a line moves within its block, and the top of the order is left alone")
    func aLineMovesWithinItsBlock() async throws {
        let (store, transport) = try await loaded()
        await store.move("s-l1", step: .toEnd)
        #expect(transport.sent.first?.afterEntryId == "e-l3")
        #expect(transport.sent.first?.parentEntryId == "e-b")
        #expect(store.entries.map(\.segmentId) == ["s-a", "s-b", "s-c"])
        // The level was applied in place: a second key press plans from the moved line's new spot.
        await store.move("s-l1", step: .upward)
        #expect(transport.sent.last?.afterEntryId == "e-l2")
    }

    @Test("a malformed message from the page moves nothing")
    func malformedMessageMovesNothing() {
        #expect(ReaderLineMove.request(from: ["segmentId": "s-l2", "pageId": "d1", "step": "sideways"]) == nil)
        #expect(ReaderLineMove.request(from: ["segmentId": "", "pageId": "d1", "step": "up"]) == nil)
        #expect(ReaderLineMove.request(from: ["segmentId": "s-l2", "step": "up"]) == nil)
        #expect(["up", "down", "toStart", "toEnd"].compactMap(ReaderLineMove.step(named:)) == [.upward, .downward, .toStart, .toEnd])
    }

    @Test("a segment in no level of the order is refused, with nothing sent")
    func unknownSegmentIsRefused() async throws {
        let (store, transport) = try await loaded()
        #expect(await store.move("s-nowhere", step: .upward) == nil)
        #expect(transport.sent.isEmpty)
        #expect(store.lastRefusal?.contains("notInThisOrder") == true)
    }

    @Test("the Order section lists the inspected segment's children, and a drag there stays in that level")
    func showsChildrenAndDragsWithinThem() async throws {
        let (store, transport) = try await loaded()
        await store.show(childrenOf: "s-b")
        #expect(store.shown.map(\.segmentId) == ["s-l1", "s-l2", "s-l3"])
        await store.move("s-l3", to: 0)
        #expect(transport.sent.last?.parentEntryId == "e-b")
        #expect(transport.sent.last?.afterEntryId == nil)
        #expect(store.shown.map(\.segmentId) == ["s-l3", "s-l1", "s-l2"])
        #expect(store.entries.map(\.segmentId) == ["s-a", "s-b", "s-c"])   // the top is untouched
    }

    /// #6422: the Preview shades lines along the order a list shows; the store gives it as one sequence, a region's
    /// lines after the region, reading only the regions' levels (one read each), never every line's words.
    @Test("source.editor.colour.reading-order-gradient: the order shown as one sequence, regions opened")
    func theOrderShownAsOneSequence() async throws {
        let (store, transport) = try await loaded()
        let before = transport.entriesCalls
        let ids = await store.fullSequence { $0 == "s-b" }
        #expect(ids == ["s-a", "s-b", "s-l1", "s-l2", "s-l3", "s-c"])
        #expect(transport.entriesCalls == before + 1)
        await store.show(childrenOf: "s-b")
        await store.move("s-l3", to: 0)
        #expect(store.sequence == ["s-a", "s-b", "s-l3", "s-l1", "s-l2", "s-c"], "a reorder is in the sequence")
    }

    @Test("words under a line are listed and moved with the same verbs as lines")
    func wordsReorderUnderTheirLine() async throws {
        let (store, transport) = try await loaded()
        await store.show(childrenOf: "s-l2")
        #expect(store.shown.map(\.segmentId) == ["s-w1", "s-w2"])
        await store.move("s-w2", step: .upward)
        #expect(transport.sent.last == .init(
            orderId: "o-written", segmentId: "s-w2", afterEntryId: nil, expectedVersion: 1, parentEntryId: "e-l2"
        ))
    }

    @Test("a segment the order does not hold shows NOTHING, never the top in its place; nil shows the top")
    func unknownParentShowsNothing() async throws {
        let (store, _) = try await loaded()
        await store.show(childrenOf: "s-nowhere")
        #expect(store.shown.isEmpty)
        await store.show(childrenOf: nil)
        #expect(store.shown.map(\.segmentId) == ["s-a", "s-b", "s-c"])
    }
}
