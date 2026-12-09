import Foundation
import HTTPTypes
import OpenAPIRuntime

/// The engine did not answer health within the bound a request waited for it.
public struct EngineNotReadyError: Error, LocalizedError, Equatable {
    public let path: String
    public init(path: String) { self.path = path }
    public var errorDescription: String? {
        "The engine has not answered yet, so \(path) was not sent."
    }
}

/// Holds every request except the health check until the engine has answered health (`engine.launch.no-engine-call-before-ready`).
///
/// A gate is open until `close()` (synchronous). The app closes the shared gate at launch and the readiness probe opens it when
/// `/api/health` answers from the engine the app expects. Once open it stays open: a later drop fails requests the way
/// it did before the gate.
public final class EngineReadyGate: @unchecked Sendable {
    public static let shared = EngineReadyGate()
    /// Longest a request waits for the engine's first health answer (the measured first health is about 17 s).
    public static let defaultBound: Duration = .seconds(45)

    private let lock = NSLock()
    private var isOpen: Bool
    private var waiters: [UUID: CheckedContinuation<Bool, Never>] = [:]
    private var timers: [UUID: Task<Void, Never>] = [:]

    public init(open: Bool = true) { isOpen = open }

    /// Synchronous, so the app can close the gate before its first request is built.
    public func close() {
        lock.lock()
        isOpen = false
        lock.unlock()
    }

    public func open() {
        lock.lock()
        isOpen = true
        let waiting = waiters
        let pendingTimers = timers
        waiters = [:]
        timers = [:]
        lock.unlock()
        for timer in pendingTimers.values { timer.cancel() }
        for continuation in waiting.values { continuation.resume(returning: true) }
    }

    public var isOpenNow: Bool {
        lock.lock()
        defer { lock.unlock() }
        return isOpen
    }

    /// Returns once the gate is open; throws ``EngineNotReadyError`` after `bound`, `CancellationError` when cancelled.
    public func waitUntilOpen(path: String, bound: Duration = defaultBound) async throws {
        if isOpenNow { return }
        let id = UUID()
        let opened = await withTaskCancellationHandler {
            await withCheckedContinuation { (continuation: CheckedContinuation<Bool, Never>) in
                lock.lock()
                if isOpen {
                    lock.unlock()
                    continuation.resume(returning: true)
                    return
                }
                // A task cancelled before it got here ran `onCancel` with nothing registered yet: do not register.
                if Task.isCancelled {
                    lock.unlock()
                    continuation.resume(returning: false)
                    return
                }
                waiters[id] = continuation
                timers[id] = Task { [weak self] in
                    try? await Task.sleep(for: bound)
                    self?.expire(id)
                }
                lock.unlock()
            }
        } onCancel: {
            expire(id)
        }
        if Task.isCancelled { throw CancellationError() }
        if !opened { throw EngineNotReadyError(path: path) }
    }

    private func expire(_ id: UUID) {
        lock.lock()
        let timer = timers.removeValue(forKey: id)
        let continuation = waiters.removeValue(forKey: id)
        lock.unlock()
        timer?.cancel()
        continuation?.resume(returning: false)
    }
}

/// Awaits ``EngineReadyGate`` before a request is handed to the transport. The health check passes: it is the call
/// that opens the gate. So do the sign-in and pairing paths, which run against a host before any engine of this app is up.
public struct EngineReadyMiddleware: ClientMiddleware {
    static let passesTheGate = ["/api/health", "/api/pair", "/api/auth/login"]

    private let gate: EngineReadyGate
    private let bound: Duration

    public init(gate: EngineReadyGate = .shared, bound: Duration = EngineReadyGate.defaultBound) {
        self.gate = gate
        self.bound = bound
    }

    public func intercept(
        _ request: HTTPRequest,
        body: HTTPBody?,
        baseURL: URL,
        operationID: String,
        next: (HTTPRequest, HTTPBody?, URL) async throws -> (HTTPResponse, HTTPBody?)
    ) async throws -> (HTTPResponse, HTTPBody?) {
        let path = request.path ?? ""
        if !Self.passesTheGate.contains(where: path.hasPrefix) {
            try await gate.waitUntilOpen(path: path, bound: bound)
        }
        return try await next(request, body, baseURL)
    }
}
