import FicheroAPIClient
import Foundation

/// A document's language (BCP 47) and script (ISO 15924), set on one or more documents through the engine's
/// audited `PATCH /api/documents/language-script` (#8460, `docs.set-language-script`). The step goes on the
/// window's stack through `UndoableChange`, so ⌘Z puts each document's earlier language and script back
/// (`undo.one-path`, #5109).
@MainActor
enum DocumentLanguageScript {
    /// The engine's answer: the documents it changed and the audit row that reverses them.
    struct Answer: Equatable {
        let documentIds: [String]
        let auditId: String?
    }

    @discardableResult
    static func set(
        documentIds: [String], language: String?, script: String?,
        api: Client, undo: (service: (any UndoSetEngine)?, steps: WindowSteps?)
    ) async throws -> Answer {
        try await run(service: undo.service, steps: undo.steps) {
            let response = try await api.setLanguageScriptDocumentsApiDocumentsLanguageScriptPatch(
                body: .json(.init(documentIds: documentIds, language: language, script: script)))
            switch response {
            case .ok(let reply):
                let body = try reply.body.json
                return Answer(documentIds: body.documentIds, auditId: body.auditId)
            case .unprocessableContent:
                throw APIError.httpError(statusCode: 422, message: "The language or script is not known")
            case .undocumented(let statusCode, _):
                throw APIError.httpError(statusCode: statusCode, message: "The language and script were not set")
            }
        }
    }

    /// Run the change and register the audit row it answered as one step named in words.
    @discardableResult
    static func run(
        service: (any UndoSetEngine)?, steps: WindowSteps?, _ change: () async throws -> Answer
    ) async throws -> Answer {
        try await UndoableChange.run(
            named: "Set Language and Script", service: service, steps: steps, change,
            auditIds: { $0.auditId.map { [$0] } ?? [] }
        )
    }
}
