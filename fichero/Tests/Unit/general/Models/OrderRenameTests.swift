@testable import Fichero
import FicheroAPIClient
import Foundation
import Testing

/// Return and the slow click in the Order list (Step 1.25; `source.editor.rename-in-place`, #7111). What breaks without
/// these: Return renaming nothing, a multi-selection starting an edit that has nowhere to go, an unchanged commit
/// recording a new reading or a new version, or a double-click opening the name field.
struct OrderRenameTests {
    private func segment(_ id: String, kind: String, text: String? = nil, name: String? = nil, version: Int? = 1) -> Segment {
        Segment(
            id: id, provisional: false, documentId: "p1", passId: "p", kind: kind, kindRaw: nil,
            parentSegmentId: nil, version: version, provenanceKind: .externalImport,
            anchor: SourceAnchorValue(generated: Components.Schemas.SourceAnchorOutput(documentId: "p1")),
            baseline: nil, text: text, confidence: nil, sourceArtifactId: nil, boxIndex: nil, pageIndex: nil,
            metadata: name.map { ["name": AnyCodable($0)] }
        )
    }

    @Test("Return begins an edit on one line with its words, on one region, word or character with its name; not on none or several")
    func begins() {
        let line = segment("l1", kind: "line", text: "Dos Mesas")
        #expect(OrderRename.begins(on: [line]) == "Dos Mesas")
        #expect(OrderRename.begins(on: [segment("l2", kind: "line")]) == "")
        #expect(OrderRename.begins(on: []) == nil)
        #expect(OrderRename.begins(on: [line, segment("l3", kind: "line")]) == nil)
        // `source.editor.rename-in-place` (#7111): a region, word or character begins with its name, empty when it has none.
        #expect(OrderRename.begins(on: [segment("r1", kind: "region")]) == "")
        #expect(OrderRename.begins(on: [segment("r1", kind: "region", name: "Margin")]) == "Margin")
        #expect(OrderRename.begins(on: [segment("w1", kind: "word", text: "Mesas", name: "Heading word")]) == "Heading word")
        #expect(OrderRename.begins(on: [segment("c1", kind: "character", text: "M")]) == "")
        #expect(OrderRename.begins(on: [segment("r1", kind: "region"), segment("r2", kind: "region")]) == nil)
        #expect(OrderRename.placeholder(for: line) == "Words")
        #expect(OrderRename.placeholder(for: segment("r1", kind: "region")) == "Name")
    }

    @Test("a typed name is one segment.rename with the version read; the same name sends nothing; no version is refused")
    func rename() throws {
        let region = segment("r1", kind: "region", name: "Margin", version: 3)
        let call = try #require(try OrderRename.rename("  Left margin ", of: region))
        let params = try #require(JSONSerialization.jsonObject(with: JSONEncoder().encode(call.params)) as? [String: Any])
        #expect(call.action == "segment.rename")
        #expect(params["segment_id"] as? String == "r1")
        #expect(params["expected_version"] as? Int == 3)
        #expect(params["name"] as? String == "Left margin")
        #expect(try OrderRename.rename(" Margin ", of: region) == nil, "the same name is not sent")
        #expect(try OrderRename.rename("", of: segment("r2", kind: "region", version: 1)) == nil, "no name stays no name")
        // An emptied field clears the name: it is sent, empty.
        let cleared = try #require(try OrderRename.rename("   ", of: region))
        let sent = try #require(JSONSerialization.jsonObject(with: JSONEncoder().encode(cleared.params)) as? [String: Any])
        #expect(sent["name"] as? String == "")
        #expect(throws: SegmentEdit.Refusal.versionUnknown) {
            _ = try OrderRename.rename("New", of: segment("r3", kind: "region", version: nil))
        }
    }

    @Test("a slow click: on the name of a row selected for longer than a double-click, and not the second click of one")
    func slowClick() {
        let now = Date(timeIntervalSinceReferenceDate: 100)
        let selectedLongAgo = now.addingTimeInterval(-3)
        #expect(OrderRename.slowClick(selectedSince: selectedLongAgo, lastClick: nil, now: now, doubleClick: 0.5))
        #expect(OrderRename.slowClick(selectedSince: selectedLongAgo, lastClick: now.addingTimeInterval(-2), now: now, doubleClick: 0.5))
        // The click that selects the row is not a rename.
        #expect(!OrderRename.slowClick(selectedSince: now.addingTimeInterval(-0.01), lastClick: nil, now: now, doubleClick: 0.5))
        // A row that is not the one selected (none, or several) does not begin.
        #expect(!OrderRename.slowClick(selectedSince: nil, lastClick: nil, now: now, doubleClick: 0.5))
        // The second click of a double-click reveals; it does not rename.
        #expect(!OrderRename.slowClick(selectedSince: selectedLongAgo, lastClick: now.addingTimeInterval(-0.2), now: now, doubleClick: 0.5))
    }

    @Test("the commit sends changed words trimmed, and nothing for the same or empty words")
    func commit() {
        let line = segment("l1", kind: "line", text: "Dos Mesas")
        #expect(OrderRename.commit("  Dos Mesas la Una ", on: line) == "Dos Mesas la Una")
        #expect(OrderRename.commit("Dos Mesas", on: line) == nil)
        #expect(OrderRename.commit("   ", on: line) == nil)
    }
}
