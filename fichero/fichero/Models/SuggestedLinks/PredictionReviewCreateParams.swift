import Foundation

/// `pykeen.create_review`: the pending row a first decision writes (not undoable by itself).
struct PredictionReviewCreateParams: Encodable {
    let id: String
    let sourceEntityId: String
    let relation: String
    let targetEntityId: String
    let score: Double
    let rank: Int
    var state = "pending"

    enum CodingKeys: String, CodingKey {
        case id, relation, score, rank, state
        case sourceEntityId = "source_entity_id", targetEntityId = "target_entity_id"
    }
}
