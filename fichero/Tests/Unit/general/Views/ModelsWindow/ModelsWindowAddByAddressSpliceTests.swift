@testable import Fichero
import FicheroAPIClient
import Foundation
import Testing

/// Answers every request of the one session it is installed in (never registered globally), so no
/// other suite's request reaches it.
private final class AddByAddressMockURLProtocol: URLProtocol {
    nonisolated(unsafe) static var requestHandler: ((URLRequest) throws -> (Int, Data))?

    override static func canInit(with request: URLRequest) -> Bool { true }
    override static func canonicalRequest(for request: URLRequest) -> URLRequest { request }

    override func startLoading() {
        guard let handler = AddByAddressMockURLProtocol.requestHandler else {
            client?.urlProtocol(self, didFailWithError: URLError(.notConnectedToInternet))
            return
        }
        do {
            let (status, data) = try handler(request)
            let response = HTTPURLResponse(
                url: request.url!, statusCode: status, httpVersion: nil,
                headerFields: ["Content-Type": "application/json"])!
            client?.urlProtocol(self, didReceive: response, cacheStoragePolicy: .notAllowed)
            client?.urlProtocol(self, didLoad: data)
            client?.urlProtocolDidFinishLoading(self)
        } catch {
            client?.urlProtocol(self, didFailWithError: error)
        }
    }

    override func stopLoading() {}
}

private final class CandidateRequests: @unchecked Sendable {
    private let lock = NSLock()
    private var stored: [String] = []
    var value: [String] { lock.lock(); defer { lock.unlock() }; return stored }
    func add(_ line: String) { lock.lock(); stored.append(line); lock.unlock() }
}

/// `observable.people-and-library-store-mutators-splice` (#7239): a model added by its address is read as one card,
/// by the key the add answered, and spliced into the finder's list; the list is not read again.
@MainActor
@Suite("ModelsWindowStore.addByAddress", .serialized)
struct ModelsWindowAddByAddressSpliceTests {
    private static let added = "mlx:hf/acme/old-hands-reader@main"
    private static let key = "acme/old-hands-reader"

    /// The engine's real candidates answer (`model_candidates.json`), in which `added` is a bookmarked card.
    private static func answer() throws -> Components.Schemas.ModelCandidateList {
        var dir = URL(fileURLWithPath: #filePath).deletingLastPathComponent()
        while !FileManager.default.fileExists(atPath: dir.appendingPathComponent("fichero-server/tests/contracts/fixtures").path) {
            let parent = dir.deletingLastPathComponent()
            try #require(parent.path != dir.path, "contract fixtures not found")
            dir = parent
        }
        let url = dir.appendingPathComponent("fichero-server/tests/contracts/fixtures/model_candidates.json")
        return try JSONDecoder().decode(Components.Schemas.ModelCandidateList.self, from: Data(contentsOf: url))
    }

    private static func list(
        _ whole: Components.Schemas.ModelCandidateList, keeping: (Components.Schemas.ModelCandidate) -> Bool
    ) throws -> Data {
        var list = whole
        list.items = whole.items.filter(keeping)
        list.count = list.items.count
        return try JSONEncoder().encode(list)
    }

    @Test("an added model is read by its key and spliced in; the candidates list is not read again")
    func addSplicesTheOneCard() async throws {
        defer { AddByAddressMockURLProtocol.requestHandler = nil }
        let whole = try Self.answer()
        let before = try Self.list(whole) { $0.id != Self.added }
        let named = try Self.list(whole) { $0.bookmarkKey == Self.key }
        let requests = CandidateRequests()
        AddByAddressMockURLProtocol.requestHandler = { request in
            let path = request.url?.path ?? ""
            let query = request.url?.query?.removingPercentEncoding ?? ""
            switch (request.httpMethod, path) {
            case ("POST", "/api/recipes/candidates/add"):
                requests.add("add")
                return (200, Data("{\"key\":\"\(Self.key)\"}".utf8))
            case ("GET", "/api/recipes/candidates"):
                let byKey = query.contains("keys=\(Self.key)")
                requests.add(byKey ? "card" : "list")
                return (200, byKey ? named : before)
            default:
                return (404, Data("{\"detail\":\"not stubbed\"}".utf8))
            }
        }
        let configuration = URLSessionConfiguration.ephemeral
        configuration.protocolClasses = [AddByAddressMockURLProtocol.self]
        let client = FicheroClient(
            baseURL: URL(string: "https://test.fichero")!, libraryPath: "/tmp/test.fichero",
            session: URLSession(configuration: configuration))
        let finder = ModelFinderStore(client: client)
        let store = ModelsWindowStore(client: client, finder: finder)
        await finder.load(.init(scripts: ["Latn"], languages: ["es"]))
        let listed = finder.candidates.map(\.id)
        #expect(!listed.isEmpty && !listed.contains(Self.added))

        let done = await store.addByAddress(Self.key)

        #expect(done)
        #expect(store.errorMessage == nil)
        // Every row that was listed keeps its place; the one new card joins them.
        #expect(finder.candidates.map(\.id) == listed + [Self.added])
        #expect(finder.candidates.last?.bookmarked == true)
        #expect(requests.value == ["list", "add", "card"])

        // Adding the same model again replaces its card where it is: no second row.
        #expect(await store.addByAddress(Self.key))
        #expect(finder.candidates.map(\.id) == listed + [Self.added])
        #expect(requests.value == ["list", "add", "card", "add", "card"])
    }
}
