import FicheroAPIClient
import FicheroCore
import SwiftUI

/// The one place a language or a script is chosen outside Set Up (#8401): type to find, the engine registry's matches
/// under the field (`CodeSearch`, the same search Set Up's `CodeTokenField` asks), a pick calls `onPick` with the
/// match. No list of names lives in a view; a word the engine does not know is refused in words, never kept as typed.
struct LanguageScriptChooserView: View {
    let search: CodeSearch
    let scripts: Bool
    let onPick: (CodeChoice) -> Void
    @State private var query = ""
    @State private var matches: [CodeChoice] = []
    @State private var refusal: String?

    private var title: LocalizedStringKey { scripts ? "Writing system" : "Language" }

    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            TextField(
                title, text: $query,
                prompt: Text(scripts ? MaterialPrompts.writingSystem : MaterialPrompts.languages))
                .textFieldStyle(.roundedBorder)
                .onSubmit { submit() }
            ForEach(matches, id: \.self) { match in
                Button { pick(match) } label: {
                    VStack(alignment: .leading, spacing: 0) {
                        Text(match.name)
                        if let detail = match.detail { Text(detail).font(.caption).foregroundStyle(.secondary) }
                    }
                }
                .buttonStyle(.plain)
            }
            if let refusal {
                Label(refusal, systemImage: "exclamationmark.triangle").font(.caption).foregroundStyle(.orange)
            }
        }
        .task(id: query) {
            let needle = query.trimmingCharacters(in: .whitespaces)
            guard !needle.isEmpty else { matches = []; return }
            try? await Task.sleep(for: .milliseconds(200))  // typing: ask once the person pauses
            guard !Task.isCancelled else { return }
            matches = await found(needle)
        }
    }

    private func found(_ needle: String) async -> [CodeChoice] {
        do {
            return try await (scripts ? search.scripts(needle) : search.languages(needle))
        } catch {
            if !error.isCancellationError { refusal = String(localized: "Could not search: \(error.localizedDescription)", comment: "Language chooser: the search failed; the argument is the error text") }
            return []
        }
    }

    /// Return takes the engine's best answer for the typed word.
    private func submit() {
        let word = query.trimmingCharacters(in: .whitespaces)
        guard !word.isEmpty else { return }
        Task {
            let lowered = word.lowercased()
            let found = await found(word)
            let exact = found.first { $0.name.lowercased() == lowered || $0.code.lowercased() == lowered }
            guard let choice = exact ?? found.first else {
                refusal = scripts
                    ? String(localized: "Fichero doesn't know a script called “\(word)”.", comment: "Language chooser: the typed word is not a script the engine knows")
                    : String(localized: "Fichero doesn't know a language called “\(word)”.", comment: "Language chooser: the typed word is not a language the engine knows")
                return
            }
            pick(choice)
        }
    }

    private func pick(_ choice: CodeChoice) {
        query = ""
        matches = []
        refusal = nil
        onPick(choice)
    }
}

#Preview("Language chooser") {
    LanguageScriptChooserView(search: CodeSearch(client: FicheroClient(libraryPath: nil)), scripts: false) { _ in }
        .padding()
        .frame(width: 280)
}
