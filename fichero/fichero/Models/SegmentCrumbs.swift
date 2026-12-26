import Foundation

/// The tail of a pane's path for what is SELECTED on the page (`source.editor.order-list-selection-shows-everywhere`,
/// Step 1.25): "Region 1 › Line 2" for one segment; for several, the path they share and a count, "3 lines". So the
/// head says what the window acts on, in the words the lists use.
enum SegmentCrumbs {
    struct Crumb: Equatable {
        let segmentId: String?
        let title: String
    }

    /// The page head's title: "Page 002.jpg" when the page's name is known, else "Page". The page is the head, so a
    /// region's crumb names the page it is on (#8402).
    static func pageTitle(_ pageName: String?) -> String {
        pageName.map { "Page \($0)" } ?? "Page"
    }

    static func trail(selected ids: [String], in segments: [Segment], pageName: String? = nil) -> [Crumb] {
        guard !ids.isEmpty else { return [] }
        if ids.count == 1 {
            return InspectorPath.to(ids[0], in: segments)?.crumbs.map { step in
                Crumb(segmentId: step.segmentId, title: label(step.segmentId, kind: step.label, in: segments, pageName: pageName))
            } ?? []
        }
        let shared = InspectorPath.common(ids, in: segments)?.crumbs.map { step in
            Crumb(segmentId: step.segmentId, title: label(step.segmentId, kind: step.label, in: segments, pageName: pageName))
        } ?? []
        let counts = InspectorPath.kindCounts(ids, in: segments).map { "\($0.count) \($0.kind.lowercased())\($0.count == 1 ? "" : "s")" }
        return shared + [Crumb(segmentId: nil, title: counts.joined(separator: ", "))]
    }

    /// "Line 2": the kind and the segment's place among its parent's children of that kind, as the lists number them.
    private static func label(_ id: String, kind: String, in segments: [Segment], pageName: String?) -> String {
        guard let segment = segments.first(where: { $0.id == id }), segment.cell == nil else { return kind }
        let siblings = segments.filter { $0.parentSegmentId == segment.parentSegmentId && $0.kind == segment.kind }
        guard let place = siblings.firstIndex(where: { $0.id == id }) else { return kind }
        // A region names its page when the page's name is known: "Region 1 of 002.jpg" (#8402).
        let pageSuffix = segment.kind.lowercased() == "region" ? pageName.map { " of \($0)" } ?? "" : ""
        return "\(kind) \(place + 1)\(pageSuffix)"
    }
}
