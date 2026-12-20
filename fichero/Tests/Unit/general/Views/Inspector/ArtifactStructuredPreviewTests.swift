@testable import Fichero
import XCTest

/// #8115: the inspector's structured artifact preview shows the whole artifact, never a clipped few lines.
final class ArtifactStructuredPreviewTests: XCTestCase {

    func testPlainTextOf200LinesKeepsAll200() {
        let content = (1...200).map { "line \($0)" }.joined(separator: "\n")
        let shown = ArtifactPanel.structuredDisplayText(content)
        XCTAssertEqual(shown.split(separator: "\n").count, 200)
        XCTAssertTrue(shown.hasSuffix("line 200"))
    }

    func testJSONArrayOf200ItemsKeepsAll200() {
        let content = "[" + (1...200).map { "{\"n\":\($0)}" }.joined(separator: ",") + "]"
        let shown = ArtifactPanel.structuredDisplayText(content)
        XCTAssertTrue(shown.contains("\"n\" : 200"))
        XCTAssertGreaterThanOrEqual(shown.split(separator: "\n").count, 200)
    }
}
