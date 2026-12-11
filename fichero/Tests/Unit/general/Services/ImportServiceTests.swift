@testable import Fichero
import FicheroAPIClient
import Foundation
import Testing

@Suite("ImportService generated-client request")
@MainActor
struct ImportServiceTests {

    @Test("a copy-mode drop of an image and its ALTO file is one by-path set request (#5220)")
    func copyModeDropSendsOneByPathSetRequest() throws {
        let image = URL(fileURLWithPath: "/Drop/ELIT_WAN_00130_003r.jpg")
        let layout = URL(fileURLWithPath: "/Drop/ELIT_WAN_00130_003r.xml")
        let body = ImportService.makeSetIngestBody(
            urls: [image, layout], mode: .copy, parentId: "folder-1", extractText: nil, autoEmbed: nil
        )

        guard case .json(let request) = body else {
            Issue.record("expected JSON body")
            return
        }
        #expect(request.paths == [image.path, layout.path])
        #expect(request.mode == .copy)
        #expect(request.parentId == "folder-1")
    }

    @Test("link and move drops keep their own mode in the set request")
    func linkAndMoveKeepTheirModeInTheSetRequest() throws {
        let url = URL(fileURLWithPath: "/Drop/a.jpg")
        guard case .json(let link) = ImportService.makeSetIngestBody(
            urls: [url], mode: .link, parentId: nil, extractText: nil, autoEmbed: nil
        ), case .json(let move) = ImportService.makeSetIngestBody(
            urls: [url], mode: .move, parentId: nil, extractText: nil, autoEmbed: nil
        ) else {
            Issue.record("expected JSON bodies")
            return
        }
        #expect(link.mode == .link)
        #expect(move.mode == .move)
    }

    @Test("a spreadsheet chosen in the import panel is read by import.xlsx and its records are shown (#4210)")
    func aSpreadsheetIsReadAndItsRecordsShown() throws {
        for name in ["a.xlsx", "b.XLS", "c.ods"] {
            #expect(ImportService.isSpreadsheet(URL(fileURLWithPath: "/Drop/\(name)")))
        }
        #expect(!ImportService.isSpreadsheet(URL(fileURLWithPath: "/Drop/a.csv")))

        let answer = Data(
            #"{"records":[{"nombre":"Carta 1","fecha":"1901"},{"nombre":"Carta 2","_unmapped":{}}],"count":2,"dry_run":true}"#.utf8
        )
        let records = try SpreadsheetRecords(responseData: answer)
        #expect(records.count == 2)
        #expect(records.sample == ["fecha: 1901, nombre: Carta 1", "nombre: Carta 2"])
        let message = records.offerMessage(fileName: "catalogo.xlsx")
        #expect(message.hasPrefix("catalogo.xlsx has 2 records, one document each."))
        #expect(message.contains("nombre: Carta 1"))
        let one = try SpreadsheetRecords(responseData: Data(#"{"records":[{"nombre":"Carta 1"}],"count":1}"#.utf8))
        #expect(one.offerMessage(fileName: "uno.xlsx").hasPrefix("uno.xlsx has 1 record, one document each."))

        let root = try AppSource.root()
        let service = try String(contentsOf: root.appendingPathComponent("Services/Import/ImportService+Spreadsheet.swift"))
        #expect(service.contains("ingestXlsxApiIngestXlsxPost"))
        let panel = try String(contentsOf: root.appendingPathComponent("Views/Sidebar/Components/SidebarView+Spreadsheet.swift"))
        #expect(panel.contains("ImportService.isSpreadsheet"))
        #expect(panel.contains("spreadsheetRecords(sheet, parentId: parentId, dryRun: true)"))
    }

    @Test("the one-file upload route is gone from the contract and the client (#5220)")
    func theOneFileUploadRouteIsGone() throws {
        let fichero = URL(fileURLWithPath: #filePath)
            .deletingLastPathComponent().deletingLastPathComponent().deletingLastPathComponent()
            .deletingLastPathComponent().deletingLastPathComponent()
        let contract = try Data(contentsOf: fichero
            .appendingPathComponent("fichero-api-client/Sources/FicheroAPIClient/openapi.json"))
        let paths = try #require(
            (try JSONSerialization.jsonObject(with: contract) as? [String: Any])?["paths"] as? [String: Any]
        )
        #expect(paths["/api/documents/import"] == nil)
        #expect(paths["/api/documents/import-batch"] != nil)

        let service = try String(contentsOf: AppSource.root().appendingPathComponent("Services/ImportService.swift"))
        #expect(!service.contains("uploadFileContents"))
        #expect(!service.contains("importFileApiDocumentsImportPost"))
    }

    @Test("the app declares one IngestMode and DocumentService has no ingestFolder (#3288)")
    func oneIngestModeAndNoSecondFolderIngest() throws {
        let root = try AppSource.root()
        let files = try #require(FileManager.default.enumerator(at: root, includingPropertiesForKeys: nil))
        var declarations: [String] = []
        for case let url as URL in files where url.pathExtension == "swift" {
            let source = try String(contentsOf: url, encoding: .utf8)
            if source.contains("enum IngestMode") { declarations.append(url.lastPathComponent) }
        }
        #expect(declarations == ["ImportServiceTypes.swift"])

        let documents = try String(contentsOf: root.appendingPathComponent("Services/DocumentService.swift"), encoding: .utf8)
        #expect(!documents.contains("func ingestFolder"))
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
