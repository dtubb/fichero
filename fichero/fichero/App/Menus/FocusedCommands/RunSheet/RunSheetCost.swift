import Foundation

/// The sheet's price line for the chosen model.
enum RunSheetCost {
    /// Local: no cost. Cloud with a price: the rates per million tokens (not a total for this run). Cloud without one: says so.
    static func line(isLocal: Bool, pricing: SharedModelPricing?) -> String {
        if isLocal {
            return String(localized: "Runs on this Mac: no cost.", comment: "Run sheet: a local model has no price")
        }
        guard let pricing else {
            return String(localized: "Cloud model: the catalog has no price for it.", comment: "Run sheet: no price in the catalog")
        }
        let input = pricing.inputPerMillion.formatted(.currency(code: "USD"))
        let output = pricing.outputPerMillion.formatted(.currency(code: "USD"))
        return String(localized: "\(input) in / \(output) out per million tokens",
                      comment: "Run sheet: a cloud model's price; both amounts are already formatted as currency")
    }
}
