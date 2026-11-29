import Foundation

/// `segment.rename`: the region, word or character, the version read, and the name (empty clears it).
struct SegmentRenameRequest: Encodable, Equatable {
    let segmentId: String
    let expectedVersion: Int
    let name: String

    enum CodingKeys: String, CodingKey { case segmentId = "segment_id", expectedVersion = "expected_version", name }
}
