import FicheroAPIClient
import Foundation
import OSLog

extension ActionLibraryService {
    // MARK: - CRUD

    /// Get action by ID
    func getAction(_ actionId: String) async -> ActionItem? {
        do {
            let response = try await client.api.getActionApiActionsActionIdGet(
                path: .init(actionId: actionId),
            )
            switch response {
            case .ok(let okResponse):
                return try decodeModel(from: try okResponse.body.json, as: ActionItem.self)
            case .unprocessableContent, .undocumented:
                return nil
            }
        } catch {
            if error.isCancellationError { return nil }   // superseded — not a failure
            logger.error("Failed to get action: \(error.localizedDescription)")
            return nil
        }
    }

    /// Delete an action
    func deleteAction(_ actionId: String) async throws {
        let response = try await client.api.deleteActionApiActionsActionIdDelete(
            path: .init(actionId: actionId),
        )
        switch response {
        case .ok:
            logger.info("Deleted action: \(actionId)")
        case .undocumented(let statusCode, let payload):
            if statusCode == 403 {
                throw ActionLibraryError.cannotDeleteBuiltin
            }
            throw await ActionLibraryError.refused(payload)
        case .unprocessableContent:
            throw ActionLibraryError.serverError
        }
    }

    /// Set the script (and optionally the language) of documents through `PATCH /api/documents/language-script`
    /// (#8460): the same audited `document.set_language_script` action the CLI and MCP reach, answering the
    /// audit row that undoes it. The caller registers it as a step (`UndoableChange.run`) on the window's UndoManager.
    func setDocumentsLanguageScript(
        documentIds: [String], language: String? = nil, script: String? = nil
    ) async throws -> String? {
        let response = try await client.api.setDocumentsLanguageScriptApiDocumentsLanguageScriptPatch(
            body: .json(.init(documentIds: documentIds, language: language, script: script))
        )
        switch response {
        case .ok(let okResponse):
            return try okResponse.body.json.auditId
        case .unprocessableContent(let error):
            let message = (try? error.body.json)?.detail?.description ?? "Action failed"
            throw APIError.httpError(statusCode: 422, message: message)
        case .undocumented(let statusCode, let payload):
            let message = await EngineErrorDetail.message(from: payload) ?? "Action failed"
            throw APIError.httpError(statusCode: statusCode, message: message)
        }
    }
}
