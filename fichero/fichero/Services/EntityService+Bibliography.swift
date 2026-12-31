import FicheroAPIClient
import Foundation
import Observation
import OpenAPIRuntime
import OSLog

extension EntityService {
    // MARK: - Bibliography (per-document metadata)

    /// Fetch bibliographic metadata for a document — title, authors,
    /// year, container, identifiers, etc. The backend stores
    /// extractor-emitted bib data alongside user edits and merges them.
    /// Backed by `/api/bibliography/document/{document_id}`.
    func bibliographyMetadata(
        forDocumentId documentId: String
    ) async throws -> Components.Schemas.MetadataResponse {
        let response = try await client.api.getMetadataApiBibliographyDocumentDocumentIdGet(
            path: .init(documentId: documentId),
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

    /// Set bibliographic metadata for a document. ⚠️ The backend **replaces**
    /// `source_metadata` wholesale — unspecified keys (including extractor-
    /// emitted fields like canonical BibTeX / identifiers) are DROPPED, not
    /// merged. To preserve them, GET the current metadata and merge client-side
    /// before calling. (#3253: this documents today's behavior so a metadata
    /// editor built on this wrapper doesn't silently destroy fields; the
    /// eventual merge-vs-replace semantics are a pending product decision.)
    /// Pass the full key/value set the bibliography editor supports — title,
    /// authors, year, container_title, etc.
    /// Backed by `PATCH /api/bibliography/document/{document_id}`.
    func patchBibliographyMetadata(
        forDocumentId documentId: String,
        metadata: [String: any Sendable]
    ) async throws -> Components.Schemas.MetadataResponse {
        let payload = Components.Schemas.MetadataPatchRequest.MetadataPayload(
            additionalProperties: try .init(unvalidatedValue: metadata)
        )
        let body = Components.Schemas.MetadataPatchRequest(metadata: payload)
        let response = try await client.api.patchMetadataApiBibliographyDocumentDocumentIdPatch(
            path: .init(documentId: documentId),
            body: .json(body)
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

    /// Trigger the bibliography extractor on a document — re-runs the
    /// LLM-backed metadata extraction and replaces extractor-emitted
    /// fields (user-edited fields are preserved per the backend's merge
    /// rule). Backed by
    /// `POST /api/bibliography/document/{document_id}/extract`.
    func runBibliographyExtractor(
        forDocumentId documentId: String
    ) async throws -> Components.Schemas.MetadataResponse {
        let response = try await client.api.runExtractorApiBibliographyDocumentDocumentIdExtractPost(
            path: .init(documentId: documentId),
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

    func exportBibliographyBib(documentIds: [String]) async throws -> String {
        let response = try await client.api.exportBibtexApiBibliographyExportBibPost(
            body: .json(.init(documentIds: documentIds))
        )
        switch response {
        case .ok(let okResponse):
            return try await String(collecting: okResponse.body.plainText, upTo: 1 << 24)
        case .unprocessableContent(let error):
            let detail = try? error.body.json
            throw ServiceError.validationError(detail?.detail?.description ?? "Validation error")
        case .undocumented(let code, _):
            throw ServiceError.unexpectedResponse(code)
        }
    }

    func importBibliography(
        text: String,
        format: String? = nil
    ) async throws -> Components.Schemas.FicheroServerApiRoutesCitationBibliographyImportResponse {
        let response = try await client.api.importBibliographyApiBibliographyImportPost(
            body: .json(.init(text: text, format: format))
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

    func resolveBibliography(
        doi: String? = nil,
        isbn: String? = nil,
        documentId: String? = nil
    ) async throws -> Components.Schemas.MetadataResponse {
        let response = try await client.api.resolveApiBibliographyResolvePost(
            query: .init(documentId: documentId),
            body: .json(.init(doi: doi, isbn: isbn))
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

    func renderDocumentCitation(
        documentId: String,
        style: String = "bibtex"
    ) async throws -> Components.Schemas.FicheroServerApiRoutesCitationRenderingCitationResponse {
        guard let stylePayload = Operations.CiteDocumentApiCitationsDocumentDocumentIdGet.Input.Query.StylePayload(
            rawValue: style)
        else {
            throw ServiceError.validationError("Unknown citation style: \(style)")
        }
        let response = try await client.api.citeDocumentApiCitationsDocumentDocumentIdGet(
            path: .init(documentId: documentId),
            query: .init(style: stylePayload)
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

    func documentBibtexCitation(documentId: String) async throws -> String {
        let response = try await client.api.citeDocumentBibtexApiCitationsDocumentDocumentIdBibGet(
            path: .init(documentId: documentId)
        )
        switch response {
        case .ok(let okResponse):
            return try await String(collecting: okResponse.body.plainText, upTo: 1 << 24)
        case .unprocessableContent(let error):
            let detail = try? error.body.json
            throw ServiceError.validationError(detail?.detail?.description ?? "Validation error")
        case .undocumented(let code, _):
            throw ServiceError.unexpectedResponse(code)
        }
    }

    func exportCitationsBibtex(documentIds: [String]) async throws -> String {
        let response = try await client.api.exportBibtexApiCitationsExportGet(query: .init(documentIds: documentIds))
        switch response {
        case .ok(let okResponse):
            return try await String(collecting: okResponse.body.plainText, upTo: 1 << 24)
        case .unprocessableContent(let error):
            let detail = try? error.body.json
            throw ServiceError.validationError(detail?.detail?.description ?? "Validation error")
        case .undocumented(let code, _):
            throw ServiceError.unexpectedResponse(code)
        }
    }

    func listReferences(limit: Int = 100, offset: Int = 0) async throws -> Components.Schemas.ReferenceListResponse {
        let response = try await client.api.listReferencesApiReferencesGet(query: .init(limit: limit, offset: offset))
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

    func getReference(_ referenceId: String) async throws -> Components.Schemas.ReferenceWithProvenanceResponse {
        let response = try await client.api.getReferenceApiReferencesReferenceIdGet(
            path: .init(referenceId: referenceId)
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

    func patchReference(
        _ referenceId: String,
        patch: Components.Schemas.ReferencePatchRequest
    ) async throws -> Components.Schemas.Reference {
        let response = try await client.api.patchReferenceApiReferencesReferenceIdPatch(
            path: .init(referenceId: referenceId),
            body: .json(patch)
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

    @discardableResult
    func deleteReference(
        _ referenceId: String
    ) async throws -> Components.Schemas.FicheroServerApiRoutesCitationReferencesDeletedResponse {
        let response = try await client.api.deleteReferenceApiReferencesReferenceIdDelete(
            path: .init(referenceId: referenceId)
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

    func listSources() async throws -> Components.Schemas.SourceListResponse {
        let response = try await client.api.listSourcesApiSourcesGet()
        switch response {
        case .ok(let okResponse):
            return try okResponse.body.json
        case .undocumented(let code, _):
            throw ServiceError.unexpectedResponse(code)
        }
    }

    func upsertSource(
        _ request: Components.Schemas.SourceUpsertRequest
    ) async throws -> Components.Schemas.SourceUpsertResponse {
        let response = try await client.api.upsertSourceApiSourcesPost(body: .json(request))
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

    func getSource(_ sourceId: String) async throws -> Components.Schemas.SourceUpsertResponse {
        let response = try await client.api.getSourceApiSourcesSourceIdGet(path: .init(sourceId: sourceId))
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

    func updateSource(
        _ sourceId: String,
        _ request: Components.Schemas.SourceUpsertRequest
    ) async throws -> Components.Schemas.SourceUpsertResponse {
        let response = try await client.api.updateSourceApiSourcesSourceIdPut(
            path: .init(sourceId: sourceId),
            body: .json(request)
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

    func deleteSource(_ sourceId: String) async throws {
        let response = try await client.api.deleteSourceApiSourcesSourceIdDelete(path: .init(sourceId: sourceId))
        switch response {
        case .noContent:
            return
        case .unprocessableContent(let error):
            let detail = try? error.body.json
            throw ServiceError.validationError(detail?.detail?.description ?? "Validation error")
        case .undocumented(let code, _):
            throw ServiceError.unexpectedResponse(code)
        }
    }
}
