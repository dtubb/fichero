import FicheroAPIClient
import SwiftUI

/// The Reader's rendition of an entity selection (#4838): the engine's
/// readable entry, one clickable sentence per `sentences[]` item. The view
/// composes no prose; a sentence click selects its claim and asks the shared
/// source cursor to open that claim's source at `.reader`, which
/// `ContentView.handleOpenClaimSource` honours. Curation stays in the
/// Inspector.
struct EntityReadableEntryView: View {
    let entityId: String
    let entityService: EntityService

    @Environment(ClaimSourceNavigationState.self)
    private var claimSourceNavigationState: ClaimSourceNavigationState?
    @Environment(KGFocusState.self) private var kgFocusState

    enum Phase: Equatable {
        case loading
        case empty
        case failed(String)
        case loaded(Components.Schemas.EntityReadableResponse)
    }

    @State private var phase: Phase = .loading
    @State private var claimsById: [String: Components.Schemas.KnowledgeClaim] = [:]

    /// The empty/failed copy, pure so a test pins it without mounting.
    static func phase(for result: Result<Components.Schemas.EntityReadableResponse, Error>) -> Phase {
        switch result {
        case .success(let entry):
            return entry.sentences.isEmpty ? .empty : .loaded(entry)
        case .failure(let error):
            return .failed(error.localizedDescription)
        }
    }

    var body: some View {
        Group {
            switch phase {
            case .loading:
                ProgressView("Reading the entry…")
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
            case .empty:
                Text(String(
                    localized: "This entity has no statements to read yet.",
                    comment: "Reader pane when the selected entity has no statements"
                ))
                    .foregroundStyle(.secondary)
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
            case .failed(let message):
                Text(String(
                    localized: "The readable entry could not be loaded: \(message)",
                    comment: "Reader pane on failure; the argument is the error's description"
                ))
                .foregroundStyle(.secondary)
                .frame(maxWidth: .infinity, maxHeight: .infinity)
            case .loaded(let entry):
                ScrollView {
                    entryText(entry)
                        .font(.body)
                        .lineSpacing(6)
                        .textSelection(.enabled)
                        .padding()
                        .frame(maxWidth: .infinity, alignment: .leading)
                }
            }
        }
        .task(id: entityId) { await load() }
    }

    private func entryText(_ entry: Components.Schemas.EntityReadableResponse) -> some View {
        // One Text per sentence in a wrapping flow would lose the paragraph;
        // links in one AttributedString keep it a paragraph.
        Text(Self.attributed(entry))
            .environment(\.openURL, OpenURLAction { url in
                guard let index = Int(url.host ?? ""), entry.sentences.indices.contains(index) else {
                    return .discarded
                }
                return open(entry.sentences[index]) ? .handled : .discarded
            })
    }

    /// Sentence `i` carries the link `fichero-sentence://i`.
    static func attributed(_ entry: Components.Schemas.EntityReadableResponse) -> AttributedString {
        var prose = AttributedString()
        for (index, sentence) in entry.sentences.enumerated() {
            if index > 0 { prose += AttributedString(" ") }
            var run = AttributedString(sentence.text)
            var parts = URLComponents()
            parts.scheme = "fichero-sentence"
            parts.host = String(index)
            if !sentence.claimIds.isEmpty, let url = parts.url {
                run.link = url
                run.foregroundColor = .primary
                run.underlineStyle = .single
            }
            prose += run
        }
        return prose
    }

    private func load() async {
        phase = .loading
        do {
            let entry = try await entityService.entityReadableEntry(entityId)
            phase = Self.phase(for: .success(entry))
            if case .loaded = phase {
                let claims = try await entityService.listClaims(entityId: entityId, limit: 500)
                claimsById = Dictionary(claims.compactMap { claim in claim.id.map { ($0, claim) } },
                                        uniquingKeysWith: { first, _ in first })
            }
        } catch {
            phase = Self.phase(for: .failure(error))
        }
    }

    /// The first claim of the sentence that has a source to go to.
    private func open(_ sentence: Components.Schemas.ReadableSentence) -> Bool {
        for claimId in sentence.claimIds {
            guard let claim = claimsById[claimId],
                  let request = ClaimSourceRequest.request(for: claim, destination: .reader)
            else { continue }
            kgFocusState.readerEntryEntityId = nil
            claimSourceNavigationState?.request(request)
            return true
        }
        return false
    }
}

#Preview("Readable entry") {
    let entry = Components.Schemas.EntityReadableResponse(
        entityId: "e1",
        paragraph: "Ana Reyes wrote the letter. Ana Reyes lived in Seville.",
        sentences: [
            .init(text: "Ana Reyes wrote the letter.", start: 0, end: 27, claimIds: ["c1"], role: "main", revoiced: false),
            .init(text: "Ana Reyes lived in Seville.", start: 28, end: 55, claimIds: ["c2"], role: "main", revoiced: false)
        ]
    )
    ScrollView {
        Text(EntityReadableEntryView.attributed(entry))
            .font(.body)
            .lineSpacing(6)
            .padding()
            .frame(maxWidth: .infinity, alignment: .leading)
    }
    .frame(width: 420, height: 160)
}
