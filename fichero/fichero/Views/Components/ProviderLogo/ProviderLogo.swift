/// What a provider is drawn with: the catalog's bundled logo when it has one, else the catalog's own SF Symbol.
enum ProviderLogo: Equatable, Sendable {
    case asset(String)
    case symbol(String)

    init(asset: String?, symbol: String) {
        if let asset, !asset.isEmpty { self = .asset(asset) } else { self = .symbol(symbol) }
    }
}
