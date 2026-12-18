import Foundation

/// One result row of `GET /api/kg/search`: a name (`entity`) or a statement (`claim`).
struct GraphSearchHit: Identifiable, Equatable {
    enum Kind: String { case name = "entity", statement = "claim" }

    let kind: Kind
    let hitId: String
    let title: String
    let snippet: String
    /// The page's document, for a statement.
    let documentId: String?
    /// How the query met it: `exact`, `folded`, `spelling` or `authority`.
    let matchedBy: String?

    var id: String { "\(kind.rawValue):\(hitId)" }
}
