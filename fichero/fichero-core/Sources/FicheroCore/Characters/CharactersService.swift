import FicheroAPIClient
import Foundation
import OpenAPIRuntime

/// Reads the engine's per-character inventory and out-of-script findings for a document (#8597).
@MainActor
public final class CharactersService {
    /// The engine answered a status the client does not document.
    public struct Refused: Error { public let statusCode: Int }

    let client: FicheroClient

    public init(ficheroClient: FicheroClient) {
        self.client = ficheroClient
    }

    public func report(documentId: String) async throws -> CharactersReport? {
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
        case .undocumented(let statusCode, _): throw Refused(statusCode: statusCode)
        }
    }
}
