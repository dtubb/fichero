import FicheroAPIClient
import Foundation

extension EntityService {
    // MARK: - Wikidata enrichment (builds on the #3757 authority-link seam)

    /// POST `/api/kg/entity-curation/enrich/preview` — fetch a linked entity's
    /// Wikidata statements for review. Returns the generated response. Opt-in
    /// outbound network, gated server-side by the same external-authority switch
    /// as the authority refresh — a 403 surfaces when enrichment is disabled.
    func enrichPreview(entityId: String, qid: String? = nil) async throws -> Components.Schemas.EnrichPreviewResponse {
        let response = try await client.api.enrichPreviewApiKgEntityCurationEnrichPreviewPost(
            body: .json(.init(entityId: entityId, qid: qid?.isEmpty == false ? qid : nil))
        )
        switch response {
        case .ok(let okResponse):
            return try okResponse.body.json
        case .unprocessableContent(let error):
            let detail = try? error.body.json
            throw ServiceError.validationError(detail?.detail?.description ?? "Validation error")
        case .undocumented(let code, _):
            throw ServiceError.unexpectedResponse(code)
        }
    }

    /// POST `/api/kg/entity-curation/enrich/import` — import the selected Wikidata
    /// statements as WIKIDATA-SOURCED claims. Returns the generated
    /// `{ imported, claim_ids }` response; a non-throwing call is success.
    @discardableResult
    func enrichImport(
        entityId: String,
        qid: String,
        statements: [Components.Schemas.EnrichImportStatement]
    ) async throws -> Components.Schemas.EnrichImportResponse {
        let response = try await client.api.enrichImportApiKgEntityCurationEnrichImportPost(
            body: .json(.init(entityId: entityId, qid: qid, statements: statements))
        )
        switch response {
        case .ok(let okResponse):
            return try okResponse.body.json
        case .unprocessableContent(let error):
            let detail = try? error.body.json
            throw ServiceError.validationError(detail?.detail?.description ?? "Validation error")
        case .undocumented(let code, _):
            throw ServiceError.unexpectedResponse(code)
        }
    }
}
