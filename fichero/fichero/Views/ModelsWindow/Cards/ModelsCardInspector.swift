import SwiftUI

/// The selected model's full card in the Inspector (`models.cards.one-card-view`, #6588): what it is, who made it, what
/// it can do, its facts and what it ran here today, a link to its page, and its one action (`action`, drawn below).
struct ModelsCardInspector<Action: View>: View {
    let card: ModelsCard
    @ViewBuilder let action: () -> Action
    @Environment(\.openWindow) private var openWindow

    var body: some View {
        Form {
            Section {
                Text(card.title).font(.title3.bold())
                if let note = card.note, note != card.title {
                    Text(note).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
                }
                if !card.capabilities.isEmpty {
                    HStack(spacing: 8) { ForEach(card.capabilities, id: \.self) { CapabilityChip(capability: $0) } }
                }
            }
            Section {
                ForEach(card.lines, id: \.label) { LabeledContent($0.label, value: $0.value) }
                if let link = card.link { Link("Visit Its Page", destination: link) }
            }
            Section {
                action()
                if let step = card.trainedForStep {
                    Button("Show Step") {
                        RecipesWindowRequest.shared.show(.step(step))
                        openWindow(id: RecipesWindowModel.windowID)
                    }
                    .accessibilityIdentifier("recipes-window.way-in.models-show-step")
                }
            }
        }
        .formStyle(.grouped)
        .accessibilityIdentifier("models.inspector.card")
    }
}

#Preview("A card in the Inspector") {
    ModelsCardInspector(card: ModelsCard(
        id: "a", title: "Claude Sonnet", madeBy: "Anthropic", note: "claude-sonnet", capabilities: ["vision"], size: nil,
        price: "$3.00 in · $15.00 out per million tokens", licence: nil, link: URL(string: "https://www.anthropic.com"),
        state: .added, removal: .chosen("m1"), today: "12 pages · 12 calls")) {
        EmptyView()
    }
    .frame(width: 300, height: 420)
}
