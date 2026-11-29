@testable import Fichero
import FicheroAPIClient
import Foundation
import Testing

/// `source.segment.text-orientation` (#7108), app half: the Inspector's orientation row sends the number, Rotate 90°
/// adds 90 modulo 360 as one `segment.update_many`, and a segment's orientation is carried without touching its text.
struct SegmentOrientationFormTests {
    private func line(
        _ id: String, version: Int? = 1, orientation: Double? = nil, parent: String? = nil, text: String? = "abc"
    ) -> Segment {
        let anchor = SourceAnchorValue(generated: Components.Schemas.SourceAnchorOutput(documentId: "page-1", rect: [0.1, 0.2, 0.5, 0.05]))
        return Segment(
            id: id, provisional: false, documentId: "page-1", passId: "imported", kind: "line", kindRaw: nil,
            parentSegmentId: parent, version: version, provenanceKind: .externalImport, anchor: anchor, baseline: nil,
            text: text, confidence: nil, language: nil, script: nil, direction: nil, orientation: orientation,
            sourceArtifactId: nil, boxIndex: 0, pageIndex: nil, metadata: nil
        )
    }

    private func updates(_ call: SegmentEdit.Call) throws -> [[String: Any]] {
        let data = try JSONEncoder().encode(call.params)
        let body = try #require(JSONSerialization.jsonObject(with: data) as? [String: Any])
        return try #require(body["updates"] as? [[String: Any]])
    }

    @Test("the orientation row sends the number on every segment picked, in one update_many")
    func rowSendsTheNumber() throws {
        let call = try InspectorForm.edit(rowKey: "orientation", to: "90", on: [line("a"), line("b")]).get()
        #expect(call.action == "segment.update_many")
        let sent = try updates(call)
        #expect(sent.count == 2)
        #expect(sent.allSatisfy { ($0["orientation"] as? Double) == 90 })
    }

    @Test("a custom angle goes as typed; text that is not a number is not sent")
    func customAngle() throws {
        let call = try InspectorForm.edit(rowKey: "orientation", to: "12.5", on: [line("a")]).get()
        #expect(try updates(call).first?["orientation"] as? Double == 12.5)
        #expect(InspectorForm.edit(rowKey: "orientation", to: "tilted", on: [line("a")]) == .failure(.tooFew))
        #expect(InspectorForm.edit(rowKey: "orientation", to: "nan", on: [line("a")]) == .failure(.tooFew))
    }

    @Test("Rotate 90° adds 90 modulo 360 to each line, from its own value, else its region's, else 0")
    func rotate() throws {
        let lines = [line("own", orientation: 270), line("inherits", parent: "r"), line("none")]
        let call = try SegmentEdit.rotate(lines, inherited: ["inherits": 180]).get()
        #expect(call.action == "segment.update_many")
        let sent = try updates(call)
        #expect(sent.map { $0["orientation"] as? Double } == [0, 270, 90])
    }

    @Test("Rotate 90° sends nothing for no line or a line with no version")
    func rotateRefusals() {
        #expect(SegmentEdit.rotate([]) == .failure(.tooFew))
        #expect(SegmentEdit.rotate([line("a", version: nil)]) == .failure(.versionUnknown))
    }

    @Test("a segment's orientation is carried and its reading text is left as it was")
    func orientationNeverTurnsText() {
        let turned = line("a", orientation: 90, text: "upright text")
        #expect(turned.orientation == 90)
        #expect(turned.text == "upright text")
    }
}
