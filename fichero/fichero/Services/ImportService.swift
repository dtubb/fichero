import FicheroAPIClient
import Foundation
import Observation
import OpenAPIRuntime
import OSLog
import UniformTypeIdentifiers

private let logger = Logger(subsystem: "app.fichero.fichero", category: "ImportService")

/// ImportService using the generated OpenAPI client.
/// Handles file and folder import operations.
/// Note: Folder imports are async - they return a task that must be polled for completion.
@MainActor
@Observable
class ImportService {
    // MARK: - Published State

    var isImporting: Bool = false
    var importProgress: ImportProgress?
    var lastError: ImportError?
    var currentTask: IngestTask?

    /// The folders imports are filling, for the sidebar rows (#7066).
    let folderImports = FolderImportTracker()

    /// The live folder-import status, republished on every poll — nil when
    /// nothing is importing. The progress surfaces observe THIS rather than
    /// polling themselves, so the Activity window and the toolbar island always
    /// show the same numbers (#4203).
    var activeIngest: IngestTaskStatus?

    /// Display name of the library the active import is filling. The user's first
    /// question on seeing an import is WHICH library it's going into, and with
    /// several open the path alone doesn't answer that.
    var activeIngestLibraryName: String?

    /// Internal, not private, so `ImportService+Ingest.swift` can reach it.
    /// Swift has no extension-scoped access level: an extension in another file
    /// is a different file, so `private` hides this from the type's own folder
    /// -ingest half. Widened deliberately as part of the #4208 split rather than
    /// duplicating the client or threading it through every call.
    let client: FicheroClient

    /// How many per-file failures the client keeps from a task's failure list.
    /// The engine's list grows for the life of the import; the UI shows a
    /// handful and the exact total comes from `failed`, so retaining more would
    /// cost memory and republish churn for something never rendered (#4203).
    static let retainedFailureLimit = 50

    init(ficheroClient: FicheroClient) {
        self.client = ficheroClient
    }

    convenience init(apiClient: APIClient) {
        // Share the library's own client (a reference type), never a new one on the app-wide host: a library pinned to
        // a paired Mac keeps dialling that Mac (`sharing.guest.library-pinned-to-its-host`, #6360).
        self.init(ficheroClient: apiClient.client)
    }

    // MARK: - Import Files

    /// Import multiple files from URLs
    /// For folders, this starts an async task and polls until completion
    ///
    /// `extractText`/`autoEmbed` are `nil` by default and OMITTED from the
    /// request, so the engine's documented defaults apply (#3276). They used to
    /// default to `false` here, which silently overrode the backend's `True` on
    /// every drag-drop and menu import — the engine chose `True` precisely to
    /// avoid the first-run "search returns nothing because nothing is indexed"
    /// trap, and the app was re-deciding it four layers away with no UI saying
    /// so. A caller that genuinely wants indexing off now has to say `false`.
    func importFiles(
        _ urls: [URL],
        mode: IngestMode = .link,
        parentId: String? = nil,
        extractText: Bool? = nil,
        autoEmbed: Bool? = nil,
        onProgress: ((Int, Int) -> Void)? = nil
    ) async throws -> ImportOutcome {
        isImporting = true
        ImportActivityGauge.shared.begin()
        defer {
            isImporting = false
            ImportActivityGauge.shared.end()
        }

        var imported: [Document] = []
        var errors: [ImportError] = []

        logger.info("Starting import of \(urls.count) files")

        // #5220: loose files dropped TOGETHER go to the engine as ONE set, so a layout file (ALTO, PAGE,
        // hOCR, TEI, .box, a .txt beside its image) pairs with its image and becomes its pass -- one at a
        // time the engine never saw them together and every .xml landed as a document beside its image.
        // Link and move hand the engine the paths; a copy drop uploads the set in one request (`uploadFilesTogether`).
        var perItem = urls
        let looseFiles = urls.filter { !Self.isDirectory($0) }
        if looseFiles.count >= 2 {
            do {
                let batch = mode == .copy
                    ? try await uploadFilesTogether(looseFiles, parentId: parentId)
                    : try await ingestFilesTogether(
                        looseFiles, mode: mode, parentId: parentId, extractText: extractText, autoEmbed: autoEmbed
                    )
                imported += batch.documents
                errors += batch.failures
                perItem = urls.filter { Self.isDirectory($0) }
            } catch {
                if error.isCancellationError { throw error }
                logger.error("Batch import of \(looseFiles.count) files failed: \(error.localizedDescription)")
                errors += looseFiles.map { ImportError(url: $0, error: error) }
                perItem = urls.filter { Self.isDirectory($0) }
            }
        }

        for (index, url) in perItem.enumerated() {
            do {
                // Update progress
                onProgress?(index + 1, urls.count)
                importProgress = ImportProgress(
                    current: index + 1,
                    total: urls.count,
                    currentFile: url.lastPathComponent
                )

                // A folder is imported as a folder, never as one file (`isDirectory`).
                if Self.isDirectory(url) {
                    try await importFolderGrantingAccess(
                        url,
                        mode: mode,
                        parentId: parentId,
                        extractText: extractText,
                        autoEmbed: autoEmbed
                    )
                } else {
                    // Import single file (synchronous)
                    let doc = try await importFile(
                        url,
                        mode: mode,
                        parentId: parentId,
                        extractText: extractText,
                        autoEmbed: autoEmbed
                    )
                    imported.append(doc)
                    logger.info("Successfully imported: \(url.lastPathComponent)")
                }

            } catch {
                // A cancelled import (task torn down / user aborted) is not a
                // per-file failure — abort the whole batch cleanly rather than
                // logging it and collecting it as an error.
                if error.isCancellationError { throw error }
                logger.error("Failed to import \(url.lastPathComponent): \(error.localizedDescription)")
                errors.append(ImportError(url: url, error: error))
            }
        }

        importProgress = nil
        currentTask = nil

        try recordImportErrors(errors, imported: imported, urls: urls)

        logger.info("Import completed: \(imported.count) successful, \(errors.count) failed")
        // Failures ride back with the successes (#3276). Returning a bare
        // [Document] made the partial case indistinguishable from a clean one
        // at every call site, and the only record of it — `lastError` — was
        // read by no view.
        return ImportOutcome(
            documents: imported, failures: errors, attempted: urls.count,
            pagesWithoutImage: ImportOutcome.pagesWithoutImage(in: imported)
        )
    }

    /// Whether a chosen URL is a folder. Read with the URL's own security-scoped access started: a folder picked in
    /// the sandbox reads as not existing before it, and was then recorded as one file ("Is a directory",
    /// 2026-10-11). The URL's own directory flag answers when the file system cannot.
    nonisolated static func isDirectory(_ url: URL) -> Bool {
        let didStart = url.startAccessingSecurityScopedResource()
        defer { if didStart { url.stopAccessingSecurityScopedResource() } }
        if let flag = try? url.resourceValues(forKeys: [.isDirectoryKey]).isDirectory { return flag }
        var isDirectory: ObjCBool = false
        if FileManager.default.fileExists(atPath: url.path, isDirectory: &isDirectory) { return isDirectory.boolValue }
        return url.hasDirectoryPath
    }

    /// `POST /api/ingest/files` (#5220): the dropped files as ONE set, each parent folder granted first (the
    /// engine reads them in place). A layout file the engine could not pair or import comes back by name and
    /// is reported as that file's failure, never dropped silently.
    private func ingestFilesTogether(
        _ urls: [URL],
        mode: IngestMode,
        parentId: String?,
        extractText: Bool?,
        autoEmbed: Bool?
    ) async throws -> (documents: [Document], failures: [ImportError]) {
        for url in urls { try? await FolderAccessManager.shared.grantAccessForImport(url) }
        // `longRunningAPI`: an online-only Box or iCloud file comes down first, within the engine's own bound
        // (#6248); the 60-second request deadline failed it while it downloaded.
        let response = try await client.longRunningAPI.ingestFilesApiIngestFilesPost(
            body: .json(.init(
                paths: urls.map(\.path),
                parentId: parentId,
                mode: mode == .move ? .move : .link,
                extractText: extractText,
                autoEmbed: autoEmbed
            ))
        )
        switch response {
        case .ok(let okResponse):
            let body = try okResponse.body.json
            let documents = try body.documents.map { try convertToDocument($0) }
            let byName = Dictionary(urls.map { ($0.lastPathComponent, $0) }, uniquingKeysWith: { first, _ in first })
            let reasons = (body.notImported?.additionalProperties ?? [:])
            let failures = reasons.map { name, why in
                ImportError(
                    url: byName[name] ?? URL(fileURLWithPath: name),
                    error: ImportServiceError.serverError("\(name) did not become a pass: \(why)")
                )
            }
            if let passes = body.importedAsPasses, !passes.isEmpty {
                logger.info("Paired as passes: \(passes.joined(separator: ", "))")
            }
            return (documents, failures)
        case .unprocessableContent(let error):
            let detail = try? error.body.json
            throw ImportServiceError.serverError(detail?.detail?.description ?? "Validation error")
        case .undocumented(let statusCode, _):
            throw ImportServiceError.unexpectedResponse(statusCode)
        }
    }

    /// A folder import needs the sandboxed engine granted access BEFORE the
    /// ingest request reads it, and the grant must be awaited (#3773). Only
    /// document ids come back, not documents, so nothing is returned — the
    /// caller fetches what it needs.
    private func importFolderGrantingAccess(
        _ url: URL,
        mode: IngestMode,
        parentId: String?,
        extractText: Bool?,
        autoEmbed: Bool?
    ) async throws {
        logger.info("Detected folder: \(url.lastPathComponent), using async folder import")
        let documentIds = try await FolderAccessManager.grantThenEngineWork(
            grant: { try await FolderAccessManager.shared.saveBookmarkIfDirectory(url) },
            engineWork: {
                try await importFolderAndWait(
                    url,
                    mode: mode,
                    parentId: parentId,
                    recursive: true,
                    extractText: extractText,
                    autoEmbed: autoEmbed
                )
            }
        )
        logger.info("Successfully imported folder with \(documentIds.count) documents: \(url.lastPathComponent)")
    }

    /// Record what failed, and throw only when NOTHING imported. A partial
    /// batch still returns its successes.
    private func recordImportErrors(
        _ errors: [ImportError],
        imported: [Document],
        urls: [URL]
    ) throws {
        guard !errors.isEmpty else { return }
        lastError = errors.first
        logger.warning("Import completed with \(errors.count) errors")
        guard imported.isEmpty else { return }
        // Surface EVERY per-file failure, not one opaque "All imports
        // failed" — the previous blanket NSError discarded the
        // collected `errors` and left the user with no idea which files
        // failed or why (#4068, prefer-raise-over-silent-fallback).
        throw ImportError(
            url: urls.first ?? URL(fileURLWithPath: ""),
            error: Self.makeAllImportsFailedError(errors: errors)
        )
    }

    /// Import a single file (synchronous - returns document immediately).
    /// `POST /api/ingest/file` for link/move; `POST /api/documents/import`
    /// for copy, which uploads the bytes instead of pointing at a path.
    private func importFile(
        _ url: URL,
        mode: IngestMode,
        parentId: String?,
        extractText: Bool?,
        autoEmbed: Bool?
    ) async throws -> Document {
        // Enable security-scoped access in sandboxed builds; non-sandboxed builds
        // return false but the URL remains accessible via normal file I/O.
        let didStartAccess = url.startAccessingSecurityScopedResource()
        defer {
            if didStartAccess { url.stopAccessingSecurityScopedResource() }
        }

        if mode == .copy {
            return try convertToDocument(try await uploadFileContents(url, parentId: parentId))
        }

        // LINK/MOVE: the ENGINE reads this path server-side, so it needs a
        // grant exactly like a folder does (2026-08-27: 92 link imports
        // 403'd "outside every allowed root" with no grant ever attempted —
        // only directories were granted). try?: a failed grant already logs
        // loudly, and the engine's own 403 is the honest surface for it.
        try? await FolderAccessManager.shared.grantAccessForImport(url)
        return try await ingestFileInPlace(
            url,
            mode: mode,
            parentId: parentId,
            extractText: extractText,
            autoEmbed: autoEmbed
        )
    }

    /// `.copy`: the app reads the file data and uploads it via multipart — the
    /// engine never reads `url.path`, so no engine security-scoped grant is
    /// needed (the caller's app-side `startAccessing` is enough).
    private func uploadFileContents(
        _ url: URL,
        parentId: String?
    ) async throws -> Components.Schemas.Document {
        let fileData = try Data(contentsOf: url)
        // `longRunningAPI`, not `api`: an ingest's duration scales with the
        // document, not with server health, so the 60-second whole-request
        // deadline on `api` is the wrong bound for it. A 50-page scan took 61s
        // and the app reported "All 1 import(s) failed" for an import the engine
        // then completed (2026-08-04).
        let response = try await client.longRunningAPI.importFileApiDocumentsImportPost(
            Self.makeImportUploadInput(
                data: fileData,
                filename: url.lastPathComponent,
                parentId: parentId
            )
        )
        switch response {
        case .ok(let okResponse):
            return try okResponse.body.json
        case .unprocessableContent(let error):
            let detail = try? error.body.json
            throw ImportServiceError.serverError(detail?.detail?.description ?? "Validation error")
        case .undocumented(let statusCode, _):
            throw ImportServiceError.unexpectedResponse(statusCode)
        }
    }
}

// MARK: - Ingesting a file in place

@MainActor extension ImportService {
    private func ingestFileInPlace(
        _ url: URL,
        mode: IngestMode,
        parentId: String?,
        extractText: Bool?,
        autoEmbed: Bool?
    ) async throws -> Document {
        // .link / .move: the engine reads (and for .move, deletes) the file
        // at `url.path`. The sandboxed engine (App Store build) cannot read
        // a path the Powerbox granted to the APP — that grant is
        // process-local and not inherited by the child engine. Mint a
        // security-scoped bookmark for the file's PARENT directory and hand
        // it to the running engine BEFORE the ingest call, mirroring the
        // folder seam (`grantThenEngineWork` / `saveBookmarkIfDirectory`,
        // #3773). Without it a single-file image drag from Finder errors
        // "All imports failed" in the sandboxed release build (#4068). For
        // .move the parent grant also authorises the delete (move = copy +
        // unlink, the unlink needs write access to the parent).
        //
        // `saveBookmarkIfDirectory` is a no-op for paths the engine can
        // already reach (non-sandboxed DMG build, transient temp paths the
        // app owns) and throws when a live grant is refused — the caller
        // surfaces the failure rather than letting the ingest race the
        // grant and fail with an inscrutable permission error.
        let parent = url.deletingLastPathComponent()
        return try await FolderAccessManager.grantThenEngineWork(
            grant: { try await FolderAccessManager.shared.saveBookmarkIfDirectory(parent) },
            engineWork: {
                // `longRunningAPI`, as above: a cloud placeholder downloads before it imports (#6248).
                let response = try await self.client.longRunningAPI.ingestFileApiIngestFilePost(
                    body: .json(.init(
                        path: url.path,
                        parentId: parentId,
                        copyMode: mode == .copy,
                        // Send the explicit ingest mode so .move is honoured instead of
                        // silently resolving to link (#3270 — data-loss: original never
                        // moved, library links to a file the user then deletes). Mapped
                        // by CASE to the generated lowercase enum, NOT `rawValue` (which
                        // is uppercase "MOVE" and would 422 the backend's
                        // Literal["link","copy","move"], the #3288 trap).
                        mode: mode == .copy ? .copy : (mode == .move ? .move : .link),
                        extractText: extractText,
                        autoEmbed: autoEmbed
                    ))
                )
                switch response {
                case .ok(let okResponse):
                    return try self.convertToDocument(try okResponse.body.json)
                case .unprocessableContent(let error):
                    let detail = try? error.body.json
                    throw ImportServiceError.serverError(detail?.detail?.description ?? "Validation error")
                case .undocumented(let statusCode, _):
                    throw ImportServiceError.unexpectedResponse(statusCode)
                }
            }
        )
    }

}

/// App-wide count of imports in flight, across every library's ImportService
/// (2026-08-09). Exists for ONE reader: the backend heartbeat, which must not
/// declare a BUSY engine dead — heavy ingest starves the engine's event loop,
/// probes exceed their deadline, and the #4064 supervisor SIGKILLed the very
/// import it was guarding (Daniel's book, twice). MainActor like everything
/// around it; a simple counter, no observation.
@MainActor
final class ImportActivityGauge {
    static let shared = ImportActivityGauge()
    private(set) var inFlight = 0

    func begin() { inFlight += 1 }
    func end() { inFlight = max(0, inFlight - 1) }
}

extension ImportService {
    /// Poll BACKOFF (2026-08-09 storm): 2 polls/s against an engine busy
    /// ingesting stole loop time from the ingest itself (dozens of
    /// /ingest/status hits per 11s window, live log). Quiet polls double the
    /// interval up to 4s; any visible progress snaps it back to the base so
    /// an active import still tracks closely. Consumed by
    /// `importFolderAndWait` (ImportService+Ingest.swift).
    struct IngestPollPacer {
        let base: TimeInterval
        private(set) var interval: TimeInterval
        private var lastMark = -1.0

        init(base: TimeInterval) {
            self.base = base
            interval = base
        }

        mutating func record(progress: Double?) {
            let mark = progress ?? -1.0
            if mark != lastMark {
                lastMark = mark
                interval = base
            } else {
                interval = min(4.0, interval * 2)
            }
        }
    }
}
