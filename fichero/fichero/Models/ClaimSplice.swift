import FicheroAPIClient

extension ClaimStore {
    /// The scope the store is currently loaded against. Determines which query
    /// `reload()` re-issues and which change events the store reacts to.
    enum Scope: Equatable {
        case none
        case document(String)
        case entity(String)
    }
}

/// The in-place edits a change event makes to the claim list and the grouped graphs.
@MainActor
enum ClaimSplice {
    typealias Claim = Components.Schemas.KnowledgeClaim

    /// A held row is replaced at its index; a row the store does not hold enters `claims` only when it belongs
    /// to `scope` (its source document, or an entity it names). A merge passes the named ids and drops the ones the server no longer
    /// returns when `dropsMissingOf` is given. The graphs splice every row (they ignore a claim they do not hold).
    static func apply(
        _ rows: [Claim], dropsMissingOf named: [String]?, scope: ClaimStore.Scope,
        into claims: inout [Claim], graphs: ClaimGraphs
    ) {
        if let named {
            remove(Set(named).subtracting(rows.compactMap(\.id)), from: &claims, graphs: graphs)
        }
        for row in rows {
            graphs.splice(row)
            if let index = claims.firstIndex(where: { $0.id == row.id }) {
                claims[index] = row
            } else if belongs(row, to: scope) {
                claims.append(row)
            }
        }
    }

    static func remove(_ ids: Set<String>, from claims: inout [Claim], graphs: ClaimGraphs) {
        claims.removeAll { claim in claim.id.map(ids.contains) ?? false }
        graphs.remove(ids: ids)
    }

    private static func belongs(_ claim: Claim, to scope: ClaimStore.Scope) -> Bool {
        switch scope {
        case .none: return false
        case .document(let documentId): return claim.sourceDocumentId == documentId
        case .entity(let entityId): return claim.entityIds?.contains(entityId) ?? false
        }
    }
}
