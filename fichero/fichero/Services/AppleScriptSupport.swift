#if os(macOS)
import Cocoa
#endif
import FicheroAPIClient
import Foundation
import OpenAPIRuntime
import OSLog

#if os(macOS)

private let logger = Logger(subsystem: "app.fichero.fichero", category: "AppleScript")

// MARK: - Errors

enum AppleScriptBridgeError: LocalizedError {
    case validationError(String)
    case unexpectedResponse(Int)
    /// The engine refused with its own words (#3931).
    case engineRefused(Int, String)

    /// The error for an undocumented status: the engine's `detail` when it gave one, else the status alone.
    static func refused(_ statusCode: Int, _ payload: UndocumentedPayload) async -> AppleScriptBridgeError {
        guard let words = await EngineErrorDetail.message(from: payload) else { return .unexpectedResponse(statusCode) }
        return .engineRefused(statusCode, words)
    }

    /// What a script reads as the command's error text.
    var errorDescription: String? {
        switch self {
        case .validationError(let message): return message
        case .unexpectedResponse(let statusCode): return "Unexpected response: HTTP \(statusCode)"
        case .engineRefused(_, let words): return words
        }
    }
}

// MARK: - Async Helper

/// Thread-safe result box for runAsyncWithoutBlocking
final class ResultBox<T>: @unchecked Sendable {
    private var result: Result<T, Error>?
    private let lock = NSLock()

    func set(_ newValue: Result<T, Error>) {
        lock.lock()
        defer { lock.unlock() }
        result = newValue
    }

    func get() -> Result<T, Error>? {
        lock.lock()
        defer { lock.unlock() }
        return result
    }
}

/// Sendable wrapper for CFRunLoop
struct SendableCFRunLoop: @unchecked Sendable {
    let runLoop: CFRunLoop
}

/// Helper to run async code from synchronous AppleScript commands without blocking the main thread.
/// Uses RunLoop to process events while waiting for the async operation to complete.
func runAsyncWithoutBlocking<T: Sendable>(_ operation: @escaping @Sendable () async throws -> T) throws -> T {
    let resultBox = ResultBox<T>()
    let runLoop = RunLoop.current
    let sendableRunLoop = SendableCFRunLoop(runLoop: runLoop.getCFRunLoop())

    // #4024: run on a DETACHED task, not `Task { @MainActor }`. The caller (an AppleScript
    // command, or the main-thread test) blocks the MainActor by spinning its RunLoop below,
    // so a MainActor-isolated task could never start on that monopolized executor — it hung.
    // A detached task runs off-MainActor immediately; any actor-isolated (e.g. @MainActor
    // AppleScriptBridge) call it awaits hops onto the MainActor, which the RunLoop pump below
    // services, then it stops the caller's run loop.
    Task.detached {
        do {
            let value = try await operation()
            resultBox.set(.success(value))
        } catch {
            resultBox.set(.failure(error))
        }
        CFRunLoopStop(sendableRunLoop.runLoop)
    }

    // Process events until the async operation completes
    // This allows the main thread to remain responsive
    while resultBox.get() == nil {
        runLoop.run(mode: .default, before: Date(timeIntervalSinceNow: 0.05))
    }

    switch resultBox.get()! {
    case .success(let value):
        return value
    case .failure(let error):
        throw error
    }
}

// MARK: - AppleScript Bridge

extension ActionLibraryService {
    /// `invokeAction` with params as a JSON object's text; the one invoke call is in `ActionInvokeService.swift`.
    @discardableResult
    func invokeAction(name: String, paramsJSON: String, client clientName: String) async throws -> ActionInvokeResult {
        let payload = try JSONDecoder().decode(
            Components.Schemas.InvokeActionRequest.ParamsPayload.self, from: Data(paramsJSON.utf8))
        return try await invokeAction(name: name, params: payload, client: clientName)
    }
}

/// Bridge to communicate with the Fichero backend API for AppleScript commands.
/// Uses the generated OpenAPI client for typed, pinned, authed transport.
@MainActor
class AppleScriptBridge {
    static let shared = AppleScriptBridge()

    private let client: FicheroClient
    /// The one audited-action route (`ActionInvokeService.swift`); AppleScript verbs call it with the client `applescript`.
    let actions: ActionLibraryService
    private let workflowExecutionService: WorkflowExecutionService
    private let importService: ImportService
    private nonisolated(unsafe) var hostChangeObservation: NSObjectProtocol?

    private init() {
        self.client = FicheroClient(baseURL: EngineConfig.host, transportMode: EngineConfig.transportMode)
        self.actions = ActionLibraryService(client: client)
        self.workflowExecutionService = WorkflowExecutionService(ficheroClient: client)
        self.importService = ImportService(ficheroClient: client)
        // Rebind on a pairing / Settings host change (#2349) — otherwise AppleScript
        // workflow commands keep hitting the launch host (localhost) after the app
        // has moved to a remote engine.
        hostChangeObservation = NotificationCenter.default.addObserver(
            forName: EngineConfig.engineHostDidChangeNotification,
            object: nil,
            queue: nil
        ) { [weak self] _ in
            Task { @MainActor in
                self?.client.reconfigure(baseURL: EngineConfig.host, transportMode: EngineConfig.transportMode)
            }
        }
    }

    deinit {
        if let hostChangeObservation {
            NotificationCenter.default.removeObserver(hostChangeObservation)
        }
    }

    // MARK: - Workflow Operations

    func runWorkflow(
        workflowId: String,
        inputs: [String: any Sendable],
        selectedDocIds: [String] = []
    ) async throws -> String {
        var mergedInputs = Dictionary(uniqueKeysWithValues: inputs.map { ($0.key, $0.value as Any) })
        var selection: Components.Schemas.WorkflowSelection?
        if !selectedDocIds.isEmpty {
            // The typed field is what lets the server REJECT an incoherent
            // scope (#4414); the legacy inputs key is still what the executor
            // builds the run state from — both travel together, exactly as the
            // in-app call sites do (see executeAccepted's doc comment).
            selection = .init(kind: .documents, ids: selectedDocIds)
            mergedInputs["selected_doc_ids"] = selectedDocIds
        }
        let accepted = try await workflowExecutionService.executeAccepted(
            workflowId: workflowId,
            inputs: mergedInputs,
            selection: selection
        )
        return accepted.threadId
    }

    /// Stop (cancel) a running workflow. Returns what the ENGINE said —
    /// discarding the outcome body was the whole of #4402.
    func stopRun(threadId: String) async throws -> String {
        let outcome = try await workflowExecutionService.stopWorkflow(threadId: threadId)
        return String(describing: outcome)
    }

    func getWorkflowStatus(threadId: String) async throws -> String {
        let status = try await workflowExecutionService.getThreadStatus(threadId: threadId)
        return status.status.rawValue
    }

    func pauseWorkflow(threadId: String) async throws -> Bool {
        try await workflowExecutionService.pauseWorkflow(threadId: threadId)
        return true
    }

    func resumeWorkflow(threadId: String) async throws -> String {
        let status = try await workflowExecutionService.resumeWorkflow(threadId: threadId)
        return status.status.rawValue
    }

    func listWorkflows() async throws -> [String] {
        let response = try await client.api.listWorkflowsApiWorkflowsGet(.init())

        switch response {
        case .ok(let okResponse):
            return try okResponse.body.json.items.map(\.name)
        case .unprocessableContent(let error):
            let detail = try? error.body.json
            throw AppleScriptBridgeError.validationError(detail?.detail?.description ?? "Validation error")
        case .undocumented(let statusCode, let payload):
            throw await AppleScriptBridgeError.refused(statusCode, payload)
        }
    }

    // MARK: - Chain Operations

    func runChain(chainId: String, inputs: [String: any Sendable]) async throws -> String {
        let response = try await client.api.executeChainApiChainsChainIdExecutePost(
            path: .init(chainId: chainId),
            body: .json(.init(
                inputs: .init(additionalProperties: try makeObjectContainer(inputs))
            ))
        )

        switch response {
        case .ok(let okResponse):
            return try okResponse.body.json.executionId
        case .unprocessableContent(let error):
            let detail = try? error.body.json
            throw AppleScriptBridgeError.validationError(detail?.detail?.description ?? "Validation error")
        case .undocumented(let statusCode, let payload):
            throw await AppleScriptBridgeError.refused(statusCode, payload)
        }
    }

    // MARK: - Document Operations

    func listDocuments(folderPath: String?, limit: Int) async throws -> [String] {
        // ponytail: legacy AppleScript param was a path string; the generated /api/documents
        // filter is parent_id. Passing the value through preserves the caller contract.
        let response = try await client.api.listDocumentsApiDocumentsGet(
            query: .init(parentId: folderPath, limit: limit)
        )

        switch response {
        case .ok(let okResponse):
            return try okResponse.body.json.items.map(\.name)
        case .unprocessableContent(let error):
            let detail = try? error.body.json
            throw AppleScriptBridgeError.validationError(detail?.detail?.description ?? "Validation error")
        case .undocumented(let statusCode, let payload):
            throw await AppleScriptBridgeError.refused(statusCode, payload)
        }
    }

    func searchDocuments(query: String, limit: Int) async throws -> [String] {
        let response = try await client.api.enhancedSearchApiSearchPost(
            body: .json(.init(query: query, limit: limit))
        )

        switch response {
        case .ok(let okResponse):
            let results = try okResponse.body.json.results
            return results.map { result in
                result.metadata.additionalProperties.value["name"] as? String ?? result.documentId
            }
        case .unprocessableContent(let error):
            let detail = try? error.body.json
            throw AppleScriptBridgeError.validationError(detail?.detail?.description ?? "Validation error")
        case .undocumented(let statusCode, let payload):
            throw await AppleScriptBridgeError.refused(statusCode, payload)
        }
    }

    /// Imports one file through `ImportService`, the app's one import path: the folder grant, the mode and the
    /// engine's route are its, not this bridge's. `folderPath` is the parent document id.
    func importFile(filePath: String, folderPath: String?, mode: String) async throws -> String {
        guard let ingestMode = IngestMode(rawValue: mode.uppercased()), ingestMode != .index else {
            throw AppleScriptBridgeError.validationError("mode must be link, copy or move, not '\(mode)'")
        }
        let outcome = try await importService.importFiles(
            [URL(fileURLWithPath: filePath)], mode: ingestMode, parentId: folderPath
        )
        if let failure = outcome.failures.first { throw failure.error }
        return outcome.documents.first?.id ?? ""
    }

    func getDocumentInfo(documentId: String) async throws -> [String: any Sendable] {
        let response = try await client.api.getDocumentApiDocumentsDocIdGet(
            path: .init(docId: documentId)
        )

        switch response {
        case .ok(let okResponse):
            let document = try okResponse.body.json
            return try encodeToSendableDictionary(document)
        case .unprocessableContent(let error):
            let detail = try? error.body.json
            throw AppleScriptBridgeError.validationError(detail?.detail?.description ?? "Validation error")
        case .undocumented(let statusCode, let payload):
            throw await AppleScriptBridgeError.refused(statusCode, payload)
        }
    }

    // MARK: - Helpers

    private func makeObjectContainer(_ inputs: [String: any Sendable]) throws -> OpenAPIObjectContainer {
        try OpenAPIObjectContainer(unvalidatedValue: inputs.mapValues { $0 as (any Sendable)? })
    }

    private func encodeToSendableDictionary<T: Encodable>(_ value: T) throws -> [String: any Sendable] {
        let encoder = JSONEncoder()
        encoder.dateEncodingStrategy = .iso8601
        let data = try encoder.encode(value)
        return try JSONSerialization.jsonObject(with: data) as? [String: any Sendable] ?? [:]
    }
}

#else

// iOS stub: AppleScript bridge is macOS-only. These symbols are only referenced
// from AppleScriptCommands.swift, which is also gated, so minimal no-op stubs
// keep the module interface consistent on iOS.

final class ResultBox<T>: @unchecked Sendable {
    private var result: Result<T, Error>?
    private let lock = NSLock()

    func set(_ newValue: Result<T, Error>) {
        lock.lock()
        defer { lock.unlock() }
        result = newValue
    }

    func get() -> Result<T, Error>? {
        lock.lock()
        defer { lock.unlock() }
        return result
    }
}

struct SendableCFRunLoop: @unchecked Sendable {
    let runLoop: CFRunLoop
}

func runAsyncWithoutBlocking<T: Sendable>(_ operation: @escaping @Sendable () async throws -> T) throws -> T {
    let sem = DispatchSemaphore(value: 0)
    let resultBox = ResultBox<T>()
    Task { @MainActor in
        do {
            resultBox.set(.success(try await operation()))
        } catch {
            resultBox.set(.failure(error))
        }
        sem.signal()
    }
    sem.wait()
    switch resultBox.get()! {
    case .success(let value): return value
    case .failure(let error): throw error
    }
}

@MainActor
class AppleScriptBridge {
    static let shared = AppleScriptBridge()
    private init() {}

    func runWorkflow(
        workflowId: String,
        inputs: [String: any Sendable],
        selectedDocIds: [String] = []
    ) async throws -> String { "" }
    func stopRun(threadId: String) async throws -> String { "unknown" }
    func getWorkflowStatus(threadId: String) async throws -> String { "unknown" }
    func pauseWorkflow(threadId: String) async throws -> Bool { false }
    func resumeWorkflow(threadId: String) async throws -> String { "unknown" }
    func listWorkflows() async throws -> [String] { [] }
    func runChain(chainId: String, inputs: [String: any Sendable]) async throws -> String { "" }
    func listDocuments(folderPath: String?, limit: Int) async throws -> [String] { [] }
    func searchDocuments(query: String, limit: Int) async throws -> [String] { [] }
    func importFile(filePath: String, folderPath: String?, mode: String) async throws -> String { "" }
    func getDocumentInfo(documentId: String) async throws -> [String: any Sendable] { [:] }
}

#endif
