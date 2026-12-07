import FicheroAPIClient
import Foundation

/// One grouped document read (`/api/documents/{id}/knowledge-graph`): the claims plus the entity
/// groups the KG section buckets by kind.
struct ClaimGraph {
    var claims: [Components.Schemas.KnowledgeClaim] = []
    var groups: [Components.Schemas.KGEntityGroup] = []
    var isLoading = false
    var loadError: String?
}
