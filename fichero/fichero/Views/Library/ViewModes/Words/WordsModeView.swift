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
    @State private var concordanceTerm: WordsTableView.Row?

    var body: some View {
        Group {
            if let errorText {
                ContentUnavailableView("The engine refused", systemImage: "exclamationmark.triangle",
                                       description: Text(errorText))
            } else if let vocabulary {
                if vocabulary.linesRead == 0 {
                    ContentUnavailableView("No lines are read in this folder yet", systemImage: "text.word.spacing")
                } else {
                    WordsTableView(heading: Self.heading(vocabulary), rows: vocabulary.terms.map(WordsTableView.Row.init),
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

    /// "Counted: the transcription reading · 3 lines read · 10 words" (`explore.corpus.which-reading`): one localized
    /// sentence, each noun agreeing with its count by Foundation's inflection.
    static func heading(_ vocabulary: Components.Schemas.VocabularyResponse) -> String {
        let reading = [vocabulary.kind, vocabulary.level].compactMap { $0 }.joined(separator: ", ")
        let lines = vocabulary.linesRead, words = vocabulary.wordsRead
        let said = AttributedString(
            localized: "Counted: the \(reading) reading · ^[\(lines) line](inflect: true) read · ^[\(words) word](inflect: true)",
            comment: "Words view: the table's head, naming the reading counted, then the lines and words read")
        return String(said.characters)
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

#Preview("Words mode — no engine") {
    WordsModeView(folderId: "folder-1", researchService: LibraryPreviewFixtures.library.researchService,
                  onOpenDocument: { _ in })
        .frame(width: 760, height: 320)
}
