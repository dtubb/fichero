import FicheroAPIClient
import Foundation
import Observation
import OpenAPIRuntime
import OSLog

extension ProviderAPIService {
    /// List available models for a provider type from LiteLLM registry (returns generated type)
    func listAvailableModelsGenerated(providerType: String) async throws -> [Components.Schemas.ModelResponse] {
        let response = try await client.api.listModelsForProviderApiProvidersModelsProviderTypeGet(
            path: .init(providerType: providerType)
        )

        switch response {
        case .ok(let okResponse):
            return try okResponse.body.json.items
        case .unprocessableContent(let error):
            let detail = try? error.body.json
            throw ProviderAPIServiceError.validationError(detail?.detail?.description ?? "Validation error")
        case .undocumented(let statusCode, let payload):
            throw await ProviderAPIServiceError.refused(statusCode, payload)
        }
    }

    /// List available models for a provider type, returning app ModelInfo type (for backward compatibility)
    func listAvailableModels(providerType: String) async throws -> [ModelInfo] {
        let models = try await listAvailableModelsGenerated(providerType: providerType)
        return models.map { convertToModelInfo($0) }
    }

    /// Convert generated ModelResponse to app ModelInfo
    private func convertToModelInfo(_ response: Components.Schemas.ModelResponse) -> ModelInfo {
        ModelInfo(
            modelId: response.modelId,
            fullName: response.fullName,
            description: response.description,
            isRecommended: response.isRecommended ?? false,
            isLocal: response.isLocal ?? false,
            inputCostPerMillion: response.inputCostPerMillion ?? 0,
            outputCostPerMillion: response.outputCostPerMillion ?? 0,
            batchInputCostPerMillion: response.batchInputCostPerMillion,
            batchOutputCostPerMillion: response.batchOutputCostPerMillion,
            cacheReadCostPerMillion: response.cacheReadCostPerMillion,
            maxInputTokens: response.maxInputTokens,
            maxOutputTokens: response.maxOutputTokens,
            mode: response.mode,
            supportsVision: response.supportsVision ?? false,
            supportsFunctionCalling: response.supportsFunctionCalling ?? false,
            supportsAudioInput: response.supportsAudioInput ?? false,
            supportsAudioOutput: response.supportsAudioOutput ?? false,
            supportsPdfInput: response.supportsPdfInput ?? false,
            supportsPromptCaching: response.supportsPromptCaching ?? false,
            supportsReasoning: response.supportsReasoning ?? false,
            supportsWebSearch: response.supportsWebSearch ?? false,
            supportsStreaming: response.supportsStreaming ?? false,
            supportsBatchApi: response.supportsBatchApi ?? false,
            provider: response.provider
        )
    }

    /// List user's configured models for a provider
    func listProviderModels(providerId: String) async throws -> [Components.Schemas.UserModelResponse] {
        let response = try await client.api.listProviderModelsApiProvidersProviderIdModelsGet(
            path: .init(providerId: providerId)
        )

        switch response {
        case .ok(let okResponse):
            return try okResponse.body.json.items
        case .unprocessableContent(let error):
            let detail = try? error.body.json
            throw ProviderAPIServiceError.validationError(detail?.detail?.description ?? "Validation error")
        case .undocumented(let statusCode, let payload):
            throw await ProviderAPIServiceError.refused(statusCode, payload)
        }
    }

    /// `listProviderModels`, shared: pickers that ask together get one request per provider, and a
    /// provider the engine has no model list for (404) has an empty one (#6376).
    func configuredModels(providerId: String) async throws -> [Components.Schemas.UserModelResponse] {
        try await configuredLists.models(providerId: providerId) { [self] in
            try await listProviderModels(providerId: providerId)
        }
    }

    /// Add a model to a provider
    func addModel(
        providerId: String,
        modelId: String,
        name: String? = nil,
        isDefault: Bool = false
    ) async throws -> Components.Schemas.UserModelResponse {
        let request = Components.Schemas.ModelCreate(
            providerId: providerId,
            modelId: modelId,
            name: name,
            isDefault: isDefault
        )

        let response = try await client.api.addModelToProviderApiProvidersProviderIdModelsPost(
            path: .init(providerId: providerId),
            body: .json(request)
        )

        switch response {
        case .ok(let okResponse):
            invalidateRunWorkflowProviderMenus()
            return try okResponse.body.json
        case .unprocessableContent(let error):
            let detail = try? error.body.json
            throw ProviderAPIServiceError.validationError(detail?.detail?.description ?? "Validation error")
        case .undocumented(let statusCode, let payload):
            throw await ProviderAPIServiceError.refused(statusCode, payload)
        }
    }

    /// Remove a model from a provider
    func removeModel(providerId: String, modelId: String) async throws {
        let response = try await client.api.removeModelFromProviderApiProvidersProviderIdModelsModelIdDelete(
            path: .init(providerId: providerId, modelId: modelId)
        )

        switch response {
        case .ok:
            invalidateRunWorkflowProviderMenus()
            return
        case .unprocessableContent(let error):
            let detail = try? error.body.json
            throw ProviderAPIServiceError.validationError(detail?.detail?.description ?? "Validation error")
        case .undocumented(let statusCode, let payload):
            throw await ProviderAPIServiceError.refused(statusCode, payload)
        }
    }

    /// Test connection to a provider
    func testConnection(providerType: String) async throws -> Components.Schemas.ConnectionTestResponse {
        let response = try await client.api.testProviderConnectionApiProvidersProviderTypeTestPost(
            path: .init(providerType: providerType)
        )

        switch response {
        case .ok(let okResponse):
            return try okResponse.body.json
        case .unprocessableContent(let error):
            let detail = try? error.body.json
            throw ProviderAPIServiceError.validationError(detail?.detail?.description ?? "Validation error")
        case .undocumented(let statusCode, let payload):
            throw await ProviderAPIServiceError.refused(statusCode, payload)
        }
    }

    /// List provider references for the current library
    func listProviderRefs() async throws -> [Components.Schemas.ProviderRefResponse] {
        let response = try await client.api.listLibraryProviderRefsApiProvidersRefsGet()

        switch response {
        case .ok(let okResponse):
            return try okResponse.body.json.items
        case .undocumented(let statusCode, let payload):
            throw await ProviderAPIServiceError.refused(statusCode, payload)
        }
    }

    /// Add a provider reference to the current library
    func addProviderRef(providerId: String) async throws -> Components.Schemas.ProviderRefResponse {
        let request = Components.Schemas.ProviderRefCreate(providerId: providerId)

        let response = try await client.api.addProviderRefApiProvidersRefsPost(
            body: .json(request)
        )

        switch response {
        case .ok(let okResponse):
            invalidateRunWorkflowProviderMenus()
            return try okResponse.body.json
        case .unprocessableContent(let error):
            let detail = try? error.body.json
            throw ProviderAPIServiceError.validationError(detail?.detail?.description ?? "Validation error")
        case .undocumented(let statusCode, let payload):
            throw await ProviderAPIServiceError.refused(statusCode, payload)
        }
    }

    /// Update a provider reference
    func updateProviderRef(
        refId: String,
        enabled: Bool? = nil,
        sortOrder: Int? = nil
    ) async throws -> Components.Schemas.ProviderRefResponse {
        let request = Components.Schemas.ProviderRefUpdate(
            enabled: enabled,
            sortOrder: sortOrder
        )

        let response = try await client.api.updateProviderRefApiProvidersRefsRefIdPatch(
            path: .init(refId: refId),
            body: .json(request)
        )

        switch response {
        case .ok(let okResponse):
            invalidateRunWorkflowProviderMenus()
            return try okResponse.body.json
        case .unprocessableContent(let error):
            let detail = try? error.body.json
            throw ProviderAPIServiceError.validationError(detail?.detail?.description ?? "Validation error")
        case .undocumented(let statusCode, let payload):
            throw await ProviderAPIServiceError.refused(statusCode, payload)
        }
    }

    /// Delete a provider reference
    func deleteProviderRef(refId: String) async throws {
        let response = try await client.api.deleteProviderRefApiProvidersRefsRefIdDelete(
            path: .init(refId: refId),
        )

        switch response {
        case .ok:
            invalidateRunWorkflowProviderMenus()
            return
        case .unprocessableContent(let error):
            let detail = try? error.body.json
            throw ProviderAPIServiceError.validationError(detail?.detail?.description ?? "Validation error")
        case .undocumented(let statusCode, let payload):
            throw await ProviderAPIServiceError.refused(statusCode, payload)
        }
    }

    /// Extract API key status from untyped response container
    private func extractAPIKeyStatus(from container: OpenAPIRuntime.OpenAPIValueContainer, providerType: String) -> APIKeyStatus {
        var hasApiKey = false
        var isLocal = false
        var keychainAvailable = true

        if let dict = container.value as? [String: Any] {
            if let hasKey = dict["has_api_key"] as? Bool {
                hasApiKey = hasKey
            }
            if let local = dict["is_local"] as? Bool {
                isLocal = local
            }
            if let keychain = dict["keychain_available"] as? Bool {
                keychainAvailable = keychain
            }
        }

        return APIKeyStatus(
            providerType: providerType,
            hasApiKey: hasApiKey,
            isLocal: isLocal,
            keychainAvailable: keychainAvailable
        )
    }

    /// The enabled providers with their configured models, as the Run Workflow
    /// menus and the model chip list them. Vision comes from the configured
    /// row's capabilities, with the family-floor fallback for rows saved
    /// without capabilities (the same rule the node popover uses). The on-device
    /// runtimes the engine lists but does not store (404 on their model route)
    /// list their installed models from `/api/local-models`. A provider is
    /// available when the engine reports a key for it (the on-device runtimes report one).
    func listConfiguredLLMProviders() async throws -> [LLMProvider] {
        var result: [LLMProvider] = []
        var installed: [Components.Schemas.LocalModelInfoResponse]?
        for provider in try await listProviders() where provider.enabled {
            let rows = try await configuredModels(providerId: provider.id)
            var details = rows.map { row in
                LLMProviderModelDetail(
                    modelId: row.modelId,
                    supportsVision: row.capabilities.contains("vision")
                        || (row.capabilities.isEmpty
                            && AISettingsView.TierCapability.idLooksVisionCapable(row.modelId))
                )
            }
            if rows.isEmpty {
                if installed == nil { installed = try await installedLocalModels() }
                details = (installed ?? []).filter { $0.modelType == provider.providerType && $0.isDownloaded }.map {
                    LLMProviderModelDetail(
                        modelId: $0.modelId,
                        supportsVision: AISettingsView.TierCapability.idLooksVisionCapable($0.modelId)
                    )
                }
            }
            result.append(
                LLMProvider(
                    id: provider.id,
                    name: provider.name,
                    models: details.map(\.modelId),
                    available: provider.hasApiKey,
                    supportsVision: details.contains { $0.supportsVision },
                    modelDetails: details
                )
            )
        }
        return result
    }

    private func installedLocalModels() async throws -> [Components.Schemas.LocalModelInfoResponse] {
        switch try await client.api.listLocalModelsApiLocalModelsGet(query: .init()) {
        case .ok(let okResponse): return try okResponse.body.json.models
        case .unprocessableContent: throw ProviderAPIServiceError.validationError("Validation error")
        case .undocumented(let statusCode, let payload):
            throw await ProviderAPIServiceError.refused(statusCode, payload)
        }
    }
}
