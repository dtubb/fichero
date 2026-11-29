import Foundation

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
