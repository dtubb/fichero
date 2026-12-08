@testable import Fichero
import XCTest

/// The stall profile's dominant class (stalls.log 2026-08-24: ~340s/day of
/// main-thread time inside value-witness copies of SidebarView /
/// ReaderToolbar / DocumentTabView / Document) is a function of these types'
/// VALUE SIZE — every graph update copies them through gesture and
/// conditional wrappers. This test is the measurement the slimming program
/// works from, and a ratchet: a type that grows past its recorded ceiling
/// fails here BEFORE it grows the stall log.
///
/// Ceilings = measured 2026-08-25 values + headroom (Document 400,
/// SidebarView 1088, ReaderToolbar 592, DocumentTabView 713, LibraryView
/// 3672, ContentView 4832): room for a field or two, a hard stop for
/// another embedded array. NOTE the declared structs are the multiplier,
/// not the whole cost — the copies the stall log sampled are of the
/// COMPOSED body values (nested _ConditionalContent/gesture generics),
/// which the #4331 AnyView caps bound at case boundaries.
final class ViewValueSizeTests: XCTestCase {
    private func assertSize<T>(_ type: T.Type, atMost ceiling: Int) {
        let size = MemoryLayout<T>.size
        print("view-value-size: \(String(describing: type)) = \(size) bytes")
        XCTAssertLessThanOrEqual(
            size, ceiling,
            "\(type) grew past \(ceiling) bytes — every main-thread graph "
            + "update copies this value; shrink or box before shipping "
            + "(see stalls.log 2026-08-24 analysis)"
        )
    }

    func testStallImplicatedValueSizes() {
        assertSize(Document.self, atMost: 512)
        assertSize(SidebarView.self, atMost: 1536)
        // 1024 → 1056: the quiet bar's Filter text, one `Binding<String>?` (32 bytes), `panes.chrome.one-filter-pattern` (#6741).
        // 1056 → 1088: Show Baselines and Show Selection, two `Binding<Bool>?` (16 bytes each) for the Source Show menu (#6741).
        assertSize(ReaderToolbar.self, atMost: 1088)
        assertSize(DocumentTabView.self, atMost: 1024)
        assertSize(LibraryView.self, atMost: 4096)
        // 5632 → 5760 (workspaces state) → 5824 (2026-08-30 evening: the
        // run-context SceneStorage string) → 5864 (2026-09-06: the workflow-bar
        // cost chip's @State stagedChainCost + stagedChainActualCost and nav's
        // stagedChainRunTask — legitimate feature state landed without bumping
        // this). This is the LAST raise: the deferred boxing (fold the
        // stagedChain* + workspace SceneStorage into one reference holder) is
        // now a hard follow-up owned by the workflow-bar lane — the next growth
        // must box, not raise. Bumped under a demo freeze; the refactor is
        // tracked for after, not rushed the night before travel.
        // 5864 → 6064 (2026-09-10: the Document `language` field + inspector
        // language attribute — legitimate feature state). This raise OVERRIDES the
        // "last raise" note above by creative-director decision; the boxing
        // follow-up (fold stagedChain* + workspace SceneStorage into one reference
        // holder) is now OVERDUE, not optional.
        assertSize(ContentView.self, atMost: 6064)
    }
}
