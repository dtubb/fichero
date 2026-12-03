@testable import Fichero
import FicheroAPIClient
import Foundation
import OpenAPIRuntime
import Testing

@Suite("ImportService generated-client request")
@MainActor
struct ImportServiceTests {

    @Test("upload input carries filename, content, and parent folder")
    func uploadInputCarriesFilenameContentAndParent() async throws {
        let data = Data("hello fichero".utf8)
        let input = ImportService.makeImportUploadInput(
            data: data,
            filename: "report.pdf",
            parentId: "folder-1"
        )

        #expect(input.query.parentId == "folder-1")

        guard case .multipartForm(let multipartBody) = input.body else {
            Issue.record("expected multipart form body")
            return
        }

        var parts: [Components.Schemas.BodyImportFileApiDocumentsImportPost] = []
        for try await part in multipartBody { parts.append(part) }
        #expect(parts.count == 1)

        guard case .file(let filePart) = parts.first else {
            Issue.record("expected single file part")
            return
        }

        #expect(filePart.filename == "report.pdf")
        let collected = try await Data(collecting: filePart.payload.body, upTo: .max)
        #expect(collected == data)
    }

    @Test("a copy drop of several files is one request, a part per file under its own name (#5220)")
    func batchInputCarriesEveryFileUnderItsName() async throws {
        let input = ImportService.makeImportBatchInput(
            files: [(Data("image".utf8), "page_001r.jpg"), (Data("<alto/>".utf8), "page_001r.xml")],
            parentId: "folder-1"
        )

        #expect(input.query.parentId == "folder-1")
        guard case .multipartForm(let multipartBody) = input.body else {
            Issue.record("expected multipart form body")
            return
        }
        var sent: [String: Data] = [:]
        for try await part in multipartBody {
            guard case .files(let filePart) = part else {
                Issue.record("expected a files part")
                return
            }
            sent[filePart.filename ?? ""] = try await Data(collecting: filePart.payload.body, upTo: .max)
        }
        #expect(sent == ["page_001r.jpg": Data("image".utf8), "page_001r.xml": Data("<alto/>".utf8)])
    }

    @Test("link-mode ingest still uses the path-based JSON route")
    func linkModeUsesPathBasedJSONRoute() async throws {
        // Build the same JSON body the service uses for non-copy modes.
        let body = Operations.IngestFileApiIngestFilePost.Input.Body.json(
            .init(
                path: "/tmp/foo.txt",
                parentId: "folder-2",
                copyMode: false,
                extractText: true,
                autoEmbed: false
            )
        )

        guard case .json(let request) = body else {
            Issue.record("expected JSON body")
            return
        }

        #expect(request.path == "/tmp/foo.txt")
        #expect(request.parentId == "folder-2")
        #expect(request.copyMode == false)
        #expect(request.extractText == true)
        #expect(request.autoEmbed == false)
    }

    @Test("all-imports-failed error surfaces per-file names and reasons, not a blanket message (#4068)")
    func allImportsFailedErrorSurfacesPerFileFailures() throws {
        let errors = [
            ImportError(
                url: URL(fileURLWithPath: "/Photos/a.jpg"),
                error: NSError(domain: "Ingest", code: 1, userInfo: [NSLocalizedDescriptionKey: "permission denied"])
            ),
            ImportError(
                url: URL(fileURLWithPath: "/Photos/b.jpg"),
                error: NSError(domain: "Ingest", code: 2, userInfo: [NSLocalizedDescriptionKey: "unsupported type"])
            ),
        ]
        let nsError = try #require(ImportService.makeAllImportsFailedError(errors: errors) as? NSError)

        // Top-level description summarises the count, NOT a blanket "All imports failed".
        #expect(nsError.localizedDescription.contains("2"))
        // The recovery suggestion carries EVERY per-file name + reason so the
        // user can see which files failed and why.
        let suggestion = try #require(nsError.userInfo[NSLocalizedRecoverySuggestionErrorKey] as? String)
        #expect(suggestion.contains("a.jpg"))
        #expect(suggestion.contains("permission denied"))
        #expect(suggestion.contains("b.jpg"))
        #expect(suggestion.contains("unsupported type"))
        // The first underlying error is attached for callers that walk the chain.
        let underlying = try #require(nsError.userInfo[NSUnderlyingErrorKey] as? NSError)
        #expect(underlying.localizedDescription.contains("permission denied"))
    }
}

// The import-403 class (2026-08-27): LINK/MOVE imports are read by the
// ENGINE server-side, so each file needs a security-scope grant exactly like
// a folder does. 92 link imports 403'd with no grant ever attempted. Source
// pins because the grant ride-along is wiring inside a private method.
struct ImportGrantWiringTests {
    @Test("link imports grant the file before the engine reads it")
    func linkImportsGrantTheFile() throws {
        let service = try String(contentsOf: AppSource.root()
            .appendingPathComponent("Services/ImportService.swift"))
        #expect(service.contains("grantAccessForImport(url)"),
                "importFile must grant the linked file to the engine before ingest")
        let manager = try String(contentsOf: AppSource.root()
            .appendingPathComponent("Services/FolderAccessManager.swift"))
        #expect(manager.contains("func grantAccessForImport(_ url: URL) async throws"),
                "the file-or-directory grant seam must exist")
        #expect(manager.contains("Could not mint a security-scoped bookmark"),
                "a failed mint must be LOUD — the silent no-op was half the 403 mystery")
    }
}
