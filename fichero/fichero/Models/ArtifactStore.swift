import FicheroAPIClient
import Foundation
import Observation
import OSLog

/// Observable domain store for a document's artifacts (#1997).
///
/// Document-scoped consumer of the generic change-stream substrate
/// (`ObservableDomainStore`). A view sets the current document scope and reads
/// `items`; an `artifact.*` event from any window whose `document_ids` cover the
/// current scope refreshes the list in place — no manual reload. Mirrors
/// `DocumentStore+ChangeStream`'s structure: a `deleted` event drops the rows it
/// names; created and updated route through the debounced scope re-fetch.
///
/// Wraps the EXISTING `ArtifactService` transport unchanged (the
/// iterate-never-replace rule): the store owns *when* to fetch; the service
/// still owns *how*.
@MainActor
@Observable
final class ArtifactStore: ObservableDomainStore {
    // ─── Published domain state (views read these directly) ───
    private(set) var items: [Artifact] = []
    private(set) var isLoading = false
    private(set) var loadError: String?

    /// The document whose artifacts are currently held. `nil` until a view
    /// calls `setScope`. The granular `apply(_:)` filters events against it.
    private(set) var currentDocumentId: String?

    /// Whether the current scope includes descendant (page-child) artifacts. A
    /// parent PDF's extractor workflows write per-page outputs to its page
    /// children, so the Content tab loads with this true; the Artifacts tab
    /// loads strict per-document (false). Part of the scope so `reload()` and the
    /// idempotence check honor it (#3186).
    private(set) var currentIncludeDescendants = false

    // ─── Transport: the EXISTING generated wrapper, unchanged ───
    private let artifactService: ArtifactService
    private let log = Logger(subsystem: "app.fichero.fichero", category: "ArtifactStore")

    /// One shared trailing-reload debouncer (the #1973 beachball fix), supplied
    /// to the `ObservableDomainStore` extension's `scheduleReload()`.
    let reloadDebouncer = ReloadDebouncer()

    init(artifactService: ArtifactService) {
        self.artifactService = artifactService
    }

    // MARK: - Scope + load (the store, not the view, owns fetching)

    /// The scope `items` were actually fetched for, set only on a SUCCESSFUL
    /// load (#4348). Distinct from `currentDocumentId`, which is the scope being
    /// *asked* for and is assigned before the await — the gap between the two is
    /// exactly where stale rows would be mislabelled as the new document's.
    private var loadedScope: String?

    /// Identity of a scope for staleness purposes. `includeDescendants` is part
    /// of it because the same document yields a different row set either way.
    private static func scopeKey(documentId: String, includeDescendants: Bool) -> String {
        "\(documentId)|\(includeDescendants)"
    }

    /// Point the store at `documentId` and load its artifacts. Idempotent: a
    /// repeated set of the same already-loaded scope is a no-op unless `force`
    /// is set (reload button / post-mutation refresh).
    func setScope(documentId: String, includeDescendants: Bool = false, force: Bool = false) async {
        // A virtual page cursor is a page that is NOT imported as a document —
        // it has no artifacts by definition. Asking the engine 404'd once per
        // swipe on unprocessed PDFs (2026-08-11 console churn).
        if Document.isVirtualPageCursorId(documentId) {
            items = []
            currentDocumentId = documentId
            currentIncludeDescendants = includeDescendants
            loadedScope = Self.scopeKey(documentId: documentId, includeDescendants: includeDescendants)
            loadError = nil
            return
        }
        let scope = Self.scopeKey(documentId: documentId, includeDescendants: includeDescendants)
        // Guards on the scope actually LOADED, not on `!items.isEmpty`. Now that
        // a failed fetch can leave rows in place, "non-empty" no longer means
        // "loaded" — a scope whose fetch failed would never be retried (#4348).
        if !force, loadedScope == scope { return }
        currentDocumentId = documentId
        currentIncludeDescendants = includeDescendants
        await reload()
    }

    /// Re-fetch the current document scope (reconnect resync / post-event).
    func reload() async {
        guard let documentId = currentDocumentId else { return }
        let scope = Self.scopeKey(
            documentId: documentId, includeDescendants: currentIncludeDescendants
        )
        isLoading = true
        loadError = nil
        defer { isLoading = false }
        do {
            items = try await artifactService.getArtifacts(
                forDocumentId: documentId,
                forceRefresh: true,
                includeDescendants: currentIncludeDescendants
            )
            loadedScope = scope
            log.debug(
                "Loaded \(self.items.count, privacy: .public) artifacts for \(documentId, privacy: .public)"
            )
        } catch {
            switch StaleDataPolicy.onFailure(
                isCancellation: error.isCancellationError,
                loadedScope: loadedScope,
                requestedScope: scope
            ) {
            case .ignore:
                // Superseded by a newer document selection — keep current state.
                return
            case .keepStale:
                // The rows on screen are this document's, just not refreshed.
                // Showing them under the error banner is the honest report.
                break
            case .clear:
                items = []
                loadedScope = nil
            }
            loadError = "Couldn't load artifacts: \(error.localizedDescription)"
            log.error(
                "Failed to load artifacts for \(documentId, privacy: .public): \(error.localizedDescription, privacy: .public)"
            )
        }
    }

    /// Delete the given artifacts, splicing only the SUCCEEDED ids out of
    /// `items` in place (#4824 — no wholesale `reload()`). The store — not
    /// the view — owns the endpoint (observable-data-layer rule). Best-effort
    /// batch: a failure on one id is logged, the rest still attempt, and a
    /// failed id's row is left untouched by construction (it's never added to
    /// `succeededIds`). Each artifact is deleted under its OWN `documentId` (a
    /// long doc's artifacts hang off page children, not the scope doc).
    /// Returns the number that failed to delete.
    /// Why the last `delete` left something in place, in the engine's words; nil when everything went.
    private(set) var deleteRefusal: String?

    @discardableResult
    func delete(_ artifacts: [Artifact]) async -> Int {
        guard !artifacts.isEmpty else { return 0 }
        deleteRefusal = nil
        var failed = 0
        var succeededIds: Set<String> = []
        for artifact in artifacts {
            do {
                try await artifactService.deleteArtifact(
                    id: artifact.id,
                    documentId: artifact.documentId
                )
                succeededIds.insert(artifact.id)
            } catch {
                failed += 1
                // The engine's own reason, kept for the view to show (#5066): a converted result
                // that still holds what its page needs says which thing it still holds.
                deleteRefusal = deleteRefusal ?? error.localizedDescription
                log.error(
                    "Failed to delete artifact \(artifact.id, privacy: .public): \(error.localizedDescription, privacy: .public)"
                )
            }
        }
        items.removeAll { succeededIds.contains($0.id) }
        return failed
    }

    /// Update an artifact's content, then splice the fresh value into `items` in
    /// place — stable identity, no wholesale reload (the no-wholesale-list-re-
    /// render rule). The store, not the view, owns the endpoint (#3186 / #1863).
    /// Returns the updated artifact.
    @discardableResult
    func update(id: String, documentId: String, content: String) async throws -> Artifact {
        let updated = try await artifactService.updateArtifact(
            id: id,
            documentId: documentId,
            content: content
        )
        if let index = items.firstIndex(where: { $0.id == updated.id }) {
            items[index] = updated
        }
        return updated
    }

    // MARK: - ObservableDomainStore

    nonisolated var changeDomain: String { "artifact" }

    /// Apply one `artifact.*` change event. Every verb works on the rows the event names (`artifact_ids`),
    /// never on the scope: a `deleted` event drops those rows in place, whatever document they hang off (a
    /// page child's artifact shows under its parent's scope); a `created` or `updated` event fetches those rows
    /// in one request and splices them in place. A row the store does not hold is taken only when the event
    /// touches the current scope. An event that names no row changes nothing.
    func apply(_ event: ChangeEvent) {
        guard !event.artifactIds.isEmpty else { return }
        if event.verb == "deleted" {
            let gone = Set(event.artifactIds)
            items.removeAll { gone.contains($0.id) }
            return
        }
        guard event.verb == "created" || event.verb == "updated",
              let scope = currentDocumentId else { return }
        let held = Set(items.map(\.id))
        let inScope = event.documentIds.isEmpty || event.documentIds.contains(scope)
        let wanted = event.artifactIds.filter { held.contains($0) || inScope }
        spliceNamedRows(wanted, scope: scope)
    }

    /// Fetch the named rows in one request and put each into `items` in place: a held row is replaced at its
    /// index, a new row is appended. Never reassigns `items`.
    private func spliceNamedRows(_ ids: [String], scope: String) {
        guard !ids.isEmpty else { return }
        Task { [weak self] in
            guard let self else { return }
            do {
                let rows = try await self.artifactService.getArtifacts(ids: ids)
                guard self.currentDocumentId == scope else { return }  // superseded by another selection
                for row in rows {
                    if let index = self.items.firstIndex(where: { $0.id == row.id }) {
                        self.items[index] = row
                    } else {
                        self.items.append(row)
                    }
                }
            } catch {
                self.log.error("Failed to fetch the artifacts a change event named: \(error.localizedDescription, privacy: .public)")
            }
        }
    }
}
