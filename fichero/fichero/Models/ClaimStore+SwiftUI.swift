import FicheroAPIClient
import Foundation
import OSLog

private let kgClearLogger = Logger(subsystem: "app.fichero.fichero", category: "ClaimStore")

// `kg.clear` (#8582): the UI half of the store, the Clear graph menu's preview and clear.
extension ClaimStore {
    /// `kg.clear` preview: how many claims and entities a clear of this scope would remove. Read-only.
    func clearPreview(folderId: String?, includeEdits: Bool) async throws -> (claims: Int, entities: Int) {
        let response = try await kgCurationService.client.api.clearPreviewApiKgClearPreviewGet(
            query: .init(folderId: folderId, includeEdits: includeEdits)
        )
        switch response {
        case .ok(let okResponse):
            let counts = try okResponse.body.json
            return (counts.int(forKey: "claims") ?? 0, counts.int(forKey: "entities") ?? 0)
        case .unprocessableContent(let error):
            let detail = try? error.body.json
            throw KGCurationService.ServiceError.validationError(detail?.detail?.description ?? "Validation error")
        case .undocumented(let code, _):
            kgClearLogger.error("clearPreview unexpected response: \(code)")
            throw KGCurationService.ServiceError.unexpectedResponse(code)
        }
    }

    /// The clear is one step on `steps`, the window's `UndoManager` stack, so ⌘Z takes the graph back (#5658).
    func clearGraph(
        folderId: String?, includeEdits: Bool, actions: ActionLibraryService, steps: WindowSteps?
    ) async throws {
        try await UndoableChange.run(
            named: "Clear Graph", service: actions, steps: steps,
            afterEach: { [weak self] in self?.changeToken &+= 1 },
            { try await postClear(folderId: folderId, includeEdits: includeEdits) },
            auditIds: { $0.map { [$0] } ?? [] }
        )
        changeToken &+= 1
    }

    private func postClear(folderId: String?, includeEdits: Bool) async throws -> String? {
        var body = Components.Schemas.KgClearRequest()
        body.folderId = folderId
        body.includeEdits = includeEdits
        let response = try await kgCurationService.client.api.clearGraphApiKgClearPost(body: .json(body))
        switch response {
        case .ok(let okResponse):
            return try okResponse.body.json.auditId
        case .unprocessableContent(let error):
            let detail = try? error.body.json
            throw KGCurationService.ServiceError.validationError(detail?.detail?.description ?? "Validation error")
        case .undocumented(let code, _):
            kgClearLogger.error("clearGraph unexpected response: \(code)")
            throw KGCurationService.ServiceError.unexpectedResponse(code)
        }
    }
}
