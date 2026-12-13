import SwiftUI

/// A provider's or runtime's models as a grid of cards with the Mac's + / − beneath (`models.cards.one-card-view`, #6588):
/// clicking a card selects it and the Inspector shows its full card; − or Delete removes the selected one, asking first
/// when that deletes a model's files from this Mac. A card carries no button of its own.
struct ModelsCardGrid: View {
    let cards: [ModelsCard]
    @Binding var selection: ModelsCard?
    /// What + does here; nil draws no +.
    var add: (() -> Void)?
    let remove: (ModelsCard.Removal) -> Void
    let emptyWords: String
    @State private var confirming: ModelsCard?

    var body: some View {
        Section("Models") {
            if cards.isEmpty {
                Text(emptyWords).foregroundStyle(.secondary)
            } else {
                LazyVGrid(columns: [GridItem(.adaptive(minimum: 170), spacing: 10)], spacing: 10) {
                    ForEach(cards) { card in
                        ModelsCardTile(card: card, isSelected: selection?.id == card.id)
                            .onTapGesture { selection = card }
                            .accessibilityIdentifier("models.card.\(card.id)")
                    }
                }
                .focusable()
                .onDeleteCommand(perform: removeSelected)
            }
            HStack(spacing: 2) {
                if let add {
                    Button(action: add) { Image(systemName: "plus") }
                        .help("Add a model")
                        .accessibilityIdentifier("models.cards.add")
                }
                Button(action: removeSelected) { Image(systemName: "minus") }
                    .disabled(selection?.removal == nil)
                    .help("Remove the selected model")
                    .accessibilityIdentifier("models.cards.remove")
                Spacer()
            }
            .buttonStyle(.borderless)
        }
        .alert("Delete \u{201C}\(confirming?.title ?? "")\u{201D}?", isPresented: asking, presenting: confirming) { card in
            Button("Cancel", role: .cancel) {}
            Button("Delete", role: .destructive) { if let removal = card.removal { finish(removal) } }
        } message: { card in
            Text("Its files are removed from this Mac\(card.size.map { ", freeing \($0)" } ?? ""). You can download it again.")
        }
    }

    /// A downloaded model asks first (its files go); a model chosen at a provider is removed at once (it can be added back).
    private func removeSelected() {
        guard let card = selection, let removal = card.removal else { return }
        if case .localModel = removal { confirming = card } else { finish(removal) }
    }

    private func finish(_ removal: ModelsCard.Removal) {
        selection = nil
        remove(removal)
    }

    private var asking: Binding<Bool> {
        Binding(get: { confirming != nil }, set: { if !$0 { confirming = nil } })
    }
}
