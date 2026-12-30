import FicheroAPIClient
import Foundation
import Observation
import OSLog

/// Observable domain store for a document's extracted bibliography (#1999).
///
/// Consumer of the generic change-stream substrate (`ObservableDomainStore`)
/// backing the inspector's `DocumentBibliographyPanel`. Owns the document's own
/// reference (`selfRef`) plus the scholarly references it cites, loaded from
/// `GET /api/documents/{id}/citations`.
///
/// **Scoping caveat:** references are *library-wide* bibliography rows, and the
/// backend `reference.*` events carry only `reference_ids` — no `document_ids`.
/// A document-scoped panel therefore can't tell from the event alone whether an
/// edited reference appears in *this* document's bibliography, so any
/// `reference.*` event refreshes the current scope (debounced). A delete with
/// known `reference_ids` is removed in place first.
///
/// Wraps the EXISTING `EntityService.listDocumentCitations` transport
/// unchanged (iterate-never-replace).
@MainActor
@Observable
final class ReferenceStore: ObservableDomainStore {
    // ─── Published domain state (views read these directly) ───
    private(set) var references: [Components.Schemas.Reference] = []
    private(set) var selfRef: Components.Schemas.Reference?
    private(set) var isLoading = false
    private(set) var loadError: String?

    /// The document whose bibliography is currently held.
    private(set) var currentDocumentId: String?

    // ─── Transport: the EXISTING generated wrapper, unchanged ───
    private let entityService: EntityService
    private let log = Logger(subsystem: "app.fichero.fichero", category: "ReferenceStore")

    let reloadDebouncer = ReloadDebouncer()

    init(entityService: EntityService) {
        self.entityService = entityService
    }

    // MARK: - Scope + load

    /// Point the store at `documentId` and load its bibliography. Idempotent
    /// against an already-populated identical scope unless `force` is set.
    func setScope(documentId: String, force: Bool = false) async {
        if !force, currentDocumentId == documentId, !(references.isEmpty && selfRef == nil) {
            return
        }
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
            let resp = try await entityService.listDocumentCitations(documentId: documentId)
            selfRef = resp._self
            references = resp.references
        } catch {
            if error.isCancellationError {
                // Superseded by a newer document selection — keep current state.
                return
            }
            loadError = error.localizedDescription
            log.error(
                "Bibliography fetch failed for \(documentId, privacy: .public): \(error.localizedDescription, privacy: .public)"
            )
        }
    }

    // MARK: - Mutations (#3258)

    /// Delete a bibliography reference. The backend delete is undoable and
    /// 409-guarded; the `reference.deleted` change event removes the row via
    /// `apply`, but we also drop it locally so the UI updates immediately even
    /// before the event round-trips. Throws on transport/permission failure so
    /// the caller can surface it.
    func deleteReference(_ referenceId: String) async throws {
        try await entityService.deleteReference(referenceId)
        references.removeAll { $0.id == referenceId }
        if selfRef?.id == referenceId { selfRef = nil }
    }

    /// Run the bibliography extractor over the current document. The extractor
    /// writes `reference.*` rows, which `apply` picks up from the change
    /// stream; this re-reads only the document's own reference (`selfRef`).
    func runExtractor() async throws {
        guard let documentId = currentDocumentId else { return }
        _ = try await entityService.runBibliographyExtractor(forDocumentId: documentId)
        try await refetchSelfRef()
    }

    /// Patch a reference's metadata (undoable, 409-guarded server-side). The
    /// server returns the updated reference, which replaces its row by id.
    func patchReference(_ referenceId: String, patch: [String: Any]) async throws {
        let data = try await entityService.patchReference(referenceId, patch: patch)
        let updated = try JSONDecoder().decode(Components.Schemas.Reference.self, from: data)
        if let index = references.firstIndex(where: { $0.id == referenceId }) {
            references[index] = updated
        }
        if selfRef?.id == referenceId { selfRef = updated }
    }

    /// Resolve a reference's metadata from its DOI/ISBN against the external
    /// bibliographic sources (CrossRef/etc.). The backend persists the resolved
    /// fields onto the document's bibliography; `selfRef` is re-read by id.
    func resolveReference(doi: String?, isbn: String?) async throws {
        guard let documentId = currentDocumentId else { return }
        _ = try await entityService.resolveBibliography(doi: doi, isbn: isbn, documentId: documentId)
        try await refetchSelfRef()
    }

    private func refetchSelfRef() async throws {
        guard let selfId = selfRef?.id else { return }
        let data = try await entityService.getReference(selfId)
        selfRef = try JSONDecoder().decode(Components.Schemas.Reference.self, from: data)
    }

    // MARK: - ObservableDomainStore

    nonisolated var changeDomain: String { "reference" }

    /// Apply one `reference.*` change event. A delete removes the named ids in place. A create or update fetches
    /// the document's bibliography restricted to the named ids (the server drops references that are not in this
    /// document's bibliography) and splices the rows in place, replacing `selfRef` when it is named. An event that
    /// names no id changes nothing.
    func apply(_ event: ChangeEvent) {
        guard let scope = currentDocumentId, !event.referenceIds.isEmpty else { return }
        switch event.verb {
        case "deleted":
            let removed = Set(event.referenceIds)
            references.removeAll { $0.id.map(removed.contains) ?? false }
            if let selfId = selfRef?.id, removed.contains(selfId) { selfRef = nil }
        case "created", "updated":
            spliceNamedRows(event.referenceIds, scope: scope)
        default:
            break
        }
    }

    /// Fetch the named rows in one request and put each into `references` in place; never reassigns the list.
    private func spliceNamedRows(_ ids: [String], scope: String) {
        Task { [weak self] in
            guard let self else { return }
            do {
                let resp = try await self.entityService.listDocumentCitations(documentId: scope, ids: ids)
                guard self.currentDocumentId == scope else { return }  // superseded by another selection
                for row in resp.references {
                    if let index = self.references.firstIndex(where: { $0.id == row.id }) {
                        self.references[index] = row
                    } else {
                        self.references.append(row)
                    }
                }
                // `self` is null on a by-ids read that does not name the document's own citation.
                if let own = resp._self, let selfId = own.id, ids.contains(selfId) { self.selfRef = own }
            } catch {
                self.log.error("Failed to fetch the references a change event named: \(error.localizedDescription, privacy: .public)")
            }
        }
    }
}
