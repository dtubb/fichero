import FicheroAPIClient
import SwiftUI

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
                if let concordance {
                    Text("^[\(concordance.count) line](inflect: true)", comment: "Concordance sheet: how many lines hold the term")
                        .foregroundStyle(.secondary)
                }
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

#Preview("Concordance — no engine") {
    ConcordanceSheet(term: "rain", folderId: "folder-1", researchService: LibraryPreviewFixtures.library.researchService,
                     onOpenDocument: { _ in })
}
