import Foundation

extension SegmentEdit {
    /// Rotate 90°: each line picked is set to its own stated orientation plus 90, modulo 360 -- ONE
    /// `segment.update_many`, so one ⌘Z undoes it. A line that states none starts from the `inherited` value
    /// (its region's, from the engine's `effective_orientation`), 0 when none is given.
    static func rotate(_ segments: [Segment], inherited: [String: Double] = [:]) -> Result<Call, Refusal> {
        guard !segments.isEmpty else { return .failure(.tooFew) }
        var updates: [SegmentAttributeUpdateParams] = []
        for segment in segments {
            guard let version = segment.version else { return .failure(.versionUnknown) }
            var update = SegmentAttributeUpdateParams(segmentId: segment.id, expectedVersion: version)
            let turn = (segment.orientation ?? inherited[segment.id] ?? 0) + 90
            update.orientation = turn.truncatingRemainder(dividingBy: 360)
            updates.append(update)
        }
        return .success(Call(
            action: "segment.update_many", params: .updateMany(SegmentUpdateManyRequest(updates: updates))
        ))
    }
}
