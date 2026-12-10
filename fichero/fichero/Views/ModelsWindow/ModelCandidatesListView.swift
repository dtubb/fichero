import FicheroAPIClient
import SwiftUI

/// The cards of one candidates list in the Models window (`models.search.is-the-finder`,
/// `models.bookmark.kept-not-added`, #6588): one row per card with its name, where it was found, its size, the Usable
/// words and the card's one verb. Every word is `ModelCandidateRules`'s or the engine's; the verbs are the store's.
struct ModelCandidatesListView: View {
    let store: ModelsWindowStore
    let list: ModelCandidateRules.List
    let search: String
    /// The sidebar row this list is under and the groups the person closed there (`models.window.list-is-a-tree`).
    let item: ModelsWindowModel.Item
    @Binding var expansion: ModelsProviderTree.Expansion
    /// The open project's Set Up store: its recipe's steps for Use for…, and the one call that sets a step's model.
    var setup: RecipeSetupStore?

    var body: some View {
        let cards = store.cards(list, matching: search)
        let groups = Dictionary(grouping: cards, by: { ModelFinderStore.sourceWords($0.card.source.rawValue) })
        let names = cards.map { ModelFinderStore.sourceWords($0.card.source.rawValue) }.reduce(into: [String]()) {
            if !$0.contains($1) { $0.append($1) }
        }
        List {
            ForEach(names, id: \.self) { name in
                DisclosureGroup(isExpanded: open(name)) {
                    ForEach(groups[name] ?? []) { entry in cardRow(entry) }
                } label: {
                    Text(name).fontWeight(.semibold)
                }
            }
        }
        .overlay {
            if cards.isEmpty {
                ContentUnavailableView(store.finder.errorMessage ?? store.finder.searchLine ?? "Nothing here",
                                       systemImage: "magnifyingglass")
            }
        }
        .accessibilityIdentifier("models.candidates")
    }

    private func open(_ name: String) -> Binding<Bool> {
        Binding(get: { expansion.isOpen(name, in: item) }, set: { expansion.set(name, open: $0, in: item) })
    }

    /// Use for… on a usable card: the open project's steps that take its kind; picking one sets it as that step's model,
    /// through Set Up's own call (`RecipeSetupStore.useCandidate`), which the Start plan shows at once.
    @ViewBuilder private func useFor(_ entry: ModelsWindowStore.Entry) -> some View {
        let steps = (setup?.recipe?.steps ?? []).map { (id: $0.id, job: $0.job) }
        let ids = ModelCandidateRules.useForSteps(steps, job: store.finder.query?.job ?? ModelFinderStore.readingJob,
                                                    facts: entry.facts)
        if let setup, !ids.isEmpty, ModelFinderCard.offersUse(entry.card) {
            Menu("Use for…") {
                ForEach(ids, id: \.self) { step in
                    Button(setup.title(ofStepId: step)) { Task { await setup.useCandidate(entry.card, forStep: step) } }
                }
            }
            .fixedSize()
            .accessibilityIdentifier("models.row.\(entry.card.id).useFor")
        }
    }

    private func cardRow(_ entry: ModelsWindowStore.Entry) -> some View {
        let card = entry.card
        return HStack {
            HStack(spacing: 4) {
                Text(card.name)
                // A bookmarked card is kept, not added (`models.bookmark.kept-not-added`): the glyph says so.
                if entry.facts.bookmarked {
                    Image(systemName: "bookmark.fill").foregroundStyle(.secondary).help("Bookmarked: kept in your list")
                        .accessibilityLabel("Bookmarked")
                }
            }
            .frame(maxWidth: .infinity, alignment: .leading)
            Text(card.size).frame(width: 90, alignment: .leading)
            Text(ModelCandidateRules.usableWords(entry.facts)).frame(width: 190, alignment: .leading)
            useFor(entry)
            if let verb = ModelCandidateRules.verb(entry.facts) {
                Button(verb) { Task { await store.press(card) } }
                    .frame(width: 130)
                    .accessibilityIdentifier("models.row.\(card.id).button")
            } else {
                Color.clear.frame(width: 130, height: 1)
            }
        }
    }
}

#Preview("The candidates, in the Models pane") {
    ModelsPaneView()
        .environment(LibraryManager.shared)
        .frame(width: 1100, height: 600)
}
