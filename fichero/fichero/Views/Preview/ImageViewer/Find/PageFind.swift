import Foundation

/// The Source view's Filter (`panes.chrome.one-filter-pattern`, owner 2026-11-27: the filter is the find): what the typed
/// text finds on the page image, for the highlight to paint. Pure, so the match is tested without a view.
enum PageFind {
    /// The boxes whose recognised text holds `query`, case and accents folded: the page's lines, or its words when it
    /// has no lines. Regions are never matched (one would wash over every line in it). An empty query finds nothing.
    static func matches(_ boxes: [OCRGeometryBox], query: String) -> [OCRGeometryBox] {
        let needle = query.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !needle.isEmpty else { return [] }
        let level = boxes.contains { $0.level == "line" } ? "line" : "word"
        return boxes.filter {
            $0.level == level && $0.text.range(of: needle, options: [.caseInsensitive, .diacriticInsensitive]) != nil
        }
    }
}
