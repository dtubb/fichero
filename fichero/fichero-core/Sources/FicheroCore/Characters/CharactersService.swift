import FicheroAPIClient
import Foundation
import OpenAPIRuntime

/// What the Reader's Characters and Out of script views show for one reading (#8597; `GET /api/characters`):
/// the engine's counts, never recomputed here.
struct CharactersReport: Equatable {
    struct Finding: Equatable {
        let kind: String
        let codePoint: String
        let name: String
        let line: Int
        let column: Int
    }

    let script: String?
    let totalLetters: Int
    let counts: [String: Int]
    let findings: [Finding]
    /// The count the Out of script tab shows.
    var findingCount: Int { counts.values.reduce(0, +) }
}

/// Reads the engine's per-character inventory and out-of-script findings for a document.
@MainActor
final class CharactersService {
    let client: FicheroClient

    init(ficheroClient: FicheroClient) {
        self.client = ficheroClient
    }

    func report(documentId: String) async throws -> CharactersReport? {
        let response = try await client.api.getCharactersApiCharactersGet(query: .init(documentId: documentId))
        switch response {
        case .ok(let okResponse):
            let body = try okResponse.body.json
            return CharactersReport(
                script: body.script,
                totalLetters: body.totalLetters,
                counts: body.counts.additionalProperties,
                findings: body.findings.map {
                    .init(kind: $0.kind, codePoint: $0.codePoint, name: $0.name, line: $0.line, column: $0.column)
                }
            )
        case .undocumented(404, _), .unprocessableContent: return nil
        case .undocumented(let statusCode, let payload): throw await SegmentServiceError.refused(statusCode, payload)
        }
    }
}
