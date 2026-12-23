import FicheroCore
import SwiftUI

/// What the window's one search finds (`models.search.reaches-online-for-the-words`, #6588, owner 2026-12-13): cards in
/// three groups: on this Mac, at the person's providers, and online (Hugging Face and Zenodo, through the finder's search
/// for the words). Selecting a card shows it in the Inspector, with its download when it has one.
struct ModelsSearchResultsPage: View {
    let search: String
    /// The models answer's rows that hold the words (`ModelsWindowModel.search`).
    let rows: [ActivityModelEntry]
    /// The project's finder; nil with no project open, and the online group says so.
    let finder: ModelFinderStore?
    let activity: ActivityStore?
    /// The cloud providers' model lists that hold the words (`models.search.includes-provider-catalogs`).
    var catalog: ModelsCatalogStore?
    @Binding var selection: ModelsCard?

    var body: some View {
        Form {
            group("On This Mac", rows.filter { $0.place == .thisMac }.map { ModelsCardRules.card($0, madeBy: nil) },
                  empty: "Nothing on this Mac holds \u{201C}\(search)\u{201D}.")
            group("Your Providers", rows.filter { $0.place != .thisMac }.map { ModelsCardRules.card($0, madeBy: $0.provider) },
                  empty: "None of your providers' models holds \u{201C}\(search)\u{201D}.")
            if let catalog {
                Section("Provider Catalogs") {
                    ForEach(catalog.providerSearch.notes, id: \.self) { Text($0).foregroundStyle(.secondary) }
                    if catalog.providerSearch.cards.isEmpty {
                        Text("No provider's model list holds \u{201C}\(search)\u{201D}.").foregroundStyle(.secondary)
                    }
                    ForEach(catalog.providerSearch.cards) { card in
                        HStack {
                            VStack(alignment: .leading) {
                                Text(card.name)
                                Text([card.provider, card.price].compactMap { $0 }.joined(separator: " · "))
                                    .font(.caption).foregroundStyle(.secondary)
                            }
                            Spacer()
                            Text(card.usableWords).foregroundStyle(card.usable ? Color.green : Color.secondary)
                        }
                        .accessibilityIdentifier("models.search.provider.\(card.id)")
                    }
                }
            }
            Section {
                if let finder {
                    if let line = finder.searchLine { Text(line).foregroundStyle(.secondary) }
                    if let failure = finder.searchFailure { Text(failure).foregroundStyle(.red) }
                    grid(online(finder), empty: finder.isSearching ? nil : "Nothing found online for \u{201C}\(search)\u{201D}.")
                } else {
                    Text("Open a project to search Hugging Face and Zenodo for its pages.").foregroundStyle(.secondary)
                }
            } header: {
                Text("Online")
            }
        }
        .formStyle(.grouped)
        // A short pause after the last key, then the words narrow the finder's list and reach the online search.
        .task(id: search) {
            try? await Task.sleep(for: .milliseconds(600))
            guard !Task.isCancelled else { return }
            await catalog?.searchProviders(search)
            guard let finder else { return }
            await finder.setSearch(search)
            if search.trimmingCharacters(in: .whitespaces).count >= 3 { await finder.searchOnline() }
        }
        .onChange(of: activity?.backgroundJobs ?? []) { _, jobs in
            Task { await finder?.observe(jobs) }
        }
        .accessibilityIdentifier("models.search.results")
    }

    /// The finder's cards not already on this Mac: what a download, a key or another place would add.
    private func online(_ finder: ModelFinderStore) -> [ModelsCard] {
        finder.candidates.filter { $0.availability != .installed && $0.availability != .ships }.map { ModelsCardRules.card($0) }
    }

    private func group(_ title: String, _ cards: [ModelsCard], empty: String) -> some View {
        Section(title) { grid(cards, empty: empty) }
    }

    @ViewBuilder private func grid(_ cards: [ModelsCard], empty: String?) -> some View {
        if cards.isEmpty {
            if let empty { Text(empty).foregroundStyle(.secondary) }
        } else {
            LazyVGrid(columns: [GridItem(.adaptive(minimum: 170), spacing: 10)], spacing: 10) {
                ForEach(cards) { card in
                    ModelsCardTileView(card: card, isSelected: selection?.id == card.id)
                        .onTapGesture { selection = card }
                        .accessibilityIdentifier("models.search.card.\(card.id)")
                }
            }
        }
    }
}

#Preview("Search results with no project open") {
    ModelsSearchResultsPage(
        search: "qwen",
        rows: [ActivityModelEntry(id: "this-mac|MLX|qwen", name: "qwen2.5-vl-7b", place: .thisMac, provider: "MLX")],
        finder: nil, activity: nil, selection: .constant(nil))
    .frame(width: 640, height: 420)
}
