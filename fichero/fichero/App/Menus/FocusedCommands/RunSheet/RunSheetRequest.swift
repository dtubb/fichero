import Foundation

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
