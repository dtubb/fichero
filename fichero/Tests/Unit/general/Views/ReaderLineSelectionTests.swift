@testable import Fichero
import FicheroAPIClient
import Foundation
import Testing

/// #5155: the Reader's caret line and the Source view's selection are one selection. What breaks
/// without these: a malformed page message selecting something anyway, or a segment id with a quote
/// in it breaking the script the app sends the page.
struct ReaderLineSelectionTests {
    @Test("a whole lineFocused message is read; a partial one is not")
    func parsesOnlyWholeMessages() {
        #expect(ReaderLineSelection.focus(from: ["pageId": "p1", "segmentId": "l7"]) == .init(pageId: "p1", segmentId: "l7"))
        #expect(ReaderLineSelection.focus(from: ["pageId": "p1"]) == nil)
        #expect(ReaderLineSelection.focus(from: ["pageId": "", "segmentId": "l7"]) == nil)
    }

    @Test("the ids reach the page as a JSON array, safely escaped, through an optional call")
    func showLinesScriptIsSafe() throws {
        let script = ReaderLineSelection.showLinesScript(["a", #"b"); alert("x"#])
        #expect(script.hasPrefix("window.fichero?.showLines?.(") && script.hasSuffix(");"))
        let json = String(script.dropFirst("window.fichero?.showLines?.(".count).dropLast(2))
        let ids = try JSONSerialization.jsonObject(with: Data(json.utf8)) as? [String]
        #expect(ids == ["a", #"b"); alert("x"#])
        #expect(ReaderLineSelection.showLinesScript([]) == "window.fichero?.showLines?.([]);")
    }

    @Test("the Reader's lines follow the picked order; a line it lacks comes last; no order changes nothing (#6576)")
    func linesFollowThePickedOrder() {
        func line(_ id: String) -> Segment {
            Segment(
                id: id, provisional: false, documentId: "p1", passId: "p", kind: "line", kindRaw: nil,
                parentSegmentId: nil, provenanceKind: .externalImport,
                anchor: SourceAnchorValue(generated: Components.Schemas.SourceAnchorOutput(documentId: "p1")),
                baseline: nil, text: nil, confidence: nil, sourceArtifactId: nil, boxIndex: nil, pageIndex: nil, metadata: nil
            )
        }
        let lines = ["a", "b", "c", "d"].map(line)
        #expect(ReaderLines.ordered(lines, by: ["c", "a", "x", "b"]).map(\.id) == ["c", "a", "b", "d"])
        #expect(ReaderLines.ordered(lines, by: []).map(\.id) == ["a", "b", "c", "d"])
    }

    @Test("a load's own order steps are never remembered; the person's pick after it is (#6576)")
    func onlyThePersonsPickIsRemembered() {
        let loading = ReaderLines.SettledOrder?.none
        #expect(ReaderLines.orderToRemember(newId: "as-written", settled: loading, documentId: "p2") == nil)
        let otherItem = ReaderLines.SettledOrder(documentId: "p1", orderId: "o2")
        #expect(ReaderLines.orderToRemember(newId: "as-written", settled: otherItem, documentId: "p2") == nil)
        let settled = ReaderLines.SettledOrder(documentId: "p2", orderId: "o2")
        #expect(ReaderLines.orderToRemember(newId: "o2", settled: settled, documentId: "p2") == nil)
        #expect(ReaderLines.orderToRemember(newId: nil, settled: settled, documentId: "p2") == nil)
        #expect(ReaderLines.orderToRemember(newId: "o3", settled: settled, documentId: "p2") == "o3")
    }

    @Test("the order chosen is remembered per item, and cleared when none is chosen (#6576)")
    func theChosenOrderIsRememberedPerItem() throws {
        let defaults = try #require(UserDefaults(suiteName: "ReaderOrderMemoryTests"))
        defaults.removePersistentDomain(forName: "ReaderOrderMemoryTests")
        let memory = ReaderLines.OrderMemory(defaults: defaults)
        memory.remember("o2", for: "p1")
        #expect(memory.chosen(for: "p1") == "o2" && memory.chosen(for: "p2") == nil)
        memory.remember(nil, for: "p1")
        #expect(memory.chosen(for: "p1") == nil)
    }
}
