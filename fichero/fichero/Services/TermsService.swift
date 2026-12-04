import FicheroAPIClient
import Foundation

/// The sources' own words (#7017): a set's vocabulary and a term's concordance, read from the engine's
/// `terms_vocabulary` and `terms_concordance` operations. Both return the generated schema values unchanged.
final class TermsService {
    let client: FicheroClient

    init(ficheroClient: FicheroClient) {
        self.client = ficheroClient
    }

    /// Every term of the set under `folderId` (the whole project when empty) with its count, rate, documents and attestation dates.
    func vocabulary(folderId: String = "", kind: String = "transcription", limit: Int? = nil) async throws -> Components.Schemas.VocabularyResponse {
        let response = try await client.api.termsVocabulary(.init(
            query: .init(folderId: folderId, kind: kind, limit: limit)
        ))
        guard case .ok(let ok) = response else { throw TermsServiceError.notOK }
        return try ok.body.json
    }

    /// Every occurrence of `term` in its line, `window` words each side; `count` is the total, `limit` and `offset` page the rows.
    func concordance(term: String, folderId: String = "", kind: String = "transcription", window: Int = 6, limit: Int? = nil, offset: Int = 0) async throws -> Components.Schemas.ConcordanceResponse {
        let response = try await client.api.termsConcordance(.init(
            query: .init(term: term, folderId: folderId, kind: kind, window: window, limit: limit, offset: offset)
        ))
        guard case .ok(let ok) = response else { throw TermsServiceError.notOK }
        return try ok.body.json
    }
}

private enum TermsServiceError: Error {
    case notOK
}
