import FicheroAPIClient
import Foundation

/// How the engine's answers become cards (`models.cards.one-card-view`, #6588), apart from any view.
enum ModelsCardRules {
    /// A local runtime's catalog entry as a card: bundled is built in, installed is on this Mac, unsupported says why,
    /// anything else offers its download size.
    static func card(_ entry: Components.Schemas.LocalModelCatalogEntry, madeBy: String?) -> ModelsCard {
        let size = (entry.diskUsageBytes ?? entry.downloadSizeBytes).map(bytesWords)
        let state: ModelsCard.State
        if entry.source == .bundled {
            state = .builtIn
        } else if entry.installed == true {
            state = .onThisMac
        } else if entry.supported == false {
            state = .unavailable(entry.unsupportedReason ?? "Cannot run on this Mac")
        } else {
            state = .download(size ?? "")
        }
        return ModelsCard(
            id: "local|\(entry.modelId)", title: entry.displayName, madeBy: madeBy, note: entry.note,
            capabilities: entry.capabilities ?? [], size: size, price: nil, licence: entry.licenseLabel, link: nil,
            state: state, removal: state == .onThisMac ? .localModel(entry.modelId) : nil, localModelId: entry.modelId)
    }

    /// A model the models answer lists with no catalog entry (Apple Intelligence, a local server's model, a search embedder)
    /// as a card: one that cannot run here says why; one with a delete address is on this Mac; a cloud one is added. Its
    /// removal is its runtime page's (the catalog's card), so this card removes nothing.
    static func card(_ row: ActivityModelEntry, madeBy: String?) -> ModelsCard {
        let state: ModelsCard.State
        if row.fitsHere == .wontFit, let why = row.fitsNote {
            state = .unavailable(why)
        } else if row.place == .cloud {
            state = .added
        } else {
            state = row.modelType != nil ? .onThisMac : .builtIn
        }
        return withToday(ModelsCard(
            id: "row|\(row.id)", title: row.name, madeBy: madeBy, note: nil, capabilities: [],
            size: row.sizeBytes.map(bytesWords), price: nil, licence: row.licence, link: nil,
            state: state, removal: nil), row: row)
    }

    /// A model chosen at a cloud provider as a card: its price per million tokens, in and out, where the engine knows it.
    static func card(_ chosen: Components.Schemas.UserModelResponse, provider: ModelsProviderRules.Row) -> ModelsCard {
        ModelsCard(
            id: "cloud|\(chosen.id)", title: chosen.name, madeBy: provider.name, note: chosen.modelId,
            capabilities: chosen.capabilities, size: nil, price: priceWords(in: chosen.inputCost, out: chosen.outputCost),
            licence: nil, link: provider.homepage.flatMap(URL.init(string:)), state: .added, removal: .chosen(chosen.id))
    }

    /// "$3.00 in · $15.00 out per million tokens"; nil when neither is known.
    static func priceWords(in input: Double?, out output: Double?) -> String? {
        let parts = [input.map { "\(dollars($0)) in" }, output.map { "\(dollars($0)) out" }].compactMap { $0 }
        return parts.isEmpty ? nil : parts.joined(separator: " · ") + " per million tokens"
    }

    /// Providers price in US dollars whatever this Mac's region, so the sign is written plainly.
    private static func dollars(_ value: Double) -> String { String(format: "$%.2f", value) }

    private static func bytesWords(_ bytes: Int) -> String {
        ByteCountFormatter.string(fromByteCount: Int64(bytes), countStyle: .file)
    }

    /// What a model ran here today and its newest failure, from the models answer's row for it.
    static func withToday(_ card: ModelsCard, row: ActivityModelEntry?) -> ModelsCard {
        guard let row else { return card }
        var card = card
        card.today = row.pagesToday + row.callsToday == 0 ? "Nothing yet" : "\(row.pagesToday) pages · \(row.callsToday) calls"
        card.lastFailed = row.lastFailed?.words
        return card
    }

    /// Cards on this Mac first (built in, then downloaded), then the ones to download, then the ones that cannot run here.
    static func sorted(_ cards: [ModelsCard]) -> [ModelsCard] {
        func rank(_ state: ModelsCard.State) -> Int {
            switch state {
            case .builtIn: 0
            case .onThisMac, .added: 1
            case .download, .elsewhere: 2
            case .unavailable: 3
            }
        }
        return cards.enumerated().sorted { (rank($0.element.state), $0.offset) < (rank($1.element.state), $1.offset) }.map(\.element)
    }
}
