@testable import Fichero
import XCTest

/// Claim writes go through `ClaimStore`, never straight to the services.
///
/// `ClaimStore` states this rule in its own doc comment — "a view never calls
/// `EntityService` / `KGCurationService` claim methods directly" — and for a
/// long time the app routed around it: six of its eight named write actions
/// had zero callers while the views needing exactly those operations called
/// the underlying services themselves.
///
/// That is a worse failure than two implementations nobody reconciled. The
/// reconciliation point existed, was written and was tested; it was simply not
/// used. The rule was enforced by nothing but the comment asserting it, and a
/// comment is not a constraint.
///
/// So this suite is the constraint. It reads source rather than behaviour
/// because what it guards IS a source-level property — which call a view makes
/// — and because the alternative is instantiating SwiftUI views with a live
/// library, which tests the harness more than the routing.
///
/// Why routing matters beyond tidiness: a store write reloads the claim scope,
/// so every claim surface reflects it (#1862). A direct service call updates
/// the server and leaves every other surface holding stale rows — which
/// presents as a sync bug, and gets investigated as one.
final class ClaimStoreRoutingTests: XCTestCase {

    /// Was a hand-counted root that landed ONE LEVEL DEEP — the same mistake as
    /// `WorkflowStreamEndReconciliationTests`, in the opposite direction, in a
    /// file written the same day (#4493). Only the sweep's population floor
    /// made mine legible; this helper makes the arithmetic unnecessary.
    private static func appSource(_ relativePath: String) throws -> String {
        try AppSource.text(relativePath)
    }

    // MARK: - Inspector bulk curation and merge

    func testInspectorBulkCurationRoutesThroughTheStore() throws {
        let source = try Self.appSource(
            "Views/Inspector/Knowledge/KnowledgeGraph/KnowledgeGraphInspectorSection+Actions.swift"
        )

        XCTAssertTrue(source.contains("claimStore.setCuration("))
        XCTAssertFalse(
            source.contains("kgCurationService.batchSetClaimCurationState("),
            "the store action wraps this exact call plus the scope reload"
        )
        XCTAssertFalse(source.contains("kgCurationService.batchCreateClaimRules("))
    }

    /// #4913: the entity digest reads its own entity's scope, so another window's load of a different entity
    /// cannot replace what it shows.
    func testEntityDigestReadsItsOwnScopeNotTheLastLoadedOne() throws {
        let source = try Self.appSource("Views/Inspector/Knowledge/EntityDigestContent+Provenance.swift")

        XCTAssertTrue(source.contains("claimStore.claims(for: .entity(entityId))"))
        XCTAssertFalse(source.contains("claims = claimStore.claims\n"))
    }

    /// #8142: the library's claims pane, narrowed to an entity, reads that entity's rows and never the scope the
    /// store loaded last, which another window on the same library moves.
    func testClaimsPaneReadsItsOwnEntityScopeNotTheLastLoadedOne() throws {
        let source = try Self.appSource("Views/Library/ViewModes/Table/ClaimsLibraryContent.swift")

        XCTAssertTrue(source.contains("claimStore?.claims(for: .entity(entityId))"))
        XCTAssertFalse(source.contains("claimStore?.claims ?? []"))
    }

    func testInspectorMergeRoutesThroughTheStore() throws {
        let source = try Self.appSource(
            "Views/Inspector/Knowledge/KnowledgeGraph/KnowledgeGraphInspectorSection+Actions.swift"
        )

        XCTAssertTrue(source.contains("claimStore.merge("))
        XCTAssertFalse(source.contains("kgCurationService.mergeClaims("))
    }

    func testInspectorPruneRoutesThroughTheStore() throws {
        let source = try Self.appSource(
            "Views/Inspector/Knowledge/KnowledgeGraph/KnowledgeGraphInspectorSection+Actions.swift"
        )

        XCTAssertTrue(source.contains("claimStore.pruneTrivialClaims("))
        XCTAssertFalse(source.contains("kgCurationService.pruneTrivialClaims("))
    }

    // MARK: - The review queue

    func testReviewQueueRoutesThroughTheStore() throws {
        let source = try Self.appSource(
            "Views/Library/ViewModes/Graph/Ontology/Claim/ClaimReviewQueueSheet.swift"
        )

        XCTAssertTrue(source.contains("claimStore.patch("))
        XCTAssertFalse(
            source.contains("entityService.patchClaim("),
            "this sheet used to edit a list that did not know it had changed"
        )
    }

    /// It also stops reaching for the global-library singleton.
    ///
    /// That was a live bug, not only a style point: the sheet resolved
    /// `LibraryManager.shared.globalLibrary` regardless of which window it was
    /// open in, so in a detached window on a second library it wrote curation
    /// states to the WRONG library. Taking the store from the environment makes
    /// it the window's store by construction.
    func testReviewQueueDoesNotReachForTheGlobalLibrary() throws {
        let source = try Self.appSource(
            "Views/Library/ViewModes/Graph/Ontology/Claim/ClaimReviewQueueSheet.swift"
        )

        XCTAssertFalse(source.contains("LibraryManager.shared.globalLibrary"))
        XCTAssertTrue(source.contains("@Environment(ClaimStore.self)"))
    }

    // MARK: - Heuristic link acceptance

    func testHeuristicAcceptRoutesThroughTheStore() throws {
        let source = try Self.appSource(
            "Views/Library/ViewModes/Graph/Ontology/Claim/HeuristicReviewSheet.swift"
        )

        XCTAssertTrue(source.contains("claimStore.link("))
        XCTAssertFalse(source.contains("entityService.createClaimLink("))
        XCTAssertFalse(source.contains("LibraryManager.shared.globalLibrary"))
    }

    // MARK: - The rule, swept

    /// No view anywhere calls a claim-writing service method directly.
    ///
    /// A sweep rather than a list, because the failure this guards is a NEW
    /// view added later that copies the old shape — exactly how the six
    /// uncalled store actions came to be routed around in the first place.
    func testNoViewWritesClaimsThroughAServiceDirectly() throws {
        let viewsRoot = try AppSource.root().appendingPathComponent("Views")

        let banned = [
            "entityService.patchClaim(",
            "entityService.deleteClaim(",
            "entityService.createClaimLink(",
            // The transition operations themselves (#5613: the hand-rolled
            // `entityService.transitionClaim` / `batchTransitionClaims` are deleted).
            ".transitionClaimApiClaimsClaimIdTransitionPatch(",
            ".batchTransitionClaimsApiClaimsBatchTransitionPost(",
            "kgCurationService.batchSetClaimCurationState(",
            "kgCurationService.mergeClaims(",
            "kgCurationService.unmergeClaims(",
            "kgCurationService.pruneTrivialClaims("
        ]

        let enumerator = FileManager.default.enumerator(
            at: viewsRoot, includingPropertiesForKeys: nil
        )
        var scanned = 0
        var offenders: [String] = []

        while let url = enumerator?.nextObject() as? URL {
            guard url.pathExtension == "swift" else { continue }
            guard let source = try? String(contentsOf: url, encoding: .utf8) else { continue }
            scanned += 1
            for call in banned where source.contains(call) {
                offenders.append("\(url.lastPathComponent): \(call)")
            }
        }

        // The sweep must know it swept something. Zero files scanned and zero
        // offenders print the same result, and the Views tree has hundreds.
        XCTAssertGreaterThan(
            scanned, 100,
            "scanned only \(scanned) files — the tree moved and this guard went blind"
        )
        XCTAssertEqual(
            offenders, [],
            "these views bypass ClaimStore; route them through the named action"
        )
    }
}
