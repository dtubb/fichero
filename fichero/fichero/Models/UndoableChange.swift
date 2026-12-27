import FicheroAPIClient
import Foundation

/// The one way a person's change reaches ⌘Z (`undo.one-path`, #5658): run the change through the
/// generated client, read the audit rows its answer names, and register ONE named step on the
/// window's stack (`WindowSteps`). Undo and redo take those rows back as a set through the engine's
/// set route (`POST /api/actions/audit/undo`); a refusal is shown in the window in the engine's words.
///
/// Only calls a person starts in a window come here: a workflow run, an agent, an App Intent and a
/// background job never register a step (`safety.undo.agents-and-runs-are-not-in-my-stack`).
@MainActor
enum UndoableChange {
    /// Register a change that already ran and named its rows. Nothing is registered without steps
    /// (a surface outside a window) or without rows (nothing to take back).
    @discardableResult
    static func register(
        _ auditIds: [String], named name: String, service: (any UndoSetEngine)?, steps: WindowSteps?,
        afterEach: @escaping @MainActor () async -> Void = {}
    ) -> ActionUndo.Handle? {
        guard let steps, let service else { return nil }
        return steps.register(auditIds, named: name, engine: service, afterEach: afterEach)
    }

    /// Run a person's change and register the rows `auditIds` reads from its answer, as one step.
    /// Undo and Redo in the window wait while it is out (`undo.window.in-flight`).
    @discardableResult
    static func run<Answer>(
        named name: String, service: (any UndoSetEngine)?, steps: WindowSteps?,
        afterEach: @escaping @MainActor () async -> Void = {},
        _ change: () async throws -> Answer, auditIds: (Answer) -> [String]
    ) async throws -> Answer {
        steps?.callStarted()
        defer { steps?.callEnded() }
        let answer = try await change()
        register(auditIds(answer), named: name, service: service, steps: steps, afterEach: afterEach)
        return answer
    }

    /// One audited action by name, as `invokeAction` runs it, registered as one step.
    @discardableResult
    static func invoke<Params: Encodable>(
        _ action: String, params: Params, named name: String,
        service: ActionLibraryService, steps: WindowSteps?,
        afterEach: @escaping @MainActor () async -> Void = {}
    ) async throws -> ActionInvokeResult {
        try await run(named: name, service: service, steps: steps, afterEach: afterEach, {
            try await service.invokeAction(name: action, params: params)
        }, auditIds: { [$0.auditId] })
    }

    /// Several changes as ONE step (`undo.batches`): each runs in turn and the rows they wrote are
    /// registered together after the last, never with a group held open across awaits. A failure
    /// stops the batch; what was written is still one step, named by how many it holds (`named`).
    static func batch<Item>(
        _ items: [Item], named: (Int) -> String,
        service: (any UndoSetEngine)?, steps: WindowSteps?,
        afterEach: @escaping @MainActor () async -> Void = {},
        change: @MainActor (Item) async throws -> [String]
    ) async throws {
        steps?.callStarted()
        defer { steps?.callEnded() }
        var written: [String] = []
        var count = 0
        defer {
            register(written, named: named(count), service: service, steps: steps, afterEach: afterEach)
        }
        for item in items {
            written += try await change(item)
            count += 1
        }
    }

    /// A step's name, counted (`undo.naming.counts`): "Delete Note", "Delete 3 Items".
    nonisolated static func named(_ verb: String, count: Int, one: String, many: String) -> String {
        count == 1 ? "\(verb) \(one)" : "\(verb) \(count) \(many)"
    }
}

/// The one parameter shape of `document.delete`, the Trash action (`safety.trash.one-delete-path`, #5243): the sidebar,
/// the Library pane and Shortcuts all send this, so a delete has one call shape for the engine to hold to.
struct DocumentDeleteActionParams: Encodable, Sendable {
    let docId: String

    enum CodingKeys: String, CodingKey {
        case docId = "doc_id"
    }
}

/// A document's language (BCP 47) and script (ISO 15924), set on one or more documents through the engine's
/// audited `PATCH /api/documents/language-script` (#8460, `docs.set-language-script`). The step goes on the
/// window's `UndoManager` through `WindowSteps`, so ⌘Z puts each document's earlier language and script back.
@MainActor
extension UndoableChange {
    /// The engine's answer: the documents it changed and the audit row that reverses them.
    struct LanguageScriptAnswer: Equatable {
        let documentIds: [String]
        let auditId: String?
    }

    @discardableResult
    static func setLanguageScript(
        documentIds: [String], language: String?, script: String?,
        api: Client, undo: (service: (any UndoSetEngine)?, steps: WindowSteps?)
    ) async throws -> LanguageScriptAnswer {
        try await runLanguageScript(service: undo.service, steps: undo.steps) {
            let response = try await api.setLanguageScriptDocumentsApiDocumentsLanguageScriptPatch(
                body: .json(.init(documentIds: documentIds, language: language, script: script)))
            switch response {
            case .ok(let reply):
                let body = try reply.body.json
                return LanguageScriptAnswer(documentIds: body.documentIds, auditId: body.auditId)
            case .unprocessableContent:
                throw APIError.httpError(statusCode: 422, message: "The language or script is not known")
            case .undocumented(let statusCode, _):
                throw APIError.httpError(statusCode: statusCode, message: "The language and script were not set")
            }
        }
    }

    /// Run the change and register the audit row it answered as one step named in words.
    @discardableResult
    static func runLanguageScript(
        service: (any UndoSetEngine)?, steps: WindowSteps?, _ change: () async throws -> LanguageScriptAnswer
    ) async throws -> LanguageScriptAnswer {
        try await run(
            named: "Set Language and Script", service: service, steps: steps, change,
            auditIds: { $0.auditId.map { [$0] } ?? [] }
        )
    }
}
