@testable import Fichero
import FicheroAPIClient
import XCTest

/// source-model App slice A stage 1 (#4954): `source.app.one-segment-store`.
/// `SegmentStore`/`SegmentService` had NO test at all (test audit, F-none-
/// numbered but named directly: "no test that `SegmentStore`/`SegmentService`
/// exist"). This is their first.
///
/// First tests for this store. Mock transport copied locally (not shared) —
/// the same idiom `ArtifactStoreTests`/`InterpretationStoreTests` use, not a
/// new mocking layer.
@MainActor
final class SegmentStoreTests: XCTestCase {

    // MARK: - Mock transport (copied, not shared)

    private struct Stub {
        let pathContains: String
        let method: String
        let status: Int
        let body: Data
    }

    private final class MockTransportURLProtocol: URLProtocol {
        private static let lock = NSLock()
        nonisolated(unsafe) private static var stubs: [Stub] = []
        nonisolated(unsafe) private static var requests: [URLRequest] = []

        static func reset(_ stubs: [Stub]) {
            lock.lock()
            self.stubs = stubs
            requests = []
            lock.unlock()
        }

        static func recorded() -> [URLRequest] {
            lock.lock()
            defer { lock.unlock() }
            return requests
        }

        /// The segment LISTING requests only. A load also fetches `/text` for line directions
        /// (best effort, added after these tests) and `/types` for the region-type picker (same), which are extra
        /// requests per load, not a refetch.
        static func listingRequests() -> [URLRequest] {
            recorded().filter { $0.url?.path.hasSuffix("/text") != true && $0.url?.path.hasSuffix("/types") != true }
        }

        // swiftlint:disable:next static_over_final_class
        override class func canInit(with request: URLRequest) -> Bool {
            request.url?.host == "127.0.0.1" && request.url?.path.hasPrefix("/api/") == true
        }

        // swiftlint:disable:next static_over_final_class
        override class func canonicalRequest(for request: URLRequest) -> URLRequest {
            request
        }

        override func startLoading() {
            let path = request.url?.path ?? ""
            let method = request.httpMethod ?? ""
            Self.lock.lock()
            Self.requests.append(request)
            let stub = Self.stubs.first {
                !$0.pathContains.isEmpty && path.contains($0.pathContains) && $0.method == method
            }
            Self.lock.unlock()

            let resolved = stub ?? Stub(pathContains: "", method: "", status: 200, body: Data("{}".utf8))
            // Runtime values — a force-unwrap here would crash the whole test
            // host on a malformed fixture, not just fail one test.
            guard let url = request.url,
                  let response = HTTPURLResponse(
                      url: url,
                      statusCode: resolved.status,
                      httpVersion: "HTTP/1.1",
                      headerFields: ["Content-Type": "application/json"]
                  ) else {
                client?.urlProtocol(self, didFailWithError: URLError(.badURL))
                return
            }
            client?.urlProtocol(self, didReceive: response, cacheStoragePolicy: .notAllowed)
            client?.urlProtocol(self, didLoad: resolved.body)
            client?.urlProtocolDidFinishLoading(self)
        }

        override func stopLoading() {}
    }

    override func setUp() {
        super.setUp()
        setenv("FICHERO_AUTH_TOKEN", "test-token", 1)
        MockTransportURLProtocol.reset([])
    }

    private static func storeWithMockTransport() -> SegmentStore {
        let configuration = URLSessionConfiguration.ephemeral
        configuration.protocolClasses = [MockTransportURLProtocol.self]
        let session = URLSession(configuration: configuration)
        let client = FicheroClient(
            baseURL: URL(string: "https://127.0.0.1:8765")!,
            libraryPath: "/tmp/SegmentStoreTests.fichero",
            session: session
        )
        let service = SegmentService(ficheroClient: client)
        return SegmentStore(service: service)
    }

    // MARK: - Fixture JSON (every stub satisfies its response schema's `required` fields)

    private static func passJSON(id: String, documentId: String, name: String = "transcription") -> [String: Any] {
        [
            "id": id, "provisional": false, "document_id": documentId,
            "name": name, "provenance_kind": "workflow"
        ]
    }

    private static func segmentJSON(
        id: String, documentId: String, passId: String, boxIndex: Int, text: String
    ) -> [String: Any] {
        [
            "id": id, "provisional": false, "document_id": documentId, "pass_id": passId,
            "kind": "word", "provenance_kind": "workflow",
            "anchor": ["document_id": documentId, "rect": [0.1, 0.1, 0.2, 0.2]],
            "box_index": boxIndex, "text": text
        ]
    }

    private static func listResponseJSON(
        documentId: String, passes: [[String: Any]], segments: [[String: Any]]
    ) -> Data {
        try! JSONSerialization.data(withJSONObject: [
            "document_id": documentId, "passes": passes, "segments": segments
        ])
    }

    private static func stubSuccess(documentId: String, passes: [[String: Any]], segments: [[String: Any]]) {
        MockTransportURLProtocol.reset([
            Stub(
                pathContains: "/api/segments/document/\(documentId)", method: "GET", status: 200,
                body: listResponseJSON(documentId: documentId, passes: passes, segments: segments)
            )
        ])
    }

    private static func stubFailure(documentId: String, status: Int = 422) -> Stub {
        Stub(
            pathContains: "/api/segments/document/\(documentId)", method: "GET", status: status,
            body: Data(#"{"detail":"nope"}"#.utf8)
        )
    }

    /// #6424: the engine's per-segment read carries no `box_index`; splicing that row in made
    /// `SegmentDisplay.geometry` refuse the whole pass (its boxes must be exactly 0..<count), so the Preview drew
    /// nothing while the lists still showed rows. A patch keeps the position the held row already had.
    func testAPatchWithoutABoxIndexKeepsTheHeldRowsPosition() async throws {
        let store = Self.storeWithMockTransport()
        Self.stubSuccess(
            documentId: "doc-1",
            passes: [Self.passJSON(id: "pass-1", documentId: "doc-1")],
            segments: [
                Self.segmentJSON(id: "seg-1", documentId: "doc-1", passId: "pass-1", boxIndex: 0, text: "one"),
                Self.segmentJSON(id: "seg-2", documentId: "doc-1", passId: "pass-1", boxIndex: 1, text: "two")
            ]
        )
        await store.load(documentId: "doc-1")
        var reread = try XCTUnwrap(store.segments(documentId: "doc-1").first { $0.id == "seg-2" })
        reread.boxIndex = nil
        reread.text = "two, read again"
        store.patch(segmentId: "seg-2", with: reread)
        let held = store.segments(documentId: "doc-1")
        XCTAssertEqual(held.first { $0.id == "seg-2" }?.text, "two, read again", "the new text is taken")
        XCTAssertEqual(Set(held.compactMap(\.boxIndex)), [0, 1], "the position is kept, so the pass still draws")
    }

    // MARK: - load(documentId:) replaces ONLY that document's entry

    func testLoadReplacesOnlyTheNamedDocumentsEntryLeavesOthersUntouched() async throws {
        let store = Self.storeWithMockTransport()

        Self.stubSuccess(
            documentId: "doc-1",
            passes: [Self.passJSON(id: "pass-1", documentId: "doc-1")],
            segments: [Self.segmentJSON(id: "seg-1", documentId: "doc-1", passId: "pass-1", boxIndex: 0, text: "one")]
        )
        await store.load(documentId: "doc-1")
        XCTAssertEqual(store.segments(documentId: "doc-1").map(\.id), ["seg-1"])

        Self.stubSuccess(
            documentId: "doc-2",
            passes: [Self.passJSON(id: "pass-2", documentId: "doc-2")],
            segments: [Self.segmentJSON(id: "seg-2", documentId: "doc-2", passId: "pass-2", boxIndex: 0, text: "two")]
        )
        await store.load(documentId: "doc-2")

        XCTAssertEqual(store.segments(documentId: "doc-2").map(\.id), ["seg-2"], "doc-2 loaded its own segments")
        XCTAssertEqual(
            store.segments(documentId: "doc-1").map(\.id), ["seg-1"],
            "loading doc-2 must not touch doc-1's already-loaded entry"
        )
        XCTAssertEqual(store.passes(documentId: "doc-1").map(\.id), ["pass-1"], "doc-1's passes are also untouched")
    }

    // MARK: - a run's lines reach a page that was already open (`source.preview.draws-what-a-run-wrote`)

    /// The owner's page: opened (loaded, nothing on it yet), then a recipe run wrote its lines and the engine said so with ONE
    /// `artifact.updated` event, which this store does not consume. The overlay's reload, now carrying the artifact generation,
    /// must read the page again and draw what the run wrote, through the real store and the real `SegmentDisplay`.
    func testAnOpenPageDrawsTheLinesARunWroteAfterTheArtifactGenerationMoves() async throws {
        let store = Self.storeWithMockTransport()

        Self.stubSuccess(documentId: "doc-1", passes: [], segments: [])
        await store.load(documentId: "doc-1", seeingArtifactRevision: 0)
        XCTAssertNil(SegmentDisplay.selected(for: "doc-1", store: store), "nothing to draw before the run")

        Self.stubSuccess(
            documentId: "doc-1",
            passes: [Self.passJSON(id: "pass-run", documentId: "doc-1")],
            segments: [Self.segmentJSON(id: "line-1", documentId: "doc-1", passId: "pass-run", boxIndex: 0, text: "a line")]
        )
        // the same generation (the task fired for another reason): the held list stands, no refetch
        await store.load(documentId: "doc-1", seeingArtifactRevision: 0)
        XCTAssertNil(SegmentDisplay.selected(for: "doc-1", store: store))

        // the run finished: the artifact generation moved
        await store.load(documentId: "doc-1", seeingArtifactRevision: 1)
        let drawn = try XCTUnwrap(SegmentDisplay.selected(for: "doc-1", store: store), "the page drew nothing after the run")
        XCTAssertEqual(drawn.geometry.boxes.count, 1)
    }

    /// ## 1054: a surface that asks with no generation (the Lines pane, Order tab) still re-reads after a run, because
    /// the store itself compares against the artifact generation it last read under.
    func testAPlainLoadAfterARunRereadsWhenTheStoreKnowsTheArtifactGeneration() async throws {
        let store = Self.storeWithMockTransport()
        var generation = 0
        store.artifactRevision = { _ in generation }

        Self.stubSuccess(documentId: "doc-1", passes: [], segments: [])
        await store.load(documentId: "doc-1")
        XCTAssertTrue(store.segments(documentId: "doc-1").isEmpty)

        Self.stubSuccess(
            documentId: "doc-1",
            passes: [Self.passJSON(id: "pass-run", documentId: "doc-1")],
            segments: [Self.segmentJSON(id: "line-1", documentId: "doc-1", passId: "pass-run", boxIndex: 0, text: "a line")]
        )
        await store.load(documentId: "doc-1")  // same generation: held list stands
        XCTAssertTrue(store.segments(documentId: "doc-1").isEmpty)

        generation = 1  // the run finished
        let before = store.revision(for: "doc-1")
        await store.load(documentId: "doc-1")  // a plain load, no generation passed
        XCTAssertEqual(store.segments(documentId: "doc-1").map(\.id), ["line-1"])
        XCTAssertEqual(store.revision(for: "doc-1"), before + 1, "surfaces observing the store refresh")
    }

    // MARK: - an event's re-read never leaves a gap in a page's boxes (owner bug 1, 2026-10-24)

    private static func threeLines() -> [[String: Any]] {
        (0..<3).map { Self.segmentJSON(id: "seg-\($0 + 1)", documentId: "doc-1", passId: "pass-1", boxIndex: $0, text: "t") }
    }

    /// A busy engine fails the one-segment read an event asked for: the row stays held, so the page still draws all its
    /// boxes (a dropped row left `boxIndex` 0, 2 and `SegmentDisplay` refused the whole pass).
    func testAFailedSegmentRereadKeepsTheRowAndThePageStillDraws() async throws {
        let store = Self.storeWithMockTransport()
        let list = Stub(pathContains: "/api/segments/document/doc-1", method: "GET", status: 200,
                        body: Self.listResponseJSON(documentId: "doc-1", passes: [Self.passJSON(id: "pass-1", documentId: "doc-1")],
                                                    segments: Self.threeLines()))
        let busy = Stub(pathContains: "/api/segments/seg-2", method: "GET", status: 500, body: Data(#"{"detail":"busy"}"#.utf8))
        MockTransportURLProtocol.reset([list, busy])
        await store.load(documentId: "doc-1")

        await store.reread(segmentId: "seg-2")

        XCTAssertEqual(store.segments(documentId: "doc-1").map(\.id), ["seg-1", "seg-2", "seg-3"])
        let drawn = try XCTUnwrap(SegmentDisplay.selected(for: "doc-1", store: store), "the page drew nothing")
        XCTAssertEqual(drawn.geometry.boxes.count, 3)
    }

    /// The engine no longer has the segment (a delete): the page is read again, so its boxes are the engine's
    /// renumbered 0..<count and the pass is still drawn.
    func testAGoneSegmentRereadsThePageSoTheBoxIndexesStayContiguous() async throws {
        let store = Self.storeWithMockTransport()
        let list = Stub(pathContains: "/api/segments/document/doc-1", method: "GET", status: 200,
                        body: Self.listResponseJSON(documentId: "doc-1", passes: [Self.passJSON(id: "pass-1", documentId: "doc-1")],
                                                    segments: Self.threeLines()))
        MockTransportURLProtocol.reset([list])
        await store.load(documentId: "doc-1")

        let gone = Stub(pathContains: "/api/segments/seg-2", method: "GET", status: 404, body: Data(#"{"detail":"gone"}"#.utf8))
        let renumbered = Stub(
            pathContains: "/api/segments/document/doc-1", method: "GET", status: 200,
            body: Self.listResponseJSON(
                documentId: "doc-1", passes: [Self.passJSON(id: "pass-1", documentId: "doc-1")],
                segments: [Self.segmentJSON(id: "seg-1", documentId: "doc-1", passId: "pass-1", boxIndex: 0, text: "t"),
                           Self.segmentJSON(id: "seg-3", documentId: "doc-1", passId: "pass-1", boxIndex: 1, text: "t")]))
        MockTransportURLProtocol.reset([gone, renumbered])

        await store.reread(segmentId: "seg-2")

        XCTAssertEqual(store.segments(documentId: "doc-1").map(\.id), ["seg-1", "seg-3"])
        let drawn = try XCTUnwrap(SegmentDisplay.selected(for: "doc-1", store: store), "the page drew nothing")
        XCTAssertEqual(drawn.geometry.boxes.count, 2)
    }

    // MARK: - a forced second load replaces in place, not a merge

    func testForceReloadReplacesADocumentsEntryRatherThanMerging() async throws {
        let store = Self.storeWithMockTransport()

        Self.stubSuccess(
            documentId: "doc-1",
            passes: [Self.passJSON(id: "pass-1", documentId: "doc-1")],
            segments: [Self.segmentJSON(id: "seg-old", documentId: "doc-1", passId: "pass-1", boxIndex: 0, text: "old")]
        )
        await store.load(documentId: "doc-1")
        XCTAssertEqual(store.segments(documentId: "doc-1").map(\.id), ["seg-old"])

        Self.stubSuccess(
            documentId: "doc-1",
            passes: [Self.passJSON(id: "pass-2", documentId: "doc-1")],
            segments: [Self.segmentJSON(id: "seg-new", documentId: "doc-1", passId: "pass-2", boxIndex: 0, text: "new")]
        )
        await store.load(documentId: "doc-1", force: true)

        XCTAssertEqual(
            store.segments(documentId: "doc-1").map(\.id), ["seg-new"],
            "a forced reload REPLACES the document's entry — the old segment must be gone, not unioned with the new one"
        )
        XCTAssertEqual(store.passes(documentId: "doc-1").map(\.id), ["pass-2"])
    }

    // MARK: - without force, an already-loaded document is not re-fetched

    func testWithoutForceASecondLoadOfAnAlreadyLoadedDocumentDoesNotRefetch() async throws {
        let store = Self.storeWithMockTransport()
        Self.stubSuccess(
            documentId: "doc-1",
            passes: [Self.passJSON(id: "pass-1", documentId: "doc-1")],
            segments: [Self.segmentJSON(id: "seg-1", documentId: "doc-1", passId: "pass-1", boxIndex: 0, text: "one")]
        )
        await store.load(documentId: "doc-1")
        await store.load(documentId: "doc-1")  // no force — same document, already loaded, no error

        XCTAssertEqual(
            MockTransportURLProtocol.listingRequests().count, 1,
            "an unforced load of an already-loaded, error-free document must not issue a second request"
        )
    }

    // MARK: - force bypasses the "already loaded" skip

    func testForceLoadRefetchesEvenWhenAlreadyLoadedSuccessfully() async throws {
        let store = Self.storeWithMockTransport()
        Self.stubSuccess(
            documentId: "doc-1",
            passes: [Self.passJSON(id: "pass-1", documentId: "doc-1")],
            segments: [Self.segmentJSON(id: "seg-1", documentId: "doc-1", passId: "pass-1", boxIndex: 0, text: "one")]
        )
        await store.load(documentId: "doc-1")
        await store.load(documentId: "doc-1", force: true)

        XCTAssertEqual(
            MockTransportURLProtocol.listingRequests().count, 2,
            "force: true must issue a second request even though the document already loaded without error"
        )
    }

    // MARK: - a failed load leaves the previous data and surfaces the error

    /// What the store does today, confirmed by reading `SegmentStore.load(documentId:force:)`:
    /// on `catch`, `segmentsByDocument[documentId]`/`passesByDocument[documentId]`
    /// are NOT written — the previous entry is left exactly as it was — and
    /// `loadErrorsByDocumentId[documentId]` is set from the caught error's
    /// `localizedDescription`. This is NOT a silent swallow: the error is
    /// surfaced through `loadError(documentId:)`. This test pins that
    /// behaviour positively rather than reporting it as a defect.
    func testAFailedForcedReloadKeepsThePreviousDataAndSurfacesTheError() async throws {
        let store = Self.storeWithMockTransport()
        Self.stubSuccess(
            documentId: "doc-1",
            passes: [Self.passJSON(id: "pass-1", documentId: "doc-1")],
            segments: [Self.segmentJSON(id: "seg-1", documentId: "doc-1", passId: "pass-1", boxIndex: 0, text: "one")]
        )
        await store.load(documentId: "doc-1")
        XCTAssertNil(store.loadError(documentId: "doc-1"))

        MockTransportURLProtocol.reset([Self.stubFailure(documentId: "doc-1")])
        await store.load(documentId: "doc-1", force: true)

        XCTAssertEqual(
            store.segments(documentId: "doc-1").map(\.id), ["seg-1"],
            "a failed reload must leave the previously loaded segments in place"
        )
        let error = try XCTUnwrap(store.loadError(documentId: "doc-1"), "the failure must be surfaced, not swallowed")
        XCTAssertFalse(error.isEmpty)
    }

    /// The failure half of a document that has NEVER loaded successfully:
    /// no previous data to preserve, but the error still surfaces and the
    /// arrays read back empty rather than crashing.
    func testAFailedFirstLoadSurfacesTheErrorWithEmptyArrays() async throws {
        let store = Self.storeWithMockTransport()
        MockTransportURLProtocol.reset([Self.stubFailure(documentId: "doc-1", status: 500)])

        await store.load(documentId: "doc-1")

        XCTAssertTrue(store.segments(documentId: "doc-1").isEmpty)
        XCTAssertTrue(store.passes(documentId: "doc-1").isEmpty)
        XCTAssertNotNil(store.loadError(documentId: "doc-1"))
    }

    /// A DELIBERATE consequence of the guard's third condition
    /// (`loadErrorsByDocumentId[documentId] == nil`): once a document has a
    /// recorded error, the NEXT `load` call re-fetches even WITHOUT
    /// `force: true` — the store does not need to be told to retry a document
    /// it knows failed. Pinned here so a future edit to the guard's three
    /// conditions is deliberate, not accidental.
    func testAfterAFailedLoadTheNextCallRetriesWithoutNeedingForce() async throws {
        let store = Self.storeWithMockTransport()
        MockTransportURLProtocol.reset([Self.stubFailure(documentId: "doc-1")])
        await store.load(documentId: "doc-1")
        XCTAssertNotNil(store.loadError(documentId: "doc-1"))

        Self.stubSuccess(
            documentId: "doc-1",
            passes: [Self.passJSON(id: "pass-1", documentId: "doc-1")],
            segments: [Self.segmentJSON(id: "seg-1", documentId: "doc-1", passId: "pass-1", boxIndex: 0, text: "one")]
        )
        await store.load(documentId: "doc-1")  // still no force

        XCTAssertEqual(store.segments(documentId: "doc-1").map(\.id), ["seg-1"])
        XCTAssertNil(store.loadError(documentId: "doc-1"), "a successful retry clears the prior error")
    }

    // MARK: - Reacting to change events (source.app.segment-events-patch-in-place)
    //
    // The behaviour: "when the engine says which segments changed, the store
    // replaces those items and no others; when it says this document's results
    // changed, it re-reads that one document". The decision is tested as a
    // decision — `plan` is pure — because "those items and no others" is a claim
    // about what the store CHOOSES, and a test of the choice cannot be fooled by
    // a coincidentally-correct fetch.

    private func changeEvent(
        type: String, documentIds: [String] = [], segmentIds: [String] = []
    ) throws -> ChangeEvent {
        let payload: [String: Any] = [
            "type": type, "document_ids": documentIds, "segment_ids": segmentIds,
            "actor": "historian"
        ]
        return try JSONDecoder().decode(
            ChangeEvent.self, from: try JSONSerialization.data(withJSONObject: payload)
        )
    }

    /// `source.segment.live-during-a-run` (#7115): the engine says a page of a running recipe became segments with one
    /// `segment.converted` event. The page the Source pane holds open draws its boxes from that event alone: no `load`
    /// is called here after the event, only `apply`.
    func testAConvertedPageEventFillsAnOpenPageWithoutAReload() async throws {
        let store = Self.storeWithMockTransport()
        Self.stubSuccess(documentId: "doc-1", passes: [], segments: [])
        await store.load(documentId: "doc-1")
        XCTAssertTrue(store.segments(documentId: "doc-1").isEmpty)

        Self.stubSuccess(
            documentId: "doc-1",
            passes: [Self.passJSON(id: "pass-run", documentId: "doc-1")],
            segments: [Self.segmentJSON(id: "line-1", documentId: "doc-1", passId: "pass-run", boxIndex: 0, text: "a line")]
        )
        store.apply(try changeEvent(type: "segment.converted", documentIds: ["doc-1"]))

        for _ in 0..<200 where store.segments(documentId: "doc-1").isEmpty {
            try await Task.sleep(nanoseconds: 10_000_000)
        }
        XCTAssertEqual(store.segments(documentId: "doc-1").map(\.id), ["line-1"])
    }

    func testAnEventNamingHeldSegmentsPatchesThoseAndDoesNotReload() throws {
        let event = try changeEvent(
            type: "segment.updated", documentIds: ["doc-1"], segmentIds: ["seg-2"]
        )

        let plan = SegmentStore.plan(
            for: event, heldSegmentIds: ["seg-1", "seg-2"], loadedDocumentIds: ["doc-1"]
        )

        XCTAssertEqual(plan, .patch(segmentIds: ["seg-2"]))
    }

    /// A split adds a row and a delete removes one, so "this document's results
    /// changed" cannot be expressed as a patch of named ids — there is no id for a
    /// row that did not exist before. ONE document, never the whole store.
    func testAnEventNamingNoSegmentReloadsThatOneDocumentOnly() throws {
        let event = try changeEvent(type: "pass.created", documentIds: ["doc-1"])

        let plan = SegmentStore.plan(
            for: event, heldSegmentIds: ["seg-1"], loadedDocumentIds: ["doc-1", "doc-2"]
        )

        XCTAssertEqual(plan, .reload(documentIds: ["doc-1"]))
    }

    func testAnEventAboutADocumentThisStoreNeverLoadedDoesNothing() throws {
        let event = try changeEvent(
            type: "segment.updated", documentIds: ["doc-99"], segmentIds: ["seg-99"]
        )

        let plan = SegmentStore.plan(
            for: event, heldSegmentIds: ["seg-1"], loadedDocumentIds: ["doc-1"]
        )

        XCTAssertEqual(plan, .nothing, "loading a page nobody is looking at is not a repair")
    }

    /// Every segment event also names its document. If the document branch ran
    /// first, every patchable event would become a page reload and the behaviour
    /// would be unimplementable — this ordering IS the behaviour.
    func testPatchWinsOverReloadWhenAnEventCarriesBoth() throws {
        let event = try changeEvent(
            type: "segment.updated", documentIds: ["doc-1"], segmentIds: ["seg-1"]
        )

        let plan = SegmentStore.plan(
            for: event, heldSegmentIds: ["seg-1"], loadedDocumentIds: ["doc-1"]
        )

        XCTAssertEqual(plan, .patch(segmentIds: ["seg-1"]))
    }

    func testPatchReplacesARowInPlaceWithoutMovingAnyOther() async throws {
        let store = Self.storeWithMockTransport()
        Self.stubSuccess(
            documentId: "doc-1",
            passes: [Self.passJSON(id: "pass-1", documentId: "doc-1")],
            segments: [
                Self.segmentJSON(id: "seg-1", documentId: "doc-1", passId: "pass-1", boxIndex: 0, text: "one"),
                Self.segmentJSON(id: "seg-2", documentId: "doc-1", passId: "pass-1", boxIndex: 1, text: "two"),
                Self.segmentJSON(id: "seg-3", documentId: "doc-1", passId: "pass-1", boxIndex: 2, text: "three")
            ]
        )
        await store.load(documentId: "doc-1")

        let json = try JSONSerialization.data(withJSONObject: Self.segmentJSON(
            id: "seg-2", documentId: "doc-1", passId: "pass-1", boxIndex: 1, text: "TWO"
        ))
        let generated = try JSONDecoder().decode(Components.Schemas.SegmentRead.self, from: json)
        store.patch(segmentId: "seg-2", with: Segment(generated: generated))

        // Position is the engine's index (source.app.index-is-the-engines): a patch
        // that reordered would change what every index-addressed reader means.
        XCTAssertEqual(store.segments(documentId: "doc-1").map(\.id), ["seg-1", "seg-2", "seg-3"])
        XCTAssertEqual(store.segments(documentId: "doc-1")[1].text, "TWO")
    }

    /// A surface that SNAPSHOTS this store (the image Preview copies it into its draw
    /// model) keys its reload on `revision(for:)`. Without the bump, ⌘Z on a region edit
    /// -- a segment event, patched here -- left the page drawing the undone edit.
    func testAPatchBumpsThatDocumentsRevisionAndNoOther() async throws {
        let store = Self.storeWithMockTransport()
        Self.stubSuccess(
            documentId: "doc-1",
            passes: [Self.passJSON(id: "pass-1", documentId: "doc-1")],
            segments: [Self.segmentJSON(id: "seg-1", documentId: "doc-1", passId: "pass-1", boxIndex: 0, text: "one")]
        )
        await store.load(documentId: "doc-1")
        XCTAssertEqual(
            store.revision(for: "doc-1"), 0,
            "a first load is asked for by the surface; bumping it would re-fire that surface's own task"
        )

        store.patch(segmentId: "seg-1", with: nil)

        XCTAssertEqual(store.revision(for: "doc-1"), 1)
        XCTAssertEqual(store.revision(for: "doc-other"), 0)
    }

    func testAForcedReloadBumpsTheRevisionAndAPatchOfAnUnheldIdDoesNot() async throws {
        let store = Self.storeWithMockTransport()
        Self.stubSuccess(
            documentId: "doc-1",
            passes: [Self.passJSON(id: "pass-1", documentId: "doc-1")],
            segments: [Self.segmentJSON(id: "seg-1", documentId: "doc-1", passId: "pass-1", boxIndex: 0, text: "one")]
        )
        await store.load(documentId: "doc-1")
        store.patch(segmentId: "seg-elsewhere", with: nil)
        XCTAssertEqual(store.revision(for: "doc-1"), 0)

        await store.load(documentId: "doc-1", force: true)

        XCTAssertEqual(store.revision(for: "doc-1"), 1)
    }

    func testPatchingWithNothingDropsTheRowRatherThanKeepingAStaleCopy() async throws {
        let store = Self.storeWithMockTransport()
        Self.stubSuccess(
            documentId: "doc-1",
            passes: [Self.passJSON(id: "pass-1", documentId: "doc-1")],
            segments: [
                Self.segmentJSON(id: "seg-1", documentId: "doc-1", passId: "pass-1", boxIndex: 0, text: "one"),
                Self.segmentJSON(id: "seg-2", documentId: "doc-1", passId: "pass-1", boxIndex: 1, text: "two")
            ]
        )
        await store.load(documentId: "doc-1")

        store.patch(segmentId: "seg-1", with: nil)

        XCTAssertEqual(store.segments(documentId: "doc-1").map(\.id), ["seg-2"])
    }

    func testPatchingAnIdThisStoreDoesNotHoldChangesNothing() async throws {
        let store = Self.storeWithMockTransport()
        Self.stubSuccess(
            documentId: "doc-1",
            passes: [Self.passJSON(id: "pass-1", documentId: "doc-1")],
            segments: [Self.segmentJSON(id: "seg-1", documentId: "doc-1", passId: "pass-1", boxIndex: 0, text: "one")]
        )
        await store.load(documentId: "doc-1")

        store.patch(segmentId: "seg-elsewhere", with: nil)

        XCTAssertEqual(
            store.segments(documentId: "doc-1").map(\.id), ["seg-1"],
            "an event about somebody else's page is not an instruction to change this one"
        )
    }

    func testTheStoreConsumesSegmentPassAndRepresentationEventsOnly() {
        let store = Self.storeWithMockTransport()

        XCTAssertEqual(store.changeDomains, ["segment", "pass", "representation", "source_setting"])
    }

    /// `source.inspector.shows-a-correction-at-once`: a reading written for a line moves THAT line's
    /// readings generation and no other's, and never reloads the document.
    func testARepresentationEventMovesOnlyTheNamedLinesReadingsGeneration() throws {
        let store = Self.storeWithMockTransport()
        let event = try changeEvent(type: "representation.created", documentIds: ["doc-1"], segmentIds: ["seg-2"])

        store.apply(event)

        XCTAssertEqual(store.readingRevision(for: "seg-2"), 1)
        XCTAssertEqual(store.readingRevision(for: "seg-1"), 0)
        XCTAssertEqual(store.revision(for: "doc-1"), 0, "no document reload")
    }

    /// A direction set on a folder or a page this store never loaded still moves that source's setting generation,
    /// which the Info tab's Direction row re-reads on.
    func testASourceSettingEventMovesTheNamedSourcesGenerationEvenWhenItIsNotLoaded() throws {
        let store = Self.storeWithMockTransport()
        let event = try changeEvent(type: "source_setting.changed", documentIds: ["folder-1"], segmentIds: [])

        store.apply(event)

        XCTAssertEqual(store.settingRevision(for: "folder-1"), 1)
        XCTAssertEqual(store.settingRevision(for: "doc-1"), 0)
        XCTAssertEqual(store.revision(for: "folder-1"), 0, "nothing was loaded")
    }

    // MARK: - an event's re-reads are batched and bounded (segments.refresh-bounded, #8461)

    private func pageOf(_ count: Int) -> Data {
        Self.listResponseJSON(
            documentId: "doc-1", passes: [Self.passJSON(id: "pass-1", documentId: "doc-1")],
            segments: (0..<count).map {
                Self.segmentJSON(id: "seg-\($0)", documentId: "doc-1", passId: "pass-1", boxIndex: $0, text: "t")
            })
    }

    private func documentListings() -> Int {
        MockTransportURLProtocol.recorded().filter {
            let path = $0.url?.path ?? ""
            return path.hasSuffix("/api/segments/document/doc-1")
        }.count
    }

    /// The events' tasks run on their own: wait until the request count has stopped moving.
    private func settle() async throws {
        var last = -1
        var steady = 0
        for _ in 0..<100 where steady < 4 {
            try await Task.sleep(nanoseconds: 50_000_000)
            let now = MockTransportURLProtocol.recorded().count
            steady = now == last ? steady + 1 : 0
            last = now
        }
    }

    /// A pass that rewrites 500 lines names all 500 in one event: the store asks for the page once, not 500 lines.
    func testAnEventNaming500SegmentsMakesABoundedNumberOfRequests() async throws {
        let store = Self.storeWithMockTransport()
        MockTransportURLProtocol.reset([Stub(pathContains: "/api/segments/document/doc-1", method: "GET", status: 200, body: pageOf(500))])
        await store.load(documentId: "doc-1")
        MockTransportURLProtocol.reset([Stub(pathContains: "/api/segments/document/doc-1", method: "GET", status: 200, body: pageOf(500))])

        store.apply(try changeEvent(type: "segment.updated", documentIds: ["doc-1"], segmentIds: (0..<500).map { "seg-\($0)" }))
        try await settle()

        let requests = MockTransportURLProtocol.recorded().count
        XCTAssertLessThanOrEqual(requests, 8, "500 named lines made \(requests) requests")
        XCTAssertEqual(documentListings(), 1)
        XCTAssertEqual(store.segments(documentId: "doc-1").count, 500)
    }

    /// 50 lines the engine no longer has cause ONE page reload, not 50.
    func testFiftyMissingSegmentsOnOnePageCauseExactlyOneReload() async throws {
        let store = Self.storeWithMockTransport()
        MockTransportURLProtocol.reset([Stub(pathContains: "/api/segments/document/doc-1", method: "GET", status: 200, body: pageOf(50))])
        await store.load(documentId: "doc-1")
        MockTransportURLProtocol.reset([
            Stub(pathContains: "/api/segments/seg-", method: "GET", status: 404, body: Data(#"{"detail":"gone"}"#.utf8)),
            Stub(pathContains: "/api/segments/document/doc-1", method: "GET", status: 200, body: pageOf(50))
        ])

        store.apply(try changeEvent(type: "segment.deleted", documentIds: ["doc-1"], segmentIds: (0..<50).map { "seg-\($0)" }))
        try await settle()

        XCTAssertEqual(documentListings(), 1)
    }

    /// Few enough lines to be read one by one: each is read once, and the ones that are gone share one reload.
    func testSixMissingSegmentsAreReadOnceEachAndShareOneReload() async throws {
        let store = Self.storeWithMockTransport()
        MockTransportURLProtocol.reset([Stub(pathContains: "/api/segments/document/doc-1", method: "GET", status: 200, body: pageOf(10))])
        await store.load(documentId: "doc-1")
        MockTransportURLProtocol.reset([
            Stub(pathContains: "/api/segments/seg-", method: "GET", status: 404, body: Data(#"{"detail":"gone"}"#.utf8)),
            Stub(pathContains: "/api/segments/document/doc-1", method: "GET", status: 200, body: pageOf(10))
        ])

        store.apply(try changeEvent(type: "segment.deleted", documentIds: ["doc-1"], segmentIds: (0..<6).map { "seg-\($0)" }))
        try await settle()

        let single = MockTransportURLProtocol.recorded().filter { ($0.url?.path ?? "").contains("/api/segments/seg-") }.count
        XCTAssertEqual(single, 6)
        XCTAssertEqual(documentListings(), 1)
    }

    /// Forced reloads of one document that overlap join the one in flight.
    func testConcurrentForcedLoadsOfOneDocumentShareOneRequest() async throws {
        let store = Self.storeWithMockTransport()
        MockTransportURLProtocol.reset([Stub(pathContains: "/api/segments/document/doc-1", method: "GET", status: 200, body: pageOf(3))])
        await store.load(documentId: "doc-1")
        MockTransportURLProtocol.reset([Stub(pathContains: "/api/segments/document/doc-1", method: "GET", status: 200, body: pageOf(3))])

        async let first: Void = store.load(documentId: "doc-1", force: true)
        async let second: Void = store.load(documentId: "doc-1", force: true)
        async let third: Void = store.load(documentId: "doc-1", force: true)
        _ = await (first, second, third)

        XCTAssertEqual(documentListings(), 1)
    }

    // MARK: - the page's boxes survive a failed reload (source.app.overlays-keep-on-failed-reload, #8463)

    private func onePass(_ passId: String, ids: [String]) -> Data {
        Self.listResponseJSON(
            documentId: "doc-1", passes: [Self.passJSON(id: passId, documentId: "doc-1")],
            segments: ids.enumerated().map {
                Self.segmentJSON(id: $0.element, documentId: "doc-1", passId: passId, boxIndex: $0.offset, text: "t")
            })
    }

    private func shownAfterReload(
        _ store: SegmentStore, kept: SegmentDisplay.Selected?, keptFrom: String = "doc-1", answering stub: Stub
    ) async -> SegmentDisplay.Reloaded {
        MockTransportURLProtocol.reset([stub])
        await store.load(documentId: "doc-1", force: true)
        return SegmentDisplay.afterReload(
            kept: kept, keptDocumentId: keptFrom, documentId: "doc-1",
            loadFailed: store.loadError(documentId: "doc-1") != nil,
            loaded: SegmentDisplay.selected(for: "doc-1", store: store))
    }

    private func okStub(_ body: Data) -> Stub {
        Stub(pathContains: "/api/segments/document/doc-1", method: "GET", status: 200, body: body)
    }

    func testAReloadThatFailsKeepsTheDrawnBoxesAndSaysTheyMayBeStale() async throws {
        let store = Self.storeWithMockTransport()
        MockTransportURLProtocol.reset([okStub(onePass("pass-1", ids: ["a", "b"]))])
        await store.load(documentId: "doc-1")
        let drawn = try XCTUnwrap(SegmentDisplay.selected(for: "doc-1", store: store))

        let after = await shownAfterReload(store, kept: drawn, answering: Self.stubFailure(documentId: "doc-1", status: 404))

        XCTAssertEqual(after.shown?.passId, "pass-1")
        XCTAssertEqual(after.shown?.geometry.boxes.count, 2)
        XCTAssertTrue(after.stale)
    }

    func testALaterSuccessfulReloadReplacesTheBoxesAndClearsTheStaleFlag() async throws {
        let store = Self.storeWithMockTransport()
        MockTransportURLProtocol.reset([okStub(onePass("pass-1", ids: ["a", "b"]))])
        await store.load(documentId: "doc-1")
        let drawn = try XCTUnwrap(SegmentDisplay.selected(for: "doc-1", store: store))
        let failed = await shownAfterReload(store, kept: drawn, answering: Self.stubFailure(documentId: "doc-1", status: 409))

        let after = await shownAfterReload(store, kept: failed.shown, answering: okStub(onePass("pass-1", ids: ["a", "b", "c"])))

        XCTAssertEqual(after.shown?.geometry.boxes.count, 3)
        XCTAssertFalse(after.stale)
    }

    func testAReloadNamingAnotherPassReplacesTheBoxesOnlyOnSuccess() async throws {
        let store = Self.storeWithMockTransport()
        MockTransportURLProtocol.reset([okStub(onePass("pass-1", ids: ["a", "b"]))])
        await store.load(documentId: "doc-1")
        let drawn = try XCTUnwrap(SegmentDisplay.selected(for: "doc-1", store: store))

        let failed = await shownAfterReload(store, kept: drawn, answering: Self.stubFailure(documentId: "doc-1", status: 500))
        XCTAssertEqual(failed.shown?.passId, "pass-1", "a failed read of the new pass keeps the old one")

        let replaced = await shownAfterReload(store, kept: failed.shown, answering: okStub(onePass("pass-2", ids: ["x"])))
        XCTAssertEqual(replaced.shown?.passId, "pass-2")
        XCTAssertFalse(replaced.stale)
    }

    func testAFailedReloadWithNothingDrawnShowsNothingAndIsNotStale() {
        let after = SegmentDisplay.afterReload(kept: nil, keptDocumentId: nil, documentId: "doc-1", loadFailed: true, loaded: nil)
        XCTAssertNil(after.shown)
        XCTAssertFalse(after.stale)
    }

    /// The view is reused when a person steps to a sibling page: boxes kept from page A are never drawn on page B.
    func testAFailedReloadOfAnotherDocumentDoesNotKeepThePreviousDocumentsBoxes() async throws {
        let store = Self.storeWithMockTransport()
        MockTransportURLProtocol.reset([okStub(onePass("pass-1", ids: ["a", "b"]))])
        await store.load(documentId: "doc-1")
        let drawn = try XCTUnwrap(SegmentDisplay.selected(for: "doc-1", store: store))

        let after = await shownAfterReload(
            store, kept: drawn, keptFrom: "doc-0", answering: Self.stubFailure(documentId: "doc-1", status: 500))

        XCTAssertNil(after.shown)
        XCTAssertFalse(after.stale)
    }
}
