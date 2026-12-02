import Foundation

/// `segment.cut_into`: the regions, lines or words selected, the level to cut into, and the versions read.
struct SegmentCutIntoRequest: Encodable, Equatable {
    let segmentIds: [String]
    let level: String
    let expectedVersions: [String: Int]

    enum CodingKeys: String, CodingKey { case segmentIds = "segment_ids", level, expectedVersions = "expected_versions" }
}
