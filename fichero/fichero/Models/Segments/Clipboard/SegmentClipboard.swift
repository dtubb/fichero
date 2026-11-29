import Foundation
#if canImport(AppKit)
import AppKit
#endif

/// Duplicate, Copy, Cut and Paste of segments (`source.editor.duplicate-anything`,
/// `source.editor.copy-cut-paste-segments`, #7111). The rules are pure; the engine makes the copies
/// (`segment.duplicate`, `segment.paste`), so the pasteboard names the segments and carries their boxes and text for
/// another app to read.
enum SegmentClipboard {
    /// The pasteboard type of a `Clip`, as JSON.
    static let pasteboardType = "ca.fichero.segments"

    /// One copied segment: a selected one or one under it.
    struct Item: Codable, Equatable {
        let id: String
        let kind: String
        let parentId: String?
        /// Its box in fractions of the page, `[x, y, width, height]`.
        let rect: [Double]?
        let text: String?
    }

    /// What Copy puts on the pasteboard.
    struct Clip: Codable, Equatable {
        /// The page the segments were copied from.
        let documentId: String
        /// The segments to paste: the selection, less any segment under another selected one.
        let rootIds: [String]
        /// The roots and everything under them, in the page's order.
        let items: [Item]
    }

    /// The selection, less any segment with a selected ancestor: a region selected with its own lines brings them once.
    static func roots(of selection: [Segment], among all: [Segment]) -> [Segment] {
        let picked = Set(selection.map(\.id))
        let byId = Dictionary(all.map { ($0.id, $0) }, uniquingKeysWith: { first, _ in first })
        return selection.filter { segment in
            var parent = segment.parentSegmentId
            var seen: Set<String> = []
            while let id = parent, seen.insert(id).inserted {
                if picked.contains(id) { return false }
                parent = byId[id]?.parentSegmentId
            }
            return true
        }
    }

    /// What Copy or Cut of `selection` carries; nil when nothing is selected or a segment is not saved yet (the engine
    /// could not find it to paste).
    static func clip(of selection: [Segment], among all: [Segment], documentId: String) -> Clip? {
        let roots = roots(of: selection, among: all)
        guard !roots.isEmpty, !roots.contains(where: \.provisional) else { return nil }
        var held = Set(roots.map(\.id))
        var grew = true
        while grew {
            let under = all.filter { $0.parentSegmentId.map(held.contains) == true }.map(\.id)
            grew = !held.isSuperset(of: under)
            held.formUnion(under)
        }
        let items = all.filter { held.contains($0.id) }.map {
            Item(id: $0.id, kind: $0.kind.lowercased(), parentId: $0.parentSegmentId, rect: $0.anchor.rect, text: $0.text)
        }
        return Clip(documentId: documentId, rootIds: roots.map(\.id), items: items)
    }

    /// The transcription another app gets: the copied lines' text, one line each; with no line copied, the copied
    /// segments' own text, a space between.
    static func plainText(_ clip: Clip) -> String {
        func texts(_ items: [Item]) -> [String] {
            items.compactMap(\.text).filter { !$0.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty }
        }
        let lines = clip.items.filter { $0.kind == "line" }
        if !lines.isEmpty { return texts(lines).joined(separator: "\n") }
        let roots = Set(clip.rootIds)
        return texts(clip.items.filter { roots.contains($0.id) }).joined(separator: " ")
    }

    /// DUPLICATE: one `segment.duplicate` for the selection's roots, one ⌘Z.
    static func duplicate(_ selection: [Segment], among all: [Segment]) -> Result<SegmentEdit.Call, SegmentEdit.Refusal> {
        let roots = roots(of: selection, among: all)
        guard !roots.isEmpty else { return .failure(.tooFew) }
        guard !roots.contains(where: \.provisional) else { return .failure(.versionUnknown) }
        return .success(SegmentEdit.Call(
            action: "segment.duplicate", params: .batch(.duplicate(SegmentDuplicateRequest(segmentIds: roots.map(\.id))))
        ))
    }

    /// The kind one level coarser than `kind`, which holds it: a region holds lines, a line words, a word characters.
    static func holder(of kind: String) -> String? {
        switch kind {
        case "line": "region"
        case "word": "line"
        case "character", "char", "glyph", "letter": "word"
        default: nil
        }
    }

    /// The segment a paste goes under: the ONE selected segment, when it is of the kind that holds every pasted root
    /// (lines pasted with a region selected go under it). Else nil: the engine keeps each one's own place.
    static func pasteParent(_ clip: Clip, selection: [Segment]) -> String? {
        guard selection.count == 1, let target = selection.first, !target.provisional else { return nil }
        let roots = Set(clip.rootIds)
        let kinds = Set(clip.items.filter { roots.contains($0.id) }.map(\.kind))
        guard kinds.count == 1, let kind = kinds.first, holder(of: kind) == target.kind.lowercased() else { return nil }
        return target.id
    }

    /// PASTE on the page `documentId`: one `segment.paste`, one ⌘Z. `point` (fractions of the page) is where the
    /// pointer is, for Paste Here; nil pastes where the segments were copied from.
    static func paste(_ clip: Clip, onto documentId: String, selection: [Segment], at point: [Double]? = nil) -> SegmentEdit.Call {
        SegmentEdit.Call(action: "segment.paste", params: .batch(.paste(SegmentPasteRequest(
            segmentIds: clip.rootIds, documentId: documentId, parentSegmentId: pasteParent(clip, selection: selection),
            point: point
        ))))
    }

    static func duplicateTitle(_ count: Int) -> String { count > 1 ? "Duplicate \(count) Segments" : "Duplicate Segment" }

    #if canImport(AppKit)
    /// The two things Copy writes: the clip as JSON under `pasteboardType`, and the transcription as plain text.
    static func write(_ clip: Clip, to pasteboard: NSPasteboard = .general) {
        guard let data = try? JSONEncoder().encode(clip) else { return }
        pasteboard.clearContents()
        pasteboard.setData(data, forType: NSPasteboard.PasteboardType(pasteboardType))
        pasteboard.setString(plainText(clip), forType: .string)
    }

    /// The clip on the pasteboard; nil when it holds no segments.
    static func read(from pasteboard: NSPasteboard = .general) -> Clip? {
        guard let data = pasteboard.data(forType: NSPasteboard.PasteboardType(pasteboardType)) else { return nil }
        return try? JSONDecoder().decode(Clip.self, from: data)
    }
    #endif
}
