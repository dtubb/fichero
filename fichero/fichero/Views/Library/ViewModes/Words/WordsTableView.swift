import FicheroAPIClient
import SwiftUI

/// The vocabulary table under its heading; a row's count calls `onCount`.
struct WordsTableView: View {
    let heading: String
    let rows: [Row]
    let onCount: (Row) -> Void

    @State private var sortOrder = [KeyPathComparator(\Row.count, order: .reverse)]

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            Text(heading)
                .font(.callout)
                .foregroundStyle(.secondary)
                .padding(.horizontal, 12)
                .padding(.vertical, 6)
            Table(rows.sorted(using: sortOrder), sortOrder: $sortOrder) {
                TableColumn("Term", value: \.term)
                TableColumn("Count", value: \.count) { row in
                    Button("\(row.count)") { onCount(row) }
                        .buttonStyle(.borderless)
                        .help("Show the \(row.count) lines this count counts")
                }
                TableColumn("Per 1,000 words", value: \.ratePerThousand) { row in
                    Text(row.ratePerThousand, format: .number.precision(.fractionLength(1)))
                }
                TableColumn("Documents", value: \.documents) { row in Text("\(row.documents)") }
                TableColumn("First", value: \.firstSort) { row in Text(WordsModeView.year(row.firstJdn)) }
                TableColumn("Last", value: \.lastSort) { row in Text(WordsModeView.year(row.lastJdn)) }
                TableColumn("Unevenness", value: \.unevennessSort) { row in
                    Text(row.unevenness.map { $0.formatted(.number.precision(.fractionLength(2))) } ?? "–")
                }
            }
        }
    }

    /// One vocabulary row with sortable keys (an undated term sorts first ascending).
    struct Row: Identifiable, Hashable {
        let term: String
        let count: Int
        let ratePerThousand: Double
        let documents: Int
        let firstJdn: Int?
        let lastJdn: Int?
        let unevenness: Double?
        var id: String { term }
        var firstSort: Int { firstJdn ?? Int.min }
        var lastSort: Int { lastJdn ?? Int.min }
        var unevennessSort: Double { unevenness ?? -1 }
    }
}

extension WordsTableView.Row {
    init(_ term: Components.Schemas.VocabularyTerm) {
        self.term = term.term
        self.count = term.count
        self.ratePerThousand = term.ratePerThousand
        self.documents = term.documents
        self.firstJdn = term.firstJdn
        self.lastJdn = term.lastJdn
        self.unevenness = term.unevenness
    }
}

#Preview("Words table — letters 1893") {
    WordsTableView(
        heading: "Counted: the transcription reading · 412 lines read · 3,870 words",
        rows: [
            .init(term: "rain", count: 14, ratePerThousand: 3.6, documents: 5, firstJdn: 2_412_465,
                  lastJdn: 2_412_810, unevenness: 0.42),
            .init(term: "archive", count: 9, ratePerThousand: 2.3, documents: 3, firstJdn: 2_412_500,
                  lastJdn: 2_412_700, unevenness: 0.81),
            .init(term: "noon", count: 4, ratePerThousand: 1.0, documents: 4, firstJdn: nil, lastJdn: nil,
                  unevenness: nil)
        ],
        onCount: { _ in }
    )
    .frame(width: 760, height: 320)
}
