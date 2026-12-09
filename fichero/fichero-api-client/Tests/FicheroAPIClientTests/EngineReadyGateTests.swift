@testable import FicheroAPIClient
import Foundation
import HTTPTypes
import OpenAPIRuntime
import XCTest

/// `engine.launch.no-engine-call-before-ready`: a request made before the engine has answered health waits for it, then
/// is sent once; one past the bound fails as an engine-not-ready error; nothing is dialled early.
final class EngineReadyGateTests: XCTestCase {
    private let base = URL(string: "https://127.0.0.1:8765")!

    private final class Dials: @unchecked Sendable {
        private let lock = NSLock()
        private var paths: [String] = []
        func add(_ path: String) { lock.lock(); paths.append(path); lock.unlock() }
        var all: [String] { lock.lock(); defer { lock.unlock() }; return paths }
    }

    private func send(_ path: String, through middleware: EngineReadyMiddleware, dials: Dials) async throws -> HTTPResponse {
        let request = HTTPRequest(method: .get, scheme: nil, authority: nil, path: path)
        let (response, _) = try await middleware.intercept(request, body: nil, baseURL: base, operationID: "op") { sent, _, _ in
            dials.add(sent.path ?? "")
            return (HTTPResponse(status: .ok), nil)
        }
        return response
    }

    func testARequestBeforeReadyWaitsThenSucceedsAndNothingDialsEarly() async throws {
        let gate = EngineReadyGate(open: false)
        let dials = Dials()
        let middleware = EngineReadyMiddleware(gate: gate, bound: .seconds(10))
        let pending = Task { try await send("/api/documents/roots", through: middleware, dials: dials) }
        try await Task.sleep(for: .milliseconds(300))
        XCTAssertEqual(dials.all, [], "no dial while the gate is closed")
        gate.open()
        let response = try await pending.value
        XCTAssertEqual(response.status, .ok)
        XCTAssertEqual(dials.all, ["/api/documents/roots"], "sent once, after the gate opened")
    }

    func testARequestPastTheBoundFailsAsEngineNotReadyWithoutDialling() async throws {
        let gate = EngineReadyGate(open: false)
        let dials = Dials()
        let middleware = EngineReadyMiddleware(gate: gate, bound: .milliseconds(200))
        do {
            _ = try await send("/api/chains", through: middleware, dials: dials)
            XCTFail("expected EngineNotReadyError")
        } catch let error as EngineNotReadyError {
            XCTAssertEqual(error.path, "/api/chains")
        }
        XCTAssertEqual(dials.all, [])
    }

    func testTheHealthCheckAndPairingPassAClosedGate() async throws {
        let gate = EngineReadyGate(open: false)
        let dials = Dials()
        let middleware = EngineReadyMiddleware(gate: gate, bound: .milliseconds(200))
        for path in ["/api/health", "/api/pair", "/api/pair/sign-in", "/api/auth/login"] {
            _ = try await send(path, through: middleware, dials: dials)
        }
        XCTAssertEqual(dials.all.count, 4)
    }

    func testACancelledWaitThrowsCancellationAndNeverDials() async throws {
        let gate = EngineReadyGate(open: false)
        let dials = Dials()
        let middleware = EngineReadyMiddleware(gate: gate, bound: .seconds(10))
        let pending = Task { try await send("/api/chains", through: middleware, dials: dials) }
        try await Task.sleep(for: .milliseconds(100))
        pending.cancel()
        do {
            _ = try await pending.value
            XCTFail("expected cancellation")
        } catch is CancellationError {}
        XCTAssertEqual(dials.all, [])
    }

    func testATaskCancelledBeforeTheWaitThrowsCancellationAtOnceAndNeverDials() async throws {
        let gate = EngineReadyGate(open: false)
        let dials = Dials()
        let middleware = EngineReadyMiddleware(gate: gate, bound: .seconds(30))
        let started = ContinuousClock.now
        let pending = Task {
            while !Task.isCancelled { await Task.yield() }
            return try await send("/api/chains", through: middleware, dials: dials)
        }
        pending.cancel()
        do {
            _ = try await pending.value
            XCTFail("expected cancellation")
        } catch is CancellationError {}
        XCTAssertLessThan(ContinuousClock.now - started, .seconds(5), "a cancelled request is not held for the bound")
        XCTAssertEqual(dials.all, [])
    }

    func testAnOpenGateIsTheDefault() {
        let isOpen = EngineReadyGate().isOpenNow
        XCTAssertTrue(isOpen, "tests and callers that never close the gate are not held")
    }
}
