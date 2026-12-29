@testable import Fichero
import XCTest

/// Tests for the pure highlight-range computation behind the reader annotation
/// rendering (#2458). Stale/out-of-bounds spans must degrade gracefully.
final class AnnotationHighlightTests: XCTestCase {

    private func annotation(
        _ start: Int?, _ end: Int?, kind: AnnotationKind = .highlight,
        color: String? = nil, lost: Bool = false
    ) -> DocumentAnnotation {
        DocumentAnnotation(
            id: UUID().uuidString, pageId: "p1", charStart: start, charEnd: end,
            kind: kind, color: color, needsReanchor: lost
        )
    }

    private func ranges(for annotations: [DocumentAnnotation], inUTF16Count count: Int) -> [Range<Int>] {
        AnnotationHighlight.spans(for: annotations, inUTF16Count: count).spans.map(\.range)
    }

    func testValidSpanProducesRange() {
        let ranges = ranges(for: [annotation(2, 5)], inUTF16Count: 10)
        XCTAssertEqual(ranges, [2..<5])
    }

    func testSpanEndAtContentLengthIsKept() {
        let ranges = ranges(for: [annotation(0, 10)], inUTF16Count: 10)
        XCTAssertEqual(ranges, [0..<10])
    }

    func testSpanBeyondContentIsSkipped() {
        // Stale offsets after the page was edited shorter.
        let ranges = ranges(for: [annotation(8, 20)], inUTF16Count: 10)
        XCTAssertTrue(ranges.isEmpty)
    }

    func testEmptyOrInvertedSpanIsSkipped() {
        XCTAssertTrue(ranges(for: [annotation(5, 5)], inUTF16Count: 10).isEmpty)
        XCTAssertTrue(ranges(for: [annotation(6, 4)], inUTF16Count: 10).isEmpty)
    }

    func testNegativeStartIsSkipped() {
        XCTAssertTrue(ranges(for: [annotation(-1, 4)], inUTF16Count: 10).isEmpty)
    }

    func testAnnotationWithoutSpanIsSkipped() {
        XCTAssertTrue(ranges(for: [annotation(nil, nil, kind: .note)], inUTF16Count: 10).isEmpty)
        XCTAssertTrue(ranges(for: [annotation(3, nil)], inUTF16Count: 10).isEmpty)
    }

    func testRangesAreSortedByStart() {
        let ranges = ranges(
            for: [annotation(6, 8), annotation(0, 2), annotation(3, 5)],
            inUTF16Count: 10
        )
        XCTAssertEqual(ranges, [0..<2, 3..<5, 6..<8])
    }

    func testTheChosenColourTravelsWithTheSpan() {
        let result = AnnotationHighlight.spans(for: [annotation(1, 4, color: "#30D158")], inUTF16Count: 10)
        XCTAssertEqual(result.spans.first?.colorHex, "#30D158")
        XCTAssertEqual(AnnotationHighlight.rgb(hex: "#FF0000")?.red, 1)
        XCTAssertNil(AnnotationHighlight.rgb(hex: "red"))
    }

    func testAFlaggedHighlightIsShownNotDropped() {
        let inside = AnnotationHighlight.spans(for: [annotation(1, 4, lost: true)], inUTF16Count: 10)
        XCTAssertEqual(inside.spans.map(\.isLost), [true])
        let outside = AnnotationHighlight.spans(for: [annotation(8, 20, lost: true)], inUTF16Count: 10)
        XCTAssertTrue(outside.spans.isEmpty)
        XCTAssertEqual(outside.unplaced, 1)
    }
}
