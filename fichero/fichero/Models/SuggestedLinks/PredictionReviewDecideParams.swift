import Foundation

/// `pykeen.decide_review`: one undoable decision.
struct PredictionReviewDecideParams: Encodable {
    let reviewId: String
    let state: String
    let note: String?

    enum CodingKeys: String, CodingKey { case reviewId = "review_id", state, note }
}
