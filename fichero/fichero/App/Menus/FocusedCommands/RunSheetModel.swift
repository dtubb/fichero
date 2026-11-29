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

/// One answer to "read which reading": sent as `input_reading` (nil sends nothing, which the engine reads as current).
struct RunInputReadingChoice: Equatable, Identifiable {
    let value: String?
    let title: String
    var id: String { value ?? "current" }

    /// A level the engine knows, with how many of the selection have it when that is known.
    struct Level: Equatable {
        let id: String
        let title: String
        var have: Int?
        var of: Int?
    }

    /// Current first, then each level; a level with counts says "N of M" so a choice that leaves segments out says so.
    static func list(levels: [Level]) -> [RunInputReadingChoice] {
        [.init(value: nil, title: "Current reading")] + levels.map {
            if let have = $0.have, let of = $0.of { .init(value: $0.id, title: "\($0.title) (\(have) of \(of))") }
            else { .init(value: $0.id, title: $0.title) }
        }
    }
}

/// The sheet's price line for the chosen model.
enum RunSheetCost {
    /// Local: no cost. Cloud with a price: the rates per million tokens (not a total for this run). Cloud without one: says so.
    static func line(isLocal: Bool, pricing: SharedModelPricing?) -> String {
        if isLocal { return "Runs on this Mac: no cost." }
        guard let pricing else { return "Cloud model: the catalog has no price for it." }
        return "$\(rate(pricing.inputPerMillion)) in / $\(rate(pricing.outputPerMillion)) out per million tokens"
    }

    private static func rate(_ value: Double) -> String {
        value == value.rounded() ? String(Int(value)) : String(format: "%.2f", value)
    }
}

/// What the sheet sends to `RecipeSetupStore.start`.
struct RunSheetRequest: Equatable {
    let steps: [String]
    let scope: RunSheetScope
    let inputReading: String?
    /// `provider/model`, nil to keep the recipe's own.
    let model: String?

    var segments: [String]? { if case .segments(let ids) = scope { ids } else { nil } }
    var documents: [String]? { scope.pageIds.isEmpty ? nil : scope.pageIds }
    /// Pages run the steps as a redo (the pages' existing output is run again as a new pass).
    var redo: [String] { segments == nil ? steps : [] }
}
