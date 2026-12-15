import FicheroAPIClient
import SwiftUI

/// Under the Models table: how each maker's names fared with the person who reviewed them
/// (`kg.teach.precision-from-review-decisions`, #5545, #7758). One line per maker and kind of name; every figure says it is
/// of the reviewed names, not of all.
struct ModelsReviewedNamesView: View {
    /// The engine that answers: the first open project's, else the global library's; nil when none is open.
    let client: FicheroClient?
    @State private var model = ReviewedNames.Model()

    var body: some View {
        ModelsReviewedNamesList(rows: model.rows, errorMessage: model.errorMessage)
            .task { await model.load(using: client) }
    }
}

#Preview("No project open") {
    ModelsReviewedNamesView(client: nil)
        .frame(width: 520)
}
