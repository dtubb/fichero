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
    /// The one card with keyboard focus (owner 2026-12-13: focus the card, never the whole grid).
    @FocusState private var focused: String?

    var body: some View {
        Section("Models") {
            if cards.isEmpty {
                Text(emptyWords).foregroundStyle(.secondary)
            } else {
                LazyVGrid(columns: [GridItem(.adaptive(minimum: 170), spacing: 10)], spacing: 10) {
                    ForEach(cards) { card in
                        ModelsCardTileView(card: card, isSelected: selection?.id == card.id)
                            .focusable()
                            // The tile's own accent outline shows selection; the system focus ring on top would be a second one.
                            .focusEffectDisabled()
                            .focused($focused, equals: card.id)
                            .onTapGesture {
                                selection = card
                                focused = card.id
                            }
                            #if os(macOS)
                            .onDeleteCommand(perform: removeSelected)
                            #endif
                            .accessibilityIdentifier("models.card.\(card.id)")
                    }
                }
                // Tabbing to a card selects it, as clicking does.
                .onChange(of: focused) { _, id in
                    if let id, let card = cards.first(where: { $0.id == id }) { selection = card }
                }
            }
            HStack(spacing: 2) {
                if let add {
                    Button(action: add) { Image(systemName: "plus") }
                        .help("Add a model")
                        .accessibilityLabel("Add a Model")
                        .accessibilityIdentifier("models.cards.add")
                }
                Button(action: removeSelected) { Image(systemName: "minus") }
                    .disabled(selection?.removal == nil)
                    .help("Remove the selected model")
                    .accessibilityLabel("Remove the Selected Model")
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

#Preview("A runtime's cards") {
    Form {
        ModelsCardGrid(
            cards: [ModelsCard(id: "a", title: "blla", madeBy: "Kraken", note: nil, capabilities: ["segmentation"], size: nil,
                               price: nil, licence: "Apache-2.0", link: nil, state: .builtIn, removal: nil)],
            selection: .constant(nil), remove: { _ in }, emptyWords: "No model for Kraken on this Mac yet.")
    }
    .formStyle(.grouped)
    .frame(width: 520, height: 260)
}
