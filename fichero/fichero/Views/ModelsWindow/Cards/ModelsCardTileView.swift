import SwiftUI

/// One model's tile in a grid of cards (`models.cards.one-card-view`, #6588): its name, who made it, what it can do as
/// Settings' capability chips, its size or price, and its one state. Selecting it shows the full card in the Inspector.
struct ModelsCardTileView: View {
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

#Preview("A card, on this Mac and to download") {
    HStack {
        ModelsCardTileView(card: ModelsCard(
            id: "a", title: "CATMuS Medieval", madeBy: "Benjamin Kiessling and contributors", note: nil,
            capabilities: ["segmentation"], size: "16 MB", price: nil, licence: "CC-BY 4.0", link: nil, state: .onThisMac,
            removal: nil), isSelected: true)
        ModelsCardTileView(card: ModelsCard(
            id: "b", title: "TRIDIS v2", madeBy: nil, note: nil, capabilities: [], size: "64 MB", price: nil, licence: nil,
            link: nil, state: .download("64 MB"), removal: nil), isSelected: false)
    }
    .padding()
    .frame(width: 420)
}
