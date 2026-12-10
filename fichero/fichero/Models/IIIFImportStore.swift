import FicheroAPIClient
import Foundation
import Observation

/// Import from IIIF (#5671): a manifest or collection URL (https only) into a folder bound to it, by reference, as one
/// job in Activity; and a bound folder's Refresh. The engine reads, binds and refreshes (`POST /api/iiif/import`,
/// `POST /api/iiif/folders/{id}/refresh`, the `import-iiif` job); this store asks and says where the job is.
@MainActor
@Observable
final class IIIFImportStore {
    let client: FicheroClient
    /// The sidebar's spinner and error mark for the folder an add fills (#7066).
    let folderImports: FolderImportTracker

    /// The import sheet is open (File › Import from IIIF…).
    var isChoosing = false
    private(set) var isStarting = false
    /// The job the last import or refresh started, for Activity.
    private(set) var startedJobId: String?
    private(set) var refusal: String?
    /// An import that did not happen or did not finish: the address and why, in words (shown as an alert).
    var failure: IIIFImportFailure?
    /// Called when the engine has made the folder and started the job, so the library lists the folder at once.
    @ObservationIgnored var onStarted: (@MainActor () async -> Void)?

    init(client: FicheroClient, folderImports: FolderImportTracker = FolderImportTracker()) {
        self.client = client
        self.folderImports = folderImports
    }

    /// A pasted source as the engine takes it: an https URL; nil for anything else (an http URL, a word, a file).
    nonisolated static func source(from text: String) -> URL? {
        let trimmed = text.trimmingCharacters(in: .whitespacesAndNewlines)
        guard let url = URL(string: trimmed), url.scheme?.lowercased() == "https", let host = url.host,
              !host.isEmpty else { return nil }
        return url
    }

    /// Import the source into `folderId` (nil: the folder already bound to it, else a new one named after it).
    /// Returns whether the engine started the job.
    @discardableResult
    func importSource(_ url: URL, into folderId: String?) async -> Bool {
        refusal = nil
        isStarting = true
        defer { isStarting = false }
        do {
            let response = try await client.api.importFromIiifApiIiifImportPost(
                body: .json(.init(url: url.absoluteString, folderId: folderId))
            )
            switch response {
            case .ok(let success):
                let started = try success.body.json
                startedJobId = started.jobId
                watch(jobId: started.jobId, folderId: started.folderId, url: url.absoluteString)
                await onStarted?()
                return true
            case .unprocessableContent(let error):
                // The engine's sentence names the address and the reason.
                let detail = (try? error.body.json)?.detail?.description
                fail(url: url.absoluteString, reason: detail ?? "it is not a IIIF manifest or collection")
            case .undocumented(let code, let payload):
                fail(url: url.absoluteString,
                     reason: await EngineErrorDetail.message(from: payload) ?? "Fichero Server answered HTTP \(code)")
            }
        } catch {
            if error.isCancellationError { return false }
            fail(url: url.absoluteString, reason: error.localizedDescription)
        }
        return false
    }

    /// The folder shows a spinner from the engine's start answer until the job ends; a failed job keeps the row, marked,
    /// with the job's reason (#7066). The job's state is read from the same Activity route the Activity window uses.
    private static let unreadableLimit = 5

    private func fail(url: String, reason: String) {
        refusal = reason
        failure = IIIFImportFailure(url: url, reason: reason)
    }

    /// `url` is the pasted address of an import: a failed or stopped job then also raises the alert, and the library's
    /// folder list is read again as the job ends. A refresh passes nil.
    private func watch(jobId: String, folderId: String, url: String? = nil) {
        folderImports.begin(folderId: folderId)
        Task { [weak self, client, folderImports] in
            var unreadable = 0
            while !Task.isCancelled {
                // The job route failing again and again (job pruned, engine restarted, library closed): stop, say so.
                if unreadable >= Self.unreadableLimit {
                    folderImports.fail(folderId: folderId, reason: "Fichero lost track of this import.")
                    return
                }
                if let tree = try? await client.api.getJobTreeApiActivityJobsJobIdGet(path: .init(jobId: jobId)),
                   case .ok(let read) = tree, let job = try? read.body.json {
                    switch job.state {
                    case "done", "completed":
                        folderImports.finish(folderId: folderId)
                        await self?.onStarted?()
                        return
                    case "cancelled":
                        folderImports.finish(folderId: folderId)
                        if let url {
                            self?.failure = IIIFImportFailure(url: url, reason: "the import was stopped")
                        }
                        await self?.onStarted?()
                        return
                    case "failed":
                        let why = job.reason.flatMap { $0.isEmpty ? nil : $0 } ?? "The import failed."
                        folderImports.fail(folderId: folderId, reason: why)
                        if let url { self?.failure = IIIFImportFailure(url: url, reason: why) }
                        await self?.onStarted?()
                        return
                    default: unreadable = 0
                    }
                } else {
                    unreadable += 1
                }
                try? await Task.sleep(for: .seconds(2))
            }
        }
    }

    /// Read a bound folder's source again, as one job: what the institution added appears; nothing is made twice.
    @discardableResult
    func refresh(folderId: String) async -> Bool {
        refusal = nil
        isStarting = true
        defer { isStarting = false }
        do {
            let response = try await client.api.refreshIiifFolderApiIiifFoldersFolderIdRefreshPost(
                path: .init(folderId: folderId)
            )
            switch response {
            case .ok(let success):
                let started = try success.body.json
                startedJobId = started.jobId
                watch(jobId: started.jobId, folderId: started.folderId)
                return true
            case .unprocessableContent:
                refusal = "Fichero could not refresh this folder."
            case .undocumented(let code, let payload):
                refusal = await EngineErrorDetail.message(from: payload) ?? "Could not refresh (HTTP \(code))."
            }
        } catch {
            if error.isCancellationError { return false }
            refusal = "Could not refresh: \(error.localizedDescription)"
        }
        return false
    }
}

/// An import that failed: the address pasted and the reason.
struct IIIFImportFailure: Equatable, Identifiable {
    let url: String
    let reason: String
    var id: String { url + reason }
    var message: String { "Could not import \(url): \(reason)" }
}

/// What a folder bound to a IIIF source says about it (`metadata.iiif_source` and the refresh's counts), or nil for
/// a folder that is not bound.
struct IIIFFolderSource: Equatable {
    let url: String
    let canvases: Int?
    let withdrawn: Int?
    let refreshedAt: String?
    let rights: String?
    let importingDone: Int?
    let importingTotal: Int?
    let provider: String?

    static func of(_ document: Document) -> IIIFFolderSource? {
        guard document.docType == .folder,
              let url = document.metadata["iiif_source"]?.value as? String, !url.isEmpty else { return nil }
        let meta = document.metadata
        return IIIFFolderSource(
            url: url,
            canvases: meta["iiif_canvases"]?.value as? Int,
            withdrawn: meta["iiif_withdrawn"]?.value as? Int,
            refreshedAt: meta["iiif_refreshed_at"]?.value as? String,
            rights: meta["iiif_rights"]?.value as? String,
            importingDone: meta["iiif_importing_done"]?.value as? Int,
            importingTotal: meta["iiif_importing_total"]?.value as? Int,
            provider: meta["iiif_provider"]?.value as? String
        )
    }

    /// "Importing 40 of 320 pages", while the job runs (the engine clears the counts when it ends); nil otherwise.
    var importingSentence: String? {
        guard let importingTotal else { return nil }
        return "Importing \((importingDone ?? 0).formatted()) of \(importingTotal.formatted()) pages"
    }

    /// The tooltip: who provides it, else the source's host.
    var providerOrHost: String? { provider ?? URL(string: url)?.host }

    /// The counts in words: "1,204 pages; 3 no longer listed by the source".
    var countsSentence: String? {
        guard let canvases else { return nil }
        var words = canvases == 1 ? "1 page" : "\(canvases.formatted()) pages"
        if let withdrawn, withdrawn > 0 {
            words += "; \(withdrawn) no longer listed by the source, kept here"
        }
        return words
    }
}

extension LibraryManager.LibraryReference {
    /// The library's IIIF import store; the engine makes the folder before the job runs, so the library lists it
    /// at once, and again as the job ends.
    func makeIIIFStore() -> IIIFImportStore {
        let store = IIIFImportStore(client: ficheroClient, folderImports: importService.folderImports)
        store.onStarted = { [weak self] in await self?.documentStore.loadCollections() }
        return store
    }
}
