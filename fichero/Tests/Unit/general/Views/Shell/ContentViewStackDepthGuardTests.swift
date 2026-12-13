@testable import Fichero
import XCTest

/// #7750: ContentView's window chain is mounted as `ChainSegmentModifier` nodes, one per segment, so no single body
/// carries the whole modifier stack on the main thread's stack.
final class ContentViewStackDepthGuardTests: XCTestCase {
    /// The chain's depth and order: the sidebar column, then each decoration segment outward.
    func testTheChainIsFiveSegmentsInTheOrderTheyWrap() {
        XCTAssertEqual(
            ChainSegmentModifier.Kind.allCases,
            [.sidebar, .decorated, .requestBuses, .busScope, .mainContent])
    }
}
