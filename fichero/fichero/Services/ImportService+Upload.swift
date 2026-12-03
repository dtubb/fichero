import FicheroAPIClient
import Foundation
import OpenAPIRuntime

extension ImportService {
    /// Build the multipart body for the generated `POST /api/documents/import` upload.
    /// ponytail: exposed static helper so tests can verify filename/content
    ///          without a real network call or security-scoped URL.
    static func makeImportUploadBody(
        data: Data,
        filename: String
    ) -> Operations.ImportFileApiDocumentsImportPost.Input.Body {
        let part = OpenAPIRuntime.MultipartPart(
            payload: Components.Schemas.BodyImportFileApiDocumentsImportPost.FilePayload(
                body: OpenAPIRuntime.HTTPBody(data)
            ),
            filename: filename
        )
        return .multipartForm([.file(part)])
    }

    /// Build the full generated input for a single-file upload.
    static func makeImportUploadInput(
        data: Data,
        filename: String,
        parentId: String?
    ) -> Operations.ImportFileApiDocumentsImportPost.Input {
        .init(
            query: .init(parentId: parentId),
            body: makeImportUploadBody(data: data, filename: filename)
        )
    }

    /// Build the generated input for `POST /api/documents/import-batch`: one `files` part per file, each
    /// under its own name, which is what the engine pairs a layout file with its image by (#5220).
    static func makeImportBatchInput(
        files: [(data: Data, filename: String)],
        parentId: String?
    ) -> Operations.ImportFilesTogetherApiDocumentsImportBatchPost.Input {
        typealias Part = Components.Schemas.BodyImportFilesTogetherApiDocumentsImportBatchPost
        let parts = files.map { file in
            Part.files(.init(payload: .init(body: OpenAPIRuntime.HTTPBody(file.data)), filename: file.filename))
        }
        return .init(query: .init(parentId: parentId), body: .multipartForm(.init(parts)))
    }

    /// A copy drop of several files as ONE upload (#5220), so a layout file (ALTO, PAGE, hOCR, TEI, .box, a
    /// .txt beside its image) pairs with its image and becomes its pass, as a link or move drop does through
    /// `ingestFilesTogether`. A file that cannot be read, that the engine refused, or whose pass was not
    /// written comes back as that file's failure.
    func uploadFilesTogether(
        _ urls: [URL],
        parentId: String?
    ) async throws -> (documents: [Document], failures: [ImportError]) {
        var files: [(data: Data, filename: String)] = []
        var failures: [ImportError] = []
        for url in urls {
            let didStart = url.startAccessingSecurityScopedResource()
            defer { if didStart { url.stopAccessingSecurityScopedResource() } }
            do {
                // ponytail: the whole set is one request, each file memory-mapped. A set too large for one
                // request needs an upload that takes the set in parts under one task (#4579).
                files.append((try Data(contentsOf: url, options: .mappedIfSafe), url.lastPathComponent))
            } catch {
                failures.append(ImportError(url: url, error: error))
            }
        }
        guard !files.isEmpty else { return ([], failures) }
        let response = try await client.longRunningAPI.importFilesTogetherApiDocumentsImportBatchPost(
            Self.makeImportBatchInput(files: files, parentId: parentId)
        )
        switch response {
        case .ok(let okResponse):
            let body = try okResponse.body.json
            let byName = Dictionary(urls.map { ($0.lastPathComponent, $0) }, uniquingKeysWith: { first, _ in first })
            for (name, why) in body.failed?.additionalProperties ?? [:] {
                let url = byName[name] ?? URL(fileURLWithPath: name)
                failures.append(ImportError(url: url, error: ImportServiceError.serverError(why)))
            }
            for (name, why) in body.notImported?.additionalProperties ?? [:] {
                let reason = ImportServiceError.serverError("\(name) did not become a pass: \(why)")
                failures.append(ImportError(url: byName[name] ?? URL(fileURLWithPath: name), error: reason))
            }
            return (try body.documents.map { try convertToDocument($0) }, failures)
        case .unprocessableContent(let error):
            let detail = try? error.body.json
            throw ImportServiceError.serverError(detail?.detail?.description ?? "Validation error")
        case .undocumented(let statusCode, _):
            throw ImportServiceError.unexpectedResponse(statusCode)
        }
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
