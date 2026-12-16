import Foundation

/// `review.accept` and `review.reject` take the pair's id.
struct ReviewPairParams: Encodable {
    let pairId: String

    enum CodingKeys: String, CodingKey { case pairId = "pair_id" }
}
