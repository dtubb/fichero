import Foundation

/// One suggested link for the selected entity: a triple the link-suggestion model proposes, never a
/// statement a source makes (`kg.predict.inspector-suggested-section`, #7369).
struct SuggestedLink: Identifiable, Equatable {
    let subjectId: String
    let predicate: String
    let objectId: String
    let score: Double
    /// 1-based position in the engine's answer, strongest first.
    let rank: Int
    /// Set when the engine already holds a (pending) review row for this triple, so a decision reuses it.
    var reviewId: String?

    var id: String { "\(subjectId)|\(predicate)|\(objectId)" }
}
