@testable import Fichero
import XCTest

/// The quiet Reader bar (`panes.chrome.one-filter-pattern`, #8334): exactly one Metadata button, and the Filter is the
/// last item at the far right, as in every pane's bottom bar. Driven through the layout the bar is built from.
final class ReaderQuietBarMetadataTests: XCTestCase {
    func testQuietBarHasOneMetadataButtonWithOrWithoutSegments() {
        for hasSegments in [true, false] {
            let layout = ReaderQuietBarLayout.items(hasSegments: hasSegments)
            let all = layout.content + layout.trailing
            XCTAssertEqual(all.map(\.metadataCount).reduce(0, +), 1, "one Metadata (segments: \(hasSegments))")
            XCTAssertEqual(all.map(\.filterCount).reduce(0, +), 1, "one Filter (segments: \(hasSegments))")
        }
    }

    func testFilterIsTheLastItemWhereItLives() {
        let segments = ReaderQuietBarLayout.items(hasSegments: true)
        XCTAssertEqual(segments.content, [.segmentsBar], "the segments bar carries Metadata then Filter")
        XCTAssertEqual(segments.trailing, [.pin], "nothing else carries them")
        XCTAssertEqual(ReaderQuietBarLayout.items(hasSegments: false).trailing.last, .filter)
    }
}
