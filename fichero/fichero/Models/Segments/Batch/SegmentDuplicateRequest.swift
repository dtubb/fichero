import Foundation

/// `segment.duplicate`: the segments to copy beside themselves; each brings its children.
struct SegmentDuplicateRequest: Encodable, Equatable {
    let segmentIds: [String]

    enum CodingKeys: String, CodingKey { case segmentIds = "segment_ids" }
}
