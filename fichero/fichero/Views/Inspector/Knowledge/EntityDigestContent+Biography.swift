import FicheroAPIClient
import SwiftUI

extension EntityDigestContent {
    /// The Inspector keeps curation; the readable entry lives in the Reader
    /// (#4838). Here: the entry composer's first sentence and "Open in Reader".
    var biographySection: some View {
        EntityReadableSummaryView(entityId: entity.id, entityService: entityService)
            .frame(maxWidth: .infinity, alignment: .leading)
    }
}

/// One summary line drawn from the engine's `sentences[]` plus the button
/// that puts the whole entry in the Reader. No prose is composed here.
struct EntityReadableSummaryView: View {
    let entityId: String?
    let entityService: EntityService

    @Environment(KGFocusState.self) private var kgFocusState: KGFocusState?

    @State private var phase: EntityReadableEntryView.Phase = .loading

    /// What the row says for a phase; `nil` while loading.
    static func line(for phase: EntityReadableEntryView.Phase) -> String? {
        switch phase {
        case .loading:
            return nil
        case .empty:
            return String(localized: "No statements to read yet.", comment: "Inspector biography row when the entity has no statements")
        case .failed(let message):
            return String(
                localized: "The readable entry could not be loaded: \(message)",
                comment: "Inspector biography row on failure; the argument is the error's description"
            )
        case .loaded(let entry):
            return entry.sentences.first?.text
        }
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text("Biography")
                .font(.headline)
            if let line = Self.line(for: phase) {
                Text(line)
                    .font(.body)
                    .foregroundStyle(phase == .empty ? .secondary : .primary)
                    .textSelection(.enabled)
            } else {
                ProgressView()
            }
            if let entityId, case .loaded = phase {
                Button("Open in Reader") { kgFocusState?.readerEntryEntityId = entityId }
            }
        }
        .task(id: entityId) {
            guard let entityId else { phase = .empty; return }
            phase = .loading
            do {
                phase = EntityReadableEntryView.phase(
                    for: .success(try await entityService.entityReadableEntry(entityId))
                )
            } catch {
                phase = EntityReadableEntryView.phase(for: .failure(error))
            }
        }
    }
}

#Preview("Summary line") {
    let entry = Components.Schemas.EntityReadableResponse(
        entityId: "e1",
        paragraph: "Ana Reyes wrote the letter.",
        sentences: [.init(text: "Ana Reyes wrote the letter.", start: 0, end: 27, claimIds: ["c1"], role: "main", revoiced: false)]
    )
    VStack(alignment: .leading, spacing: 8) {
        Text("Biography").font(.headline)
        Text(EntityReadableSummaryView.line(for: .loaded(entry)) ?? "")
        Button("Open in Reader") {}
    }
    .padding()
    .frame(width: 320)
}
