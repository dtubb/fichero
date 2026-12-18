@testable import Fichero
import FicheroAPIClient
import Foundation
import Testing

/// Stub URLProtocol for the AuditStore tests, scoped to `/api/actions/audit` so it never takes
/// another suite's requests under Swift Testing's parallel execution.
private final class AuditStoreMockURLProtocol: URLProtocol {
    nonisolated(unsafe) static var requestHandler: ((URLRequest) throws -> (HTTPURLResponse, Data))?

    override static func canInit(with request: URLRequest) -> Bool {
        request.url?.path.hasPrefix("/api/actions/audit") == true
    }
    override static func canonicalRequest(for request: URLRequest) -> URLRequest { request }

    override func startLoading() {
        guard let handler = AuditStoreMockURLProtocol.requestHandler else {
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

private final class AuditRequests: @unchecked Sendable {
    private let lock = NSLock()
    private var stored: [String] = []
    var value: [String] { lock.lock(); defer { lock.unlock() }; return stored }
    func add(_ line: String) { lock.lock(); stored.append(line); lock.unlock() }
}

@MainActor
@Suite("AuditStore", .serialized)
struct AuditStoreTests {

    private func makeStore(handler: @escaping (URLRequest) throws -> (HTTPURLResponse, Data)) -> AuditStore {
        AuditStoreMockURLProtocol.requestHandler = handler
        let configuration = URLSessionConfiguration.ephemeral
        configuration.protocolClasses = [AuditStoreMockURLProtocol.self]
        return AuditStore(client: FicheroClient(
            baseURL: URL(string: "https://test.fichero")!,
            libraryPath: "/tmp/test.fichero",
            session: URLSession(configuration: configuration)
        ))
    }

    private func response(for request: URLRequest, body: String) -> (HTTPURLResponse, Data) {
        (
            HTTPURLResponse(
                url: request.url!, statusCode: 200, httpVersion: nil,
                headerFields: ["Content-Type": "application/json"]
            )!,
            Data(body.utf8)
        )
    }

    private func row(_ id: String, undone: Bool = false, inverseOf: String? = nil) -> String {
        let inverse = inverseOf.map { "\"\($0)\"" } ?? "null"
        return """
        {"id":"\(id)","action_name":"claim.delete","actor":"ui","target_ids":["c-\(id)"],
         "created_at":"2026-01-01T00:00:00Z","undone":\(undone),"inverse_of":\(inverse),"undoable":\(!undone)}
        """
    }

    @Test("undo reads the step and the new row by id and splices them, with no list reload")
    func undoSplicesTheTwoRowsItChanged() async {
        defer { AuditStoreMockURLProtocol.requestHandler = nil }
        let requests = AuditRequests()
        let store = makeStore { request in
            let query = request.url?.query ?? ""
            requests.add("\(request.httpMethod ?? "") \(request.url?.path ?? "")?\(query)")
            switch (request.httpMethod, request.url?.path) {
            case ("GET", "/api/actions/audit") where query.contains("ids="):
                return response(for: request, body: """
                    {"items":[\(row("undo-1", inverseOf: "step-2")),\(row("step-2", undone: true))],"count":2}
                    """)
            case ("GET", "/api/actions/audit"):
                return response(for: request, body: """
                    {"items":[\(row("step-3")),\(row("step-2")),\(row("step-1"))],"count":3}
                    """)
            case ("POST", "/api/actions/audit/step-2/undo"):
                return response(for: request, body: """
                    {"ok":true,"result":{},"audit_id":"undo-1","changed_domains":["claim"]}
                    """)
            default:
                throw URLError(.badURL)
            }
        }
        await store.load()

        let undone = await store.undo("step-2")

        #expect(undone)
        // The new row is the newest, so it is first; the step keeps its place and reads as undone.
        #expect(store.entries.map(\.id) == ["undo-1", "step-3", "step-2", "step-1"])
        #expect(store.entries[0].inverseOf == "step-2")
        #expect(store.entries[2].undone)
        #expect(!store.canUndo(store.entries[2]))
        // One list read (the load), one undo, one read by ids naming the two rows: never a second list read.
        let lists = requests.value.filter { $0.hasPrefix("GET /api/actions/audit?") }
        #expect(lists.count == 2)
        #expect(lists.filter { !$0.contains("ids=") }.count == 1)
        let byIds = lists.first { $0.contains("ids=") } ?? ""
        #expect(byIds.contains("ids=step-2"))
        #expect(byIds.contains("ids=undo-1"))
    }
}
