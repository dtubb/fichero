@testable import Fichero
import FicheroAPIClient
import XCTest

/// #4824 — `ArtifactStore.delete` used to track only a FAILURE COUNT and then
/// call `await reload()` unconditionally (a full server re-fetch), discarding
/// which ids actually succeeded. It now tracks `succeededIds` and splices
/// only those out of `items` in place — a failed delete keeps its row by
/// construction, never by an incidental server round-trip.
///
/// `update(id:documentId:content:)` was ALREADY the correct in-place-splice
/// pattern (`items[index] = updated`, no reload) — this is its first
/// regression test, added alongside `delete`'s.
///
/// First tests for this store. Mock transport copied locally (not shared).
@MainActor
final class ArtifactStoreTests: XCTestCase {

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
            // Runtime values (the loaded request's own URL, the constructed
            // response) — a force-unwrap here would crash the whole test
            // host on a malformed fixture, not just fail one test. Fail the
            // individual load instead.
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

    private static func storeWithMockTransport() -> ArtifactStore {
        let configuration = URLSessionConfiguration.ephemeral
        configuration.protocolClasses = [MockTransportURLProtocol.self]
        let session = URLSession(configuration: configuration)
        let client = FicheroClient(
            baseURL: URL(string: "https://127.0.0.1:8765")!,
            libraryPath: "/tmp/ArtifactStoreTests.fichero",
            session: session
        )
        let service = ArtifactService(ficheroClient: client)
        return ArtifactStore(artifactService: service)
    }

    private static func artifactJSON(id: String, documentId: String) -> [String: Any] {
        [
            "id": id, "document_id": documentId, "artifact_type": "transcription",
            "version": 1, "reviewed": false, "created_at": "2026-09-18T00:00:00Z"
        ]
    }

    /// A store scoped to "doc-1" and already holding two artifacts —
    /// seeded via the same `setScope` path a real caller uses.
    private static func storeWithTwoArtifacts() async -> ArtifactStore {
        MockTransportURLProtocol.reset([
            Stub(
                pathContains: "/api/artifacts/document/doc-1", method: "GET", status: 200,
                body: try! JSONSerialization.data(withJSONObject: [
                    "items": [artifactJSON(id: "art-1", documentId: "doc-1"), artifactJSON(id: "art-2", documentId: "doc-1")],
                    // `ArtifactListResponse` REQUIRES `count`; without it the generated
                    // client fails to decode and the seed silently loads nothing.
                    "count": 2
                ])
            )
        ])
        let store = Self.storeWithMockTransport()
        await store.setScope(documentId: "doc-1")
        XCTAssertEqual(store.items.count, 2, "test setup must seed exactly two artifacts")
        MockTransportURLProtocol.reset([])
        return store
    }

    // MARK: - delete: mixed success/failure

    func testDeleteMixedSuccessAndFailureOnlyRemovesTheSucceededId() async throws {
        let store = await Self.storeWithTwoArtifacts()
        let art1 = try XCTUnwrap(store.items.first { $0.id == "art-1" })
        let art2 = try XCTUnwrap(store.items.first { $0.id == "art-2" })

        // art-1 deletes fine; art-2's DELETE fails.
        MockTransportURLProtocol.reset([
            Stub(pathContains: "/api/artifacts/art-1", method: "DELETE", status: 204, body: Data()),
            Stub(pathContains: "/api/artifacts/art-2", method: "DELETE", status: 422, body: Data(#"{"detail":"nope"}"#.utf8))
        ])

        let failedCount = await store.delete([art1, art2])

        XCTAssertEqual(failedCount, 1, "exactly one delete failed")
        XCTAssertFalse(store.items.contains { $0.id == "art-1" }, "the succeeded delete must remove its row")
        XCTAssertTrue(store.items.contains { $0.id == "art-2" }, "the failed delete must keep its row")
        // No list re-fetch alongside the two DELETE calls.
        let requests = MockTransportURLProtocol.recorded()
        XCTAssertEqual(requests.count, 2, "only the two DELETE requests — no GET re-fetch")
    }

    func testDeleteAllFailuresLeavesTheListCompletelyUntouched() async throws {
        let store = await Self.storeWithTwoArtifacts()
        let art1 = try XCTUnwrap(store.items.first { $0.id == "art-1" })
        let art2 = try XCTUnwrap(store.items.first { $0.id == "art-2" })

        MockTransportURLProtocol.reset([
            Stub(pathContains: "/api/artifacts/art-1", method: "DELETE", status: 422, body: Data(#"{"detail":"nope"}"#.utf8)),
            Stub(pathContains: "/api/artifacts/art-2", method: "DELETE", status: 422, body: Data(#"{"detail":"nope"}"#.utf8))
        ])

        let failedCount = await store.delete([art1, art2])

        XCTAssertEqual(failedCount, 2)
        XCTAssertEqual(store.items.count, 2, "both rows must remain when every delete fails")
    }

    // MARK: - delete: a refused converted result (#5066)

    /// The engine refuses to delete a converted result something still depends on, and its 409 says
    /// what. The app showed "Couldn't delete artifact." (the Inspector) or nothing at all (the list),
    /// because the 409 was undeclared and arrived as a bare status. The reason is kept, word for word.
    func testARefusedDeleteKeepsTheEnginesReasonAndTheRow() async throws {
        let store = await Self.storeWithTwoArtifacts()
        let art1 = try XCTUnwrap(store.items.first { $0.id == "art-1" })
        let reason = "Artifact art-1 cannot be deleted yet: its boxes became the segments of pass p1, "
            + "and 3 of them have no reading of their own."
        MockTransportURLProtocol.reset([
            Stub(pathContains: "/api/artifacts/art-1", method: "DELETE", status: 409,
                 body: try JSONSerialization.data(withJSONObject: ["detail": reason]))
        ])

        let failed = await store.delete([art1])

        XCTAssertEqual(failed, 1)
        XCTAssertEqual(store.deleteRefusal, reason, "the engine's sentence, not a status code")
        XCTAssertTrue(store.items.contains { $0.id == "art-1" }, "a refused delete keeps the row")

        MockTransportURLProtocol.reset([
            Stub(pathContains: "/api/artifacts/art-1", method: "DELETE", status: 204, body: Data())
        ])
        _ = await store.delete([art1])
        XCTAssertNil(store.deleteRefusal, "a delete that went through leaves no stale reason")
    }

    // MARK: - update: already-correct pattern, first regression test

    func testUpdateSplicesInPlaceByIndexPreservingTheOtherRow() async throws {
        let store = await Self.storeWithTwoArtifacts()
        let originalOrder = store.items.map(\.id)

        var updatedFields = Self.artifactJSON(id: "art-1", documentId: "doc-1")
        updatedFields["content"] = "edited content"
        MockTransportURLProtocol.reset([
            Stub(pathContains: "/api/artifacts/art-1", method: "PUT", status: 200,
                 body: try! JSONSerialization.data(withJSONObject: updatedFields))
        ])

        let updated = try await store.update(id: "art-1", documentId: "doc-1", content: "edited content")

        XCTAssertEqual(updated.content, "edited content")
        XCTAssertEqual(store.items.map(\.id), originalOrder, "update must not reorder the list")
        XCTAssertEqual(store.items.count, 2, "update must not change the list's length")
        let requests = MockTransportURLProtocol.recorded()
        XCTAssertEqual(requests.count, 1, "only the PUT — no list re-fetch")
    }

    // MARK: - apply: a deleted artifact leaves in place (#4824)

    private static func deletedEvent(artifactIds: [String], documentIds: [String]) throws -> ChangeEvent {
        let payload: [String: Any] = [
            "type": "artifact.deleted", "actor": "test",
            "artifact_ids": artifactIds, "document_ids": documentIds
        ]
        return try JSONDecoder().decode(ChangeEvent.self, from: JSONSerialization.data(withJSONObject: payload))
    }

    /// An `artifact.deleted` event names the artifact it removed, so the store drops that one row as the
    /// event arrives and asks the engine for nothing.
    func testADeletedEventRemovesTheNamedRowInPlaceWithNoRefetch() async throws {
        let store = await Self.storeWithTwoArtifacts()

        store.apply(try Self.deletedEvent(artifactIds: ["art-1"], documentIds: ["doc-1"]))

        XCTAssertEqual(store.items.map(\.id), ["art-2"], "the named row is gone as the event is applied")
        try await Task.sleep(for: .seconds(1))  // longer than the reload debounce
        XCTAssertEqual(MockTransportURLProtocol.recorded().count, 0, "no list re-fetch for a delete the event names")
    }

    /// A page child's artifact shows under its parent's scope (include descendants); its delete event
    /// names the page, not the scope document, and the row still leaves.
    func testADeletedEventForAnotherDocumentStillRemovesARowTheStoreHolds() async throws {
        let store = await Self.storeWithTwoArtifacts()

        store.apply(try Self.deletedEvent(artifactIds: ["art-2"], documentIds: ["page-9"]))

        XCTAssertEqual(store.items.map(\.id), ["art-1"])
    }

    // MARK: - apply: a created or updated artifact is spliced from one by-ids fetch (#7234)

    private static func event(_ type: String, artifactIds: [String], documentIds: [String]) throws -> ChangeEvent {
        let payload: [String: Any] = [
            "type": type, "actor": "test", "artifact_ids": artifactIds, "document_ids": documentIds
        ]
        return try JSONDecoder().decode(ChangeEvent.self, from: JSONSerialization.data(withJSONObject: payload))
    }

    private static func waitForRequests(_ count: Int) async throws {
        for _ in 0..<50 where MockTransportURLProtocol.recorded().count < count {
            try await Task.sleep(for: .milliseconds(100))
        }
        try await Task.sleep(for: .milliseconds(300))  // let the splice land
    }

    /// An `artifact.updated` event for one artifact changes that one row: one request, filtered by the id,
    /// and no fetch of the document scope.
    func testAnUpdatedEventSplicesTheNamedRowFromOneByIdsFetch() async throws {
        let store = await Self.storeWithTwoArtifacts()
        var fresh = Self.artifactJSON(id: "art-2", documentId: "doc-1")
        fresh["content"] = "edited elsewhere"
        let body = try JSONSerialization.data(withJSONObject: ["items": [fresh], "count": 1])
        MockTransportURLProtocol.reset([
            Stub(pathContains: "/api/artifacts", method: "GET", status: 200, body: body)
        ])

        store.apply(try Self.event("artifact.updated", artifactIds: ["art-2"], documentIds: ["doc-1"]))
        try await Self.waitForRequests(1)
        // The splice lands after the response is decoded; a loaded machine needs more than a fixed pause.
        for _ in 0..<200 where store.items.last?.content != "edited elsewhere" {
            try await Task.sleep(for: .milliseconds(50))
        }

        XCTAssertEqual(store.items.map(\.id), ["art-1", "art-2"], "the row keeps its place")
        XCTAssertEqual(store.items.last?.content, "edited elsewhere")
        let requests = MockTransportURLProtocol.recorded()
        // URLComponents keeps the trailing slash; URL.path drops it on some Foundation versions.
        let paths = requests.compactMap { $0.url.flatMap { URLComponents(url: $0, resolvingAgainstBaseURL: false)?.path } }
        XCTAssertEqual(paths, ["/api/artifacts/"], "one by-ids request, no scope re-fetch")
        XCTAssertTrue(requests.first?.url?.query?.contains("ids=art-2") == true, "query: \(requests.first?.url?.query ?? "none")")
    }

    /// An `artifact.created` event for the current scope adds the named row.
    func testACreatedEventAppendsTheNamedRow() async throws {
        let store = await Self.storeWithTwoArtifacts()
        let body = try JSONSerialization.data(withJSONObject: [
            "items": [Self.artifactJSON(id: "art-3", documentId: "doc-1")], "count": 1
        ])
        MockTransportURLProtocol.reset([
            Stub(pathContains: "/api/artifacts", method: "GET", status: 200, body: body)
        ])

        store.apply(try Self.event("artifact.created", artifactIds: ["art-3"], documentIds: ["doc-1"]))
        try await Self.waitForRequests(1)

        XCTAssertEqual(store.items.map(\.id), ["art-1", "art-2", "art-3"])
    }

    /// A created artifact of another document is not this scope's row: nothing is fetched.
    func testACreatedEventForAnotherDocumentFetchesNothing() async throws {
        let store = await Self.storeWithTwoArtifacts()

        store.apply(try Self.event("artifact.created", artifactIds: ["art-9"], documentIds: ["doc-2"]))
        try await Task.sleep(for: .seconds(1))

        XCTAssertEqual(MockTransportURLProtocol.recorded().count, 0)
        XCTAssertEqual(store.items.count, 2)
    }
}
