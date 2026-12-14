@testable import Fichero
import Foundation
import Testing

/// Page > Names Checked on This Page (`kg.teach.page-is-checked-for-names`, #5545), the app's half: the item sets or
/// clears the mark through the route as one undo step, and the reader says who and when.
private final class NamesCheckedEngine: URLProtocol {
    struct Seen { let method: String; let path: String; let body: [String: Any] }
    private static let lock = NSLock()
    nonisolated(unsafe) private static var seen: [Seen] = []

    static func reset() { lock.lock(); seen = []; lock.unlock() }
    static func recorded() -> [Seen] { lock.lock(); defer { lock.unlock() }; return seen }

    override static func canInit(with request: URLRequest) -> Bool { request.url?.host == "names-checked.test" }
    override static func canonicalRequest(for request: URLRequest) -> URLRequest { request }

    override func startLoading() {
        let path = request.url?.path ?? ""
        let body = (try? JSONSerialization.jsonObject(with: request.bodyOrStream())) as? [String: Any] ?? [:]
        Self.lock.lock()
        Self.seen.append(Seen(method: request.httpMethod ?? "", path: path, body: body))
        Self.lock.unlock()
        let checked = (body["checked"] as? Bool) ?? true
        let json = #"{"document_id":"p1","kind":"names","checked":\#(checked),"audit_id":"a1"}"#
        let response = HTTPURLResponse(url: request.url!, statusCode: 200, httpVersion: nil,
                                       headerFields: ["Content-Type": "application/json"])!
        client?.urlProtocol(self, didReceive: response, cacheStoragePolicy: .notAllowed)
        client?.urlProtocol(self, didLoad: Data(json.utf8))
        client?.urlProtocolDidFinishLoading(self)
    }

    override func stopLoading() {}
}

@Suite("A page marked checked for names, the app's half (#5545)", .serialized)
struct PageNamesCheckedTests {
    private func page(_ metadata: [String: Any] = [:]) -> Document {
        Document(id: "p1", docType: .page, name: "0970.jpg", metadata: metadata.mapValues { AnyCodable($0) })
    }

    private let marked: [String: Any] = [
        "checked_for": ["names": ["by": "ana", "at": "2026-12-14T09:30:00+00:00", "text_sha": "x"]]
    ]
    private let cleared: [String: Any] = [
        "checked_for": [String: Any](),
        "checked_for_cleared": ["names": ["why": "the page text changed after it was marked checked"]]
    ]

    private func service() -> DocumentService {
        NamesCheckedEngine.reset()
        setenv("FICHERO_AUTH_TOKEN", "test-token", 1)
        let configuration = URLSessionConfiguration.ephemeral
        configuration.protocolClasses = [NamesCheckedEngine.self]
        let client = FicheroClient(
            baseURL: URL(string: "https://names-checked.test")!, libraryPath: "/tmp/names-checked.fichero",
            session: URLSession(configuration: configuration)
        )
        return DocumentService(ficheroClient: client)
    }

    @Test("the item is titled as the spec says and the mark shows on the page that carries it")
    func markShows() {
        #expect(PageNamesChecked.menuTitle == "Names Checked on This Page")
        #expect(!PageNamesChecked.isMarked(page()))
        #expect(PageNamesChecked.isMarked(page(marked)))
        #expect(PageNamesChecked.mark(of: page(marked))?.author == "ana")
    }

    @Test("the reader names who and when while the mark stands, and says so in words once a correction cleared it")
    func readerLine() throws {
        #expect(PageNamesChecked.readerLine(for: page()) == nil)
        #expect(PageNamesChecked.readerLine(for: nil) == nil)
        let line = try #require(PageNamesChecked.readerLine(for: page(marked)))
        #expect(line.hasPrefix("Names checked by ana, "))
        #expect(PageNamesChecked.readerLine(for: page(cleared)) == "Names check cleared: the text changed")
    }

    @MainActor
    @Test("choosing the item on an unmarked page asks the route to set the mark; on a marked page, to clear it")
    func itemCallsTheRoute() async {
        let service = service()
        #expect(await PageNamesChecked.toggle(page(), using: service, undo: nil, steps: nil))
        #expect(await PageNamesChecked.toggle(page(marked), using: service, undo: nil, steps: nil))
        let sent = NamesCheckedEngine.recorded().filter { $0.path == "/api/documents/p1/checked" }
        #expect(sent.map { $0.method } == ["POST", "POST"])
        #expect(sent.map { $0.body["checked"] as? Bool } == [true, false])
    }

    @Test("the undo step is named so Edit > Undo says what it takes back")
    func undoNames() {
        #expect(PageNamesChecked.markStepName == "Mark Names Checked")
        #expect(PageNamesChecked.clearStepName == "Clear Names Checked Mark")
    }
}
