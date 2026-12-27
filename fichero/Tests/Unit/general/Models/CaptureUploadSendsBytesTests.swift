@testable import Fichero
import FicheroAPIClient
import Foundation
import Testing

private final class BatchURLProtocol: URLProtocol {
    struct Seen { let method: String; let path: String; let body: Data }
    nonisolated(unsafe) static var seen: [Seen] = []

    override static func canInit(with request: URLRequest) -> Bool { true }
    override static func canonicalRequest(for request: URLRequest) -> URLRequest { request }
    override func startLoading() {
        Self.seen.append(Seen(method: request.httpMethod ?? "GET", path: request.url?.path ?? "",
                              body: request.bodyOrStream()))
        let response = HTTPURLResponse(url: request.url!, statusCode: 200, httpVersion: nil,
                                       headerFields: ["Content-Type": "application/json"])!
        client?.urlProtocol(self, didReceive: response, cacheStoragePolicy: .notAllowed)
        client?.urlProtocol(self, didLoad: Data(#"{"documents":[],"failed":{}}"#.utf8))
        client?.urlProtocolDidFinishLoading(self)
    }
    override func stopLoading() {}
}

/// `transport.ios-outbox-never-drops` (#3281): a queued capture reaches the engine as bytes under its own file
/// name on `import-batch`; the phone's path is never sent, because a remote engine cannot read it.
@MainActor
@Suite(.serialized)
struct CaptureUploadSendsBytesTests {
    @Test("the upload posts the file's bytes and name to import-batch, never to ingest/file")
    func uploadPostsBytesNotPath() async throws {
        BatchURLProtocol.seen = []
        let configuration = URLSessionConfiguration.ephemeral
        configuration.protocolClasses = [BatchURLProtocol.self]
        let service = ImportService(ficheroClient: FicheroClient(
            baseURL: URL(string: "https://test.fichero")!,
            libraryPath: "/tmp/Capture-\(UUID().uuidString).fichero",
            session: URLSession(configuration: configuration)
        ))
        let file = FileManager.default.temporaryDirectory.appendingPathComponent("capture-1.jpg")
        let bytes = Data("capture-bytes-3281".utf8)
        try bytes.write(to: file)
        defer { try? FileManager.default.removeItem(at: file) }

        // The stub returns no document, so the call throws after the request is made; the request is what is pinned.
        _ = try? await service.uploadFileBytes(file, parentId: nil)

        let request = try #require(BatchURLProtocol.seen.first)
        #expect(request.method == "POST")
        #expect(request.path == "/api/documents/import-batch")
        #expect(request.body.range(of: bytes) != nil)
        #expect(request.body.range(of: Data("capture-1.jpg".utf8)) != nil)
        #expect(BatchURLProtocol.seen.allSatisfy { $0.path != "/api/ingest/file" })
    }
}
