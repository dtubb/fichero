@testable import Fichero
import Testing

/// `models.providers.logos`, `models.providers.add` (#6588): the sidebar row, the add page and the provider page draw the
/// catalog entry's `logoAsset`, else its own symbol, never a generic box.
@Suite struct ModelsProviderLogosTests {
    private static let catalog: [ModelsProviderRules.CatalogLine] = [
        .init(type: "anthropic", name: "Anthropic", summary: "Claude", isLocal: false, isBuiltin: false, hasKey: false,
              logoAsset: "Providers/Anthropic", symbol: "brain", colorName: "orange"),
        .init(type: "kraken", name: "Kraken", summary: "Reads text", isLocal: true, isBuiltin: false, hasKey: false,
              logoAsset: nil, symbol: "text.viewfinder", colorName: "teal"),
        .init(type: "ollama", name: "Ollama", summary: "Run yourself", isLocal: true, isBuiltin: false, hasKey: false,
              logoAsset: "Providers/Ollama", symbol: "hare", colorName: "gray")
    ]

    private static var rows: [ModelsProviderRules.Row] { ModelsProviderRules.rows(catalog: catalog, added: []) }

    @Test func aRowTakesTheCatalogEntrysLogoAsset() {
        #expect(Self.rows.first { $0.type == "anthropic" }?.logo == .asset("Providers/Anthropic"))
    }

    @Test func aRowWithoutALogoTakesTheCatalogsSymbolNeverTheShippingBox() {
        let kraken = Self.rows.first { $0.type == "kraken" }
        #expect(kraken?.logo == .symbol("text.viewfinder"))
        #expect(Self.rows.allSatisfy { $0.logo != .symbol("shippingbox") })
    }

    @Test func theAddPageListsEveryProviderWithItsLogoGroupedLocalAndCloud() {
        let sections = ModelsProviderRules.addPageSections(Self.rows, query: "")
        #expect(sections.local.map(\.type) == ["kraken", "ollama"])
        #expect(sections.cloud.map(\.type) == ["anthropic"])
        #expect(sections.local.map(\.logo) == [.symbol("text.viewfinder"), .asset("Providers/Ollama")])
        #expect(sections.cloud.map(\.logo) == [.asset("Providers/Anthropic")])
    }

    @Test func theAddPageSearchKeepsTheMatchingProviders() {
        let sections = ModelsProviderRules.addPageSections(Self.rows, query: "olla")
        #expect(sections.local.map(\.type) == ["ollama"])
        #expect(sections.cloud.isEmpty)
    }

    @Test func anEmptyAssetNameFallsBackToTheSymbol() {
        #expect(ProviderLogo(asset: "", symbol: "cube") == .symbol("cube"))
        #expect(ProviderLogo(asset: nil, symbol: "cube") == .symbol("cube"))
    }
}
