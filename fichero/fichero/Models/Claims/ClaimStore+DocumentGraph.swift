import FicheroAPIClient
import Foundation

/// The Inspector's grouped document read and the library-wide prune (#3186).
extension ClaimStore {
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

    /// Suppress the trivially-true claims in `scope`. A prune can touch rows outside the
    /// loaded scope, so `changeToken` bumps and every surface that keeps its own read resyncs.
    func pruneTrivialClaims(
        scope pruneScope: KGCurationService.PruneTrivialScope
    ) async throws -> Components.Schemas.PruneTrivialClaimsResponse {
        let response = try await kgCurationService.pruneTrivialClaims(scope: pruneScope)
        changeToken &+= 1
        return response
    }
}
