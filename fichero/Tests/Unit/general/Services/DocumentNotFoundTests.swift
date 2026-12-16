@testable import Fichero
import OpenAPIRuntime
import Testing

/// A missing document says so (#6477, #6479). What breaks without these: a restored selection of a deleted library
/// reads "Unexpected response from server" and the store keeps its error state instead of falling back to the root set.
struct DocumentNotFoundTests {
    @Test("a not-found is told apart from an unexpected response and worded as missing")
    func notFound() {
        #expect(DocumentServiceError.notFound("d1").isNotFound)
        #expect(!DocumentServiceError.unexpectedResponse.isNotFound)
        #expect(!DocumentServiceError.httpStatus(operation: "save", code: 409).isNotFound)
        #expect(DocumentServiceError.notFound("d1").errorDescription == "Document not found: d1")
    }

    @Test("an artifact 404 says it is missing; another status keeps its code")
    func artifact404() {
        #expect(ArtifactServiceError.unexpectedResponse(404).errorDescription == "Not found: it is no longer in this library")
        #expect(ArtifactServiceError.unexpectedResponse(500).errorDescription?.contains("500") == true)
    }

    @Test("an artifact refusal says the engine's words; a 404 and a bare status keep theirs (#3931)")
    func artifactRefusalSaysTheEnginesWords() async {
        let body = UndocumentedPayload(body: HTTPBody(#"{"detail":"This segment belongs to a locked run."}"#))
        #expect(await ArtifactServiceError.refused(409, body).errorDescription == "This segment belongs to a locked run.")
        let gone = UndocumentedPayload(body: HTTPBody(#"{"detail":"Artifact not found"}"#))
        #expect(await ArtifactServiceError.refused(404, gone).errorDescription == "Not found: it is no longer in this library")
        #expect(await ArtifactServiceError.refused(503, UndocumentedPayload()).errorDescription?.contains("503") == true)
    }

    @Test("a provider refusal says the engine's words; a 404 and a bare status keep their code (#3931)")
    func providerRefusalSaysTheEnginesWords() async {
        let body = UndocumentedPayload(body: HTTPBody(#"{"detail":"This provider is turned off for this library."}"#))
        let refusal = await ProviderAPIServiceError.refused(403, body)
        #expect(refusal.errorDescription == "This provider is turned off for this library.")
        let gone = UndocumentedPayload(body: HTTPBody(#"{"detail":"Provider not found"}"#))
        guard case .unexpectedResponse(404) = await ProviderAPIServiceError.refused(404, gone) else {
            Issue.record("a 404 must stay unexpectedResponse(404): ConfiguredModelLists reads it as no model list")
            return
        }
        let bare = await ProviderAPIServiceError.refused(503, UndocumentedPayload())
        #expect(bare.errorDescription?.contains("503") == true)
    }
}
