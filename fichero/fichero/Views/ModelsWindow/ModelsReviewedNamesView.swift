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

/// The lines themselves, apart from reading them, so a preview can show them.
struct ModelsReviewedNamesList: View {
    let rows: [ReviewedNames.Row]
    var errorMessage: String?

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            Text(ReviewedNames.title).font(.headline)
            if let message = errorMessage {
                Text(message).foregroundStyle(.red)
            } else if rows.isEmpty {
                Text("No name has a maker to show yet.").foregroundStyle(.secondary)
            } else {
                ForEach(rows) { row in
                    HStack(alignment: .firstTextBaseline) {
                        Text("\(row.maker) · \(row.kind)")
                        Spacer()
                        Text(row.figure).monospacedDigit()
                        if let caveat = row.caveat {
                            Text(caveat).font(.caption).foregroundStyle(.secondary)
                        }
                    }
                    .accessibilityElement(children: .combine)
                    .accessibilityIdentifier("models.reviewedNames.row")
                }
            }
        }
        .padding(10)
        .frame(maxWidth: .infinity, alignment: .leading)
        .accessibilityIdentifier("models.reviewedNames")
    }
}

#Preview("A reviewed maker and an unreviewed one") {
    ModelsReviewedNamesList(rows: [
        .init(id: "a", maker: "spacy · es_core_news_sm · no prompt version", kind: "person",
              figure: "80% of 10 reviewed", caveat: "of the reviewed, not of all"),
        .init(id: "b", maker: "openai · gpt-4o-mini · v2", kind: "person", figure: "not reviewed", caveat: nil)
    ])
    .frame(width: 520)
}
