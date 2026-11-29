import Foundation

/// `segment.paste`: the copied or cut segments, the page to paste on, and where: under a parent, at a point, or (both
/// nil) where they were copied from.
struct SegmentPasteRequest: Encodable, Equatable {
    let segmentIds: [String]
    let documentId: String
    var parentSegmentId: String?
    var point: [Double]?

    enum CodingKeys: String, CodingKey {
        case segmentIds = "segment_ids", documentId = "document_id", parentSegmentId = "parent_segment_id", point
    }
}
