import FicheroAPIClient
import Foundation
import Observation

/// The grouped reads `ClaimStore` holds, one per `ClaimGraphKey`, so two sections showing different
/// documents (the Inspector and the Reader) never overwrite each other. Only `ClaimStore` calls the
/// methods that change it; a view reads `graph(for:)`.
@MainActor
@Observable
final class ClaimGraphs {
    private(set) var byKey: [ClaimGraphKey: ClaimGraph] = [:]

    func graph(for key: ClaimGraphKey) -> ClaimGraph { byKey[key] ?? ClaimGraph() }

    /// Read `documentId`'s grouped graph through `service`, replacing that key's held graph wholesale:
    /// a new scope or an explicit resync, never a row edit.
    func load(documentId: String, includeChildren: Bool, service: EntityService) async {
        let key = ClaimGraphKey(documentId: documentId, includeChildren: includeChildren)
        begin(key)
        do {
            let response = try await service.documentKnowledgeGraph(documentId: documentId, includeChildren: includeChildren)
            finish(key, claims: response.claims, groups: response.groups)
        } catch {
            if error.isCancellationError {
                cancel(key)
            } else {
                fail(key, message: "Couldn't load: \(error.localizedDescription)")
            }
        }
    }

    private func begin(_ key: ClaimGraphKey) {
        var graph = byKey[key] ?? ClaimGraph()
        graph.isLoading = true
        graph.loadError = nil
        byKey[key] = graph
    }

    private func finish(_ key: ClaimGraphKey, claims: [Components.Schemas.KnowledgeClaim], groups: [Components.Schemas.KGEntityGroup]) {
        byKey[key] = ClaimGraph(claims: claims, groups: groups)
    }

    /// A read that failed empties that key's rows and says why.
    private func fail(_ key: ClaimGraphKey, message: String) {
        byKey[key] = ClaimGraph(loadError: message)
    }

    /// A read superseded by a newer one keeps the rows it had.
    private func cancel(_ key: ClaimGraphKey) {
        byKey[key]?.isLoading = false
    }

    func contains(claimId: String?) -> Bool {
        guard let claimId else { return false }
        return byKey.values.contains { $0.claims.contains { $0.id == claimId } }
    }

    /// Replace the row with `updated`'s id in every held graph. No fetch.
    func splice(_ updated: Components.Schemas.KnowledgeClaim) {
        guard let id = updated.id else { return }
        for key in byKey.keys {
            guard let index = byKey[key]?.claims.firstIndex(where: { $0.id == id }) else { continue }
            byKey[key]?.claims[index] = updated
        }
    }

    func setCuration(ids: Set<String>, to state: Components.Schemas.ClaimCurationState) {
        for key in byKey.keys {
            guard let claims = byKey[key]?.claims else { continue }
            for index in claims.indices {
                guard let id = claims[index].id, ids.contains(id) else { continue }
                byKey[key]?.claims[index].curationState = state
            }
        }
    }

    func remove(ids: Set<String>) {
        for key in byKey.keys {
            byKey[key]?.claims.removeAll { claim in
                guard let id = claim.id else { return false }
                return ids.contains(id)
            }
        }
    }
}
