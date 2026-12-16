import FicheroAPIClient
import Foundation

/// The provider rows of the Models and Providers sidebar (`models.providers.in-sidebar`, #6588): one read of the engine's
/// catalog and of the providers the person has added, through the project's `ProviderAPIService`.
@MainActor @Observable
final class ModelsProvidersStore {
    /// The project's provider service; the Add Model sheet draws Settings' model list over it.
    let service: ProviderAPIService
    private(set) var rows: [ModelsProviderRules.Row] = []
    /// The engine's words when the last read failed; the rows keep their last answer.
    private(set) var failure: String?
    private(set) var isLoading = false
    /// Each provider's saved key as its page shows it, "••••" and its last four characters, read from the Keychain.
    private(set) var savedKeys: [String: String] = [:]
    /// What the test run after a save said, per provider: "Works", or a short reason in red.
    private(set) var keyChecks: [String: KeyCheck] = [:]
    /// What could not be done and why (a key saved or removed, a provider removed): the window shows it as an alert, and
    /// dismissing the alert clears it.
    var alert: Refusal?

    struct Refusal: Equatable, Sendable {
        let title: String
        let why: String
    }
    /// The save a paste or an edit of the key field waits on; a newer edit cancels it (`models.providers.key-saves-on-paste`).
    private(set) var pendingKeySave: Task<Void, Never>?
    /// The models the person chose at each provider, by its type (`models.providers.add-a-model`).
    private(set) var chosenModels: [String: [Components.Schemas.UserModelResponse]] = [:]
    /// The engine's id of each added provider, by its type: the model routes take it.
    private(set) var providerIds: [String: String] = [:]

    /// Reads a provider's saved key from the app's Keychain (`ProviderKeyStore`); a test fakes it.
    var readKey: @Sendable (String) -> String? = ProviderKeyStore.key
    /// How long the key field waits after the last change before it saves.
    var keyPause = Duration.milliseconds(700)

    enum KeyCheck: Equatable, Sendable {
        case testing, works, notVerified
        case failed(String)

        var isFailure: Bool { if case .failed = self { true } else { false } }
    }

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
            let trimmed = key.trimmingCharacters(in: .whitespacesAndNewlines)
            // The engine refuses a cloud provider created without its key ("requires an API key"), so the key goes
            // with the create (#8111); `setAPIKey` then stores it in the app's Keychain as Settings does.
            _ = try await service.createProvider(providerType: type, apiKey: trimmed.isEmpty ? nil : trimmed)
            if !trimmed.isEmpty { try await service.setAPIKey(providerType: type, apiKey: trimmed) }
        } catch {
            failure = error.inWords
            return false
        }
        failure = nil
        return true
    }

    /// The engine's id of an added provider; nil when it is not added.
    func providerId(type: String) async -> String? {
        if let id = providerIds[type] { return id }
        let id = try? await service.listProviders().first { $0.providerType == type }?.id
        providerIds[type] = id
        return id
    }

    /// Reads the models chosen at a provider, after an add too.
    func loadChosenModels(type: String) async {
        guard let id = await providerId(type: type) else { return }
        do {
            chosenModels[type] = try await service.listProviderModels(providerId: id)
        } catch where error.isCancellationError {
            return
        } catch {
            failure = error.inWords
        }
    }

    /// Removes chosen models from a provider (its − or Delete); a model a provider offers can be added again.
    func removeChosenModels(type: String, ids: Set<String>) async {
        guard let providerId = await providerId(type: type) else { return }
        var removed: Set<String> = []
        _ = await change("The model could not be removed") {
            for id in ids {
                try await self.service.removeModel(providerId: providerId, modelId: id)
                removed.insert(id)
            }
        }
        chosenModels[type]?.removeAll { removed.contains($0.id) }
    }

    /// Removes an added provider (the sidebar's − or Delete): the engine forgets it and its model list; a key it had stays
    /// in the Keychain for when it is added again. Reads the rows again.
    func remove(type: String) async -> Bool {
        let removed = await change("The provider could not be removed") {
            for provider in try await self.service.listProviders() where provider.providerType == type {
                try await self.service.deleteProvider(provider.id)
            }
        }
        if removed {
            providerIds[type] = nil
            chosenModels[type] = nil
            update(type) { $0.with(state: .notAdded, isAdded: false) }
        }
        return removed
    }

    /// The key field changed (a paste or typing): after `keyPause` with no newer change, the key is saved and tested.
    /// `saved` runs when it went through, so the page can empty the field and show the masked key.
    func keyChanged(type: String, key: String, saved: @escaping () -> Void = {}) {
        pendingKeySave?.cancel()
        guard !key.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty else { return }
        pendingKeySave = Task { [keyPause] in
            try? await Task.sleep(for: keyPause)
            guard !Task.isCancelled else { return }
            if await saveKey(type: type, key: key) { saved() }
        }
    }

    /// Saves the key (engine and Keychain), shows it masked, reads the rows again and tests it.
    func saveKey(type: String, key: String) async -> Bool {
        let saved = await change("The key could not be saved") {
            try await self.service.setAPIKey(providerType: type, apiKey: key)
        }
        guard saved else { return false }
        savedKeys[type] = ModelsProviderRules.masked(key.trimmingCharacters(in: .whitespacesAndNewlines))
        update(type) { $0.state == .needsKey ? $0.with(state: .keySaved) : $0 }
        await check(type: type)
        return true
    }

    /// Reads the saved key's mask for a provider's page (the Keychain, off the main actor, #5265).
    func readSavedKey(type: String) async {
        let read = readKey
        savedKeys[type] = ModelsProviderRules.masked(await Task.detached { read(type) }.value)
    }

    /// Removes the saved key (engine and Keychain).
    func removeKey(type: String) async -> Bool {
        let removed = await change("The key could not be removed") { try await self.service.deleteAPIKey(providerType: type) }
        guard removed else { return false }
        savedKeys[type] = nil
        keyChecks[type] = nil
        update(type) { $0.state == .keySaved ? $0.with(state: .needsKey) : $0 }
        return true
    }

    /// Tests the saved key; a round trip that did not verify it says so (#4816).
    func check(type: String) async {
        keyChecks[type] = .testing
        do {
            let result = try await service.testConnection(providerType: type)
            switch KeyTestOutcome.from(result) {
            case .verified: keyChecks[type] = .works
            case .savedNotVerified: keyChecks[type] = .notVerified
            case .failed: keyChecks[type] = .failed(result.message)
            }
        } catch {
            keyChecks[type] = .failed(error.inWords)
        }
    }

    /// The probe of a provider's account, kept for its row (`models.row.account-from-a-probe`, #6588); a failed probe says why
    /// in `failure`.
    private(set) var accounts: [String: Components.Schemas.ProviderAccountResponse] = [:]
    /// What the search over the cloud providers' model lists found, with the providers it could not read.
    private(set) var cloudSearch: Components.Schemas.CloudModelSearchResponse?

    func probe(type: String) async {
        do {
            accounts[type] = try await service.probeAccount(providerType: type)
        } catch where error.isCancellationError {
            return
        } catch {
            alert = Refusal(title: "The account could not be probed", why: error.inWords)
        }
    }

    /// Reads the answer the engine kept from the last probe, without a new round trip.
    func readAccount(type: String) async {
        if let kept = try? await service.keptAccount(providerType: type) { accounts[type] = kept }
    }

    func searchCloud(_ text: String, refresh: Bool = false) async {
        do {
            cloudSearch = try await service.searchCloudModels(text, refresh: refresh)
        } catch where error.isCancellationError {
            return
        } catch {
            alert = Refusal(title: "The search could not run", why: error.inWords)
        }
    }

    /// One row changed in place (#4824): the list is never read again for a change the window made itself.
    private func update(_ type: String, _ change: (ModelsProviderRules.Row) -> ModelsProviderRules.Row) {
        if let index = rows.firstIndex(where: { $0.type == type }) { rows[index] = change(rows[index]) }
    }

    private func change(_ title: String, _ work: () async throws -> Void) async -> Bool {
        do { try await work() } catch {
            alert = Refusal(title: title, why: error.inWords)
            return false
        }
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
                      readsPictures: $0.supportsVision, logoAsset: $0.logoAsset, symbol: $0.icon, colorName: $0.color,
                      about: $0.about, madeBy: $0.madeBy, homepage: $0.homepageUrl)
            },
            // The last connection test's failure joins here with the provider page (step 2.4).
            added: added.map { .init(type: $0.providerType, enabled: $0.enabled, hasKey: $0.hasApiKey, error: nil) }
        )
    }
}
