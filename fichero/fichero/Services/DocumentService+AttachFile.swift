//  DocumentService+AttachFile.swift
//  Fichero
//
//  A file for a record that exists, or a new file for the record's old one (#9374,
//  `importer.attach-file`). The record keeps its id, so its name, metadata, note and links stay;
//  importing the file as a second record and linking `copy_of` is not this.

import FicheroAPIClient
import Foundation
import OpenAPIRuntime

extension DocumentService {
    /// `POST /api/documents/{doc_id}/file`: the engine copies the bytes into the library and, for a PDF,
    /// makes the pages from them. The answer names the audit row ⌘Z takes back (`FileAttached.registerUndo`).
    func attachFile(
        documentId: String, data: Data, filename: String
    ) async throws -> Components.Schemas.FileAttached {
        let part = OpenAPIRuntime.MultipartPart(
            payload: Components.Schemas.BodyAttachDocumentFileApiDocumentsDocIdFilePost.FilePayload(
                body: OpenAPIRuntime.HTTPBody(data)
            ),
            filename: filename
        )
        let response = try await client.longRunningAPI.attachDocumentFileApiDocumentsDocIdFilePost(
            .init(path: .init(docId: documentId), body: .multipartForm([.file(part)]))
        )
        switch response {
        case .ok(let okResponse):
            return try okResponse.body.json
        case .unprocessableContent(let error):
            let detail = try? error.body.json
            throw DocumentServiceError.serverError(detail?.detail?.description ?? "Validation error")
        case .undocumented(let statusCode, let payload):
            let words = await EngineErrorDetail.message(from: payload)
            throw DocumentServiceError.serverError(words ?? "Fichero Server answered \(statusCode).")
        }
    }
}

extension Components.Schemas.FileAttached {
    /// ⌘Z for this change, by the audit row the engine wrote (`undo.one-path`): the record's old file comes back.
    @MainActor
    @discardableResult
    func registerUndo(
        named name: String = "Attach File", service: (any UndoSetEngine)?, steps: WindowSteps?,
        afterChange: @escaping @MainActor () async -> Void = {}
    ) -> ActionUndo.Handle? {
        UndoableChange.register(
            [auditId].compactMap { $0 }, named: name, service: service, steps: steps, afterEach: afterChange
        )
    }
}
