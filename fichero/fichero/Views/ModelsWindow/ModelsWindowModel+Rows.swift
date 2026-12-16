import Foundation

/// What the rows say and do from the answer the window already has (`models.row.loaded-and-active`,
/// `models.row.credit-and-limits`, `models.place.egress-from-the-address`, `models.trained.are-rows`, #6588).
extension ModelsWindowModel {
    /// The fix verbs of a row's failure or missing key, offered in the context menu beside the state verbs.
    static let fixVerbs = ["Add Key…", "Retry", "Open provider page", "Download again"]

    /// An installed model that will not load (`models.row.installed-means-it-loads`): on this Mac, its newest failure is
    /// `model-broken`. It shows a red X and its one button is Download again.
    static func isBroken(_ row: ActivityModelEntry) -> Bool {
        row.modelType != nil && row.modelId != nil && row.lastFailed?.kind == "model-broken"
    }

    /// The mark before a row's name (`models.row.loaded-and-active`): a red X for a broken install, else Activity's filled mark
    /// while loaded and hollow when not.
    static func mark(for row: ActivityModelEntry) -> String { isBroken(row) ? "xmark.circle.fill" : row.symbol }

    /// The green dot of a model working now; nil when nothing is using it.
    static func showsActiveDot(_ row: ActivityModelEntry) -> Bool { row.active }

    /// The place a row sits at: the one set up under its provider and place; nil when the answer lists none.
    static func place(of row: ActivityModelEntry, in places: [ActivityModelEntry.SetUp]) -> ActivityModelEntry.SetUp? {
        places.first { $0.provider == row.provider && $0.place == row.place }
    }

    /// The Inspector's lines about the place (`models.place.egress-from-the-address`, `models.row.credit-and-limits`): where
    /// its data goes, its credit and its calls in flight; "—" where the answer has none.
    static func placeLines(for row: ActivityModelEntry, in places: [ActivityModelEntry.SetUp]) -> [InspectorLine] {
        let place = place(of: row, in: places)
        return [
            InspectorLine(label: "Data goes to", value: place?.egressWords ?? "—"),
            InspectorLine(label: "Credit", value: place?.creditWords ?? "—"),
            InspectorLine(label: "Calls", value: place?.limitsWords ?? "—")
        ]
    }

    /// What Unload says it gave back (`models.row.what-unloading-gives-back`): the names the Fichero Server let go of.
    static func unloadWords(freed: [String]) -> String {
        freed.isEmpty ? "No idle model was loaded, so nothing was freed." : "Freed \(freed.joined(separator: ", "))."
    }

    /// The Trained here lines of one trained model (`models.trained.are-rows`, `models.ground-truth.counts`).
    static func trainedLines(_ model: ActivityModelEntry.Trained) -> [InspectorLine] {
        [InspectorLine(label: "Name", value: model.name), InspectorLine(label: "Kind", value: model.kind),
         InspectorLine(label: "Size", value: model.sizeWords),
         InspectorLine(label: "Trained on", value: model.groundTruthWords)]
    }
}
