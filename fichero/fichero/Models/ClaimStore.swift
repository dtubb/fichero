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
/// Claims are loaded against one of two scopes (whichever the view set last):
///   • a *document* scope (`loadClaims(forDocument:)`) — the inspector claims
///     list, backed by `/api/claims?source_document_id=…`;
///   • an *entity* scope (`loadClaims(forEntity:)`) — the entity-detail / related
///     claims panel, backed by `/api/claims?entity_id=…`.
///
/// Mirrors `WorkflowExecutionObserver`: typed event in → mutate observable state
/// → SwiftUI re-renders every bound view. One instance per library (registered on
/// `LibraryReference`), shared across that library's windows.
@MainActor
@Observable
final class ClaimStore: ObservableDomainStore {
    /// The scope the store is currently loaded against. Determines which query
    /// `reload()` re-issues and which change events the store reacts to.
    enum Scope: Equatable {
        case none
        case document(String)
        case entity(String)
    }

    // ─── Published domain state (views read these directly) ───
    private(set) var claims: [Components.Schemas.KnowledgeClaim] = [] {
        didSet { claimsRevision &+= 1 }
    }
    /// Bumped on every change to `claims`, so a table rebuilds its rows only when they changed, not
    /// on every render (the rainbow cursor on a library with tens of thousands of claims).
    private(set) var claimsRevision = 0
    private(set) var isLoading = false
    private(set) var loadError: String?
    private(set) var scope: Scope = .none

    // ─── The Inspector's grouped document read (`/api/documents/{id}/knowledge-graph`) ───
    // Separate from `claims`: that list is the flat `/api/claims` scope; this one is the
    // claims plus the entity groups the KG section buckets by kind (#3186).
    private(set) var graphClaims: [Components.Schemas.KnowledgeClaim] = []
    private(set) var graphGroups: [Components.Schemas.KGEntityGroup] = []
    private(set) var graphIsLoading = false
    private(set) var graphLoadError: String?

    /// Monotonic counter bumped on every applied `claim.*` change event,
    /// regardless of scope. Views that keep their own (differently-scoped) claim
    /// load — e.g. the OntologyBrowser entity-detail panel's cross-document merge
    /// or the inspector's grouped KG read — observe this token and resync their
    /// own list when it changes. This is how those not-yet-store-backed surfaces
    /// retire their `.ficheroClaim*` NotificationCenter receivers (#1862) while
    /// keeping their bespoke load logic (iterate, never replace).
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
        if !force, scope == .document(documentId), !claims.isEmpty { return }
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
        if !force, scope == .entity(entityId), !claims.isEmpty { return }
        await load(.entity(entityId)) {
            try await self.entityService.listClaims(
                entityId: entityId,
                limit: 500
            )
        }
    }

    /// Load the grouped claims + entity groups for a document. Replaces the held
    /// graph wholesale: it is a new scope or an explicit resync, never a row edit.
    func loadDocumentGraph(documentId: String, includeDescendants: Bool) async {
        graphIsLoading = true
        graphLoadError = nil
        defer { graphIsLoading = false }
        do {
            let response = try await entityService.documentKnowledgeGraph(
                documentId: documentId,
                includeChildren: includeDescendants
            )
            graphClaims = response.claims
            graphGroups = response.groups
        } catch {
            if error.isCancellationError {
                // Superseded by a newer selection — keep current state.
                return
            }
            graphLoadError = "Couldn't load: \(error.localizedDescription)"
            graphClaims = []
            graphGroups = []
        }
    }

    /// Replace one row of the grouped read with `updated`, by id. No fetch.
    func spliceGraphClaim(_ updated: Components.Schemas.KnowledgeClaim) {
        guard let id = updated.id, let index = graphClaims.firstIndex(where: { $0.id == id }) else { return }
        graphClaims[index] = updated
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
            claims = loaded
            scope = newScope
            log.debug("Loaded \(loaded.count, privacy: .public) claims for scope")
        } catch {
            if error.isCancellationError {
                // Superseded by a newer selection — keep current state.
                return
            }
            loadError = "Couldn't load claims: \(error.localizedDescription)"
            claims = []
            scope = newScope
            log.error("Failed to load claims: \(error.localizedDescription, privacy: .public)")
        }
    }

    /// Re-fetch the current scope (post-mutation / reconnect resync).
    func reload() async {
        switch scope {
        case .none:
            return
        case .document(let documentId):
            await loadClaims(forDocument: documentId, force: true)
        case .entity(let entityId):
            await loadClaims(forEntity: entityId, force: true)
        }
    }

    // MARK: - Named actions (map 1:1 to the audited action layer, #1848)

    /// Set the curation state of `claimIds` and optionally write library-wide
    /// suppress rules. Splices `curationState` onto the rows the SERVER
    /// confirms it actually touched (#4824) — `BatchClaimCurationResponse`
    /// carries an optional `claim_ids` list of exactly which ids succeeded
    /// (not merely an echo of the request; some could be rejected). When
    /// `claim_ids` is nil (an older/partial server) the response's `updated`
    /// count still lets us trust the FULL request ONLY IF it exactly matches
    /// — a partial count with no id list is genuinely ambiguous, and painting
    /// a state the server never confirmed is worse than a reload, so that
    /// case falls back to one.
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
                await reload()
            }
            if !confirmedIds.isEmpty {
                for index in claims.indices {
                    guard let id = claims[index].id, confirmedIds.contains(id) else { continue }
                    claims[index].curationState = state
                }
                for index in graphClaims.indices {
                    guard let id = graphClaims[index].id, confirmedIds.contains(id) else { continue }
                    graphClaims[index].curationState = state
                }
            }
        }
        if !suppressRules.isEmpty {
            _ = try await kgCurationService.batchCreateClaimRules(suppressRules)
        }
    }

    // `transition` / `batchTransition` / `unmerge` were removed here: three write
    // actions with zero callers, ever. On a store whose whole purpose is being
    // THE write path, an uncalled action is worse than ordinary dead code — it
    // advertises a route nobody has taken, so the next person adding a
    // review-queue action wires one up believing it was proven. The lifecycle
    // transitions the review queue actually performs go through `patch`.
    //
    // The hand-rolled `entityService.transitionClaim` / `batchTransitionClaims`
    // are gone too (#5613): uncalled, and both sent `state` where the engine
    // takes `to_state`, so the first caller would have met a 422. A transition
    // goes through the generated client (`transitionClaimApiClaimsClaimIdTransitionPatch`,
    // as `StatementService.reject` does). `kgCurationService.unmergeClaims` still
    // exists and is still banned in views by ClaimStoreRoutingTests. If a surface
    // ever needs one, add the store action back with its caller in the same
    // commit, so it is never again a route that exists only in theory.
    //
    // `unmerge` in particular was here for #1689, the claim-unmerge UI that has
    // not been built. Whoever builds it adds the action back alongside the view
    // that calls it — that is four lines, and it is the commit where the
    // behaviour can actually be tested.

    /// Edit a claim in place (`InlineClaimEditor`, #1135). Returns the updated
    /// claim so callers can update not-yet-migrated surfaces.
    ///
    /// **Updates the one row, never the list** (#4393, #4389). This used to end
    /// in `await reload()` like every other action here, and for a patch that is
    /// wrong twice over. The server has just handed back the authoritative
    /// updated claim, so re-fetching 500 rows asks a question already answered;
    /// and replacing the whole array re-renders every row, which loses scroll
    /// position and selection at the exact moment the user is mid-edit. An edit
    /// that makes the list jump reads as an edit that failed.
    ///
    /// A patch cannot move a claim out of the current scope — neither
    /// `source_document_id` nor `entity_ids` is patchable — so the row that was
    /// there is still there. When the id is genuinely absent (the claim was
    /// edited from a surface holding a different scope) this falls back to a
    /// reload rather than silently dropping the result on the floor.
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
        spliceGraphClaim(updated)
        if let index = claims.firstIndex(where: { $0.id == claimId }) {
            claims[index] = updated
        } else {
            await reload()
        }
        return updated
    }

    /// Merge `absorbedIds` into `survivorId` — NOT a one-item change (#4824):
    /// two-plus rows become one. `ClaimAuditResponse` carries no updated claim
    /// body, only which ids were absorbed (`sourceClaimIds`) and which id
    /// survived (`targetClaimId`), so this removes the absorbed rows
    /// outright, then — only if the survivor is still present in the CURRENT
    /// scope — fetches its fresh copy (aggregate fields like corroboration/
    /// mention counts plausibly changed) and splices it in by index. If that
    /// follow-up fetch fails, the merge itself already succeeded: the
    /// absorbed rows stay removed and the survivor's row is left as it was
    /// pre-merge — nothing is resurrected, nothing is thrown.
    ///
    /// Returns the audit response, which carries the audit id an unmerge needs.
    /// The one caller discards it today — the unmerge UI is #1689, unbuilt — so this
    /// is a return value kept for a caller that does not exist yet, deliberately:
    /// the id is not recoverable from anywhere else once the response is dropped.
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
        claims.removeAll { claim in
            guard let id = claim.id else { return false }
            return absorbed.contains(id)
        }
        graphClaims.removeAll { claim in
            guard let id = claim.id else { return false }
            return absorbed.contains(id)
        }
        let inScope = claims.contains { $0.id == response.targetClaimId }
        let inGraph = graphClaims.contains { $0.id == response.targetClaimId }
        if inScope || inGraph, let fresh = try? await entityService.getClaim(response.targetClaimId) {
            if let index = claims.firstIndex(where: { $0.id == response.targetClaimId }) {
                claims[index] = fresh
            }
            spliceGraphClaim(fresh)
        }
        return response
    }

    /// Link two claims (contradicts / supports / …). `KnowledgeClaim` carries
    /// no link-count/link-list field at all (checked the full generated
    /// schema, #4824) — creating a link changes neither claim's OWN visible
    /// fields, so there is nothing in `claims` to splice or reload. The
    /// cross-surface notification `HeuristicReviewSheet.accept`'s doc comment
    /// relies on ("shows up wherever claims are displayed") is `changeToken`,
    /// not the `claims` array — `EntityDigestView`/`KnowledgeGraphInspectorSection`
    /// both observe `changeToken` and re-run their OWN bespoke claim loads on
    /// change, independent of this store's `claims`. Bumping it here keeps
    /// that promise immediate instead of waiting ~300ms for the change-stream
    /// echo's own `apply(_:)` bump.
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

    /// Delete the given claims. Removes each id from `claims` INSIDE the
    /// loop, immediately after its own successful delete (#4824) — not just
    /// a wholesale-reload fix: the OLD code threw on the first failure
    /// without catching, so `await reload()` at the end was never reached,
    /// and any claims already deleted before that failure stayed visibly
    /// present until some unrelated later reload. Splicing per-success fixes
    /// that latent bug too — a failed id further down the list still throws
    /// (unchanged contract), but everything deleted before it is gone.
    func delete(claimIds: [String]) async throws {
        for claimId in claimIds {
            try await entityService.deleteClaim(claimId)
            claims.removeAll { $0.id == claimId }
            graphClaims.removeAll { $0.id == claimId }
        }
    }

    /// Suppress the trivially-true claims in `scope`. A prune can touch rows outside the
    /// loaded scope, so the current scope is re-fetched and `changeToken` bumps for every
    /// surface that keeps its own read.
    func pruneTrivialClaims(
        scope pruneScope: KGCurationService.PruneTrivialScope
    ) async throws -> Components.Schemas.PruneTrivialClaimsResponse {
        let response = try await kgCurationService.pruneTrivialClaims(scope: pruneScope)
        changeToken &+= 1
        await reload()
        return response
    }

    // MARK: - ChangeEventConsumer (called by LibraryChangeStream, NOT by views)

    nonisolated var changeDomain: String { "claim" }

    func apply(_ event: ChangeEvent) {
        switch event.verb {
        case "updated", "merged", "linked", "created":
            // Reconstructing the grouped/scoped list from ids alone isn't cheap;
            // reload the current scope (a single document/entity-scoped query).
            changeToken &+= 1
            scheduleReload()
        case "deleted":
            changeToken &+= 1
            let deleted = Set(event.claimIds)
            claims.removeAll { claim in
                guard let id = claim.id else { return false }
                return deleted.contains(id)
            }
            graphClaims.removeAll { claim in
                guard let id = claim.id else { return false }
                return deleted.contains(id)
            }
        default:
            break
        }
    }

    /// Holds the shared 300ms trailing-reload debouncer (#1973). `scheduleReload()`
    /// (called above for non-delete verbs) and `resync()` are provided by the
    /// `ObservableDomainStore` extension — no per-store copies.
    let reloadDebouncer = ReloadDebouncer()
}
