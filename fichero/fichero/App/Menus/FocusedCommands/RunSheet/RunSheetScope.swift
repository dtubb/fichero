import Foundation

/// What a run sheet runs on (`segment-actions.run-sheet-from-the-outline`, #7112): the segments or the pages under
/// a selection, or the page being read.
enum RunSheetScope: Equatable {
    case segments([String])
    case pages([String])
    case currentPage(String)

    /// "3 segments", "1 page".
    var countLine: String {
        switch self {
        case .segments(let ids): "\(ids.count) \(ids.count == 1 ? "segment" : "segments")"
        case .pages(let ids): "\(ids.count) \(ids.count == 1 ? "page" : "pages")"
        case .currentPage: "1 page"
        }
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
        case .currentPage(let id): [id]
        }
    }
}
