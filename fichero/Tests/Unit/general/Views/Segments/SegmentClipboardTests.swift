#if canImport(AppKit)
import AppKit
#endif
@testable import Fichero
import FicheroAPIClient
import Foundation
import Testing

/// Spec: docs/contributor_manual/specs/source/segment-editor.md -- `source.editor.duplicate-anything` and
/// `source.editor.copy-cut-paste-segments`. One `segment.duplicate` or `segment.paste` for the selection's roots, the two
/// pasteboard types, the parent a paste goes under, and the chords following the focus. What breaks without these: a
/// region's lines copied twice, ⌘C taken from a text field in another pane, or another app pasting nothing.
@MainActor
@Suite(.tags(.paleography))
struct SegmentClipboardTests {
    private func segment(_ id: String, _ kind: String, text: String? = nil, parent: String? = nil, provisional: Bool = false) -> Segment {
        let anchor = SourceAnchorValue(
            generated: Components.Schemas.SourceAnchorOutput(documentId: "page-1", rect: [0, 0.2, 1, 0.05])
        )
        var made = Segment(
            id: id, provisional: provisional, documentId: "page-1", passId: "imported",
            kind: kind, kindRaw: nil, version: 1, provenanceKind: .externalImport, anchor: anchor,
            baseline: nil, text: text, confidence: nil, language: nil, script: nil, direction: nil,
            sourceArtifactId: nil, boxIndex: 0, pageIndex: nil, metadata: nil
        )
        made.parentSegmentId = parent
        return made
    }

    private var page: [Segment] {
        [
            segment("r", "region"), segment("a", "line", text: "en el", parent: "r"),
            segment("w", "word", text: "en", parent: "a"), segment("b", "line", text: "nombre", parent: "r"),
            segment("other", "region"), segment("c", "line", text: "de Dios")
        ]
    }

    private func params(_ call: SegmentEdit.Call) throws -> [String: Any] {
        try #require(JSONSerialization.jsonObject(with: JSONEncoder().encode(call.params)) as? [String: Any])
    }

    @Test("Duplicate is one segment.duplicate naming the selection's roots: a region selected with its own line names the region")
    func duplicateNamesTheRoots() throws {
        let all = page
        let call = try SegmentClipboard.duplicate([all[1], all[0], all[5]], among: all).get()
        #expect(call.action == "segment.duplicate")
        #expect(try params(call)["segment_ids"] as? [String] == ["r", "c"])
    }

    @Test("Duplicate with nothing selected, or a segment not saved yet, sends nothing")
    func duplicateRefusals() {
        #expect(SegmentClipboard.duplicate([], among: page) == .failure(.tooFew))
        let unsaved = segment("new", "line", provisional: true)
        #expect(SegmentClipboard.duplicate([unsaved], among: [unsaved]) == .failure(.versionUnknown))
        #expect(SegmentClipboard.clip(of: [unsaved], among: [unsaved], documentId: "page-1") == nil)
        #expect(SegmentClipboard.clip(of: [], among: page, documentId: "page-1") == nil)
    }

    @Test("a copied region carries its lines and their words, each with its box and text, and the lines' text as plain text")
    func theClipCarriesChildrenAndText() throws {
        let all = page
        let clip = try #require(SegmentClipboard.clip(of: [all[0]], among: all, documentId: "page-1"))
        #expect(clip.rootIds == ["r"])
        #expect(clip.items.map(\.id) == ["r", "a", "w", "b"])
        #expect(clip.items[1] == SegmentClipboard.Item(id: "a", kind: "line", parentId: "r", rect: [0, 0.2, 1, 0.05], text: "en el"))
        #expect(SegmentClipboard.plainText(clip) == "en el\nnombre")
        let word = try #require(SegmentClipboard.clip(of: [all[2]], among: all, documentId: "page-1"))
        #expect(SegmentClipboard.plainText(word) == "en")
    }

    #if canImport(AppKit)
    @Test("Copy writes the Fichero type and plain text, and the clip reads back as it was written")
    func pasteboardTypes() throws {
        let all = page
        let clip = try #require(SegmentClipboard.clip(of: [all[0]], among: all, documentId: "page-1"))
        let name = "ca.fichero.test." + UUID().uuidString
        let pasteboard = NSPasteboard(name: NSPasteboard.Name(name))
        defer { pasteboard.releaseGlobally() }
        #expect(SegmentClipboard.read(named: name) == nil)
        SegmentClipboard.write(clip, named: name)
        #expect(pasteboard.types?.contains(NSPasteboard.PasteboardType("ca.fichero.segments")) == true)
        #expect(pasteboard.string(forType: .string) == "en el\nnombre")
        #expect(SegmentClipboard.read(named: name) == clip)
    }
    #endif

    @Test("Paste is one segment.paste on the shown page; lines pasted with one region selected go under it")
    func pasteGoesUnderTheSelectedHolder() throws {
        let all = page
        let lines = try #require(SegmentClipboard.clip(of: [all[1], all[3]], among: all, documentId: "page-1"))
        let under = SegmentClipboard.paste(lines, onto: "page-2", selection: [all[4]])
        #expect(under.action == "segment.paste")
        let sent = try params(under)
        #expect(sent["segment_ids"] as? [String] == ["a", "b"])
        #expect(sent["document_id"] as? String == "page-2")
        #expect(sent["parent_segment_id"] as? String == "other")
        #expect(sent["point"] == nil)
    }

    @Test("a paste keeps its own place unless the one selected segment is of the kind that holds what is pasted")
    func pasteParentRule() throws {
        let all = page
        let region = try #require(SegmentClipboard.clip(of: [all[0]], among: all, documentId: "page-1"))
        let line = try #require(SegmentClipboard.clip(of: [all[1]], among: all, documentId: "page-1"))
        let word = try #require(SegmentClipboard.clip(of: [all[2]], among: all, documentId: "page-1"))
        #expect(SegmentClipboard.pasteParent(region, selection: [all[0]]) == nil)
        #expect(SegmentClipboard.pasteParent(line, selection: [all[1]]) == nil)
        #expect(SegmentClipboard.pasteParent(line, selection: [all[0], all[4]]) == nil)
        #expect(SegmentClipboard.pasteParent(line, selection: []) == nil)
        #expect(SegmentClipboard.pasteParent(word, selection: [all[3]]) == "b")
        let here = try params(SegmentClipboard.paste(line, onto: "page-1", selection: [], at: [0.5, 0.25]))
        #expect(here["parent_segment_id"] == nil)
        #expect(here["point"] as? [Double] == [0.5, 0.25])
    }

    @Test("⌘D, ⌘C and ⌘X are the segments' only while the Preview or the outline holds the focus with a selection")
    func selectionChordsFollowFocus() {
        #expect(SegmentClipboardRoute.takesSelection(focusedPane: .preview, selectedSegments: 1))
        #expect(SegmentClipboardRoute.takesSelection(focusedPane: .segments, selectedSegments: 2))
        #expect(!SegmentClipboardRoute.takesSelection(focusedPane: .preview, selectedSegments: 0))
        for pane in [PaneFocus.sidebar, .content, .reading, .chat, .inspector, .activity] {
            #expect(!SegmentClipboardRoute.takesSelection(focusedPane: pane, selectedSegments: 2))
        }
        #expect(!SegmentClipboardRoute.takesSelection(focusedPane: nil, selectedSegments: 2))
    }

    @Test("⌘V is the segments' only while the Preview or the outline holds the focus and segments were copied")
    func pasteChordFollowsFocus() {
        #expect(SegmentClipboardRoute.takesPaste(focusedPane: .preview, hasClip: true))
        #expect(SegmentClipboardRoute.takesPaste(focusedPane: .segments, hasClip: true))
        #expect(!SegmentClipboardRoute.takesPaste(focusedPane: .segments, hasClip: false))
        #expect(!SegmentClipboardRoute.takesPaste(focusedPane: .sidebar, hasClip: true))
        #expect(!SegmentClipboardRoute.takesPaste(focusedPane: nil, hasClip: true))
    }
}
