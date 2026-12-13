import FicheroAPIClient
import Foundation
import Observation
import OSLog

/// Observable domain store for knowledge claims (#1862, mirrors `EntityStore`).
///
/// The single endpoint accessor for the claim list a view renders. A view does
/// not call `EntityService` / `KGCurationService` claim methods
/// directly — with one deliberate exception, below: it observes `claims` and
/// dispatches the named actions below. Each
/// action performs the typed write and then refreshes the current scope — today
/// via an explicit reload, and via `apply(_:)` once the per-library change-stream
/// (#1863) emits `claim.*` events. Swapping reload for push is then a no-op at
/// every call site.
///
/// `pruneTrivialClaims` is a named action like the others: it calls
/// `KGCurationService`, reloads the current scope and bumps `changeToken` so every
/// surface that keeps its own differently-scoped read resyncs. `ClaimStoreRoutingTests`
/// sweeps all of `Views/` for direct claim writes.
///
/// Claims are loaded against a scope, and the store keeps the rows of every scope it has loaded
/// (`claims(for:)`), so two windows on one library showing different entities each read their own
/// rows (#4913):
///   • a *document* scope (`loadClaims(forDocument:)`), backed by `/api/claims?source_document_id=…`
///     (no view calls it today; the document Inspector's Knowledge tab reads `documentKnowledgeGraph`);
///   • an *entity* scope (`loadClaims(forEntity:)`) — the entity-detail / related
///     claims panel, backed by `/api/claims?entity_id=…`.
/// `claims` and `scope` name the scope loaded last; a reader that must not follow another window's
/// load reads `claims(for:)`.
///
/// Mirrors `WorkflowExecutionObserver`: typed event in → mutate observable state
/// → SwiftUI re-renders every bound view. One instance per library (registered on
/// `LibraryReference`), shared across that library's windows.
@MainActor
@Observable
final class ClaimStore: ObservableDomainStore {
    // ─── Published domain state (views read these directly) ───
    private var claimsByScope: [Scope: [Components.Schemas.KnowledgeClaim]] = [:] {
        didSet { claimsRevision &+= 1 }
    }
    /// Loaded scopes, least recently used first; the store keeps at most `maxLoadedScopes` of them.
    @ObservationIgnored private var scopeOrder: [Scope] = []
    static let maxLoadedScopes = 8

    /// The rows of the scope loaded last.
    var claims: [Components.Schemas.KnowledgeClaim] { claimsByScope[scope] ?? [] }

    /// The rows loaded for `scope`; empty when that scope was never loaded.
    func claims(for scope: Scope) -> [Components.Schemas.KnowledgeClaim] { claimsByScope[scope] ?? [] }

    /// Bumped on every change to `claims`, so a table rebuilds its rows only when they changed, not
    /// on every render (the rainbow cursor on a library with tens of thousands of claims).
    private(set) var claimsRevision = 0
    private(set) var isLoading = false
    private(set) var loadError: String?
    private(set) var scope: Scope = .none

    /// The Inspector's and the Reader's grouped document reads, one per document and scope (#3186).
    /// Separate from `claims`: that list is the flat `/api/claims` scope.
    let graphs = ClaimGraphs()

    /// Monotonic counter bumped on every applied `claim.*` change event, regardless of scope. Views that keep
    /// their own differently-scoped claim load observe it and resync their own list (#1862; iterate, never replace).
    private(set) var changeToken: Int = 0

    // ─── Transport: the EXISTING generated wrappers, unchanged ───
    private let entityService: EntityService
    private let kgCurationService: KGCurationService
    private let libraryPath: String
    private let log = Logger(subsystem: "app.fichero.fichero", category: "ClaimStore")

    init(
        entityService: EntityService,
        kgCurationService: KGCurationService,
        libraryPath: String
    ) {
        self.entityService = entityService
        self.kgCurationService = kgCurationService
        self.libraryPath = libraryPath
    }

    // MARK: - Load (the store, not the view, owns fetching)

    /// Load the claims for a document scope. Idempotent: re-loading the same
    /// already-populated scope is a no-op unless `force` is set.
    func loadClaims(
        forDocument documentId: String,
        includeDescendants: Bool = false,
        force: Bool = false
    ) async {
        if !force, !claims(for: .document(documentId)).isEmpty {
            makeCurrent(.document(documentId))
            return
        }
        await load(.document(documentId)) {
            try await self.entityService.listClaims(
                sourceDocumentId: documentId,
                includeDescendants: includeDescendants,
                limit: 500
            )
        }
    }

    /// Load the claims for an entity scope (entity-detail / related-claims panel).
    /// Idempotent against the same already-populated scope unless `force`.
    func loadClaims(
        forEntity entityId: String,
        force: Bool = false
    ) async {
        if !force, !claims(for: .entity(entityId)).isEmpty {
            makeCurrent(.entity(entityId))
            return
        }
        await load(.entity(entityId)) {
            try await self.entityService.listClaims(
                entityId: entityId,
                limit: 500
            )
        }
    }

    private func load(
        _ newScope: Scope,
        _ fetch: @escaping () async throws -> [Components.Schemas.KnowledgeClaim]
    ) async {
        isLoading = true
        loadError = nil
        defer { isLoading = false }
        do {
            let loaded = try await fetch()
            claimsByScope[newScope] = loaded
            makeCurrent(newScope)
            log.debug("Loaded \(loaded.count, privacy: .public) claims for scope")
        } catch {
            if error.isCancellationError {
                // Superseded by a newer selection — keep current state.
                return
            }
            loadError = "Couldn't load claims: \(error.localizedDescription)"
            claimsByScope[newScope] = []
            makeCurrent(newScope)
            log.error("Failed to load claims: \(error.localizedDescription, privacy: .public)")
        }
    }

    /// Make `target` the scope loaded last and evict the least recently used scopes beyond the cap,
    /// so `reload()` re-reads a bounded number of scopes however many entities a session visits.
    private func makeCurrent(_ target: Scope) {
        scope = target
        scopeOrder.removeAll { $0 == target }
        scopeOrder.append(target)
        while scopeOrder.count > Self.maxLoadedScopes {
            claimsByScope[scopeOrder.removeFirst()] = nil
        }
    }

    /// Re-fetch every loaded scope (post-mutation / reconnect resync), the one loaded last last.
    func reload() async {
        let last = scope
        for loaded in claimsByScope.keys where loaded != last { await reloadScope(loaded) }
        await reloadScope(last)
    }

    // MARK: - Named actions (map 1:1 to the audited action layer, #1848)

    /// Set the curation state of `claimIds` and optionally write library-wide suppress rules.
    /// Splices `curationState` onto the rows the server confirms it touched (#4824): its `claim_ids`
    /// list, or the whole request when `updated` equals the request size. A partial count with no id
    /// list is ambiguous, so each requested row in a loaded list is fetched by id and spliced.
    func setCuration(
        claimIds: [String],
        to state: Components.Schemas.ClaimCurationState,
        suppressRules: [Components.Schemas.ClaimRuleCreateRequest] = []
    ) async throws {
        if !claimIds.isEmpty {
            let response = try await kgCurationService.batchSetClaimCurationState(
                claimIds: claimIds,
                curationState: state
            )
            let confirmedIds: Set<String>
            if let serverIds = response.claimIds {
                confirmedIds = Set(serverIds)
            } else if response.updated == claimIds.count {
                confirmedIds = Set(claimIds)
            } else {
                confirmedIds = []
                for claimId in claimIds where isLoaded(claimId) {
                    let fresh = try await entityService.getClaim(claimId)
                    graphs.splice(fresh)
                    replaceRow(fresh)
                }
            }
            if !confirmedIds.isEmpty {
                updateRows { rows in
                    for index in rows.indices {
                        guard let id = rows[index].id, confirmedIds.contains(id) else { continue }
                        rows[index].curationState = state
                    }
                }
                graphs.setCuration(ids: confirmedIds, to: state)
            }
        }
        if !suppressRules.isEmpty {
            _ = try await kgCurationService.batchCreateClaimRules(suppressRules)
        }
    }

    // `transition` / `batchTransition` / `unmerge` were removed: write actions with zero callers
    // advertise a route nobody has taken. The review queue's transitions go through `patch`;
    // a surface that needs one adds the action back with its caller in the same commit
    // (the claim-unmerge UI, #1689, is unbuilt).

    /// Edit a claim in place (`InlineClaimEditor`, #1135). Returns the updated
    /// claim so callers can update not-yet-migrated surfaces.
    ///
    /// **Updates the one row, never the list** (#4393, #4389): the server returned the updated claim,
    /// and replacing the array would lose scroll position and selection mid-edit. A patch cannot move
    /// a claim out of a scope; when the id is in no loaded list the lists are left as they are.
    @discardableResult
    func patch(
        claimId: String,
        text: String? = nil,
        subjectCanonical: String? = nil,
        // #4833: subject_entity_id — the engine (commit 69fba6090) updates
        // entity_ids and regenerates the sentence's subject text from the
        // entity this resolves to; pair with a nil subjectCanonical so the
        // client never overrides that with a name it made up.
        subjectEntityId: String? = nil,
        predicateVerb: String? = nil,
        objectPhrase: String? = nil,
        sourcePageLabel: String? = nil,
        curationState: Components.Schemas.ClaimCurationState? = nil,
        claimType: Components.Schemas.ClaimType? = nil,
        epistemicStatus: Components.Schemas.EpistemicStatus? = nil,
        confidence: Double? = nil,
        speakerName: String? = nil,
        speakerEntityId: String? = nil,
        // #4833: time_start / time_end / time_precision — wire fields that
        // already existed on both KnowledgeClaim and ClaimPatchRequest; no
        // editor ever read or wrote them until now.
        timeStart: String? = nil,
        timeEnd: String? = nil,
        timePrecision: String? = nil
    ) async throws -> Components.Schemas.KnowledgeClaim {
        let updated = try await entityService.patchClaim(
            claimId,
            text: text,
            subjectCanonical: subjectCanonical,
            subjectEntityId: subjectEntityId,
            predicateVerb: predicateVerb,
            objectPhrase: objectPhrase,
            sourcePageLabel: sourcePageLabel,
            curationState: curationState,
            claimType: claimType,
            epistemicStatus: epistemicStatus,
            confidence: confidence,
            speakerName: speakerName,
            speakerEntityId: speakerEntityId,
            timeStart: timeStart,
            timeEnd: timeEnd,
            timePrecision: timePrecision
        )
        graphs.splice(updated)
        replaceRow(updated)
        return updated
    }

    /// Merge `absorbedIds` into `survivorId` (#4824). The response names the absorbed ids and the
    /// survivor, not a claim body, so this removes the absorbed rows, then — when the survivor is in
    /// a loaded list — fetches its fresh copy and splices it in. If that fetch fails the merge still
    /// stands: nothing is resurrected and nothing is thrown.
    ///
    /// Returns the audit response, whose audit id an unmerge needs (the unmerge UI, #1689, is unbuilt).
    @discardableResult
    func merge(
        absorbedIds: [String],
        into survivorId: String
    ) async throws -> Components.Schemas.ClaimAuditResponse {
        let response = try await kgCurationService.mergeClaims(
            survivorId: survivorId,
            absorbedIds: absorbedIds
        )
        let absorbed = Set(response.sourceClaimIds)
        removeRows(absorbed)
        let inScope = isLoaded(response.targetClaimId)
        let inGraph = graphs.contains(claimId: response.targetClaimId)
        if inScope || inGraph, let fresh = try? await entityService.getClaim(response.targetClaimId) {
            replaceRow(fresh)
            graphs.splice(fresh)
        }
        return response
    }

    /// Link two claims (contradicts / supports / …). `KnowledgeClaim` carries no link field (#4824),
    /// so there is no row to splice; the surfaces that keep their own claim loads observe
    /// `changeToken`, which this bumps now instead of waiting for the change-stream echo.
    @discardableResult
    func link(
        claimId: String,
        relatedClaimId: String,
        relationType: Components.Schemas.ClaimRelationType,
        linkQuality: Double? = nil,
        evidence: String? = nil
    ) async throws -> Components.Schemas.KnowledgeClaimLink {
        let linkResult = try await entityService.createClaimLink(
            claimId: claimId,
            relatedClaimId: relatedClaimId,
            relationType: relationType,
            linkQuality: linkQuality,
            evidence: evidence
        )
        changeToken &+= 1
        return linkResult
    }

    /// Delete the given claims. Each id leaves the rows right after its own successful delete (#4824),
    /// so a failure further down the list still throws but everything deleted before it is gone.
    func delete(claimIds: [String]) async throws {
        for claimId in claimIds {
            try await entityService.deleteClaim(claimId)
            removeRows([claimId])
        }
    }

    /// Load the grouped claims + entity groups for a document into that key's held graph.
    func loadDocumentGraph(documentId: String, includeDescendants: Bool) async {
        await graphs.load(documentId: documentId, includeChildren: includeDescendants, service: entityService)
    }

    /// Suppress the trivially-true claims in `scope`; `changeToken` bumps so every surface resyncs (#3186).
    func pruneTrivialClaims(
        scope pruneScope: KGCurationService.PruneTrivialScope
    ) async throws -> Components.Schemas.PruneTrivialClaimsResponse {
        let response = try await kgCurationService.pruneTrivialClaims(scope: pruneScope)
        changeToken &+= 1
        return response
    }

    // MARK: - ChangeEventConsumer (called by LibraryChangeStream, NOT by views)

    nonisolated var changeDomain: String { "claim" }

    /// Created, updated, linked and merged events fetch the named claim ids in one request and splice them;
    /// a deleted event removes the ids. A `claim.updated` without `claim_ids` (curation rules) bumps `changeToken` only.
    func apply(_ event: ChangeEvent) {
        let ids = event.claimIds
        switch event.verb {
        case "updated", "merged", "linked", "created":
            changeToken &+= 1
            if !ids.isEmpty { fetchAndSplice(ids, dropsMissing: event.verb == "merged") }
        case "deleted":
            changeToken &+= 1
            removeRows(Set(ids))
        default:
            break
        }
    }

    private func fetchAndSplice(_ ids: [String], dropsMissing: Bool) {
        guard scope != .none else { return }
        Task { [weak self] in
            guard let self else { return }
            do {
                let rows = try await self.entityService.listClaims(limit: max(ids.count, 1), ids: ids)
                for key in self.claimsByScope.keys {
                    ClaimSplice.apply(
                        rows, dropsMissingOf: dropsMissing ? ids : nil, scope: key,
                        into: &self.claimsByScope[key]!, graphs: self.graphs)
                }
            } catch {
                self.log.error("Failed to fetch the claims a change event named: \(error.localizedDescription, privacy: .public)")
            }
        }
    }

    /// Holds the shared 300ms trailing-reload debouncer (#1973). `scheduleReload()`
    /// (called above for non-delete verbs) and `resync()` are provided by the
    /// `ObservableDomainStore` extension — no per-store copies.
    let reloadDebouncer = ReloadDebouncer()
}

extension ClaimStore {
    /// Apply `change` to the rows of every loaded scope.
    private func updateRows(_ change: (inout [Components.Schemas.KnowledgeClaim]) -> Void) {
        for key in claimsByScope.keys { change(&claimsByScope[key]!) }
    }

    private func replaceRow(_ claim: Components.Schemas.KnowledgeClaim) {
        updateRows { rows in
            if let index = rows.firstIndex(where: { $0.id == claim.id }) { rows[index] = claim }
        }
    }

    private func removeRows(_ ids: Set<String>) {
        for key in claimsByScope.keys { ClaimSplice.remove(ids, from: &claimsByScope[key]!, graphs: graphs) }
        if claimsByScope.isEmpty { graphs.remove(ids: ids) }
    }

    private func isLoaded(_ claimId: String) -> Bool {
        claimsByScope.values.contains { $0.contains { $0.id == claimId } }
    }

    private func reloadScope(_ target: Scope) async {
        switch target {
        case .none:
            return
        case .document(let documentId):
            await loadClaims(forDocument: documentId, force: true)
        case .entity(let entityId):
            await loadClaims(forEntity: entityId, force: true)
        }
    }
}
