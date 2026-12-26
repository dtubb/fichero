import Foundation
import SwiftUI

/// What the polygon and rectangle tools make (#7083): a region, a line or a word, by the person's choice or, until they
/// choose, by the selection. A baseline is always a line.
extension SegmentShapes {
    enum DrawnLevel: String, CaseIterable, Identifiable {
        case region, line, word
        var id: String { rawValue }
        var title: String { rawValue.capitalized }
        /// The kind of segment that holds one of this level; nil for a region, which sits at page level.
        var parentKind: String? {
            switch self {
            case .region: nil
            case .line: "region"
            case .word: "line"
            }
        }
    }

    /// The level to draw: the chosen one, else one level below a single selected region or line, else a region.
    static func level(chosen: DrawnLevel?, selected: [Segment]) -> DrawnLevel {
        if let chosen { return chosen }
        return addLevel(for: selected) ?? .region
    }

    /// What Add Line (on one region) or Add Word (on one line) draws; nil for any other selection.
    static func addLevel(for selected: [Segment]) -> DrawnLevel? {
        guard selected.count == 1, let only = selected.first else { return nil }
        switch only.kind.lowercased() {
        case "region": return .line
        case "line": return .word
        default: return nil
        }
    }

    /// The segment a drawn shape of `level` goes into: the region (for a line) or the line (for a word) holding most of it.
    static func containingParent(for points: [[Double]], level: DrawnLevel, among segments: [Segment]) -> Segment? {
        guard let kind = level.parentKind else { return nil }
        return containingRegion(for: points, among: segments, kind: kind)
    }

    /// Said when a line is drawn where no region holds it.
    static let noRegionNotice = "This line is in no region"

    /// The kinds Change Kind turns a segment into: a region becomes a line, a line a region or a word, a word a line.
    static func changedKinds(of segment: Segment) -> [String] {
        switch segment.kind.lowercased() {
        case "region": ["line"]
        case "line": ["region", "word"]
        case "word": ["line"]
        default: []
        }
    }

    /// The kinds Change Kind offers for a selection: each one every selected segment is or can become, and not one they
    /// all already are. Empty when a selected segment cannot change.
    static func changeKinds(for selected: [Segment]) -> [String] {
        guard !selected.isEmpty, selected.allSatisfy({ !changedKinds(of: $0).isEmpty }) else { return [] }
        return ["region", "line", "word"].filter { kind in
            selected.allSatisfy { $0.kind.lowercased() == kind || changedKinds(of: $0).contains(kind) }
                && !selected.allSatisfy { $0.kind.lowercased() == kind }
        }
    }

    /// A Change Kind item's title: a literal key per kind, so it is localized.
    static func kindTitle(_ kind: String) -> LocalizedStringKey {
        switch kind {
        case "region": "Region"
        case "word": "Word"
        default: "Line"
        }
    }

    /// The undo and notice name of a convert-level edit: a literal key per level, so it is localized.
    static func convertName(to level: String) -> String {
        switch level {
        case "region": String(localized: "Convert to Region")
        case "word": String(localized: "Convert to Word")
        default: String(localized: "Convert to Line")
        }
    }

    /// Whether Change Kind is offered: some kind can be offered for the selection.
    static func offersChangeKind(_ selected: [Segment]) -> Bool {
        !changeKinds(for: selected).isEmpty
    }

    /// The region types Change Kind offers: the page's own types for a selection of regions only (a region's type is its
    /// `kind_raw`, its kind stays "region"); none for a line, a word or a mixed selection.
    static func regionTypeChoices(for selected: [Segment], types: [RegionTypeChoice]) -> [RegionTypeChoice] {
        guard !selected.isEmpty, selected.allSatisfy({ $0.kind.lowercased() == "region" }) else { return [] }
        return types
    }

    /// The line a line made a word goes under: the other line holding most of it, nil when none does.
    static func wordParent(for segment: Segment, among segments: [Segment]) -> Segment? {
        guard let points = segment.anchor.polygon ?? segment.anchor.rect.map({ rect in
            [[rect[0], rect[1]], [rect[0] + rect[2], rect[1]], [rect[0] + rect[2], rect[1] + rect[3]], [rect[0], rect[1] + rect[3]]]
        }) else { return nil }
        return containingRegion(for: points, among: segments.filter { $0.id != segment.id }, kind: "line")
    }

    /// The line every selected line goes under when made words: the one holding the first, chosen from the lines not selected.
    static func wordParent(forSelection selected: [Segment], among segments: [Segment]) -> Segment? {
        let chosen = Set(selected.map(\.id))
        return selected.first.flatMap { wordParent(for: $0, among: segments.filter { !chosen.contains($0.id) }) }
    }
}
