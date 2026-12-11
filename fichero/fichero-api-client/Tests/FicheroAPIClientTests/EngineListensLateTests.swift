@testable import FicheroAPIClient
import Foundation
import HTTPTypes
import OpenAPIRuntime
import XCTest

/// `engine.launch.no-engine-call-before-ready`: a stub engine that binds its unix socket 3 s after the app starts
/// asking.
/// Callers that go through `EngineReadyMiddleware` are held until a health answer opens the gate, so the stub's first
/// request is the health check, no caller meets a refused connection, and every held request is answered once.
@MainActor
final class EngineListensLateTests: XCTestCase {
    /// A unix-socket HTTP stub: binds after `delay`, answers each connection once, and records the paths it saw
    /// in arrival order.
    private final class LateEngine: @unchecked Sendable {
        let path = "/tmp/fl-\(UUID().uuidString.prefix(8)).sock"
        private let lock = NSLock()
        private var seen: [String] = []
        private var listener: Int32 = -1
        private var stopped = false
        var paths: [String] { lock.lock(); defer { lock.unlock() }; return seen }

        func start(after delay: TimeInterval) {
            Thread.detachNewThread { [self] in
                Thread.sleep(forTimeInterval: delay)
                let socketFd = socket(AF_UNIX, SOCK_STREAM, 0)
                var address = sockaddr_un()
                address.sun_family = sa_family_t(AF_UNIX)
                _ = withUnsafeMutableBytes(of: &address.sun_path) { buffer in
                    path.utf8CString.withUnsafeBytes { buffer.copyBytes(from: $0.prefix(buffer.count - 1)) }
                }
                let bound = withUnsafePointer(to: &address) {
                    $0.withMemoryRebound(to: sockaddr.self, capacity: 1) {
                        Darwin.bind(socketFd, $0, socklen_t(MemoryLayout<sockaddr_un>.size))
                    }
                }
                precondition(bound == 0 && Darwin.listen(socketFd, 16) == 0, "the stub engine could not listen")
                lock.lock(); listener = socketFd; lock.unlock()
                while true {
                    let connection = accept(socketFd, nil, nil)
                    if connection < 0 { return }
                    Thread.detachNewThread { [self] in serve(connection) }
                }
            }
        }

        private func serve(_ connection: Int32) {
            defer { close(connection) }
            var received = Data()
            var byte = [UInt8](repeating: 0, count: 4096)
            while !received.suffix(4).elementsEqual(Data("\r\n\r\n".utf8)) {
                let count = read(connection, &byte, byte.count)
                if count <= 0 { return }
                received.append(contentsOf: byte[0..<count])
                if received.range(of: Data("\r\n\r\n".utf8)) != nil { break }
            }
            let line = String(bytes: received.prefix(while: { $0 != 13 }), encoding: .utf8) ?? ""
            let requestPath = line.split(separator: " ").dropFirst().first.map(String.init) ?? ""
            lock.lock(); seen.append(requestPath); lock.unlock()
            let isHealth = requestPath.hasPrefix("/api/health")
            let body = isHealth ? #"{"status":"ok","launch_nonce":"n","engine_pid":1}"# : #"{"detail":"stub"}"#
            let head = "HTTP/1.1 \(isHealth ? "200 OK" : "404 Not Found")\r\nContent-Type: application/json\r\n"
                + "Content-Length: \(body.utf8.count)\r\nConnection: close\r\n\r\n"
            let reply = Array((head + body).utf8)
            _ = write(connection, reply, reply.count)
        }

        func stop() {
            lock.lock(); let socketFd = listener; lock.unlock()
            if socketFd >= 0 { close(socketFd) }
            unlink(path)
        }
    }

    private func send(_ path: String, to engine: LateEngine, gate: EngineReadyGate?) async throws -> HTTPResponse {
        let mode = TransportMode.uds(path: engine.path)
        let transport = FicheroClient.liveTransport(transportMode: mode)
        let url = FicheroClient.makeServerURL(baseURL: URL(string: "https://127.0.0.1:8765")!, transportMode: mode)
        var request = HTTPRequest(method: .get, scheme: nil, authority: nil, path: path)
        request.headerFields[.accept] = "application/json"
        typealias Sent = (HTTPResponse, HTTPBody?)
        let forward: @Sendable (HTTPRequest, HTTPBody?, URL) async throws -> Sent = { sent, body, base in
            try await transport.send(sent, body: body, baseURL: base, operationID: "op")
        }
        guard let gate else { return try await forward(request, nil, url).0 }
        let middleware = EngineReadyMiddleware(gate: gate, bound: .seconds(30))
        return try await middleware.intercept(request, body: nil, baseURL: url, operationID: "op", next: forward).0
    }

    func testNothingButHealthIsSentBeforeTheEngineAnswersHealth() async throws {
        let engine = LateEngine()
        defer { engine.stop() }
        let gate = EngineReadyGate(open: false)
        engine.start(after: 3)
        let held = ["/api/documents/roots", "/api/chains", "/api/workflows", "/api/providers"]
        let callers = held.map { path in Task { try await self.send(path, to: engine, gate: gate) } }
        // The readiness probe: health until it answers 200, then the gate opens.
        var answered = false
        for _ in 0..<40 where !answered {
            if let response = try? await send("/api/health", to: engine, gate: nil), response.status == .ok {
                answered = true
                gate.open()
            } else {
                try await Task.sleep(for: .milliseconds(250))
            }
        }
        XCTAssertTrue(answered, "the stub engine never answered health")
        for caller in callers {
            let response = try await caller.value
            XCTAssertEqual(response.status, .notFound, "a held request was answered, not refused")
        }
        let paths = engine.paths
        XCTAssertEqual(paths.first, "/api/health", "the first request the engine saw: \(paths)")
        XCTAssertEqual(Set(paths.dropFirst().filter { !$0.hasPrefix("/api/health") }), Set(held))
        XCTAssertEqual(paths.filter { $0 != "/api/health" }.count, held.count, "each held request is sent once")
    }
}
