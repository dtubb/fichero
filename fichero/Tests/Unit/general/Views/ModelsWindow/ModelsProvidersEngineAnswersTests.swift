@testable import Fichero
import FicheroAPIClient
import Foundation
import Testing

/// `models.providers.in-sidebar`, `models.providers.find` (#6588): the engine's real answers (contract fixtures
/// captured from the route functions) become the sidebar's rows and the search groups.
@Suite struct ModelsProvidersEngineAnswersTests {
    private static func fixture<T: Decodable>(_ name: String, as type: T.Type) throws -> T {
        var dir = URL(fileURLWithPath: #filePath).deletingLastPathComponent()
        while !FileManager.default.fileExists(atPath: dir.appendingPathComponent("fichero-server/tests/contracts/fixtures").path) {
            let parent = dir.deletingLastPathComponent()
            try #require(parent.path != dir.path, "contract fixtures not found")
            dir = parent
        }
        let url = dir.appendingPathComponent("fichero-server/tests/contracts/fixtures/\(name).json")
        return try JSONDecoder().decode(T.self, from: Data(contentsOf: url))
    }

    private static func rows() throws -> [ModelsProviderRules.Row] {
        let catalog = try fixture("providers_catalog", as: Components.Schemas.ProviderCatalogListResponse.self)
        let added = try fixture("providers_list", as: Components.Schemas.ProviderListResponse.self)
        return ModelsProvidersStore.rows(catalog: catalog.items, added: added.items)
    }

    @Test func everyCatalogProviderIsARowAndTheAddedOnesAreMarked() throws {
        let rows = try Self.rows()
        let catalog = try Self.fixture("providers_catalog", as: Components.Schemas.ProviderCatalogListResponse.self)
        #expect(rows.count == catalog.items.count)
        for type in ["kraken", "yolo", "whisper", "mock", "openrouter"] {
            #expect(rows.contains { $0.type == type }, "\(type)")
        }
        #expect(rows.filter(\.isAdded).map(\.type).sorted() == ["kraken", "omlx", "spacy", "whisper"])
    }

    @Test func aNotAddedOpenRouterIsFoundBySearchAsAvailable() throws {
        let groups = ModelsProviderRules.groups(try Self.rows(), query: "openrouter")
        #expect(groups.added.isEmpty)
        #expect(groups.available.map(\.type) == ["openrouter"])
    }

    @Test func anAddedOpenRouterIsARowWithItsState() throws {
        let catalog = try Self.fixture("providers_catalog", as: Components.Schemas.ProviderCatalogListResponse.self)
        let added = try Self.fixture("providers_list", as: Components.Schemas.ProviderListResponse.self).items
        let withOpenRouter = added + [.init(id: "openrouter", name: "OpenRouter", providerType: "openrouter", apiBase: nil,
                                            enabled: true, sortOrder: 9, hasApiKey: false, createdAt: "1970-01-01T00:00:00+00:00",
                                            place: "this_mac")]
        let rows = ModelsProvidersStore.rows(catalog: catalog.items, added: withOpenRouter)
        let groups = ModelsProviderRules.groups(rows, query: "openrouter")
        #expect(groups.added.map(\.type) == ["openrouter"])
        #expect(groups.added.first?.state == .needsKey)
        #expect(groups.available.isEmpty)
    }
}
