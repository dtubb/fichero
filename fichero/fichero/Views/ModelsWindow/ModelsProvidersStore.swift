import FicheroAPIClient
import Foundation

/// The provider rows of the Models and Providers sidebar (`models.providers.in-sidebar`, #6588): one read of the engine's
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
        } catch where error.isCancellationError {
            // A dropped read (the view's task restarted), bare or inside the OpenAPI `ClientError`: not a failure.
            return
        } catch {
            failure = error.inWords
        }
    }

    /// Adds a provider and, when a key was typed, saves it (the engine and the app's Keychain, `setAPIKey`), then reads the
    /// rows are read again by the caller (`load`). Returns whether it went through; `failure` says why when not.
    func add(type: String, key: String) async -> Bool {
        do {
            _ = try await service.createProvider(providerType: type)
            let trimmed = key.trimmingCharacters(in: .whitespacesAndNewlines)
            if !trimmed.isEmpty { try await service.setAPIKey(providerType: type, apiKey: trimmed) }
        } catch {
            failure = error.inWords
            return false
        }
        failure = nil
        return true
    }

    /// Replaces the saved key (engine and Keychain).
    func replaceKey(type: String, key: String) async -> Bool {
        await change { try await self.service.setAPIKey(providerType: type, apiKey: key) }
    }

    /// Removes the saved key (engine and Keychain).
    func removeKey(type: String) async -> Bool {
        await change { try await self.service.deleteAPIKey(providerType: type) }
    }

    private func change(_ work: () async throws -> Void) async -> Bool {
        do { try await work() } catch {
            failure = error.inWords
            return false
        }
        failure = nil
        return true
    }

    /// The engine's words for a connection test of the provider; a round trip that did not verify the key says so (#4816).
    func test(type: String) async -> String {
        do {
            let result = try await service.testConnection(providerType: type)
            switch KeyTestOutcome.from(result) {
            case .verified: return "Works: \(result.message)"
            case .savedNotVerified: return "Saved, not verified: \(result.message)"
            case .failed: return "Did not work: \(result.message)"
            }
        } catch {
            return "Could not test: \(error.inWords)"
        }
    }

    static func rows(
        catalog: [Components.Schemas.ProviderCatalogResponse],
        added: [Components.Schemas.ProviderResponse]
    ) -> [ModelsProviderRules.Row] {
        ModelsProviderRules.rows(
            catalog: catalog.map {
                .init(type: $0.providerType, name: $0.name, summary: $0.description, isLocal: $0.isLocal,
                      isBuiltin: $0.isBuiltin, hasKey: $0.hasApiKey, keyURL: $0.apiKeyUrl,
                      readsPictures: $0.supportsVision, logoAsset: $0.logoAsset, symbol: $0.icon, colorName: $0.color)
            },
            // The last connection test's failure joins here with the provider page (step 2.4).
            added: added.map { .init(type: $0.providerType, enabled: $0.enabled, hasKey: $0.hasApiKey, error: nil) }
        )
    }
}
