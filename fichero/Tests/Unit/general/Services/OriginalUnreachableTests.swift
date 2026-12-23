@testable import Fichero
import FicheroAPIClient
import Foundation
import Testing

/// Answers every `/api/storage/display/…` request with one 404 body.
private final class UnreachableMockURLProtocol: URLProtocol {
    nonisolated(unsafe) static var body = ""
    override static func canInit(with request: URLRequest) -> Bool {
        request.url?.path.hasPrefix("/api/storage/display/") == true
    }
    override static func canonicalRequest(for request: URLRequest) -> URLRequest { request }
    override func startLoading() {
        let response = HTTPURLResponse(
            url: request.url!, statusCode: 404, httpVersion: nil, headerFields: ["Content-Type": "application/json"]
        )!
        client?.urlProtocol(self, didReceive: response, cacheStoragePolicy: .notAllowed)
        client?.urlProtocol(self, didLoad: Data(Self.body.utf8))
        client?.urlProtocolDidFinishLoading(self)
    }
    override func stopLoading() {}
}

/// `engine.silent.originals-reason-is-one-of-three` (#6306): the engine's 404 names why a page's original cannot be
/// read (`reason`, and the words in `detail`); the app keeps the reason and shows the words, where it said only
/// "original unavailable".
@MainActor
@Suite(.serialized)
struct OriginalUnreachableTests {
    private func service(answering body: String) -> StorageService {
        UnreachableMockURLProtocol.body = body
        let configuration = URLSessionConfiguration.ephemeral
        configuration.protocolClasses = [UnreachableMockURLProtocol.self]
        let client = FicheroClient(baseURL: URL(string: "https://test.fichero")!, libraryPath: "/tmp/test.fichero",
                                   session: URLSession(configuration: configuration))
        return StorageService(ficheroClient: client)
    }

    @Test("a display 404 that names the original's reason is thrown with the reason and the engine's words")
    func theReasonAndWordsReachTheApp() async {
        let service = service(answering: """
        {"detail": "Display image not available: the drive 'Archive' is not connected", "reason": "volume_not_mounted"}
        """)
        do {
            _ = try await service.getDisplayPlatformImage("p-unreachable-1")
            Issue.record("a 404 must throw")
        } catch {
            guard case StorageServiceError.originalUnreachable(let unreachable) = error else {
                Issue.record("expected originalUnreachable, got \(error)")
                return
            }
            #expect(unreachable == OriginalUnreachable(reason: "volume_not_mounted",
                                                       words: "the drive 'Archive' is not connected"))
            #expect(error.localizedDescription == "Original not reachable: the drive 'Archive' is not connected")
            #expect(!StorageDisplayImageCanvas.isTransientStorageMiss(error), "a reasoned 404 is not retried")
        }
    }

    @Test("a 404 whose reason is not the original's (no picture made yet) stays the plain not-found")
    func otherReasonsStayNotFound() async {
        for body in [#"{"detail": "Display image not available: not generated yet", "reason": "not_generated_yet"}"#,
                     #"{"detail": "Display image not available"}"#] {
            let service = service(answering: body)
            do {
                _ = try await service.getDisplayPlatformImage("p-unreachable-2")
                Issue.record("a 404 must throw")
            } catch {
                guard case StorageServiceError.notFound = error else {
                    Issue.record("expected notFound for \(body), got \(error)")
                    return
                }
            }
        }
    }

    @Test("each of the engine's original reasons is read; the words are what follows the engine's first colon")
    func everyOriginalReasonIsRead() {
        for reason in ["no_recorded_file", "volume_not_mounted", "moved_or_deleted", "access_not_granted", "unreadable"] {
            #expect(OriginalUnreachable(reason: reason, detail: "Source file not available: why")?.words == "why")
        }
        #expect(OriginalUnreachable(reason: "no_picture", detail: "Display image not available: x") == nil)
        #expect(OriginalUnreachable(reason: nil, detail: "Display image not available") == nil)
    }
}
