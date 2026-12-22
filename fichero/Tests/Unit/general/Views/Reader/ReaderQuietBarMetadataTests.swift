@testable import Fichero
import XCTest

/// The quiet Reader bar (`panes.chrome.one-filter-pattern`, #8334): exactly one Metadata button, and the Filter is the
/// last item at the far right, as in every pane's bottom bar. Source-surface guard in the style of
/// `LibraryBottomActionBarSurfaceTests`: it reads the view source, not a rendered tree.
final class ReaderQuietBarMetadataTests: XCTestCase {
    private static func source(_ relativePath: String) throws -> String {
        try String(contentsOf: AppSource.root().appendingPathComponent(relativePath), encoding: .utf8)
    }

    /// The text of `quietBody`: from its declaration to the Metadata helper that follows it.
    private static func quietBody(in toolbar: String) throws -> Substring {
        let start = try XCTUnwrap(toolbar.range(of: "private var quietBody: some View {"))
        let end = try XCTUnwrap(toolbar.range(of: "/// The bar's Metadata", range: start.upperBound..<toolbar.endIndex))
        return toolbar[start.lowerBound..<end.lowerBound]
    }

    func testQuietBarHasOneMetadataButtonWhenSegmentsFilterIsOn() throws {
        let toolbar = try Self.source("Views/Reader/ReaderToolbar.swift")
        let quiet = try Self.quietBody(in: toolbar)
        // The page's Metadata is passed into the segments bar as its one button; quietBody adds no second one.
        XCTAssertTrue(quiet.contains("SegmentsFilterBar(") && quiet.contains("metadataButton: AnyView(whatToShowMenu)"),
                      "the segments bar must carry the page's Metadata as its one metadata button")
        XCTAssertFalse(quiet.contains("PaneMetadataButton"),
                       "quietBody must not add a Metadata button of its own beside the segments bar")
        // whatToShowMenu appears once for the segments bar and once for the no-segments trailing slot, never twice in one case.
        XCTAssertEqual(quiet.components(separatedBy: "whatToShowMenu").count - 1, 2)
    }

    func testFilterIsTheLastItemOfTheSegmentsBar() throws {
        let toolbar = try Self.source("Views/Reader/ReaderToolbar.swift")
        let quiet = try Self.quietBody(in: toolbar)
        // The bar follows the spacer, so it is pinned to the far right, and nothing trails it in the content.
        let spacer = try XCTUnwrap(quiet.range(of: "Spacer(minLength: 0)"))
        let bar = try XCTUnwrap(quiet.range(of: "SegmentsFilterBar("))
        XCTAssertLessThan(spacer.lowerBound, bar.lowerBound, "the segments bar must follow the spacer, at the far right")
        let segments = try Self.source("Views/Segments/SegmentsFilterBar.swift")
        let metadata = try XCTUnwrap(segments.range(of: "metadataButton ?? AnyView(PaneMetadataButton"))
        let field = try XCTUnwrap(segments.range(of: "PaneFilterField(text: $filter.query"))
        XCTAssertLessThan(metadata.lowerBound, field.lowerBound, "Metadata comes before the Filter, which is last")
        XCTAssertEqual(segments.components(separatedBy: "PaneFilterField(").count - 1, 1, "one Filter field in the segments bar")
    }
}
