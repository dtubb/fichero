import FicheroAPIClient
import Foundation

/// What the Inspector inspects, as segments, and the path head above it (ruled 2026-09-27,
/// `segment-editor.md`, the Inspector ruling): Source › page › block › line › word, where clicking a crumb inspects
/// that level. Pure, like `ReadingOrderMove`: the rules live where a test can reach them.
struct InspectorPath: Equatable {
    struct Crumb: Equatable, Identifiable {
        let segmentId: String
        let kind: String
        /// "Line", "Block" -- the level, which is what a crumb names; the words are the Text section's.
        /// A table cell is named by its place: "Cell, Row 3, Column 1" (#5168).
        let label: String
        var id: String { segmentId }
    }

    /// What a segment is called where its level is named -- the path head, the Segments pane's rows:
    /// its kind, or for a table cell its place in the table (#5168).
    static func name(of segment: Segment) -> String {
        guard let place = cellPlace(segment.cell) else { return segment.kind.capitalized }
        return "Cell, " + place
    }

    /// A cell's place counted from 1, as people count ("Row 3, Column 1"; "Rows 3–4, Column 1" for a
    /// span). The file counts from 0 (PAGE's `TableCell`), so row 2 there is Row 3 here.
    static func cellPlace(_ cell: Components.Schemas.TableCellPlace?) -> String? {
        guard let cell else { return nil }
        let span = { (name: String, start: Int, count: Int) -> String in
            count > 1 ? "\(name)s \(start + 1)–\(start + count)" : "\(name) \(start + 1)"
        }
        return span("Row", cell.row, cell.rowSpan ?? 1) + ", " + span("Column", cell.column, cell.columnSpan ?? 1)
    }

    /// Outermost first, ending at the inspected segment. EMPTY means the page itself: a mixed
    /// selection whose segments share no parent segment.
    let crumbs: [Crumb]

    /// The path to one segment among its page's segments; nil when it is not among them.
    ///
    /// A parent missing from the list ENDS the walk rather than guessing one, and so does a cycle:
    /// a path with a crumb nobody can open would be worse than a shorter true one.
    static func to(_ segmentId: String, in segments: [Segment]) -> InspectorPath? {
        let byId = Dictionary(segments.map { ($0.id, $0) }, uniquingKeysWith: { first, _ in first })
        guard var current = byId[segmentId] else { return nil }
        var chain = [current]
        var seen: Set<String> = [current.id]
        while let parentId = current.parentSegmentId, let parent = byId[parentId], seen.insert(parentId).inserted {
            chain.append(parent)
            current = parent
        }
        return InspectorPath(crumbs: chain.reversed().map { Crumb(segmentId: $0.id, kind: $0.kind, label: name(of: $0)) })
    }

    /// A MIXED selection shows its nearest common parent (ruled): the longest path every selected
    /// segment's path starts with. Nil when any selected id is not on the page.
    static func common(_ segmentIds: [String], in segments: [Segment]) -> InspectorPath? {
        let paths = segmentIds.compactMap { to($0, in: segments) }
        guard let first = paths.first, paths.count == segmentIds.count else { return nil }
        var shared = first.crumbs
        for path in paths.dropFirst() {
            shared = zip(shared, path.crumbs).prefix { $0 == $1 }.map(\.0)
        }
        return InspectorPath(crumbs: shared)
    }

    /// "3 lines, 1 word": a mixed selection's count by kind, most first, then by name.
    static func kindCounts(_ segmentIds: [String], in segments: [Segment]) -> [(kind: String, count: Int)] {
        let wanted = Set(segmentIds)
        var counts: [String: Int] = [:]
        for segment in segments where wanted.contains(segment.id) {
            counts[segment.kind, default: 0] += 1
        }
        return counts.map { (kind: $0.key, count: $0.value) }
            .sorted { $0.count != $1.count ? $0.count > $1.count : $0.kind < $1.kind }
    }

    /// The Source view's selection on one page as segment ids -- what the Inspector inspects. Its box
    /// indices are resolved against the boxes of the pass the Preview DRAWS (`SegmentDisplay.selected`, the
    /// one answer; #5467), read through the selection's own identity keys (`resolvedIndices(in:)`), so a list
    /// that changed order is not misread. A selection scoped to any other pass names boxes that are not on
    /// screen and resolves to nothing. The ONE resolution, called by `SourceSectionView` and its tests.
    @MainActor
    static func selectedSegmentIds(selection: RegionSelection, documentId: String, store: SegmentStore) -> [String] {
        guard !selection.isEmpty, selection.documentId == documentId,
              let shown = SegmentDisplay.selected(for: documentId, store: store),
              SegmentDisplay.selectionScope(artifactId: shown.artifactId, passId: shown.passId) == selection.artifactId
        else { return [] }
        let boxes = shown.geometry.boxes
        return selection.resolvedIndices(in: boxes).compactMap { boxes.indices.contains($0) ? boxes[$0].segmentId : nil }
    }

    /// The INVERSE (#5155, one selection across the three surfaces): make `segmentIds` the Source
    /// view's selection on this page -- a row picked in the Order list, the Reader's caret line.
    /// Written in the shown pass's scope and box indices, so the boxes light and the Inspector (which
    /// reads the same selection back through `selectedSegmentIds`) inspects them. Ids of another pass
    /// than the one shown are left out: they are not on screen to be selected. Answers the ids selected.
    @MainActor
    @discardableResult
    static func select(
        segmentIds: [String], into selection: RegionSelection, documentId: String, store: SegmentStore
    ) -> [String] {
        guard let shown = SegmentDisplay.selected(for: documentId, store: store),
              let scope = SegmentDisplay.selectionScope(artifactId: shown.artifactId, passId: shown.passId)
        else { return [] }
        // A segment's index is its place among the DRAWN boxes, read from them, not from the store again.
        let indexById = Dictionary(
            shown.geometry.boxes.enumerated().compactMap { index, box in box.segmentId.map { ($0, index) } },
            uniquingKeysWith: { first, _ in first }
        )
        let picked = segmentIds.compactMap { id in indexById[id].map { (id, $0) } }
        guard !picked.isEmpty else { return [] }
        selection.selectAll(picked.map(\.1), artifactId: scope, documentId: documentId, in: shown.geometry.boxes)
        return picked.map(\.0)
    }

    /// The rows a LIST picked (the Segments pane, the Order tab), made the shared selection in the list's own order so it
    /// reads top to bottom. Always written: the Segments pane's pick never reached the Preview or the Inspector because
    /// the list called `onSelected?(select(...))`, and an optional call with no callback never evaluates its argument
    /// (#6476). Answers the ids selected.
    @MainActor
    @discardableResult
    static func selectListPicks(
        _ picked: Set<String>, order: [String], into selection: RegionSelection, documentId: String, store: SegmentStore
    ) -> [String] {
        let inOrder = order.filter(picked.contains)
        return select(
            segmentIds: inOrder.isEmpty ? picked.sorted() : inOrder, into: selection, documentId: documentId, store: store
        )
    }

    /// Up/Down over the selected segments (#6457): the selection moves one place in reading order, as Finder's does, and
    /// Shift adds the next one beyond the far end. The edge stops it (no wrap). Answers the ids now selected, or nil when
    /// nothing moves (an id not in the order, or the edge), so the key keeps its other job.
    static func stepped(
        _ selected: [String], in order: [String], by step: Int, extend: Bool, startsFromNothing: Bool = false
    ) -> [String]? {
        guard step != 0, !order.isEmpty else { return nil }
        // Nothing selected is where the keys START, as in Finder: Down takes the first, Up the last (#6474 -- with this
        // answering nil the arrows did nothing in a window until something had been clicked).
        // Only on surfaces whose arrows have no other job (the Inspector, the Lines list): the Preview's pan and page with them.
        if selected.isEmpty { return startsFromNothing ? [step > 0 ? order[0] : order[order.count - 1]] : nil }
        let places = selected.compactMap { order.firstIndex(of: $0) }.sorted()
        guard let first = places.first, let last = places.last else { return nil }
        let target = step > 0 ? last + step : first + step
        guard order.indices.contains(target) else { return nil }
        guard extend else { return [order[target]] }
        return Array(Set(places + [target])).sorted().map { order[$0] }
    }

    /// The step a Shift+arrow takes in a list that extends (#6457): nil without Shift, so a plain arrow keeps its other job.
    static func extendPlaces(_ places: Int, shift: Bool) -> Int? { shift && places != 0 ? places : nil }

    /// The order Up/Down step through: the order the lists show (#6422), the page's other boxes after it as written; with
    /// none shown, the boxes as written. So a step after a reorder goes where the list on screen says (#6457).
    static func stepOrder(boxes: [String], shownOrder: [String]?) -> [String] {
        guard let shownOrder else { return boxes }
        let onPage = Set(boxes)
        let listed = shownOrder.filter(onPage.contains)
        let listedSet = Set(listed)
        return listed + boxes.filter { !listedSet.contains($0) }
    }

    /// Up/Down on the shared selection (#6457), for any surface that has focus: the order is the shown page's boxes in reading order,
    /// the selection moves through `select` so the Preview, the Reader and the Inspector change together. False when nothing moves.
    @MainActor
    static func stepSelection(
        by step: Int, extend: Bool, startsFromNothing: Bool = false, selection: RegionSelection, documentId: String,
        store: SegmentStore
    ) -> Bool {
        guard let shown = SegmentDisplay.selected(for: documentId, store: store) else { return false }
        let order = stepOrder(
            boxes: shown.geometry.boxes.compactMap(\.segmentId), shownOrder: store.orderShownByDocument[documentId]
        )
        let selected = selectedSegmentIds(selection: selection, documentId: documentId, store: store)
        guard let next = stepped(
            selected, in: order, by: step, extend: extend, startsFromNothing: startsFromNothing
        ) else { return false }
        select(segmentIds: next, into: selection, documentId: documentId, store: store)
        return true
    }

    /// REVEAL (#5424, `reader.order.reveal-line-in-preview`): select `segmentIds` exactly as `select`
    /// does, then ask the pane owning `selection` to scroll and zoom to their boxes (their union). The
    /// ONE reveal action: the Order tab's and the Order pane's double-click and the Reader's line click
    /// all call this, so they cannot disagree about the box or the rect. Answers the ids selected.
    @MainActor
    @discardableResult
    static func reveal(
        segmentIds: [String], into selection: RegionSelection, documentId: String, store: SegmentStore
    ) -> [String] {
        let picked = select(segmentIds: segmentIds, into: selection, documentId: documentId, store: store)
        guard !picked.isEmpty, let boxes = SegmentDisplay.selected(for: documentId, store: store)?.geometry.boxes,
              let rect = union(selection.resolvedIndices(in: boxes).map { boxes[$0].bbox })
        else { return picked }
        selection.reveal(rect)
        return picked
    }

    /// A selection the Inspector's OWN Order list wrote (#4981, #5424): the box lights in the Preview,
    /// but the Inspector stays on what it was showing (`shown`; empty is the page), so the list being
    /// clicked does not vanish under the second click of a double-click. Any other selection -- a
    /// Preview click, the Order pane, the Reader -- is followed, as #5155 rules.
    struct Hold: Equatable {
        let wrote: [String]
        let shown: [String]

        /// What the Inspector inspects, given the focused pane's selection.
        static func inspected(_ selected: [String], held: Hold?) -> [String] {
            // The same ids in another order are the same selection: `select` answers them in the click's order and the Preview
            // hands them back in box order, and a mismatch ended the hold, so the Order list's own click swapped the whole
            // Source section (its tab bar with it) for the line's inspector.
            guard let held, Set(held.wrote) == Set(selected) else { return selected }
            return held.shown
        }
    }

    /// The smallest normalized `[x, y, w, h]` holding every rect; nil when none is a whole rect.
    static func union(_ rects: [[Double]]) -> [Double]? {
        let whole = rects.filter { $0.count >= 4 }
        guard let minX = whole.map({ $0[0] }).min(), let minY = whole.map({ $0[1] }).min(),
              let maxX = whole.map({ $0[0] + $0[2] }).max(), let maxY = whole.map({ $0[1] + $0[3] }).max()
        else { return nil }
        return [minX, minY, maxX - minX, maxY - minY]
    }
}
