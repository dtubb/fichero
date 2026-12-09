import FicheroAPIClient
import Foundation
import Observation
import OSLog

/// Observable domain store for a document's hermeneutic interpretations (#2009).
///
/// Document-scoped consumer of the generic change-stream substrate
/// (`ObservableDomainStore`). Owns the interpretations (hermeneutic statements)
/// the inspector's `DocumentInterpretationsSection` renders. An
/// `interpretation.*` event from any window (chat, another window, this one)
/// refreshes the affected scope in place, so a created/edited interpretation
/// shows up live everywhere.
///
/// **Scoping:** interpretations are document-scoped, so the backend
/// `interpretation.*` events (#2008) carry `document_ids`. A document-scoped
/// panel filters on `documentIds`; `ChangeEvent` has no `interpretation_ids`
/// field, so there is no cheap granular delete-by-id path — any
/// scope-matching event arms the debounced re-fetch (the same shape
/// `CitationStore`'s `inbound` collection relies on).
///
/// Wraps the EXISTING `EntityService.listDocumentInterpretations`
/// transport unchanged (iterate-never-replace): the same call the panel made
/// directly, now owned by the store so every window stays in sync.
@MainActor
@Observable
final class InterpretationStore: ObservableDomainStore {
    // ─── Published domain state (views read these directly) ───
    private(set) var items: [Components.Schemas.Interpretation] = []
    private(set) var frameworks: [Components.Schemas.InterpretiveFramework] = []
    private(set) var isLoading = false
    private(set) var isLoadingFrameworks = false
    private(set) var loadError: String?
    private(set) var frameworksError: String?

    /// The document whose interpretations are currently held.
    private(set) var currentDocumentId: String?

    // ─── Transport: the EXISTING generated wrapper, unchanged ───
    private let entityService: EntityService
    private let log = Logger(subsystem: "app.fichero.fichero", category: "InterpretationStore")

    let reloadDebouncer = ReloadDebouncer()

    init(entityService: EntityService) {
        self.entityService = entityService
    }

    // MARK: - Scope + load

    /// The document `items` were actually fetched for, set only on a SUCCESSFUL
    /// load (#4348) — see `ArtifactStore.loadedScope` for why this cannot be
    /// `currentDocumentId`, which is assigned before the await.
    private var loadedScope: String?

    /// Point the store at `documentId` and load its interpretations. Idempotent
    /// against an already-loaded identical scope unless `force` is set.
    func setScope(documentId: String, force: Bool = false) async {
        // Guards on the scope actually LOADED rather than `!items.isEmpty`: a
        // failed fetch may now legitimately leave rows in place, and a
        // non-empty list would otherwise be mistaken for a successful one.
        if !force, loadedScope == documentId { return }
        currentDocumentId = documentId
        await reload()
    }

    /// Re-fetch the current document scope (reconnect resync / post-event).
    func reload() async {
        guard let documentId = currentDocumentId else { return }
        isLoading = true
        loadError = nil
        defer { isLoading = false }
        do {
            items = try await entityService.listDocumentInterpretations(documentId: documentId)
            loadedScope = documentId
        } catch {
            switch StaleDataPolicy.onFailure(
                isCancellation: error.isCancellationError,
                loadedScope: loadedScope,
                requestedScope: documentId
            ) {
            case .ignore:
                // Superseded by a newer document selection — keep current state.
                return
            case .keepStale:
                // These interpretations are this document's, merely unrefreshed.
                break
            case .clear:
                items = []
                loadedScope = nil
            }
            loadError = error.localizedDescription
            log.error(
                "Interpretations fetch failed for \(documentId, privacy: .public): \(error.localizedDescription, privacy: .public)"
            )
        }
    }

    func loadFrameworks() async {
        guard frameworks.isEmpty else { return }
        isLoadingFrameworks = true
        frameworksError = nil
        defer { isLoadingFrameworks = false }
        do {
            frameworks = try await entityService.listFrameworks()
        } catch {
            if error.isCancellationError {
                // Superseded by closing the interpretation form.
                return
            }
            frameworksError = error.localizedDescription
        }
    }

    /// Appends the created interpretation in place (#4824) — the server's own
    /// list route (`GET /interpretations`, `hermeneutics.py:378-394`) issues
    /// no `ORDER BY`, so a fresh `reload()` would return storage/insertion
    /// order, oldest first; `DocumentInspectorNotes`' `DocumentInterpretations
    /// Section` renders `store.items` unsorted, so array position IS display
    /// position. `append` matches what a real reload would have produced;
    /// `insert(at: 0)` would not. Gated on `documentId` matching the current
    /// scope — the one real caller passes its own section's document id,
    /// which should always match, but this is defensive parity with
    /// `NoteStore.belongs`, not a proven-reachable bug.
    @discardableResult
    func create(
        frameworkId: String,
        documentId: String,
        act: Components.Schemas.InterpretiveActType,
        text: String,
        confidence: Double
    ) async throws -> Components.Schemas.Interpretation {
        let created = try await entityService.createInterpretation(
            frameworkId: frameworkId,
            documentId: documentId,
            act: act,
            interpretationText: text,
            confidence: confidence
        )
        if created.documentId == currentDocumentId {
            items.append(created)
        }
        return created
    }

    /// Splices the updated interpretation by index (#4824), mirroring
    /// `ClaimStore.patch`'s exact shape including its fallback: when the id
    /// is genuinely absent from the current list, fall back to a reload
    /// rather than silently dropping the result.
    @discardableResult
    func update(
        interpretationId: String,
        text: String,
        confidence: Double
    ) async throws -> Components.Schemas.Interpretation {
        let updated = try await entityService.updateInterpretation(
            interpretationId: interpretationId,
            interpretationText: text,
            confidence: confidence
        )
        if let id = updated.id, let index = items.firstIndex(where: { $0.id == id }) {
            items[index] = updated
        } else {
            await reload()
        }
        return updated
    }

    // MARK: - ObservableDomainStore

    nonisolated var changeDomain: String { "interpretation" }

    /// Apply one `interpretation.*` change event. A delete removes the named ids in place. A create or update
    /// fetches the document's interpretations restricted to the named ids and splices them in place (a row of
    /// another document does not come back). Frameworks are not derived from interpretation rows, so they stay as
    /// loaded. An event that names no id changes nothing.
    func apply(_ event: ChangeEvent) {
        guard let scope = currentDocumentId, !event.interpretationIds.isEmpty else { return }
        switch event.verb {
        case "deleted":
            let removed = Set(event.interpretationIds)
            items.removeAll { $0.id.map(removed.contains) ?? false }
        case "created", "updated":
            spliceNamedRows(event.interpretationIds, scope: scope)
        default:
            break
        }
    }

    /// Fetch the named rows in one request and put each into `items` in place; never reassigns the list.
    private func spliceNamedRows(_ ids: [String], scope: String) {
        Task { [weak self] in
            guard let self else { return }
            do {
                let rows = try await self.entityService.listDocumentInterpretations(documentId: scope, ids: ids)
                guard self.currentDocumentId == scope else { return }  // superseded by another selection
                for row in rows {
                    if let index = self.items.firstIndex(where: { $0.id == row.id }) {
                        self.items[index] = row
                    } else {
                        self.items.append(row)
                    }
                }
            } catch {
                self.log.error("Failed to fetch the interpretations a change event named: \(error.localizedDescription, privacy: .public)")
            }
        }
    }
}
