import FicheroAPIClient
import Foundation

extension ImportService {
    /// `POST /api/documents/import-batch` with the file's BYTES, under its own name (#3281): the engine cannot read
    /// a path on the phone. The same name, bytes and parent come back as the document already made (#7685).
    func uploadFileBytes(_ url: URL, parentId: String?) async throws -> Document {
        let data = try Data(contentsOf: url)
        let part = OpenAPIRuntime.MultipartPart(
            payload: Components.Schemas.Body_import_files_together_api_documents_import_batch_post.FilesPayload(
                body: OpenAPIRuntime.HTTPBody(data)
            ),
            filename: url.lastPathComponent
        )
        let response = try await client.longRunningAPI.importFilesTogetherApiDocumentsImportBatchPost(
            .init(query: .init(parentId: parentId), body: .multipartForm([.files(part)]))
        )
        switch response {
        case .ok(let okResponse):
            let body = try okResponse.body.json
            if let failure = body.failed?.additionalProperties.first {
                throw ImportServiceError.serverError("\(failure.key) did not import: \(failure.value)")
            }
            guard let first = body.documents.first else {
                throw ImportServiceError.serverError("The engine returned no document for \(url.lastPathComponent)")
            }
            return try convertToDocument(first)
        case .unprocessableContent(let error):
            let detail = try? error.body.json
            throw ImportServiceError.serverError(detail?.detail?.description ?? "Validation error")
        case .undocumented(let statusCode, let payload):
            throw await ImportServiceError.refused(statusCode, payload)
        }
    }

    /// The `POST /api/ingest/files` body for files dropped together: their paths, one set, in the drop's mode.
    /// Exposed static so a test can verify the request without a network call.
    static func makeSetIngestBody(
        urls: [URL],
        mode: IngestMode,
        parentId: String?,
        extractText: Bool?,
        autoEmbed: Bool?
    ) -> Operations.IngestFilesApiIngestFilesPost.Input.Body {
        .json(.init(
            paths: urls.map(\.path),
            parentId: parentId,
            mode: mode == .copy ? .copy : (mode == .move ? .move : .link),
            extractText: extractText,
            autoEmbed: autoEmbed
        ))
    }

    /// Build the error thrown when EVERY file in a batch import failed —
    /// surfacing the per-file reasons, not one opaque "All imports failed"
    /// (#4068, prefer-raise-over-silent-fallback). The per-file descriptions
    /// ride in `NSLocalizedRecoverySuggestionErrorKey` (the alert's
    /// informative text) and the first underlying error in
    /// `NSUnderlyingErrorKey`, so the user can see WHICH files failed and WHY.
    /// Exposed static so a test can verify the shape without a live network.
    static func makeAllImportsFailedError(errors: [ImportError]) -> Error {
        let details = errors.map { error in
            "• \(error.url.lastPathComponent): \(error.error.localizedDescription)"
        }.joined(separator: "\n")
        return NSError(
            domain: "ImportService",
            code: -1,
            userInfo: [
                NSLocalizedDescriptionKey: "All \(errors.count) import(s) failed",
                NSLocalizedRecoverySuggestionErrorKey: details,
                NSUnderlyingErrorKey: errors.first?.error
                    ?? NSError(domain: "ImportService", code: -1)
            ]
        )
    }
}
