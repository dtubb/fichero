@testable import Fichero
import Foundation
import Testing

/// `panes.chrome.one-filter-pattern` (owner 2026-11-27): the Source view's Filter is the find on the page; what it
/// finds is highlighted over the image.
struct PageFindTests {
    private func box(_ text: String, _ level: String) -> OCRGeometryBox {
        OCRGeometryBox(text: text, bbox: [0, 0, 0.1, 0.1], level: level, confidence: nil)
    }

    @Test("the lines that hold the text are found, case and accents folded")
    func linesMatchFolded() {
        let boxes = [box("Sermones de Fray Martín", "line"), box("Tomo de aquarta", "line"), box("Martin", "word")]
        #expect(PageFind.matches(boxes, query: "martin").map(\.text) == ["Sermones de Fray Martín"])
    }

    @Test("a page with no lines finds its words; regions are never washed")
    func wordsWhenNoLines() {
        let boxes = [box("Sermones Martin", "region"), box("Martin", "word"), box("Fray", "word")]
        #expect(PageFind.matches(boxes, query: "mart").map(\.text) == ["Martin"])
    }

    @Test("an empty or blank query finds nothing")
    func emptyFindsNothing() {
        let boxes = [box("Tomo", "line")]
        #expect(PageFind.matches(boxes, query: "").isEmpty)
        #expect(PageFind.matches(boxes, query: "  ").isEmpty)
    }
}
