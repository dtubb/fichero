@testable import Fichero
import FicheroAPIClient
import Foundation
import XCTest

// swiftlint:disable file_length
@MainActor
// swiftlint:disable:next type_body_length
final class EntityStoreTests: XCTestCase {
    private struct MockResponse {
        let method: String
        let path: String
        let statusCode: Int
        let body: Data
    }

    private final class MockFicheroURLProtocol: URLProtocol {
        private static let lock = NSLock()
        // ponytail: keyed by (method, path) and NON-consuming — a request is
        // served the response matching its method+path, regardless of arrival
        // order or how many times it fires. This makes the mock immune to the
        // late/stray async URLSession callbacks that previously starved the
        // FIFO queue across serial test methods (the flaky #2289 EntityStore
        // failures). Unmatched requests get a benign 404, never a hard failure.
        nonisolated(unsafe) private static var responses: [MockResponse] = []
        nonisolated(unsafe) private static var requests: [URLRequest] = []

        static func configure(responses: [MockResponse]) {
            lock.lock()
            self.responses = responses
            requests = []
            lock.unlock()
        }

        static func recordedRequests() -> [URLRequest] {
            lock.lock()
            defer { lock.unlock() }
            return requests
        }

        // swiftlint:disable:next static_over_final_class
        override class func canInit(with request: URLRequest) -> Bool {
            guard let host = request.url?.host else { return false }
            return host == "127.0.0.1" && request.url?.path.hasPrefix("/api/") == true
        }

        // swiftlint:disable:next static_over_final_class
        override class func canonicalRequest(for request: URLRequest) -> URLRequest {
            request
        }

        override func startLoading() {
            let method = request.httpMethod ?? "GET"
            let path = request.url?.path ?? ""
            Self.lock.lock()
            Self.requests.append(request)
            let match = Self.responses.first { $0.method == method && $0.path == path }
            Self.lock.unlock()

            // Unmatched (e.g. a late/stray request from another test) → benign
            // 404 so it can never starve a real test's response.
            let response = match ?? MockResponse(method: method, path: path, statusCode: 404, body: Data())

            let httpResponse = HTTPURLResponse(
                url: request.url!,
                statusCode: response.statusCode,
                httpVersion: "HTTP/1.1",
                headerFields: ["Content-Type": "application/json"]
            )!
            client?.urlProtocol(self, didReceive: httpResponse, cacheStoragePolicy: .notAllowed)
            client?.urlProtocol(self, didLoad: response.body)
            client?.urlProtocolDidFinishLoading(self)
        }

        override func stopLoading() {}
    }

    private static let isoFormatter: ISO8601DateFormatter = {
        let formatter = ISO8601DateFormatter()
        formatter.formatOptions = [.withInternetDateTime]
        return formatter
    }()

    override func setUp() async throws {
        try await super.setUp()
        ensureAPIKeyFileExists()
        MockFicheroURLProtocol.configure(responses: [])
    }

    func testRenamePatchesMatchingRowWithoutReloadingList() async throws {
        MockFicheroURLProtocol.configure(
            responses: [
                .init(
                    method: "GET", path: "/api/documents/doc-1/inspector",
                    statusCode: 200,
                    body: makeDocumentInspectorResponse(
                        entities: [
                            makeEntityJSON(id: "entity-1", name: "Alpha"),
                            makeEntityJSON(id: "entity-2", name: "Beta")
                        ]
                    )
                ),
                .init(
                    method: "PATCH", path: "/api/entities/entity-1",
                    statusCode: 200,
                    body: makeEntityResponse(id: "entity-1", name: "Alpha Prime")
                )
            ]
        )

        let store = makeStore()
        await store.loadEntities(forDocument: "doc-1")

        let updated = try await store.rename(entityId: "entity-1", to: "Alpha Prime")

        XCTAssertEqual(updated.canonicalName, "Alpha Prime")
        XCTAssertEqual(store.entities(forDocument: "doc-1").compactMap(\.id), ["entity-1", "entity-2"])
        XCTAssertEqual(store.entities(forDocument: "doc-1").map(\.canonicalName), ["Alpha Prime", "Beta"])

        let requests = MockFicheroURLProtocol.recordedRequests()
        XCTAssertTrue(requests.contains { $0.httpMethod == "GET" && $0.url?.path == "/api/documents/doc-1/inspector" })
        XCTAssertTrue(requests.contains { $0.httpMethod == "PATCH" && $0.url?.path == "/api/entities/entity-1" })
    }

    func testSetCurationUpdatesMatchingRowsInPlace() async throws {
        MockFicheroURLProtocol.configure(
            responses: [
                .init(
                    method: "GET", path: "/api/documents/doc-1/inspector",
                    statusCode: 200,
                    body: makeDocumentInspectorResponse(
                        entities: [
                            makeEntityJSON(id: "entity-1", name: "Alpha"),
                            makeEntityJSON(id: "entity-2", name: "Beta"),
                            makeEntityJSON(id: "entity-3", name: "Gamma")
                        ]
                    )
                ),
                .init(
                    method: "PATCH", path: "/api/kg/entities/batch-curation",
                    statusCode: 200,
                    body: makeBatchCurationResponse(updated: 2, entityIDs: ["entity-1", "entity-3"])
                )
            ]
        )

        let store = makeStore()
        await store.loadEntities(forDocument: "doc-1")

        try await store.setCuration(entityIds: ["entity-1", "entity-3"], to: .verified)

        XCTAssertEqual(store.entities(forDocument: "doc-1").compactMap(\.id), ["entity-1", "entity-2", "entity-3"])
        XCTAssertEqual(store.entities(forDocument: "doc-1").map(\.curationState), [.verified, nil, .verified])

        let requests = MockFicheroURLProtocol.recordedRequests()
        XCTAssertTrue(requests.contains { $0.httpMethod == "GET" && $0.url?.path == "/api/documents/doc-1/inspector" })
        XCTAssertTrue(requests.contains { $0.httpMethod == "PATCH" && $0.url?.path == "/api/kg/entities/batch-curation" })
    }

    func testDeleteRemovesMatchingRowsInPlace() async throws {
        MockFicheroURLProtocol.configure(
            responses: [
                .init(
                    method: "GET", path: "/api/documents/doc-1/inspector",
                    statusCode: 200,
                    body: makeDocumentInspectorResponse(
                        entities: [
                            makeEntityJSON(id: "entity-1", name: "Alpha"),
                            makeEntityJSON(id: "entity-2", name: "Beta")
                        ]
                    )
                ),
                .init(method: "DELETE", path: "/api/entities/entity-1", statusCode: 204, body: Data())
            ]
        )

        let store = makeStore()
        await store.loadEntities(forDocument: "doc-1")

        try await store.delete(entityIds: ["entity-1"])

        XCTAssertEqual(store.entities(forDocument: "doc-1").compactMap(\.id), ["entity-2"])
        XCTAssertEqual(store.entities(forDocument: "doc-1").map(\.canonicalName), ["Beta"])

        let requests = MockFicheroURLProtocol.recordedRequests()
        XCTAssertTrue(requests.contains { $0.httpMethod == "GET" && $0.url?.path == "/api/documents/doc-1/inspector" })
        XCTAssertTrue(requests.contains { $0.httpMethod == "DELETE" && $0.url?.path == "/api/entities/entity-1" })
    }

    func testLibraryWideLoadOwnsOntologyBrowserEntityListAndCounts() async throws {
        MockFicheroURLProtocol.configure(
            responses: [
                .init(
                    method: "GET", path: "/api/entities",
                    statusCode: 200,
                    body: jsonData([
                        "items": [
                            makeEntityJSON(id: "entity-1", name: "Alpha")
                        ],
                        "count": 1
                    ])
                ),
                .init(
                    method: "GET", path: "/api/entities/claim-counts",
                    statusCode: 200,
                    body: jsonData([
                        "counts": [
                            "entity-1": 3
                        ]
                    ])
                ),
                .init(
                    method: "GET", path: "/api/documents/doc-1/inspector",
                    statusCode: 200,
                    body: makeDocumentInspectorResponse(
                        entities: [makeEntityJSON(id: "entity-2", name: "Beta")]
                    )
                )
            ]
        )

        let store = makeStore()
        await store.loadEntities(query: " Alpha ", limit: 100)

        XCTAssertEqual(store.libraryEntities.compactMap(\.id), ["entity-1"])
        XCTAssertEqual(store.libraryClaimCounts["entity-1"], 3)

        await store.loadEntities(forDocument: "doc-1")
        XCTAssertEqual(store.entities(forDocument: "doc-1").compactMap(\.id), ["entity-2"])
        XCTAssertEqual(store.libraryEntities.compactMap(\.id), ["entity-1"])

        let requests = MockFicheroURLProtocol.recordedRequests()
        XCTAssertTrue(requests.contains { request in
            request.httpMethod == "GET"
                && request.url?.path == "/api/entities"
                && request.url?.query?.contains("q=Alpha") == true
        })
        XCTAssertTrue(requests.contains { $0.httpMethod == "GET" && $0.url?.path == "/api/entities/claim-counts" })
    }

    func testReclassifyReloadsCurrentInspectorScopeAfterPatch() async throws {
        MockFicheroURLProtocol.configure(
            responses: [
                .init(
                    method: "GET", path: "/api/documents/doc-1/inspector",
                    statusCode: 200,
                    body: makeDocumentInspectorResponse(
                        entities: [
                            makeEntityJSON(id: "entity-1", name: "Alpha", type: "location")
                        ]
                    )
                ),
                .init(
                    method: "PATCH", path: "/api/entities/entity-1",
                    statusCode: 200,
                    body: makeEntityResponse(id: "entity-1", name: "Alpha", type: "person")
                ),
                .init(
                    method: "GET", path: "/api/documents/doc-1/inspector",
                    statusCode: 200,
                    body: makeDocumentInspectorResponse(
                        entities: [
                            makeEntityJSON(id: "entity-1", name: "Alpha", type: "person")
                        ]
                    )
                )
            ]
        )

        let store = makeStore()
        await store.loadEntities(forDocument: "doc-1")

        _ = try await store.reclassify(entityId: "entity-1", to: "person")

        XCTAssertEqual(store.entities(forDocument: "doc-1").first?.entityType, .location)

        let requests = MockFicheroURLProtocol.recordedRequests()
        XCTAssertTrue(requests.contains { $0.httpMethod == "PATCH" && $0.url?.path == "/api/entities/entity-1" })
        XCTAssertGreaterThanOrEqual(
            requests.filter { $0.httpMethod == "GET" && $0.url?.path == "/api/documents/doc-1/inspector" }.count,
            2
        )
    }

    /// #4389: merging used to throw the whole inspector list away and
    /// re-fetch it to recover the survivor's post-merge state — losing
    /// scroll position, selection, and any in-flight row state for every
    /// OTHER row, to learn about the one row that actually changed. Fixed
    /// to remove the absorbed rows in place and patch the survivor from a
    /// single `GET /api/entities/{id}`, matching `rename`'s pattern.
    func testMergeRemovesAbsorbedRowsAndPatchesTheSurvivorInPlaceWithoutReloading() async throws {
        MockFicheroURLProtocol.configure(
            responses: [
                .init(
                    method: "GET", path: "/api/documents/doc-1/inspector",
                    statusCode: 200,
                    body: makeDocumentInspectorResponse(
                        entities: [
                            makeEntityJSON(id: "entity-1", name: "Alpha"),
                            makeEntityJSON(id: "entity-2", name: "Alpha Alt"),
                            makeEntityJSON(id: "entity-3", name: "Alpha Alias")
                        ]
                    )
                ),
                .init(
                    method: "POST", path: "/api/actions/invoke",
                    statusCode: 200,
                    body: makeInvokeResponse(auditId: "action-audit-1")
                ),
                .init(
                    method: "GET", path: "/api/entities/entity-1",
                    statusCode: 200,
                    body: makeEntityResponse(id: "entity-1", name: "Alpha Prime")
                )
            ]
        )

        let store = makeStore()
        await store.loadEntities(forDocument: "doc-1")

        let steps = WindowSteps()
        try await store.merge(absorbedIds: ["entity-2", "entity-3"], into: "entity-1", steps: steps)

        // Absorbed rows gone, survivor's row PATCHED (canonical name from
        // the fresh fetch) rather than the list being thrown away and
        // re-fetched wholesale.
        XCTAssertEqual(store.entities(forDocument: "doc-1").compactMap(\.id), ["entity-1"])
        XCTAssertEqual(store.entities(forDocument: "doc-1").map(\.canonicalName), ["Alpha Prime"])

        let requests = MockFicheroURLProtocol.recordedRequests()
        // #5129: through the audited action, not the curation route, so ⌘Z can reach it.
        XCTAssertTrue(requests.contains { $0.httpMethod == "POST" && $0.url?.path == "/api/actions/invoke" })
        XCTAssertFalse(requests.contains { $0.url?.path == "/api/kg/entity-curation/merge" })
        XCTAssertEqual(steps.undoName, "Merge", "the merge is one step on the window's stack (#5658)")
        XCTAssertTrue(requests.contains { $0.httpMethod == "GET" && $0.url?.path == "/api/entities/entity-1" })
        // The load-bearing assertion: no second inspector fetch. Exactly one
        // GET for the initial load, none after the merge.
        XCTAssertEqual(
            requests.filter { $0.httpMethod == "GET" && $0.url?.path == "/api/documents/doc-1/inspector" }.count,
            1,
            "merge must not re-fetch the whole inspector list to recover one row"
        )
    }

    func testDocumentBucketsKeepSeparateInspectorScopesPerDocument() async throws {
        MockFicheroURLProtocol.configure(
            responses: [
                .init(
                    method: "GET", path: "/api/documents/doc-1/inspector",
                    statusCode: 200,
                    body: makeDocumentInspectorResponse(
                        documentId: "doc-1",
                        entities: [makeEntityJSON(id: "entity-1", name: "Alpha")]
                    )
                ),
                .init(
                    method: "GET", path: "/api/documents/doc-2/inspector",
                    statusCode: 200,
                    body: makeDocumentInspectorResponse(
                        documentId: "doc-2",
                        entities: [makeEntityJSON(id: "entity-2", name: "Beta")]
                    )
                )
            ]
        )

        let store = makeStore()
        await store.loadEntities(forDocument: "doc-1")
        await store.loadEntities(forDocument: "doc-2")

        // Both loads happened before any read, so each bucket holding its own
        // document's entities IS the scope-separation claim: doc-2's load did
        // not clobber doc-1's bucket. (The original third assertion here
        // re-read doc-1 and expected "Beta" — a typo that contradicted the
        // first line; the test could never pass and never ran, #4511.)
        XCTAssertEqual(store.entities(forDocument: "doc-1").map(\.canonicalName), ["Alpha"])
        XCTAssertEqual(store.entities(forDocument: "doc-2").map(\.canonicalName), ["Beta"])
        XCTAssertNotEqual(
            store.entities(forDocument: "doc-1").map(\.id),
            store.entities(forDocument: "doc-2").map(\.id),
            "the two documents' inspector scopes must stay distinct buckets"
        )
    }

    // MARK: - #4885 folder recursion (kg.tables.folder-scope-misses-subfolders)

    func testAggregatedLoadSurfacesEntitiesFromAFolderWithNoDirectChildDocuments() async throws {
        // The maintainer's exact repro: a folder whose documents live only in
        // SUBFOLDERS (no direct children at all) must still yield its entities.
        // `childDocumentIds: []` proves this — with no per-child ids to loop
        // over, the only source of "Deep" is the folder's OWN inspector call,
        // which the server recurses through the whole subtree for
        // unconditionally (verified server-side, _descendant_doc_ids).
        MockFicheroURLProtocol.configure(
            responses: [
                .init(
                    method: "GET", path: "/api/documents/folder-1/inspector",
                    statusCode: 200,
                    body: makeDocumentInspectorResponse(
                        documentId: "folder-1",
                        entities: [makeEntityJSON(id: "entity-deep", name: "Deep")]
                    )
                )
            ]
        )

        let store = makeStore()
        await store.loadAggregatedEntities(forFolder: "folder-1", childDocumentIds: [])

        XCTAssertEqual(store.entities(forDocument: "folder-1").map(\.canonicalName), ["Deep"])

        // Assert the request the app actually sent, not a constant: the ONLY
        // path hit must be the folder's own inspector route — there is no
        // separate client-side descendant-listing call.
        let paths = MockFicheroURLProtocol.recordedRequests().compactMap { $0.url?.path }
        XCTAssertEqual(paths, ["/api/documents/folder-1/inspector"])
    }

    func testAggregatedLoadOnAPlainDocumentScopeIsUnchanged() async throws {
        // Regression pin: a non-folder (plain document) scope — no children —
        // behaves exactly as `loadEntities(forDocument:)` always has.
        MockFicheroURLProtocol.configure(
            responses: [
                .init(
                    method: "GET", path: "/api/documents/doc-9/inspector",
                    statusCode: 200,
                    body: makeDocumentInspectorResponse(
                        documentId: "doc-9",
                        entities: [makeEntityJSON(id: "entity-9", name: "Solo")]
                    )
                )
            ]
        )

        let store = makeStore()
        await store.loadEntities(forDocument: "doc-9")

        XCTAssertEqual(store.entities(forDocument: "doc-9").map(\.canonicalName), ["Solo"])
        let paths = MockFicheroURLProtocol.recordedRequests().compactMap { $0.url?.path }
        XCTAssertEqual(paths, ["/api/documents/doc-9/inspector"])
    }

    func testAuthoritySettingsLoadAndToggleFlowThroughTheStore() async throws {
        // #3757 — the store is the only endpoint accessor: GET reflects the
        // persisted setting into the observable flag, PUT advances it to
        // exactly what the backend returns.
        MockFicheroURLProtocol.configure(
            responses: [
                .init(
                    method: "GET", path: "/api/kg/entity-curation/authority/settings",
                    statusCode: 200,
                    body: Data(#"{"external_authority_enabled": true}"#.utf8)
                ),
                .init(
                    method: "PUT", path: "/api/kg/entity-curation/authority/settings",
                    statusCode: 200,
                    body: Data(#"{"external_authority_enabled": false}"#.utf8)
                )
            ]
        )

        let store = makeStore()
        XCTAssertFalse(store.externalAuthorityEnabled)

        await store.loadAuthoritySettings()
        XCTAssertTrue(store.externalAuthorityEnabled)
        XCTAssertNil(store.authoritySettingsError)

        try await store.setExternalAuthorityEnabled(false)
        XCTAssertFalse(store.externalAuthorityEnabled)

        let requests = MockFicheroURLProtocol.recordedRequests()
        XCTAssertTrue(requests.contains {
            $0.httpMethod == "GET" && $0.url?.path == "/api/kg/entity-curation/authority/settings"
        })
        XCTAssertTrue(requests.contains {
            $0.httpMethod == "PUT" && $0.url?.path == "/api/kg/entity-curation/authority/settings"
        })
    }

    func testAuthoritySettingsLoadFailurePublishesErrorAndLeavesFlagUnchanged() async throws {
        // A failed probe must fail soft: keep the last-known flag and surface
        // the error, never flip the setting on a transport failure (#3757).
        MockFicheroURLProtocol.configure(
            responses: [
                .init(
                    method: "GET", path: "/api/kg/entity-curation/authority/settings",
                    statusCode: 500, body: Data()
                )
            ]
        )

        let store = makeStore()
        await store.loadAuthoritySettings()

        XCTAssertFalse(store.externalAuthorityEnabled)
        XCTAssertNotNil(store.authoritySettingsError)
    }

    func testParseAuthorityCandidatesKeepsCompleteItemsAndDropsIncomplete() {
        // #3757 — the `items` envelope is freeform; parse defensively. An item
        // missing the required authority / id / label is dropped, not crashed.
        let data = Data(#"""
        {"items":[
          {"authority":"wikidata","authority_id":"Q42","label":"Douglas Adams","description":"author","source_url":"https://wd/Q42"},
          {"authority":"viaf","authority_id":"113230702","label":"Adams, Douglas"},
          {"authority":"loc"}
        ],"count":3}
        """#.utf8)

        let candidates = EntityStore.parseAuthorityCandidates(data)
        XCTAssertEqual(candidates.map(\.id), ["wikidata|Q42", "viaf|113230702"])
        XCTAssertEqual(candidates.first?.label, "Douglas Adams")
        XCTAssertEqual(candidates.first?.description, "author")
        XCTAssertEqual(candidates.first?.sourceURL, "https://wd/Q42")
        XCTAssertNil(candidates.last?.description)
    }

    func testAuthorityRefreshAndLinkFlowThroughTheStore() async throws {
        // #3757 — the store is the only endpoint accessor: refresh returns
        // parsed candidates; link posts and succeeds on a 2xx.
        MockFicheroURLProtocol.configure(
            responses: [
                .init(
                    method: "POST", path: "/api/kg/entity-curation/authority/refresh",
                    statusCode: 200,
                    body: Data(#"{"items":[{"authority":"wikidata","authority_id":"Q42","label":"Douglas Adams"}],"count":1}"#.utf8)
                ),
                .init(
                    method: "POST", path: "/api/kg/entity-curation/authority/link",
                    statusCode: 200,
                    body: Self.authorityLinkAudit
                )
            ]
        )

        let store = makeStore()

        let candidates = try await store.refreshAuthorityCandidates(query: "Douglas Adams")
        XCTAssertEqual(candidates.map(\.id), ["wikidata|Q42"])

        try await store.linkAuthority(entityId: "entity-1", authority: "wikidata", authorityId: "Q42")

        let requests = MockFicheroURLProtocol.recordedRequests()
        XCTAssertTrue(requests.contains {
            $0.httpMethod == "POST" && $0.url?.path == "/api/kg/entity-curation/authority/refresh"
        })
        XCTAssertTrue(requests.contains {
            $0.httpMethod == "POST" && $0.url?.path == "/api/kg/entity-curation/authority/link"
        })
    }

    func testAuthorityLinkPropagatesBackendFailure() async throws {
        // A non-2xx link must throw so the sheet surfaces it — never a silent
        // success (#3757).
        MockFicheroURLProtocol.configure(
            responses: [
                .init(
                    method: "POST", path: "/api/kg/entity-curation/authority/link",
                    statusCode: 404, body: Data()
                )
            ]
        )

        let store = makeStore()
        do {
            try await store.linkAuthority(entityId: "missing", authority: "wikidata", authorityId: "Q42")
            XCTFail("Expected linkAuthority to throw on a 404")
        } catch {
            // expected
        }
    }

    /// #4489: linking discarded its response and touched nothing locally, so
    /// the link lived on the server and in the sheet's `@State` and nowhere
    /// else — every local reader kept the pre-link entity indefinitely.
    ///
    /// This asserts DELIVERY, not that a call was made: the row the store hands
    /// back afterwards must be the post-link one. `canonicalName` stands in for
    /// the linked metadata because it is observable without reaching into the
    /// generated metadata container — if the re-fetch did not land, the row
    /// still reads "Adams".
    func testAuthorityLinkPatchesTheLocalRowFromTheServer() async throws {
        MockFicheroURLProtocol.configure(
            responses: [
                .init(
                    method: "GET", path: "/api/documents/doc-1/inspector",
                    statusCode: 200,
                    body: makeDocumentInspectorResponse(
                        entities: [makeEntityJSON(id: "entity-1", name: "Adams")]
                    )
                ),
                .init(
                    method: "POST", path: "/api/kg/entity-curation/authority/link",
                    statusCode: 200, body: Self.authorityLinkAudit
                ),
                .init(
                    method: "GET", path: "/api/entities/entity-1",
                    statusCode: 200,
                    body: makeEntityResponse(id: "entity-1", name: "Douglas Adams")
                )
            ]
        )

        let store = makeStore()
        await store.loadEntities(forDocument: "doc-1")

        try await store.linkAuthority(entityId: "entity-1", authority: "wikidata", authorityId: "Q42")

        XCTAssertEqual(
            store.entities(forDocument: "doc-1").map(\.canonicalName), ["Douglas Adams"],
            "the linked entity must be re-read from the server, not left at its pre-link state"
        )
    }

    /// The partial case, which is the one that matters. The link lands and the
    /// re-fetch does not.
    ///
    /// The link is already persisted at that point, so throwing would tell the
    /// user "Link failed" about work that succeeded and invite them to redo it.
    /// A stale local row is the lesser wrong. Without this test the obvious
    /// implementation — `try await getEntity` — looks correct and quietly
    /// reports every successful link as a failure whenever the follow-up read
    /// is refused.
    func testAuthorityLinkStillSucceedsWhenTheFollowUpReadFails() async throws {
        MockFicheroURLProtocol.configure(
            responses: [
                .init(
                    method: "GET", path: "/api/documents/doc-1/inspector",
                    statusCode: 200,
                    body: makeDocumentInspectorResponse(
                        entities: [makeEntityJSON(id: "entity-1", name: "Adams")]
                    )
                ),
                .init(
                    method: "POST", path: "/api/kg/entity-curation/authority/link",
                    statusCode: 200, body: Self.authorityLinkAudit
                ),
                .init(
                    method: "GET", path: "/api/entities/entity-1",
                    statusCode: 500, body: Data()
                )
            ]
        )

        let store = makeStore()
        await store.loadEntities(forDocument: "doc-1")

        // Must NOT throw — the link itself succeeded.
        try await store.linkAuthority(entityId: "entity-1", authority: "wikidata", authorityId: "Q42")

        XCTAssertEqual(
            store.entities(forDocument: "doc-1").map(\.canonicalName), ["Adams"],
            "the row stays at its last known state rather than being cleared by a failed refresh"
        )
    }

    /// #8610: a 404 for a listed id drops it from the list, selects nothing, and reads the list again.
    func testEntityGoneDropsTheIdClearsTheFocusAndReloads() async {
        MockFicheroURLProtocol.configure(responses: [])
        let store = makeStore()
        store.libraryEntities = [
            Components.Schemas.KnowledgeEntity(id: "old-1", canonicalName: "Alpha"),
            Components.Schemas.KnowledgeEntity(id: "keep-2", canonicalName: "Beta")
        ]
        let focus = KGFocusState()
        focus.focusEntity(entityId: "old-1")

        await store.entityGone("old-1", focus: focus)

        XCTAssertEqual(store.libraryEntities.compactMap(\.id), ["keep-2"])
        XCTAssertNil(focus.focusedEntityId, "nothing is selected after a 404")
    }

    private func makeStore() -> EntityStore {
        // URLProtocol.registerClass alone does not intercept a custom
        // URLSessionConfiguration-based session — it must be listed in
        // protocolClasses explicitly, or these requests go out over the real
        // network to a non-existent engine (#3902 -1004/-1003 failures).
        let configuration = URLSessionConfiguration.ephemeral
        configuration.protocolClasses = [MockFicheroURLProtocol.self]
        let session = URLSession(configuration: configuration)
        let client = FicheroClient(
            baseURL: URL(string: "https://127.0.0.1:8765")!,
            libraryPath: "/tmp/test.fichero",
            session: session
        )
        let entityService = EntityService(ficheroClient: client)
        let kgCurationService = KGCurationService(ficheroClient: client)
        return EntityStore(
            entityService: entityService,
            kgCurationService: kgCurationService,
            actions: ActionLibraryService(client: client),
            libraryPath: "/tmp/test.fichero"
        )
    }

    private func ensureAPIKeyFileExists() {
        guard let appSupport = FileManager.default.urls(
            for: .applicationSupportDirectory,
            in: .userDomainMask
        ).first else {
            return
        }

        // The test host IS the sandboxed app, so this is the REAL token file
        // the app signs in with. Writing a fixture here and walking away
        // clobbered the synced bootstrap token and every later `⌘R` was met
        // with "Sign-in rejected" over UDS. Preserve and restore whatever
        // was there.
        let tokenDir = appSupport.appendingPathComponent("Fichero", isDirectory: true)
        let tokenFile = tokenDir.appendingPathComponent(".api-key")
        let original = try? Data(contentsOf: tokenFile)
        addTeardownBlock {
            if let original {
                try? original.write(to: tokenFile, options: [.atomic])
            } else {
                try? FileManager.default.removeItem(at: tokenFile)
            }
        }
        try? FileManager.default.createDirectory(at: tokenDir, withIntermediateDirectories: true)
        try? Data("test-token\n".utf8).write(to: tokenFile, options: [.atomic])
    }

    private func makeDocumentInspectorResponse(
        documentId: String = "doc-1",
        entities: [[String: Any]]
    ) -> Data {
        let payload: [String: Any] = [
            "document_id": documentId,
            "document": [:],
            "source_metadata": [:],
            "claim_count": 0,
            "claims": [],
            "entities": entities,
            "annotations": [],
            "notes": [],
            "citations_outbound": [],
            "citations_inbound": [],
            "interpretations": [],
            "projects": []
        ]
        return jsonData(payload)
    }

    private func makeEntityResponse(id: String, name: String, type: String? = nil) -> Data {
        jsonData(makeEntityJSON(id: id, name: name, type: type))
    }

    private func makeBatchCurationResponse(updated: Int, entityIDs: [String]) -> Data {
        let payload: [String: Any] = [
            "updated": updated,
            "entity_ids": entityIDs
        ]
        return jsonData(payload)
    }

    private func makeInvokeResponse(auditId: String) -> Data {
        jsonData(["ok": true, "result": [String: Any](), "audit_id": auditId, "changed_domains": ["entity", "claim"]])
    }


    private func makeEntityJSON(
        id: String,
        name: String,
        type: String? = nil,
        curationState: Components.Schemas.EntityCurationState? = nil
    ) -> [String: Any] {
        var payload: [String: Any] = [
            "id": id,
            "canonical_name": name,
            "created_at": Self.isoFormatter.string(from: Date(timeIntervalSince1970: 1_700_000_000)),
            "updated_at": Self.isoFormatter.string(from: Date(timeIntervalSince1970: 1_700_000_000))
        ]
        if let type {
            payload["entity_type"] = type
        }
        if let curationState {
            payload["curation_state"] = curationState.rawValue
        }
        return payload
    }

    private func jsonData(_ object: Any) -> Data {
        (try? JSONSerialization.data(withJSONObject: object)) ?? Data()
    }

    // MARK: - Folder aggregation union (#3450)

    private func aggEntity(id: String?, name: String) -> Components.Schemas.KnowledgeEntity {
        Components.Schemas.KnowledgeEntity(
            id: id,
            canonicalName: name,
            entityType: .person,
            aliases: nil,
            description: nil,
            language: nil,
            metadata: nil,
            mergedIntoId: nil
        )
    }

    func testUnionDedupesByEntityIdPreservingFirstSeenOrder() {
        let folder = [aggEntity(id: "e1", name: "Ada"), aggEntity(id: "e2", name: "Grace")]
        let childA = [aggEntity(id: "e2", name: "Grace"), aggEntity(id: "e3", name: "Alan")]
        let childB = [aggEntity(id: "e1", name: "Ada")]

        let merged = EntityStore.union([folder, childA, childB])

        // e1, e2, e3 — each once, in first-seen order across the folder + children.
        XCTAssertEqual(merged.map(\.id), ["e1", "e2", "e3"])
    }

    func testUnionFallsBackToTypeNameKeyForIdlessEntities() {
        // Two not-yet-persisted entities with the same type+name collapse to one.
        let merged = EntityStore.union([
            [aggEntity(id: nil, name: "Ada")],
            [aggEntity(id: nil, name: "Ada"), aggEntity(id: nil, name: "Grace")]
        ])
        XCTAssertEqual(merged.map(\.canonicalName), ["Ada", "Grace"])
    }

    func testAggregationKeyPrefersIdThenTypeNameFallback() {
        XCTAssertEqual(EntityStore.aggregationKey(for: aggEntity(id: "e1", name: "Ada")), "e1")
        // No id → stable type:name key (aggEntity uses .person).
        XCTAssertEqual(EntityStore.aggregationKey(for: aggEntity(id: nil, name: "Ada")), "person:Ada")
    }

    private static let authorityLinkAudit = Data(
        (#"{"id":"audit-1","operation_type":"authority_link","source_entity_ids":[],"#
            + #""target_entity_id":"entity-1","alias_changes":{},"reversal_id":null,"#
            + #""created_by":"user","created_at":"2026-12-30T10:00:00Z"}"#).utf8
    )
}
