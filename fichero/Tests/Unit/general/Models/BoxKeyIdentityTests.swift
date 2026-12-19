@testable import Fichero
import Testing

/// Several unread or unshaped segments share a zero rect and no text. Keyed by shape alone they were one box: a
/// multi-pick found the first every time (only it lit), and a colour looked up by key was the first one's.
@MainActor
struct BoxKeyIdentityTests {
    private func box(id: String?, bbox: [Double] = [0, 0, 0, 0], level: String = "line", text: String = "") -> OCRGeometryBox {
        var box = OCRGeometryBox(
            text: text, bbox: bbox, level: level, confidence: nil, pageIndex: nil, charStart: nil, charEnd: nil,
            provider: nil, source: nil
        )
        box.segmentId = id
        return box
    }

    @Test("a multi-pick of segments with the same rect and no text selects them all")
    func multiPickKeepsEveryBox() {
        let boxes = [box(id: "a"), box(id: "b"), box(id: "c")]
        let selection = RegionSelection()
        selection.selectAll([0, 1, 2], artifactId: "x", documentId: "d", in: boxes)
        #expect(selection.resolvedIndices(in: boxes) == [0, 1, 2])
    }

    @Test("geometry with no ids still matches by shape, as before")
    func idlessGeometryMatchesByShape() {
        let withIds = [box(id: "a", bbox: [0.1, 0.1, 0.2, 0.2])]
        let without = [box(id: nil, bbox: [0.1, 0.1, 0.2, 0.2])]
        #expect(BoxKey(withIds[0]) == BoxKey(without[0]))
    }

    @Test("two ids that differ are two keys")
    func differentIdsDiffer() {
        #expect(BoxKey(box(id: "a")) != BoxKey(box(id: "b")))
    }

    @Test("a selected line stays selected when an edit moves its outline (vertex drag, then undo)")
    func selectionSurvivesAnEditOfTheShape() {
        let before = [box(id: "a", bbox: [0.1, 0.1, 0.2, 0.2]), box(id: "b", bbox: [0.5, 0.5, 0.2, 0.2])]
        let selection = RegionSelection()
        selection.select(0, artifactId: "x", documentId: "d", in: before)
        let dragged = [box(id: "a", bbox: [0.1, 0.1, 0.3, 0.25]), before[1]]
        #expect(selection.resolvedIndices(in: dragged) == [0], "a vertex drag changed the bbox; the line is still the line")
        let undone = [before[1], box(id: "a", bbox: [0.1, 0.1, 0.2, 0.2])]
        #expect(selection.resolvedIndices(in: undone) == [1], "found by id after the refresh reorders the boxes")
    }

    /// `source.select.one-selection-at-every-level` (#6516): every surface reads the one shared selection back in its
    /// own list of the page's boxes, so a word or a character picked in one list must be that same segment in a list
    /// with another order, other levels left out, or a refreshed shape.
    @Test("a word or a character selected in one list is the same segment in another list", arguments: ["word", "character"])
    func aWordOrCharacterIsTheSameInAnotherList(level: String) {
        let rect = [0.1, 0.1, 0.05, 0.05]
        // Twins: the same box and the same text, as a repeated word or letter written over itself is.
        let first = box(id: "first", bbox: rect, level: level, text: "a")
        let second = box(id: "second", bbox: rect, level: level, text: "a")
        let picked = [box(id: "line", bbox: [0.1, 0.1, 0.5, 0.05]), first, second]
        let selection = RegionSelection()
        selection.select(2, artifactId: "x", documentId: "d", in: picked)

        let thisLevelOnly = [second, first]
        #expect(selection.resolvedIndices(in: thisLevelOnly) == [0], "the second twin, not the first box that looks like it")
        let reshaped = [box(id: "second", bbox: [0.2, 0.1, 0.05, 0.05], level: level, text: "a"), first]
        #expect(selection.resolvedIndices(in: reshaped) == [0], "found by id after its box moved")
        #expect(selection.resolvedIndices(in: [picked[0], first]).isEmpty, "a list without it selects nothing in its place")
    }

    @Test("two words, or two characters, with the same box and the same text stay two", arguments: ["word", "character"])
    func twinsStayTwo(level: String) {
        let rect = [0.1, 0.1, 0.05, 0.05]
        let boxes = [box(id: "first", bbox: rect, level: level, text: "a"), box(id: "second", bbox: rect, level: level, text: "a")]
        #expect(BoxKey(boxes[0]) != BoxKey(boxes[1]))
        let selection = RegionSelection()
        selection.selectAll([0, 1], artifactId: "x", documentId: "d", in: boxes)
        #expect(selection.resolvedIndices(in: boxes.reversed()) == [1, 0])
    }
}
