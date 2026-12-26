import FicheroAPIClient
import Foundation
import OSLog

private let kgClearLogger = Logger(
    subsystem: "app.fichero.fichero",
    category: "KGCurationService"
)

// `kg.clear` (#8582): typed wrappers for `/api/kg/clear` and its preview.
extension KGCurationService {
    /// `kg.clear` preview: how many claims and entities a clear of this scope would remove. Read-only.
    func clearPreview(folderId: String?, includeEdits: Bool) async throws -> (claims: Int, entities: Int) {
        let response = try await client.api.clearPreviewApiKgClearPreviewGet(
            query: .init(folderId: folderId, includeEdits: includeEdits)
        )

        switch response {
        case .ok(let okResponse):
            let counts = try okResponse.body.json
            return (counts.int(forKey: "claims") ?? 0, counts.int(forKey: "entities") ?? 0)
        case .unprocessableContent(let error):
            let detail = try? error.body.json
            throw ServiceError.validationError(detail?.detail?.description ?? "Validation error")
        case .undocumented(let code, _):
            kgClearLogger.error("clearPreview unexpected response: \(code)")
            throw ServiceError.unexpectedResponse(code)
        }
    }

    /// `kg.clear`: clears the stored graph (or one folder's tree) and returns the audit row's `audit_id`,
    /// which the caller registers as one step on the window's `UndoManager` stack (`UndoableChange`).
    func clearGraph(folderId: String?, includeEdits: Bool) async throws -> String? {
        var body = Components.Schemas.KgClearRequest()
        body.folderId = folderId
        body.includeEdits = includeEdits
        let response = try await client.api.clearGraphApiKgClearPost(body: .json(body))

        switch response {
        case .ok(let okResponse):
            return try okResponse.body.json.auditId
        case .unprocessableContent(let error):
            let detail = try? error.body.json
            throw ServiceError.validationError(detail?.detail?.description ?? "Validation error")
        case .undocumented(let code, _):
            kgClearLogger.error("clearGraph unexpected response: \(code)")
            throw ServiceError.unexpectedResponse(code)
        }
    }
}
