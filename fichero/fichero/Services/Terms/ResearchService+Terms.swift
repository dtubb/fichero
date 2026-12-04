import FicheroAPIClient
import Foundation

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
        guard case .ok(let okResponse) = response else { throw ServiceError.unexpectedResponse }
        return try okResponse.body.json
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
        guard case .ok(let okResponse) = response else { throw ServiceError.unexpectedResponse }
        return try okResponse.body.json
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
}
