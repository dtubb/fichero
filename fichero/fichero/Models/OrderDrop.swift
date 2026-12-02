import Foundation

/// Where a dragged row may land in the nested Order list (`source.editor.order-list-drag-reorders-and-reparents`,
/// Step 1.25): into a segment exactly one level coarser (a line into a region, a word into a line), never into itself
/// or something it holds. One rule for the Order list and the Reader's rows.
/// The engine (`segment.reparent`) checks pass, document, liveness and cycles but NOT the parent's level, so the app checks that.
enum OrderDrop {
    /// The dragged ids that may be dropped INTO `parent`, in the order given; empty when the drop shows no target.
    static func accepted(_ draggedIds: [String], into parent: Segment, in segments: [Segment]) -> [String] {
        let byId = Dictionary(segments.map { ($0.id, $0) }, uniquingKeysWith: { first, _ in first })
        let parentLevel = SegmentHierarchy.Level(kind: parent.kind)
        return draggedIds.filter { id in
            guard let dragged = byId[id], id != parent.id else { return false }
            guard SegmentHierarchy.Level(kind: dragged.kind).rawValue == parentLevel.rawValue + 1 else { return false }
            return !holds(id, parentId: parent.id, byId: byId)
        }
    }

    /// Whether `ancestorId` is `parentId` or sits above it (dropping a segment into what it holds).
    private static func holds(_ ancestorId: String, parentId: String, byId: [String: Segment]) -> Bool {
        var cursor: String? = parentId
        var hops = 0
        while let current = cursor, hops < 16 {
            if current == ancestorId { return true }
            cursor = byId[current]?.parentSegmentId
            hops += 1
        }
        return false
    }

    /// What a drop on a row does (`segment-editor.outline.drop-target`).
    enum Decision: Equatable {
        /// The dragged rows become children of this region.
        case into(String)
        /// The dragged rows go just before this row, at its level.
        case before(String)
        /// Nothing happens; the words say why.
        case refused(String)
    }

    /// The siblings of `targetId` and the parent they share (nil: the top of the list shown), searched through the outline.
    static func level(of targetId: String, in rows: [SegmentsPane.OutlineRow], parent: String? = nil) -> (parent: String?, ids: [String])? {
        if rows.contains(where: { $0.segmentId == targetId }) { return (parent, rows.map(\.segmentId)) }
        for row in rows {
            if let found = level(of: targetId, in: row.children, parent: row.segmentId) { return found }
        }
        return nil
    }

    /// The one decision a drop makes, from the rows dragged, the row dropped on, the page's segments and the outline shown.
    /// A region that takes the rows one level in takes them; any other row (or a region the rows already sit in) is an
    /// insertion before it, which needs every dragged row to share that row's level.
    static func decide(
        dragged: [String], on targetId: String, segments: [Segment], outline: [SegmentsPane.OutlineRow]
    ) -> Decision {
        guard let target = segments.first(where: { $0.id == targetId }) else { return .refused("That row is not on this page.") }
        guard !dragged.isEmpty else { return .refused("Nothing is being dragged.") }
        // Rows already inside the region are not moved into it again: dropping them on their own region reorders nothing.
        let movers = accepted(dragged, into: target, in: segments).filter { id in
            segments.first(where: { $0.id == id })?.parentSegmentId != targetId
        }
        if target.kind == "region", !movers.isEmpty { return .into(targetId) }
        guard !dragged.contains(targetId) else { return .refused("A row cannot be dropped on itself.") }
        guard let level = level(of: targetId, in: outline), Set(dragged).isSubset(of: level.ids) else {
            return .refused("Drop on a region to move rows into it; between rows only reorders rows of the same level.")
        }
        return .before(targetId)
    }

    /// Which row is lit and which row shows the insertion line while a drag is over the list: one value, cleared on a drop,
    /// when the drag leaves a row and when it is cancelled.
    struct Indicator: Equatable {
        private(set) var onto: String?
        private(set) var before: String?

        mutating func drag(over id: String, _ decision: Decision?, targeting: Bool) {
            guard targeting else {
                if onto == id { onto = nil }
                if before == id { before = nil }
                return
            }
            switch decision {
            case .into: onto = id; before = nil
            case .before: before = id; onto = nil
            case .refused, nil: onto = nil; before = nil
            }
        }

        mutating func clear() { onto = nil; before = nil }
    }
}
