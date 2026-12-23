@testable import Fichero
import FicheroAPIClient
import Foundation
import Testing

#if os(macOS)

/// Answers `GET /api/documents/missing-originals` from a queue, one answer per ask, the last repeated.
private final class SweepMockURLProtocol: URLProtocol {
    nonisolated(unsafe) static var answers: [String] = []
    nonisolated(unsafe) static var asks = 0
    override static func canInit(with request: URLRequest) -> Bool {
        request.url?.path == "/api/documents/missing-originals"
    }
    override static func canonicalRequest(for request: URLRequest) -> URLRequest { request }
    override func startLoading() {
        let json = Self.answers[min(Self.asks, Self.answers.count - 1)]
        Self.asks += 1
        let response = HTTPURLResponse(
            url: request.url!, statusCode: 200, httpVersion: nil, headerFields: ["Content-Type": "application/json"]
        )!
        client?.urlProtocol(self, didReceive: response, cacheStoragePolicy: .notAllowed)
        client?.urlProtocol(self, didLoad: Data(json.utf8))
        client?.urlProtocolDidFinishLoading(self)
    }
    override func stopLoading() {}
}

/// Records each path the engine is handed.
@MainActor
private final class RecordingEngine: EngineAccessGranting {
    var granted: [String] = []
    func grantAccess(toPath path: String, bookmark: Data) async throws { granted.append(path) }
}

/// `engine.silent.originals-access-restored-after-update` (#6307): after a restart only a library's grants are sent
/// again, so a linked project's originals under `/Volumes/Archive` read as missing although their folder's bookmark is
/// still stored. The stored grants holding the missing originals' folders are sent, and the engine is asked again.
@MainActor
@Suite(.serialized)
struct OriginalsGrantSweepTests {
    private static let key = "FolderAccessBookmarks"
    private static let missing = """
    {"pages": 1486, "folders": ["/Volumes/Archive/Originals/Series 1/Box 12"], "ids": ["p1"],
     "sentence": "1486 pages' originals are not where this project says."}
    """
    private static let found = """
    {"pages": 0, "folders": [], "ids": [], "sentence": "All 1,486 originals were found."}
    """

    /// Runs `body` with these bookmarks stored and a recording engine, then puts back what was there.
    private func withStored(_ paths: [String], _ body: (RecordingEngine) async -> Void) async {
        let defaults = UserDefaults.standard
        let saved = defaults.dictionary(forKey: Self.key)
        let savedEngine = FolderAccessManager.shared.engineAccessService
        let engine = RecordingEngine()
        defaults.set(Dictionary(uniqueKeysWithValues: paths.map { ($0, Data($0.utf8)) }), forKey: Self.key)
        FolderAccessManager.shared.engineAccessService = engine
        await body(engine)
        FolderAccessManager.shared.engineAccessService = savedEngine
        if let saved { defaults.set(saved, forKey: Self.key) } else { defaults.removeObject(forKey: Self.key) }
    }

    @Test("a stored grant holding a missing original's folder is sent; one holding none of them is not")
    func theGrantsHoldingTheFoldersAreSent() async {
        await withStored(["/Volumes/Archive", "/Volumes/Arch", "/Volumes/Work/Libraries"]) { engine in
            let granted = await FolderAccessManager.shared.regrantStoredFolders(
                holding: ["/Volumes/Archive/Originals/Series 1/Box 12"]
            )
            #expect(granted == 1)
            #expect(engine.granted == ["/Volumes/Archive"], "a grant on `Arch` does not hold `Archive`")
        }
    }

    @Test("a project opened with its originals missing sends their folders' grants and asks again")
    func theOpenAsksAgainAfterTheGrants() async {
        SweepMockURLProtocol.answers = [Self.missing, Self.found]
        SweepMockURLProtocol.asks = 0
        let store = store()
        var asked: [[String]] = []
        store.regrantHolding = { asked.append($0); return 1 }
        await store.loadMissingOnce()
        #expect(asked == [["/Volumes/Archive/Originals/Series 1/Box 12"]])
        #expect(SweepMockURLProtocol.asks == 2)
        #expect(store.projectMissing?.pages == 0, "the answer after the grants is the one the project shows")
    }

    @Test("with no grant to send, or nothing missing, the engine is asked once")
    func askedOnceWithNothingToSend() async {
        for (answer, took) in [(Self.missing, 0), (Self.found, 1)] {
            SweepMockURLProtocol.answers = [answer]
            SweepMockURLProtocol.asks = 0
            let store = store()
            store.regrantHolding = { _ in took }
            await store.loadMissingOnce()
            #expect(SweepMockURLProtocol.asks == 1)
        }
    }

    private func store() -> OriginalsStore {
        let configuration = URLSessionConfiguration.ephemeral
        configuration.protocolClasses = [SweepMockURLProtocol.self]
        let client = FicheroClient(baseURL: URL(string: "https://test.fichero")!, libraryPath: "/tmp/test.fichero",
                                   session: URLSession(configuration: configuration))
        return OriginalsStore(client: client)
    }
}

#endif
