import FicheroAPIClient
import SwiftUI

/// The Library's Words view mode (`terms.vocabulary.table-of-any-set`, #7017): the terms of the open folder as a
/// table from `GET /api/terms/vocabulary`, with the reading counted at its head. Columns sort; no column ranks a term
/// as important. A row's count opens the term's concordance (`counts.open.every-count-opens-to-its-lines`), and a
/// concordance row opens its document.
struct WordsModeView: View {
    let folderId: String?
    let researchService: ResearchService
    let onOpenDocument: (String) -> Void

    @State private var vocabulary: Components.Schemas.VocabularyResponse?
    @State private var errorText: String?
    @State private var concordanceTerm: WordsRow?

    var body: some View {
        Group {
            if let errorText {
                ContentUnavailableView("The engine refused", systemImage: "exclamationmark.triangle",
                                       description: Text(errorText))
            } else if let vocabulary {
                if vocabulary.linesRead == 0 {
                    ContentUnavailableView("No lines are read in this folder yet", systemImage: "text.word.spacing")
                } else {
                    WordsTable(heading: Self.heading(vocabulary), rows: vocabulary.terms.map(WordsRow.init),
                               onCount: { concordanceTerm = $0 })
                }
            } else {
                ProgressView("Counting the words of this folder…")
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
            }
        }
        .task(id: folderId) { await load() }
        .sheet(item: $concordanceTerm) { row in
            ConcordanceSheet(term: row.term, folderId: folderId ?? "",
                             researchService: researchService, onOpenDocument: { id in
                                 concordanceTerm = nil
                                 onOpenDocument(id)
                             })
        }
    }

    /// "Counted: the transcription reading · 3 lines read · 10 words" (`explore.corpus.which-reading`).
    static func heading(_ vocabulary: Components.Schemas.VocabularyResponse) -> String {
        let reading = [vocabulary.kind, vocabulary.level].compactMap { $0 }.joined(separator: ", ")
        return "Counted: the \(reading) reading · \(vocabulary.linesRead) lines read · \(vocabulary.wordsRead) words"
    }

    /// The Gregorian year of a Julian day number, "–" for an undated term.
    static func year(_ jdn: Int?) -> String {
        guard let jdn else { return "–" }
        let date = Date(timeIntervalSince1970: (Double(jdn) - 2_440_587.5) * 86_400)
        return String(Calendar(identifier: .gregorian).component(.year, from: date))
    }

    private func load() async {
        vocabulary = nil
        errorText = nil
        do {
            vocabulary = try await researchService.loadVocabulary(folderId: folderId ?? "")
        } catch {
            errorText = error.localizedDescription
        }
    }
}

/// One vocabulary row with sortable keys (an undated term sorts first ascending).
struct WordsRow: Identifiable, Hashable {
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

extension WordsRow {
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

/// The vocabulary table under its heading; a row's count calls `onCount`.
struct WordsTable: View {
    let heading: String
    let rows: [WordsRow]
    let onCount: (WordsRow) -> Void

    @State private var sortOrder = [KeyPathComparator(\WordsRow.count, order: .reverse)]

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
}

/// Every occurrence of a term in its line, the term centred (`terms.concordance.every-occurrence-in-its-line`).
/// A row opens its document.
struct ConcordanceSheet: View {
    let term: String
    let folderId: String
    let researchService: ResearchService
    let onOpenDocument: (String) -> Void

    @Environment(\.dismiss) private var dismiss
    @State private var concordance: Components.Schemas.ConcordanceResponse?
    @State private var errorText: String?

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            HStack {
                Text(term).font(.headline)
                if let concordance { Text("\(concordance.count) lines").foregroundStyle(.secondary) }
                Spacer()
                Button("Done") { dismiss() }.keyboardShortcut(.cancelAction)
            }
            if let errorText {
                ContentUnavailableView("The engine refused", systemImage: "exclamationmark.triangle",
                                       description: Text(errorText))
            } else if let concordance {
                List(concordance.rows, id: \.self) { row in
                    Button { onOpenDocument(row.documentId) } label: {
                        HStack(spacing: 6) {
                            Text(row.left.joined(separator: " "))
                                .frame(maxWidth: .infinity, alignment: .trailing)
                                .lineLimit(1).truncationMode(.head)
                            Text(row.term).bold()
                            Text(row.right.joined(separator: " "))
                                .frame(maxWidth: .infinity, alignment: .leading)
                                .lineLimit(1)
                        }
                    }
                    .buttonStyle(.plain)
                }
            } else {
                ProgressView().frame(maxWidth: .infinity, maxHeight: .infinity)
            }
        }
        .padding()
        .frame(minWidth: 560, minHeight: 360)
        .task {
            do {
                concordance = try await researchService.loadConcordance(term: term, folderId: folderId)
            } catch {
                errorText = error.localizedDescription
            }
        }
    }
}

#Preview("Words table — letters 1893") {
    WordsTable(
        heading: "Counted: the transcription reading · 412 lines read · 3,870 words",
        rows: [
            WordsRow(term: "rain", count: 14, ratePerThousand: 3.6, documents: 5, firstJdn: 2_412_465,
                     lastJdn: 2_412_810, unevenness: 0.42),
            WordsRow(term: "archive", count: 9, ratePerThousand: 2.3, documents: 3, firstJdn: 2_412_500,
                     lastJdn: 2_412_700, unevenness: 0.81),
            WordsRow(term: "noon", count: 4, ratePerThousand: 1.0, documents: 4, firstJdn: nil, lastJdn: nil,
                     unevenness: nil)
        ],
        onCount: { _ in }
    )
    .frame(width: 760, height: 320)
}
