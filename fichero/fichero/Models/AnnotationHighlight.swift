import Foundation

/// Pure helpers for rendering saved annotations as text highlights (#2458).
///
/// Kept separate from the views so the offset/bounds logic is unit-testable
/// without a running text view.
enum AnnotationHighlight {
    /// One highlight to draw: its UTF-16 range, the colour the person chose
    /// (`#RRGGBB`, nil = the default wash) and whether the engine flagged its
    /// offsets as stale (#8405).
    struct Span: Equatable {
        let range: Range<Int>
        let colorHex: String?
        let isLost: Bool
    }

    /// The default highlight colour a new Reader highlight is saved with.
    static let defaultColorHex = "#FFD60A"

    /// Annotations without a usable span are skipped; so is an unflagged one whose span falls outside
    /// the current content (a stale offset never crashes or mis-highlights). Spans are sorted by start
    /// so overlapping draws are deterministic. A flagged one outside the content is counted, not dropped.
    static func spans(
        for annotations: [DocumentAnnotation],
        inUTF16Count count: Int
    ) -> (spans: [Span], unplaced: Int) {
        var spans: [Span] = []
        var unplaced = 0
        for annotation in annotations {
            guard let start = annotation.charStart, let end = annotation.charEnd else { continue }
            guard start >= 0, end > start, end <= count else {
                if annotation.needsReanchor { unplaced += 1 }
                continue
            }
            spans.append(Span(range: start..<end, colorHex: annotation.color, isLost: annotation.needsReanchor))
        }
        return (spans.sorted { $0.range.lowerBound < $1.range.lowerBound }, unplaced)
    }

    struct RGB: Equatable { let red: Double, green: Double, blue: Double }

    /// `#RRGGBB` as 0...1 components, or nil when it is not that shape.
    static func rgb(hex: String?) -> RGB? {
        guard let hex, hex.count == 7, hex.hasPrefix("#"),
              let value = UInt32(hex.dropFirst(), radix: 16) else { return nil }
        return RGB(red: Double((value >> 16) & 0xFF) / 255, green: Double((value >> 8) & 0xFF) / 255,
                   blue: Double(value & 0xFF) / 255)
    }
}
