@testable import Fichero
import FicheroAPIClient
import Foundation
import Testing

/// Spec: docs/contributor_manual/specs/ui/segment-editor.md -- `segment-editor.outline.drop-target`. What a drop on a row
/// does (into a region, before a row at its level, or refused in words), the order a reorder below the top shows, and
/// the insertion line cleared on a drop, an exit and a cancel.
struct OrderDropDecisionTests {
    private func segment(_ id: String, kind: String, parent: String? = nil) -> Segment {
        Segment(
            id: id, provisional: false, documentId: "p1", passId: "p", kind: kind, kindRaw: nil,
            parentSegmentId: parent, provenanceKind: .externalImport,
            anchor: SourceAnchorValue(generated: Components.Schemas.SourceAnchorOutput(documentId: "p1")),
            baseline: nil, text: nil, confidence: nil, sourceArtifactId: nil, boxIndex: nil, pageIndex: nil, metadata: nil
        )
    }

    /// Region r1 holding lines l1, l2; region r2 holding l3.
    private var page: [Segment] {
        [segment("r1", kind: "region"), segment("l1", kind: "line", parent: "r1"), segment("l2", kind: "line", parent: "r1"),
         segment("r2", kind: "region"), segment("l3", kind: "line", parent: "r2")]
    }

    private var outline: [SegmentsPane.OutlineRow] { SegmentsPane.outline(page, top: ["r1", "r2"]) }

    private func decide(_ ids: [String], on target: String) -> OrderDrop.Decision {
        OrderDrop.decide(dragged: ids, on: target, segments: page, outline: outline)
    }

    @Test("line 2 dropped on line 1 goes before it, among its region's lines")
    func lineBeforeLine() throws {
        #expect(decide(["l2"], on: "l1") == .before("l1"))
        let level = try #require(OrderDrop.level(of: "l1", in: outline))
        #expect(level.parent == "r1" && level.ids == ["l1", "l2"])
        let moved = try ReadingOrderMove.move(
            orderId: "o", entries: level.ids.map { .init(entryId: $0, segmentId: $0, version: 0) },
            moving: ["l2"], before: "l1", parentSegmentId: level.parent
        ).get()
        #expect(moved.action == "reading_order.move")
    }

    @Test("a line dropped on another region goes into it; a line dropped on its own region reorders nothing")
    func ontoARegion() {
        #expect(decide(["l1"], on: "r2") == .into("r2"))
        #expect(decide(["l1"], on: "r1") == .refused(
            "Drop on a region to move rows into it; between rows only reorders rows of the same level."
        ))
    }

    @Test("a row on itself, a row from another level, and a row off the page are refused in words")
    func refusals() {
        if case .refused = decide(["l1"], on: "l1") {} else { Issue.record("a row dropped on itself must be refused") }
        if case .refused = decide(["l1"], on: "l3") {} else { Issue.record("a line from another region must be refused") }
        if case .refused = decide(["l1"], on: "nowhere") {} else { Issue.record("a row off the page must be refused") }
    }

    @Test("a reorder below the top shows at once: the outline follows the order's own sequence")
    func outlineFollowsTheOrder() {
        let shown = SegmentsPane.outline(page, top: ["r1", "r2"], order: ["r1", "l2", "l1", "r2", "l3"])
        #expect(shown.first?.children.map(\.segmentId) == ["l2", "l1"])
    }

    @Test("the insertion line and the lit row clear on a drop, on leaving the row and on a cancel")
    func indicatorClears() {
        var indicator = OrderDrop.Indicator()
        indicator.drag(over: "l1", .before("l1"), targeting: true)
        #expect(indicator.before == "l1" && indicator.onto == nil)
        indicator.clear()
        #expect(indicator == OrderDrop.Indicator())
        indicator.drag(over: "r2", .into("r2"), targeting: true)
        #expect(indicator.onto == "r2" && indicator.before == nil)
        indicator.drag(over: "r2", nil, targeting: false)
        #expect(indicator == OrderDrop.Indicator())
        indicator.drag(over: "l1", .refused("no"), targeting: true)
        #expect(indicator == OrderDrop.Indicator(), "a refused drop shows no line")
    }
}
