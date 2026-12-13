import SwiftUI

/// One model's tile in a grid of cards (`models.cards.one-card-view`, #6588): its name, who made it, what it can do as
/// Settings' capability chips, its size or price, and its one state. Selecting it shows the full card in the Inspector.
struct ModelsCardTile: View {
    let card: ModelsCard
    let isSelected: Bool

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            Text(card.title).font(.headline).lineLimit(2)
            if let maker = card.madeBy { Text(maker).font(.caption).foregroundStyle(.secondary).lineLimit(1) }
            if !card.capabilities.isEmpty {
                HStack(spacing: 8) { ForEach(card.capabilities, id: \.self) { CapabilityChip(capability: $0) } }
            }
            Spacer(minLength: 0)
            HStack {
                if let fact = card.price ?? card.size { Text(fact).font(.caption).foregroundStyle(.secondary) }
                Spacer()
                Text(card.state.words).font(.caption).foregroundStyle(stateStyle).lineLimit(1)
            }
        }
        .padding(10)
        .frame(maxWidth: .infinity, minHeight: 96, alignment: .topLeading)
        .background(.background.secondary, in: .rect(cornerRadius: 8))
        .overlay {
            RoundedRectangle(cornerRadius: 8).strokeBorder(isSelected ? Color.accentColor : .clear, lineWidth: 2)
        }
        .contentShape(.rect)
        .accessibilityElement(children: .combine)
        .accessibilityAddTraits(isSelected ? .isSelected : [])
    }

    private var stateStyle: HierarchicalShapeStyle {
        switch card.state {
        case .download, .unavailable: .tertiary
        default: .secondary
        }
    }
}
