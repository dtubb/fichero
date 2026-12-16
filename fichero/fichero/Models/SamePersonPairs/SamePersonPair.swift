import Foundation

/// One pending name pair the engine proposes as the same person (`GET /api/kg/review/pairs`, `ReviewPairResponse`).
/// `survivor` is the name that stays if the pair is accepted; `candidate` is absorbed into it.
struct SamePersonPair: Identifiable, Equatable {
    let id: String
    let survivorName: String
    let candidateName: String
    let survivorType: String
    let candidateType: String
    let score: Double
    let method: String
    /// The engine's stated reason; nil when it gave none.
    let reason: String?
}

/// `review.accept` and `review.reject` take the pair's id.
struct ReviewPairParams: Encodable {
    let pairId: String

    enum CodingKeys: String, CodingKey { case pairId = "pair_id" }
}
