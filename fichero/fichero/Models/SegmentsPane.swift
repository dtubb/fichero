import Foundation

/// The Segments pane (`segment-editor.md` "The Segments pane", approved 2026-09-27; #4942): the
/// segments of the page in scope as a list, BESIDE the Preview. Its list, its reorder verbs and its
/// selection are the Order list's own (`ReadingOrderList`, one implementation: Q5's third place);
/// this is what the pane adds -- where it is in the page, and which rows open to their children.
/// Pure: the rules live where a test can reach them.
enum SegmentsPane {
    /// What the list half of the pane shows. Never an indefinite spinner: loading only while the order
    /// store is being made from a service that is THERE; a window whose environment lacks the service
    /// says so (2026-09-28: the main window's tree lacked ReadingOrderService and the pane spun forever).
    enum ListState: Equatable { case noPage, loading, list, unavailable }

    static func listState(hasDocument: Bool, hasOrders: Bool, hasOrderService: Bool) -> ListState {
        guard hasDocument else { return .noPage }
        if hasOrders { return .list }
        return hasOrderService ? .loading : .unavailable
    }

    /// How the pane shows its segments: a list, or a strip or a grid of their pictures
    /// (`source.segments-pane.views`).
    enum Lens: String, CaseIterable, Identifiable, Hashable {
        case list, strip, grid
        var id: String { rawValue }

        var title: String {
            switch self {
            case .list: "List"
            case .strip: "Strip"
            case .grid: "Grid"
            }
        }

        var icon: String {
            switch self {
            case .list: "list.bullet"
            case .strip: "rectangle.split.3x1"
            case .grid: "square.grid.2x2"
            }
        }
    }

    /// One step of the path from the page down to the level shown.
    struct Step: Equatable, Identifiable {
        /// Nil for the page itself.
        let segmentId: String?
        let title: String
        var id: String { segmentId ?? "page" }
    }

    /// Whether a row can be opened: the segment has children on this page.
    /// One level of a page with no named order, as the page holds it (#5204): the children of `parentId`,
    /// or with nil the segments whose parent is not on the page, in the order the engine serves them
    /// (a box's own index, else creation) -- the file's order, never re-sorted here.
    static func asWritten(_ segments: [Segment], under parentId: String?) -> [String] {
        let onPage = Set(segments.map(\.id))
        return segments.filter { segment in
            guard let parentId else { return segment.parentSegmentId.map { !onPage.contains($0) } ?? true }
            return segment.parentSegmentId == parentId
        }.map(\.id)
    }

    /// The order's level when it has one, else the level as written: the strip and grid show what the list does.
    static func shownOrAsWritten(_ shown: [String]?, _ segments: [Segment], under parentId: String?) -> [String] {
        if let shown, !shown.isEmpty { return shown }
        return asWritten(segments, under: parentId)
    }

    /// One row of the nested list (`source.editor.hierarchy.segments-list-nests`, hierarchy A, #5426): a
    /// segment and what it holds -- a region its lines, a line its words -- each level in the page's
    /// as-written order (the order `RegionColours` shades along, so a line's place and its shade agree).
    struct OutlineRow: Equatable, Identifiable {
        let segmentId: String
        let kind: String
        let children: [OutlineRow]
        var id: String { segmentId }
    }

    /// The outline with only the rows a filter shows (`SegmentsFilter.Result.shown`, #6476); nil keeps every row.
    /// A row the filter hides takes its children with it: the filter always shows a match's ancestors, so a shown
    /// row never sits under a hidden one.
    static func pruned(_ rows: [OutlineRow], keeping shown: Set<String>?) -> [OutlineRow] {
        guard let shown else { return rows }
        return rows.filter { shown.contains($0.segmentId) }.map {
            OutlineRow(segmentId: $0.segmentId, kind: $0.kind, children: pruned($0.children, keeping: shown))
        }
    }

    /// The rows under `top` (the level the list shows, in its order), each holding its children as written,
    /// to any depth. An id not on the page is a row with no children.
    /// `order`: the order's whole sequence (`ReadingOrderStore.sequence`), so a level BELOW the top follows the order too,
    /// not only the segments' own order; empty keeps the order of `top`.
    static func outline(_ segments: [Segment], top: [String], order: [String] = []) -> [OutlineRow] {
        let byId = Dictionary(segments.map { ($0.id, $0) }, uniquingKeysWith: { first, _ in first })
        let byParent = Dictionary(grouping: segments.filter { $0.parentSegmentId != nil }, by: { $0.parentSegmentId ?? "" })
        // Children follow the order's own sequence where it lists them, then the segments' own order (#6425).
        let place = Dictionary((order.isEmpty ? top : order).enumerated().map { ($1, $0) }, uniquingKeysWith: { first, _ in first })
        func row(_ id: String, depth: Int) -> OutlineRow {
            let kids = (byParent[id] ?? []).enumerated().sorted {
                (place[$0.element.id] ?? Int.max, $0.offset) < (place[$1.element.id] ?? Int.max, $1.offset)
            }.map(\.element)
            let children = depth < 8 ? kids.map { row($0.id, depth: depth + 1) } : []
            return OutlineRow(segmentId: id, kind: byId[id]?.kind ?? "", children: children)
        }
        // An id whose ancestor is also in `top` is shown under that ancestor, not again beside it (#6425).
        let held = Set(top)
        func underHeldAncestor(_ id: String) -> Bool {
            var cursor = byId[id]?.parentSegmentId
            var hops = 0
            while let parent = cursor, hops < 8 {
                if held.contains(parent) { return true }
                cursor = byId[parent]?.parentSegmentId
                hops += 1
            }
            return false
        }
        return top.filter { !underHeldAncestor($0) }.map { row($0, depth: 0) }
    }

    static func hasChildren(_ segmentId: String, in segments: [Segment]) -> Bool {
        segments.contains { $0.parentSegmentId == segmentId }
    }

    /// The path to the level shown: the page, then each segment down to `parentId`, named by kind
    /// ("Region", "Line") as the Inspector's path head names them.
    static func path(pageTitle: String, to parentId: String?, in segments: [Segment]) -> [Step] {
        var steps = [Step(segmentId: nil, title: pageTitle)]
        if let parentId, let path = InspectorPath.to(parentId, in: segments) {
            steps += path.crumbs.map { Step(segmentId: $0.segmentId, title: $0.label) }
        }
        return steps
    }

    /// The kinds that carry a reading of their own. A region or a table does not (its words are its
    /// lines'), so it is never marked "No reading".
    static let readingKinds: Set<String> = ["line", "word", "character", "glyph"]

    /// A segment left WITHOUT a reading (`source.textedit.deleting-words-keeps-ink`): one of the reading
    /// kinds with no counting transcription at all -- a line drawn by its baseline, a word a segmenter
    /// found. Shown as such, never hidden. An EMPTIED line is not this: it has a reading, an empty one.
    static func lacksReading(_ segment: Segment) -> Bool {
        segment.text == nil && readingKinds.contains(segment.kind.lowercased())
    }

    /// Why a word has no reading of its own, when the engine said ("the line's reading has 9 words, its boxes 10").
    static func noReadingReason(_ segment: Segment) -> String? {
        guard let reason = segment.metadata?["no_reading_reason"]?.value as? String, !reason.isEmpty else { return nil }
        return reason
    }

    /// A row's words: its kind and its place on the level, then its reading when it has one ("Line 6 · ܐܒܪܗܡ…"),
    /// so a read line keeps its number like an unread one (#5505). `numbered: false` for a list gathered across
    /// pages, where a row's index is no place. A cell is named by its place already, so it takes no count.
    /// `direction` is the segment's resolved one (#5199): its words are an isolate in it, so a Syriac line
    /// reads right to left after the Latin kind and never reorders it. A caption stays one row, so a
    /// vertical line's words are isolated as written rather than stacked.
    /// The Segments list's first row (#6415, `source.editor.segments-list-starts-at-the-page-with-its-orders`): the page
    /// by its name, and what it holds ("19 lines, 2 regions"); shown only at the page's top level.
    struct PageRow: Equatable {
        let title: String
        let detail: String
    }

    static func pageRow(name: String?, segments: [Segment], parentId: String?) -> PageRow? {
        guard parentId == nil, !segments.isEmpty else { return nil }
        return PageRow(title: name ?? "Page", detail: InspectorMaking.counts(segments))
    }

    /// The place a row's number counts from (#6476: one numbering everywhere): a region among the page's regions -- lines
    /// folded under an earlier region would otherwise make the second one "Region 25" -- any other row by its place.
    static func numberingPlace(of segment: Segment?, at index: Int, among segments: [Segment]) -> Int {
        guard let segment, segment.kind == "region",
              let place = segments.filter({ $0.kind == "region" }).firstIndex(where: { $0.id == segment.id }) else { return index }
        return place
    }

    static func rowLabel(_ segment: Segment?, at index: Int, direction: String? = nil, numbered: Bool = true) -> String {
        let kind = segment.map(InspectorPath.name(of:)) ?? "Segment"
        // A segment given a name reads as it, in place of its kind and number (`source.editor.rename-in-place`).
        let name = OrderRename.name(of: segment)
        let named = name ?? (segment?.cell != nil ? kind : "\(kind) \(index + 1)")
        guard let text = segment?.text?.trimmingCharacters(in: .whitespaces), !text.isEmpty else {
            guard let segment, lacksReading(segment) else { return named }
            // A word the line's reading could not be tied to says why (`no_reading_reason`, #7332), not "No reading".
            return named + " · " + (noReadingReason(segment) ?? "No reading")
        }
        let horizontal = direction == "ttb" || direction == "btt" ? nil : direction
        return "\(numbered ? named : name ?? kind) · \(SegmentLabel.layout(text, direction: horizontal).text)"
    }

    /// The segment with the words its row shows (#6492): the counting reading's when the page's compare answer has one,
    /// else its own text.
    static func showing(_ shown: String?, on segment: Segment?) -> Segment? {
        guard let shown, var segment else { return segment }
        segment.text = shown
        return segment
    }

    /// What an unread row's help says to do (#5505); nil for a row with a reading or of a kind that has none.
    static func rowHelp(_ segment: Segment?) -> String? {
        guard let segment, lacksReading(segment) else { return nil }
        return "No text yet. Type it with Correct This Line, or read the page again."
    }
}

/// `segment.convert_and_edit` with no edit: the page's boxes become segments and its `as-written` order is
/// made from their order, one action with ⌘Z. What Create Named Order sends when the page has no order to
/// copy (#5204).
struct ConvertPageRequest: Encodable, Equatable {
    let documentId: String

    enum CodingKeys: String, CodingKey { case documentId = "document_id" }
}
