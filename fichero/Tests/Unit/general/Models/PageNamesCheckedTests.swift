@testable import Fichero
import FicheroAPIClient
import Foundation
import Testing

/// Page > Names Checked on This Page (`kg.teach.page-is-marked-by-a-person`, #5545), the app's half: the item sets or
/// clears the mark through the audited action as one undo step, and the reader says who and when.
private final class NamesCheckedEngine: URLProtocol {
    struct Seen { let method: String; let path: String; let body: [String: Any] }
    private static let lock = NSLock()
    nonisolated(unsafe) private static var seen: [Seen] = []

    static func reset() { lock.lock(); seen = []; lock.unlock() }
    /// Each action answers with its own audit row, as the engine does; the window folds a repeated row into one step.
    private static func auditId() -> String { lock.lock(); defer { lock.unlock() }; return "a\(seen.count)" }
    static func recorded() -> [Seen] { lock.lock(); defer { lock.unlock() }; return seen }

    override static func canInit(with request: URLRequest) -> Bool { request.url?.host == "names-checked.test" }
    override static func canonicalRequest(for request: URLRequest) -> URLRequest { request }

    override func startLoading() {
        let path = request.url?.path ?? ""
        let body = (try? JSONSerialization.jsonObject(with: request.bodyOrStream())) as? [String: Any] ?? [:]
        Self.lock.lock()
        Self.seen.append(Seen(method: request.httpMethod ?? "", path: path, body: body))
        Self.lock.unlock()
        let json = path.hasSuffix("/checked")
            ? #"{"checked":true,"by":"ana","at":"2026-12-14T09:30:00+00:00","cleared":null}"#
            : #"{"ok":true,"audit_id":"\#(Self.auditId())","changed_domains":["document"],"result":{}}"#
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
    private let marked = PageNamesChecked.State(
        checked: true, markedBy: "ana", markedAt: "2026-12-14T09:30:00+00:00", cleared: nil)
    private let cleared = PageNamesChecked.State(
        checked: false, markedBy: "ana", markedAt: "2026-12-14T09:30:00+00:00",
        cleared: "the page's text changed after the mark (ana, 2026-12-14T09:30:00+00:00); check it again")

    private func client() -> FicheroClient {
        NamesCheckedEngine.reset()
        setenv("FICHERO_AUTH_TOKEN", "test-token", 1)
        let configuration = URLSessionConfiguration.ephemeral
        configuration.protocolClasses = [NamesCheckedEngine.self]
        return FicheroClient(
            baseURL: URL(string: "https://names-checked.test")!, libraryPath: "/tmp/names-checked.fichero",
            session: URLSession(configuration: configuration)
        )
    }

    @Test("the item is titled as the spec says")
    func title() {
        #expect(PageNamesChecked.menuTitle == "Names Checked on This Page")
    }

    @Test("the reader names who and when while the mark stands, and says so in words once a correction cleared it")
    func readerLine() throws {
        #expect(PageNamesChecked.readerLine(for: nil) == nil)
        #expect(PageNamesChecked.readerLine(
            for: PageNamesChecked.State(checked: false, markedBy: nil, markedAt: nil, cleared: nil)) == nil)
        let line = try #require(PageNamesChecked.readerLine(for: marked))
        #expect(line.hasPrefix("Names checked by ana, "))
        #expect(PageNamesChecked.readerLine(for: cleared) == "Names check cleared: the text changed")
    }

    @MainActor
    @Test("the page's state is read from the engine's route, and shows in the reader line")
    func stateShows() async throws {
        let service = DocumentService(ficheroClient: client())
        let model = PageNamesCheckedModel()
        await model.load("p1", using: service)
        #expect(model.state == marked)
        #expect(try #require(PageNamesChecked.readerLine(for: model.state)).hasPrefix("Names checked by ana, "))
        #expect(NamesCheckedEngine.recorded().map { $0.path } == ["/api/pages/p1/checked"])
    }

    @MainActor
    @Test("choosing the item on an unmarked page invokes page.mark_checked; on a marked page, page.unmark_checked")
    func itemCallsTheAction() async {
        let actions = ActionsService(client: client())
        #expect(await PageNamesChecked.toggle(
            documentId: "p1", isMarked: false, actions: actions, steps: nil, afterChange: {}))
        #expect(await PageNamesChecked.toggle(
            documentId: "p1", isMarked: true, actions: actions, steps: nil, afterChange: {}))
        let sent = NamesCheckedEngine.recorded().filter { $0.path == "/api/actions/invoke" }
        #expect(sent.map { $0.body["name"] as? String } == ["page.mark_checked", "page.unmark_checked"])
        let params = sent.compactMap { $0.body["params"] as? [String: Any] }
        #expect(params.map { $0["document_id"] as? String } == ["p1", "p1"])
        #expect(params.map { $0["work"] as? String } == ["names", "names"])
    }

    @MainActor
    @Test("the mark is one undo step in the window, named so Edit > Undo says \"Undo Mark Names Checked\"")
    func markIsOneUndoStep() async {
        let steps = WindowSteps()
        let actions = ActionsService(client: client())
        await PageNamesChecked.toggle(
            documentId: "p1", isMarked: false, actions: actions, steps: steps, afterChange: {})
        #expect(steps.canUndo)
        #expect(steps.undoName == "Mark Names Checked")
        await PageNamesChecked.toggle(
            documentId: "p1", isMarked: true, actions: actions, steps: steps, afterChange: {})
        #expect(steps.undoName == "Clear Names Checked Mark")
    }
}
