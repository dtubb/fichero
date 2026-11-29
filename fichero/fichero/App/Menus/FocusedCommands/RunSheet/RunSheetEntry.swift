import Foundation

/// The places a run sheet is opened from: each gives the scope, or nil when it has nothing to run on.
enum RunSheetEntry {
    /// Outline, canvas or reader: the selected segments.
    case selectedSegments([String])
    /// Library, sidebar or page strip: the selected pages (and the pages under selected folders).
    case selectedPages([String])
    /// The Page menu or the pane's Run button: the page being read, or the selection when there is one.
    case page(current: String?, selected: [String])

    var scope: RunSheetScope? {
        switch self {
        case .selectedSegments(let ids): ids.isEmpty ? nil : .segments(ids)
        case .selectedPages(let ids): ids.isEmpty ? nil : .pages(ids)
        case .page(let current, let selected):
            if !selected.isEmpty { .pages(selected) } else if let current { .currentPage(current) } else { nil }
        }
    }
}
