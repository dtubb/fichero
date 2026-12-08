import FicheroAPIClient
import Foundation

/// The provider rows of the Models and Cluster sidebar (`models.providers.in-sidebar`, #6588): one read of the engine's
/// catalog and of the providers the person has added, through the project's `ProviderAPIService`.
@MainActor @Observable
final class ModelsProvidersStore {
    private let service: ProviderAPIService
    private(set) var rows: [ModelsProviderRules.Row] = []
    /// The engine's words when the last read failed; the rows keep their last answer.
    private(set) var failure: String?
    private(set) var isLoading = false

    init(service: ProviderAPIService) {
        self.service = service
    }

    func load() async {
        isLoading = true
        defer { isLoading = false }
        do {
            let catalog = try await service.listCatalog()
            let added = try await service.listProviders()
            rows = Self.rows(catalog: catalog, added: added)
            failure = nil
        } catch is CancellationError {
            return
        } catch {
            failure = error.localizedDescription
        }
    }

    static func rows(
        catalog: [Components.Schemas.ProviderCatalogResponse],
        added: [Components.Schemas.ProviderResponse]
    ) -> [ModelsProviderRules.Row] {
        ModelsProviderRules.rows(
            catalog: catalog.map {
                .init(type: $0.providerType, name: $0.name, summary: $0.description, isLocal: $0.isLocal,
                      isBuiltin: $0.isBuiltin, hasKey: $0.hasApiKey)
            },
            // The last connection test's failure joins here with the provider page (step 2.4).
            added: added.map { .init(type: $0.providerType, enabled: $0.enabled, hasKey: $0.hasApiKey, error: nil) }
        )
    }
}
