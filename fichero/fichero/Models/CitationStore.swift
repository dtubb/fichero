import FicheroAPIClient
import Foundation
import Observation
import OSLog

/// Observable domain store for a document's citation graph (#1998).
///
/// Document-scoped consumer of the generic change-stream substrate
/// (`ObservableDomainStore`). Owns the inbound / outbound citations and the
/// citation→claim usage rows the inspector's `CitationGraphPanel` renders. A
/// `citation.*` event from any window refreshes the affected scope in place.
///
/// Wraps the EXISTING `EntityService` transport unchanged
/// (iterate-never-replace): the same `inbound/outboundCitations` + `citationUsages`
/// calls the panel used directly, now owned by the store so every window stays
/// in sync.
@MainActor
@Observable
final class CitationStore: ObservableDomainStore {
    // ─── Published domain state (views read these directly) ───
    private(set) var inbound: [Components.Schemas.DocumentCitation] = []
    private(set) var outbound: [Components.Schemas.DocumentCitation] = []
    private(set) var usages: [EntityCitationUsage] = []
    private(set) var isLoading = false
    private(set) var loadError: String?

    /// The document whose citations are currently held.
    private(set) var currentDocumentId: String?

    // ─── Transport: the EXISTING generated wrapper, unchanged ───
    private let entityService: EntityService
    private let log = Logger(subsystem: "app.fichero.fichero", category: "CitationStore")

    let reloadDebouncer = ReloadDebouncer()

    init(entityService: EntityService) {
        self.entityService = entityService
    }

    // MARK: - Scope + load

    /// Point the store at `documentId` and load its citation graph. Idempotent
    /// against an already-populated identical scope unless `force` is set.
    func setScope(documentId: String, force: Bool = false) async {
        if !force, currentDocumentId == documentId, !(inbound.isEmpty && outbound.isEmpty) {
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
            async let inboundTask = entityService.inboundCitations(forDocumentId: documentId)
            async let outboundTask = entityService.outboundCitations(forDocumentId: documentId)
            async let usageTask = entityService.citationUsages(sourceDocumentId: documentId)
            let (inb, out, use) = try await (inboundTask, outboundTask, usageTask)
            inbound = inb
            outbound = out
            usages = use
        } catch {
            if error.isCancellationError {
                // Superseded by a newer document selection — keep current state.
                return
            }
            loadError = "Couldn't load citations."
            inbound = []
            outbound = []
            usages = []
            log.error(
                "Citations fetch failed for \(documentId, privacy: .public): \(error.localizedDescription, privacy: .public)"
            )
        }
    }

    // MARK: - Export

    /// BibTeX for the current document scope, for copy / share / drag-out to a
    /// citation manager (#3451). Empty string when nothing is scoped.
    func exportBibTeX() async throws -> String {
        guard let documentId = currentDocumentId else { return "" }
        return try await entityService.exportCitationsBibtex(documentIds: [documentId])
    }

    /// Persisted citations eligible to associate with `targetDocumentId`.
    static func associationIDs(
        from payloads: [CitationDragID],
        targetDocumentId: String
    ) -> [String] {
        Array(Set(payloads.compactMap { payload in
            guard !payload.id.isEmpty,
                  payload.sourceDocumentId != targetDocumentId,
                  payload.targetDocumentId != targetDocumentId else { return nil }
            return payload.id
        })).sorted()
    }

    /// Associate dropped citations through the existing audited patch action.
    /// Each returned citation replaces its row by id in `inbound`/`outbound`;
    /// one now targeting the current document that is in neither list is
    /// appended to `inbound`.
    func associate(citationIds: [String], with targetDocumentId: String) async {
        do {
            for citationId in citationIds {
                let updated = try await entityService.patchCitation(
                    citationId,
                    targetDocumentId: targetDocumentId
                )
                if let index = inbound.firstIndex(where: { $0.id == updated.id }) {
                    inbound[index] = updated
                } else if let index = outbound.firstIndex(where: { $0.id == updated.id }) {
                    outbound[index] = updated
                } else if updated.targetDocumentId == currentDocumentId {
                    inbound.append(updated)
                }
            }
        } catch {
            loadError = "Couldn't associate citation."
            log.error("Citation association failed: \(error.localizedDescription, privacy: .public)")
        }
    }

    // MARK: - ObservableDomainStore

    nonisolated var changeDomain: String { "citation" }

    /// Apply one `citation.*` change event. A delete removes the named ids in place. A create or update fetches
    /// only the named ids from the inbound, outbound and usage lists of the current document (the server returns
    /// only those that belong to it) and splices each result into its list. An event that names no id changes nothing.
    func apply(_ event: ChangeEvent) {
        guard let scope = currentDocumentId, !event.citationIds.isEmpty else { return }
        switch event.verb {
        case "deleted":
            let removed = Set(event.citationIds)
            inbound.removeAll { $0.id.map(removed.contains) ?? false }
            outbound.removeAll { $0.id.map(removed.contains) ?? false }
            usages.removeAll { $0.citation.id.map(removed.contains) ?? false }
        case "created", "updated":
            spliceNamedRows(event.citationIds, scope: scope)
        default:
            break
        }
    }

    /// Fetch the named rows once per list and put each into its list in place; never reassigns a list.
    private func spliceNamedRows(_ ids: [String], scope: String) {
        Task { [weak self] in
            guard let self else { return }
            do {
                async let inboundRows = self.entityService.inboundCitations(forDocumentId: scope, ids: ids)
                async let outboundRows = self.entityService.outboundCitations(forDocumentId: scope, ids: ids)
                async let usageRows = self.entityService.citationUsages(sourceDocumentId: scope, ids: ids)
                let (inb, out, use) = try await (inboundRows, outboundRows, usageRows)
                guard self.currentDocumentId == scope else { return }  // superseded by another selection
                for row in inb { Self.splice(row, id: row.id, into: &self.inbound, idOf: { $0.id }) }
                for row in out { Self.splice(row, id: row.id, into: &self.outbound, idOf: { $0.id }) }
                for row in use { Self.splice(row, id: row.citation.id, into: &self.usages, idOf: { $0.citation.id }) }
            } catch {
                self.log.error("Failed to fetch the citations a change event named: \(error.localizedDescription, privacy: .public)")
            }
        }
    }

    private static func splice<Row>(_ row: Row, id: String?, into list: inout [Row], idOf: (Row) -> String?) {
        if let id, let index = list.firstIndex(where: { idOf($0) == id }) {
            list[index] = row
        } else {
            list.append(row)
        }
    }
}
