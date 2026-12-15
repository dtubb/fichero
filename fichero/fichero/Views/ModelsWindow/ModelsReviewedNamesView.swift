import SwiftUI

/// Under the Models table: how each maker's names fared with the person who reviewed them
/// (`kg.teach.precision-from-review-decisions`, #5545, #7758). One line per maker and kind of name; every figure says it is
/// of the reviewed names, not of all.
struct ModelsReviewedNamesView: View {
    let model: ReviewedNames.Model

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            Text(ReviewedNames.title).font(.headline)
            if let message = model.errorMessage {
                Text(message).foregroundStyle(.red)
            } else if model.rows.isEmpty {
                Text("No name has a maker to show yet.").foregroundStyle(.secondary)
            } else {
                ForEach(model.rows) { row in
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
