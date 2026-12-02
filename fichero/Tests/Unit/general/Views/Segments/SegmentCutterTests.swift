@testable import Fichero
import FicheroAPIClient
import Foundation
import Testing

/// Spec: docs/contributor_manual/specs/source/segment-editor.md -- `source.editor.cut-into-words-or-characters`. One
/// `segment.cut_into` for the selection (a region stands for its lines), nothing sent while a line has no reading, and
/// the alert's words. What breaks without these: a cut per line (many undos), or an unread line sent and refused by
/// the engine with no offer to read it.
@MainActor
@Suite(.tags(.paleography))
struct SegmentCutterTests {
    private func segment(_ id: String, _ kind: String, text: String? = nil, parent: String? = nil, version: Int? = 1) -> Segment {
        let anchor = SourceAnchorValue(
            generated: Components.Schemas.SourceAnchorOutput(documentId: "page-1", rect: [0, 0.2, 1, 0.05])
        )
        var made = Segment(
            id: id, provisional: false, documentId: "page-1", passId: "imported",
            kind: kind, kindRaw: nil, version: version, provenanceKind: .externalImport, anchor: anchor,
            baseline: nil, text: text, confidence: nil, language: nil, script: nil, direction: nil,
            sourceArtifactId: nil, boxIndex: 0, pageIndex: nil, metadata: nil
        )
        made.parentSegmentId = parent
        return made
    }

    @Test("read lines are one segment.cut_into with the level and the versions read")
    func oneCall() throws {
        let lines = [segment("a", "line", text: "en el"), segment("b", "line", text: "nombre", version: 4)]
        guard case .send(let call) = SegmentCutter.plan(lines, into: .character, among: lines) else {
            Issue.record("the cut was not planned"); return
        }
        let params = try #require(JSONSerialization.jsonObject(with: JSONEncoder().encode(call.params)) as? [String: Any])
        #expect(call.action == "segment.cut_into")
        #expect(params["segment_ids"] as? [String] == ["a", "b"])
        #expect(params["level"] as? String == "character")
        #expect(params["expected_versions"] as? [String: Int] == ["a": 1, "b": 4])
    }

    @Test("a region stands for its lines, the lines of a region inside it too; an unread one stops the cut and is named")
    func aRegionStandsForItsLines() {
        let all = [
            segment("r", "region"), segment("inner", "region", parent: "r"),
            segment("a", "line", text: "en el", parent: "r"), segment("b", "line", text: " ", parent: "inner"),
            segment("elsewhere", "line")
        ]
        #expect(SegmentCutter.lines(of: [all[0]], among: all).map(\.id) == ["a", "b"])
        #expect(SegmentCutter.plan([all[0]], into: .word, among: all) == .unread(["b"]))
    }

    @Test("a word is cut into characters only; nothing cuttable, or a segment not saved yet, sends nothing")
    func refusals() {
        let word = segment("w", "word", text: "en")
        #expect(SegmentCutter.isOffered(.character, for: [word]))
        #expect(!SegmentCutter.isOffered(.word, for: [word]))
        #expect(SegmentCutter.plan([word], into: .word, among: [word]) == .refused(.tooFew))
        #expect(SegmentCutter.plan([], into: .word, among: []) == .refused(.tooFew))
        let unsaved = segment("a", "line", text: "en el", version: nil)
        #expect(SegmentCutter.plan([unsaved], into: .word, among: [unsaved]) == .refused(.versionUnknown))
        guard case .send = SegmentCutter.plan([word], into: .character, among: [word]) else {
            Issue.record("a word is cut into characters"); return
        }
    }

    @Test("the alert says how many lines are unread and what to do; the offer is the recipe's step that reads")
    func unreadWordsAndTheOffer() {
        #expect(SegmentCutter.unreadWords(1, into: .word, canRead: true)
            == "1 line has no reading yet, so nothing was cut into words. Read them first, then cut again.")
        #expect(SegmentCutter.unreadWords(3, into: .character, canRead: false).contains("3 lines have no reading yet"))
        #expect(SegmentCutter.unreadWords(3, into: .character, canRead: false).contains("Run Step ▸ Read"))
        let steps = [(name: "Find Regions", steps: ["regions"]), (name: "Transcribe (Kraken)", steps: ["lines", "read"])]
        #expect(SegmentCutter.readStep(in: steps) == ["lines", "read"])
        #expect(SegmentCutter.readStep(in: [(name: "Find Regions", steps: ["regions"])]) == nil)
    }

    @Test("the notice counts what was left alone, and is silent when everything was cut")
    func notice() {
        #expect(SegmentCutter.notice(made: 9, leftAlone: 0, into: .word) == nil)
        let said = SegmentCutter.notice(made: 3, leftAlone: 2, into: .character)
        #expect(said?.hasPrefix("Made 3 words and characters; 2 could not") == true)
    }
}
