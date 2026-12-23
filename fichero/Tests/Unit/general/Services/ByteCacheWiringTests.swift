@testable import Fichero
import FicheroAPIClient
import XCTest

/// #8261: the byte caches in `StorageService` and `RenditionService` serve a second read from memory, drop what an
/// invalidation names, and a failed rendition-list fetch is not remembered as "no renditions".
@MainActor
final class ByteCacheWiringTests: XCTestCase {
    private final class Engine: URLProtocol {
        nonisolated(unsafe) static var host = ""
        nonisolated(unsafe) static var failRenditionLists = 0
        private static let lock = NSLock()
        nonisolated(unsafe) private static var log: [String] = []
        static func count(suffix: String) -> Int { lock.withLock { log.filter { $0.hasSuffix(suffix) }.count } }
        static func reset() { lock.withLock { log = [] } }

        // swiftlint:disable:next static_over_final_class
        override class func canInit(with request: URLRequest) -> Bool { request.url?.host == host }
        // swiftlint:disable:next static_over_final_class
        override class func canonicalRequest(for request: URLRequest) -> URLRequest { request }

        override func startLoading() {
            let path = request.url?.path ?? ""
            let failing = Self.lock.withLock { () -> Bool in
                Self.log.append(path)
                guard path.hasSuffix("/renditions"), Self.failRenditionLists > 0 else { return false }
                Self.failRenditionLists -= 1
                return true
            }
            var status = 200
            var type = "application/octet-stream"
            var body = Data("bytes".utf8)
            if failing {
                status = 500
            } else if path.hasSuffix("/renditions") {
                type = "application/json"
                let item = #"{"id":"d-o","document_id":"d","role":"original","path":"o.png","is_primary":true}"#
                body = Data(#"{"count":1,"items":[\#(item)]}"#.utf8)
            } else if path.hasSuffix("/content") {
                type = "image/png"
            }
            let response = HTTPURLResponse(
                url: request.url!, statusCode: status, httpVersion: nil, headerFields: ["Content-Type": type]
            )!
            client?.urlProtocol(self, didReceive: response, cacheStoragePolicy: .notAllowed)
            client?.urlProtocol(self, didLoad: body)
            client?.urlProtocolDidFinishLoading(self)
        }

        override func stopLoading() {}
    }

    private var storage: StorageService!
    private var renditions: RenditionService!

    override func setUp() {
        super.setUp()
        Engine.host = "t\(UUID().uuidString.prefix(8).lowercased()).cache.test"
        Engine.failRenditionLists = 0
        Engine.reset()
        let configuration = URLSessionConfiguration.ephemeral
        configuration.protocolClasses = [Engine.self]
        let client = FicheroClient(
            baseURL: URL(string: "https://\(Engine.host)")!,
            libraryPath: "/tmp/cache.fichero",
            session: URLSession(configuration: configuration)
        )
        storage = StorageService(ficheroClient: client)
        renditions = RenditionService(ficheroClient: client, clearedWith: storage)
    }

    func testAFailedRenditionListIsNotCachedAsEmpty() async {
        Engine.failRenditionLists = 1
        let failed = await renditions.load(documentId: "d")
        XCTAssertTrue(failed.isEmpty)
        XCTAssertNil(renditions.renditionsByDocument["d"], "a failed fetch must not pin []")
        let retried = await renditions.load(documentId: "d")
        XCTAssertEqual(retried.map(\.id), ["d-o"])
    }

    func testRenditionBytesAreFetchedOnceThenServedFromTheCache() async throws {
        _ = try await renditions.contentData(documentId: "d", renditionId: "d-o")
        _ = try await renditions.contentData(documentId: "d", renditionId: "d-o")
        XCTAssertEqual(Engine.count(suffix: "/content"), 1)
        XCTAssertTrue(renditions.hasContent(renditionId: "d-o"))
    }

    func testSourceBytesAreFetchedOnceAndRefetchedAfterInvalidation() async throws {
        let first = try await storage.getSourceData("d")
        _ = try await storage.getSourceData("d")
        XCTAssertEqual(first, Data("bytes".utf8))
        XCTAssertEqual(Engine.count(suffix: "/d"), 1)
        storage.invalidateImageCache(for: "d")
        _ = try await storage.getSourceData("d")
        XCTAssertEqual(Engine.count(suffix: "/d"), 2)
    }
}
