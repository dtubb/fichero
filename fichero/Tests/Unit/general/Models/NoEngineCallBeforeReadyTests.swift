@testable import Fichero
import Foundation
import XCTest

/// A stub engine for the launch-load cases: it records every path asked and answers `{}` or `[]`.
private final class LaunchLoadEngine: URLProtocol {
    private static let lock = NSLock()
    nonisolated(unsafe) private static var paths: [String] = []

    static func reset() { lock.lock(); paths = []; lock.unlock() }
    static func seen() -> [String] { lock.lock(); defer { lock.unlock() }; return paths }

    override static func canInit(with request: URLRequest) -> Bool { request.url?.host == "launch-load.test" }
    override static func canonicalRequest(for request: URLRequest) -> URLRequest { request }

    override func startLoading() {
        let path = request.url?.path ?? ""
        Self.lock.lock(); Self.paths.append(path); Self.lock.unlock()
        let response = HTTPURLResponse(url: request.url!, statusCode: 200, httpVersion: nil,
                                       headerFields: ["Content-Type": "application/json"])!
        client?.urlProtocol(self, didReceive: response, cacheStoragePolicy: .notAllowed)
        client?.urlProtocol(self, didLoad: Data("[]".utf8))
        client?.urlProtocolDidFinishLoading(self)
    }

    override func stopLoading() {}
}

/// `engine.launch.no-engine-call-before-ready`: what a library open or the launch alert would send the engine waits
/// for the readiness probe, then runs once.
@MainActor
final class NoEngineCallBeforeReadyTests: XCTestCase {
    private var savedAuthToken: String?

    override func setUp() {
        super.setUp()
        savedAuthToken = getenv("FICHERO_AUTH_TOKEN").map { String(cString: $0) }
    }

    override func tearDown() {
        if let savedAuthToken { setenv("FICHERO_AUTH_TOKEN", savedAuthToken, 1) } else { unsetenv("FICHERO_AUTH_TOKEN") }
        super.tearDown()
    }

    func testOpensWaitForTheEngineThenRunOnce() {
        let manager = LibraryManager.shared
        var ran = 0
        manager.openedBeforeReady = [{ ran += 1 }, { ran += 1 }]
        XCTAssertEqual(ran, 0, "nothing runs while the engine is not ready")
        manager.runOpensWaitingForTheEngine()
        XCTAssertEqual(ran, 2)
        manager.runOpensWaitingForTheEngine()
        XCTAssertEqual(ran, 2, "a second ready does not repeat them")
    }

    func testTheLaunchAlertChecksAgainWhenTheEngineIsReady() {
        let ids = [UUID()]
        XCTAssertNotEqual(StoppedAtQuitAlert.checkKey(libraryIds: ids, engineReady: false),
                          StoppedAtQuitAlert.checkKey(libraryIds: ids, engineReady: true))
    }

    // MARK: - engine.launch.library-lists-load-on-demand (#5228)

    private func stubbedLibrary() -> LibraryManager.LibraryReference {
        LaunchLoadEngine.reset()
        setenv("FICHERO_AUTH_TOKEN", "test-token", 1)
        let configuration = URLSessionConfiguration.ephemeral
        configuration.protocolClasses = [LaunchLoadEngine.self]
        return LibraryManager.LibraryReference(
            url: URL(fileURLWithPath: "/tmp/launch-load.fichero"), document: FicheroDocument(),
            displayName: "launch-load", host: BackendHost(url: URL(string: "https://launch-load.test")!),
            session: URLSession(configuration: configuration)
        )
    }

    func testALibraryLoadAsksForNoWorkflows() async {
        let library = stubbedLibrary()
        await LibraryManager.shared.loadLibraryData(for: library)
        let asked = LaunchLoadEngine.seen()
        XCTAssertFalse(asked.isEmpty, "the load still reads what the first window shows")
        XCTAssertFalse(asked.contains { $0.contains("workflow") }, "no workflows request at launch: \(asked)")
    }

    func testOpeningTheWorkflowPaneSendsAWorkflowsRequest() async {
        let library = stubbedLibrary()
        await library.workflowStore.loadWorkflows()
        XCTAssertTrue(LaunchLoadEngine.seen().contains { $0.contains("workflow") })
    }

    func testTheRunWorkflowMenuAsksForWorkflowsOnceAfterALaunchThatDidNot() async {
        let library = stubbedLibrary()
        await LibraryManager.shared.loadLibraryData(for: library)
        XCTAssertFalse(LaunchLoadEngine.seen().contains { $0.contains("workflow") })
        await library.workflowStore.loadWorkflowsIfNeeded()
        let first = LaunchLoadEngine.seen().filter { $0.contains("workflow") }.count
        XCTAssertGreaterThan(first, 0, "a surface that reads the list loads it when it appears")
        XCTAssertTrue(library.workflowStore.workflowsLoaded)
        await library.workflowStore.loadWorkflowsIfNeeded()
        XCTAssertEqual(LaunchLoadEngine.seen().filter { $0.contains("workflow") }.count, first,
                       "a loaded list is not asked for again")
    }
}
