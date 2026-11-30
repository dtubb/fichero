import Foundation

/// What a run sheet runs on (`segment-actions.run-sheet-from-the-outline`, #7112): the segments or the pages under
/// a selection.
enum RunSheetScope: Equatable {
    case segments([String])
    case pages([String])

    /// Outline, canvas or reader: the selected segments; nil when none are selected.
    static func selectedSegments(_ ids: [String]) -> RunSheetScope? { ids.isEmpty ? nil : .segments(ids) }

    /// Library, sidebar or page strip: the selected pages (and the pages under selected folders); nil when none.
    static func selectedPages(_ ids: [String]) -> RunSheetScope? { ids.isEmpty ? nil : .pages(ids) }

    /// "Run on 3 segments", "Run on 1 page": the count agrees with its noun in the reader's language.
    var runOnLine: String {
        let text = switch self {
        case .segments(let ids):
            AttributedString(localized: "Run on ^[\(ids.count) segment](inflect: true)",
                             comment: "Run sheet title: what the run covers; the count and its noun agree")
        case .pages(let ids):
            AttributedString(localized: "Run on ^[\(ids.count) page](inflect: true)",
                             comment: "Run sheet title: what the run covers; the count and its noun agree")
        }
        return String(text.characters)
    }

    /// The reading to read applies to segments only (`input_reading` is refused without `segments`).
    var choosesInputReading: Bool {
        if case .segments = self { return true }
        return false
    }

    var pageIds: [String] {
        switch self {
        case .segments: []
        case .pages(let ids): ids
        }
    }
}
