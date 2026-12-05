import FicheroAPIClient
import Foundation
import OpenAPIRuntime

extension ResearchService {
    // MARK: - The sources' own words (#7017)

    /// Every term of the set under `folderId` (the whole project when empty), with its count and its lines query.
    func loadVocabulary(
        folderId: String = "",
        kind: String = "transcription",
        limit: Int? = nil
    ) async throws -> Components.Schemas.VocabularyResponse {
        let response = try await client.api.termsVocabulary(
            .init(query: .init(folderId: folderId, kind: kind, limit: limit))
        )
        switch response {
        case .ok(let okResponse): return try okResponse.body.json
        case .notFound(let refused):
            throw APIError.httpError(statusCode: 404, message: try refused.body.json.detail.sentence)
        case .unprocessableContent: throw ServiceError.unexpectedResponse
        case .undocumented(let statusCode, let payload): throw await Self.refusal(statusCode, payload)
        }
    }

    /// Every occurrence of `term` in its line. `count` is the total; `limit` and `offset` page the rows.
    func loadConcordance(
        term: String,
        folderId: String = "",
        window: Int = 6,
        limit: Int? = nil,
        offset: Int = 0
    ) async throws -> Components.Schemas.ConcordanceResponse {
        let response = try await client.api.termsConcordance(
            .init(query: .init(term: term, folderId: folderId, window: window, limit: limit, offset: offset))
        )
        switch response {
        case .ok(let okResponse): return try okResponse.body.json
        case .notFound(let refused):
            throw APIError.httpError(statusCode: 404, message: try refused.body.json.detail.sentence)
        case .unprocessableContent: throw ServiceError.unexpectedResponse
        case .undocumented(let statusCode, let payload): throw await Self.refusal(statusCode, payload)
        }
    }

    /// The engine's own words for a refusal (a folder that is not a document is a 404 with its `detail`).
    private static func refusal(_ statusCode: Int, _ payload: UndocumentedPayload) async -> APIError {
        let message = await EngineErrorDetail.message(from: payload)
            ?? String(localized: "The engine refused with HTTP \(statusCode).",
                      comment: "A Words view request the engine refused without its own words; the HTTP status code")
        return APIError.httpError(statusCode: statusCode, message: message)
    }

    /// The spellings of the set's words with their counts: single, proposed by a labelled method, or accepted by a person.
    func loadForms(
        folderId: String = "",
        kind: String = "transcription"
    ) async throws -> Components.Schemas.FormsResponse {
        let response = try await client.api.termsForms(
            .init(query: .init(folderId: folderId, kind: kind))
        )
        guard case .ok(let okResponse) = response else { throw ServiceError.unexpectedResponse }
        return try okResponse.body.json
    }

    /// A term's use by year as a rate per thousand words read; each year is present, absent in pages read with
    /// confidence, unknown, or has no pages held (the last two carry no count).
    func loadWhenAndWhere(
        term: String,
        folderId: String = "",
        kind: String = "transcription"
    ) async throws -> Components.Schemas.WhenAndWhereResponse {
        let response = try await client.api.termsWhenAndWhere(
            .init(query: .init(term: term, folderId: folderId, kind: kind))
        )
        guard case .ok(let okResponse) = response else { throw ServiceError.unexpectedResponse }
        return try okResponse.body.json
    }
}
