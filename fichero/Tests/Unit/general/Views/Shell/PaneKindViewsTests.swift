@testable import Fichero
import Foundation
import Testing

/// The owner, 2026-11-28: Pane ▸ holds each kind as a submenu of its views, so a pane becomes Items as a List, or Source
/// in Segments, in one choice (`panes.head.one-menu-button`).
@MainActor
struct PaneKindViewsTests {
    @Test("Pane ▸ Items ▸ lists the Items views a person can pick")
    func itemsViews() {
        #expect(PaneSpec.Kind.library.viewChoices.map(\.id) == ViewDisplayMode.selectableCases.map(\.rawValue))
        #expect(PaneSpec.Kind.library.viewChoices.map(\.title) == ViewDisplayMode.selectableCases.map(\.label))
    }

    @Test("Pane ▸ Source ▸ lists Read, Segments and Image")
    func sourceViews() {
        #expect(PaneSpec.Kind.preview.viewChoices.map(\.id) == PreviewWorkMode.allCases.map(\.rawValue))
    }

    /// The owner, 2026-11-28 (a screenshot): Items and Source had their views under Pane ▸, Reader and Segments did not.
    @Test("Pane ▸ Reader, Segments, Activity and Chat list their views too")
    func everyKindListsItsViews() {
        #expect(PaneSpec.Kind.reading.viewChoices.map(\.id) == ReaderLens.allCases.map(\.rawValue))
        #expect(PaneSpec.Kind.segments.viewChoices.map(\.id) == SegmentsPane.Lens.allCases.map(\.rawValue))
        #expect(PaneSpec.Kind.activity.viewChoices.map(\.id) == ActivityPane.Tab.allCases.map(\.rawValue))
        #expect(PaneSpec.Kind.activityGraphs.viewChoices.map(\.id) == ActivityPane.Tab.allCases.map(\.rawValue))
        #expect(PaneSpec.Kind.chat.viewChoices.map(\.id) == ChatSurfaceTab.allCases.map(\.rawValue))
        for kind in PaneSpec.Kind.selectableKinds where kind != .models {
            #expect(!kind.viewChoices.isEmpty, "\(kind.title) has no views under Pane ▸")
        }
    }

    @Test("a view asked for a pane is taken once, by that pane only")
    func aRequestIsTakenOnceByItsPane() {
        let mine = UUID(), other = UUID()
        var pending: [UUID: String] = [mine: "lines", other: "grid"]
        #expect(PaneViewRequest.take(&pending, for: mine) == "lines")
        #expect(PaneViewRequest.take(&pending, for: mine) == nil, "taken once")
        #expect(pending[other] == "grid", "another pane's request is left for it")
        #expect(PaneViewRequest.take(&pending, for: nil) == nil)
    }

    /// The owner, 2026-11-28: Split Right ▸ and Split Below ▸ split straight into a kind and its view; the view goes to
    /// the pane the split added, found among that kind's panes.
    @Test("the pane a split added is the one leaf that was not there before")
    func theSplitsNewPane() {
        let old = UUID(), new = UUID()
        #expect(PaneViewRequest.newLeaf(before: [old], after: [old, new]) == new)
        #expect(PaneViewRequest.newLeaf(before: [old], after: [old]) == nil, "nothing was added")
    }
}
