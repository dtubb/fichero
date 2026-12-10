@testable import Fichero
import FicheroAPIClient
import Foundation
import Testing

/// Stub URLProtocol dedicated to BatchStore tests, scoped to the `/api/batches` route
/// family so it never intercepts requests meant for other suites' dedicated protocols
/// under Swift Testing's parallel execution.
private final class BatchStoreMockURLProtocol: URLProtocol {
    nonisolated(unsafe) static var requestHandler: ((URLRequest) throws -> (HTTPURLResponse, Data))?

    override static func canInit(with request: URLRequest) -> Bool {
        request.url?.path.hasPrefix("/api/batches") == true
    }
    override static func canonicalRequest(for request: URLRequest) -> URLRequest { request }

    override func startLoading() {
        guard let handler = BatchStoreMockURLProtocol.requestHandler else {
            client?.urlProtocol(self, didFailWithError: URLError(.notConnectedToInternet))
            return
        }
        do {
            let (response, data) = try handler(request)
            client?.urlProtocol(self, didReceive: response, cacheStoragePolicy: .notAllowed)
            client?.urlProtocol(self, didLoad: data)
            client?.urlProtocolDidFinishLoading(self)
        } catch {
            client?.urlProtocol(self, didFailWithError: error)
        }
    }

    override func stopLoading() {}
}

@MainActor
private final class Locked<T>: @unchecked Sendable {
    private let lock = NSLock()
    private var stored: T
    init(_ value: T) { stored = value }
    var value: T { lock.lock(); defer { lock.unlock() }; return stored }
    func set(_ newValue: T) { lock.lock(); stored = newValue; lock.unlock() }
}

@Suite("BatchStore", .serialized)
struct BatchStoreTests {

    private func makeStore(
        handler: @escaping (URLRequest) throws -> (HTTPURLResponse, Data)
    ) -> BatchStore {
        BatchStoreMockURLProtocol.requestHandler = handler
        let configuration = URLSessionConfiguration.ephemeral
        configuration.protocolClasses = [BatchStoreMockURLProtocol.self]
        let client = FicheroClient(
            baseURL: URL(string: "https://test.fichero")!,
            libraryPath: "/tmp/test.fichero",
            session: URLSession(configuration: configuration)
        )
        return BatchStore(batchService: BatchService(ficheroClient: client))
    }

    private func response(for request: URLRequest, statusCode: Int = 200, body: Data) -> (HTTPURLResponse, Data) {
        (
            HTTPURLResponse(
                url: request.url!, statusCode: statusCode, httpVersion: nil,
                headerFields: ["Content-Type": "application/json"]
            )!,
            body
        )
    }

    private var batchJSON: Data {
        Data(
            """
            {"batch_id":"batch-1","workflow_id":"workflow-1","status":"pending",
             "total_items":2,"completed_items":0,"failed_items":0,"max_concurrent":5,
             "created_at":"2026-01-01T00:00:00Z"}
            """.utf8
        )
    }

    @Test("load publishes fetched batches and clears prior errors")
    func loadPublishesBatches() async {
        defer { BatchStoreMockURLProtocol.requestHandler = nil }
        let store = makeStore { request in
            #expect(request.url?.path == "/api/batches")
            return response(
                for: request,
                body: Data("{\"items\":[".utf8) + batchJSON + Data("],\"count\":1}".utf8)
            )
        }

        await store.load()

        #expect(store.batches.map(\.batchId) == ["batch-1"])
        #expect(store.lastError == nil)
        #expect(!store.isLoading)
    }

    @Test("runFolderBatch creates one selected-document item per folder, executes, then splices the fetched batch")
    func runFolderBatchSequencesCreateExecuteAndSplice() async {
        defer { BatchStoreMockURLProtocol.requestHandler = nil }
        let listed = Locked<Bool>(false)
        let store = makeStore { request in
            switch (request.httpMethod, request.url?.path) {
            case ("POST", "/api/batches"):
                // #4024: the folder→selected_doc_ids body mapping is verified via the pure
                // builder below (upload-task bodies are invisible to a URLProtocol stub;
                // request.httpBody is nil). The stub still verifies POST + path + sequence.
                return response(for: request, body: batchJSON)
            case ("POST", "/api/batches/batch-1/execute"):
                // #4024: execute's generated response body decodes as
                // OpenAPIRuntime.OpenAPIValueContainer (schema `{}`), which requires valid
                // JSON even though it accepts any value — Data() fails to decode.
                return response(for: request, body: Data("{}".utf8))
            case ("GET", "/api/batches/batch-1"):
                return response(for: request, body: batchJSON)
            case ("GET", "/api/batches"):
                listed.set(true)
                return response(for: request, body: Data("{\"items\":[],\"count\":0}".utf8))
            default:
                throw URLError(.badURL)
            }
        }

        // #4024: verify the folder→selected_doc_ids mapping directly via the pure builder.
        let builtItems = BatchStore.makeFolderItems([
            (id: "folder-a", documentIds: ["a", "b"]),
            (id: "folder-b", documentIds: ["c"])
        ])
        #expect(builtItems.count == 2)
        #expect(builtItems[0]["selected_doc_ids"] as? [String] == ["a", "b"])
        #expect(builtItems[1]["selected_doc_ids"] as? [String] == ["c"])

        let batch = await store.runFolderBatch(
            workflowId: "workflow-1",
            folders: [(id: "folder-a", documentIds: ["a", "b"]), (id: "folder-b", documentIds: ["c"])]
        )

        #expect(batch?.batchId == "batch-1")
        #expect(store.batches.map(\.batchId) == ["batch-1"])
        #expect(store.lastError == nil)
        #expect(!listed.value, "the batch list is not re-fetched")
    }

    @Test("a failed load leaves the cache intact and exposes an error")
    func loadFailureExposesError() async {
        defer { BatchStoreMockURLProtocol.requestHandler = nil }
        let store = makeStore { request in
            response(for: request, statusCode: 422, body: Data(#"{"detail":[]}"#.utf8))
        }

        await store.load()

        #expect(store.batches.isEmpty)
        #expect(store.lastError != nil)
        #expect(!store.isLoading)
    }
}
