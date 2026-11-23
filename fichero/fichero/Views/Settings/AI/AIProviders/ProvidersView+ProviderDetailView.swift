import FicheroAPIClient
import OSLog
import SwiftUI

/// #4816 (Swift half): a `ConnectionTestResponse` no longer collapses to a
/// binary green/red check. A successful HTTP round-trip does not prove the
/// KEY itself was verified — some providers (OpenRouter and others) accept
/// any non-empty key at the connect step; only a 401/403 proves a bad one.
/// The engine now reports that distinction via `verified: Bool?`. This is a
/// pure derivation, deliberately free of `View`, so it is testable without
/// standing up `ProviderDetailView`.
enum KeyTestOutcome: Equatable {
    /// The round-trip succeeded AND the engine positively verified the key.
    case verified
    /// The round-trip itself failed (network, auth, etc).
    case failed
    /// The round-trip succeeded but the engine could not verify the key —
    /// e.g. the provider accepts any non-empty key at this step. Neither a
    /// pass nor a fail: shown neutral, never green.
    case savedNotVerified

    static func from(success: Bool, verified: Bool?) -> KeyTestOutcome {
        guard success else { return .failed }
        return verified == true ? .verified : .savedNotVerified
    }

    /// The one derivation the view uses, so the icon can never be keyed on `success` alone (#4816).
    static func from(_ result: Components.Schemas.ConnectionTestResponse) -> KeyTestOutcome {
        from(success: result.success, verified: result.verified)
    }

    var systemImage: String {
        switch self {
        case .verified: "checkmark.circle.fill"
        case .failed: "xmark.circle.fill"
        case .savedNotVerified: "questionmark.circle"
        }
    }

    var tint: Color {
        switch self {
        case .verified: .green
        case .failed: .red
        case .savedNotVerified: .secondary
        }
    }
}

struct ProviderDetailView: View {
    let provider: Components.Schemas.ProviderResponse
    let catalogEntry: Components.Schemas.ProviderCatalogResponse?
    let onUpdate: () async -> Void

    @State var apiKey: String = ""
    @State var isSaving = false

    @State var isTesting = false
    @State var testResult: Components.Schemas.ConnectionTestResponse?
    @State var testError: String?

    @State var showModelBrowser = false
    @State var userModels: [Components.Schemas.UserModelResponse] = []
    @State var isLoadingModels = false
    @State var modelsLoadError: String?

    /// Save/remove-key failure, shown inline under the field. Test-connection
    /// and load-models already surface their errors this way (`testError`,
    /// `modelsLoadError`); a swallowed key-save error left the field filled
    /// with no explanation, so the user could not tell a saved key from a
    /// failed save.
    @State var keyError: String?

    @Environment(ProviderAPIService.self) var providerService
    // The on-device catalog + runtime provisioning for a LOCAL provider now live
    // INSIDE its row (Daniel, 2026-09-05). Reached through the app-wide store so
    // the same install/progress state drives every surface.
    @Environment(AppState.self) var appState
    let maskedKeyPlaceholder = "••••••••••••••••"

    var isLocalProvider: Bool {
        catalogEntry?.isLocal ?? false
    }

    /// MLX is the one local runtime that needs a Python sidecar provisioned
    /// before its models can serve; its row shows the runtime block.
    var showsRuntimeBlock: Bool {
        provider.providerType == "omlx"
    }

    /// A local runtime that answers no prompts — spaCy (grammar), Kraken (OCR),
    /// Whisper (ASR). It is in-process, not a server, so there is no connection
    /// to open and no chat model to reference: its readiness is "is the runtime/
    /// model installed", shown by the Status row + the On-Device Models section.
    ///
    /// Both of the crash-and-clutter fixes below key off this:
    /// - Test Connection is HIDDEN (Daniel: connecting to spaCy crashed the app;
    ///   a no-prompt runtime has nothing to test, and firing the connect action
    ///   at it is the crash surface — the Status row already states readiness).
    /// - the reference-model browser is HIDDEN (it opened blank for spaCy).
    var isNoPromptRuntime: Bool {
        isLocalProvider && !(catalogEntry?.supportsChat ?? true)
    }

    /// The reference-model list ("Models" + "Add Models…" browser) applies to
    /// providers whose models you REFERENCE by id — cloud providers and external
    /// local servers (ollama/lmstudio). The app's MANAGED-local runtimes
    /// (MLX/spaCy/Kraken/Whisper) are excluded: their models live in the
    /// On-Device Models section, and they're returned as always-present rows with
    /// a synthetic "local-<type>" id that has no /providers/{id}/models to fetch
    /// (spaCy's browser also just came up blank). So skip the reference list —
    /// and its model fetch — for all of them.
    var usesReferenceModels: Bool {
        !ManagedLocalRuntime.contains(provider.providerType)
    }

    var statusText: String {
        if isLocalProvider {
            return catalogEntry?.isBuiltin == true ? "Built-in" : "Local"
        }
        return provider.hasApiKey ? "Configured" : "Needs API Key"
    }

}

// MARK: - Badges & actions

extension ProviderDetailView {
    @ViewBuilder
    func capabilityBadge(_ capability: String) -> some View {
        let (icon, color): (String, Color) = {
            switch capability {
            case "vision": return ("eye", .purple)
            case "chat": return ("bubble.left.and.bubble.right", .blue)
            case "embeddings": return ("square.stack.3d.up", .green)
            case "tools": return ("wrench.and.screwdriver", .orange)
            default: return ("cpu", .gray)
            }
        }()

        Image(systemName: icon)
            .font(.caption2)
            .foregroundColor(color)
            .help(capability.capitalized)
    }

    func testConnection() {
        isTesting = true
        testResult = nil
        testError = nil

        Task {
            do {
                testResult = try await providerService.testConnection(providerType: provider.providerType)
            } catch {
                testError = error.localizedDescription
                providersViewLogger.error("Test connection failed: \(String(describing: error))")
            }
            isTesting = false
        }
    }

    func loadModels() async {
        isLoadingModels = true
        userModels = []
        modelsLoadError = nil
        defer { isLoadingModels = false }

        do {
            userModels = try await providerService.listProviderModels(providerId: provider.id)
        } catch {
            providersViewLogger.error("Load models failed: \(String(describing: error))")
            modelsLoadError = error.localizedDescription
        }
    }

    func saveAPIKey() {
        isSaving = true
        keyError = nil
        Task {
            do {
                try await providerService.setAPIKey(providerType: provider.providerType, apiKey: apiKey)
                apiKey = ""
                await onUpdate()
            } catch {
                providersViewLogger.error("Save key failed: \(String(describing: error))")
                // The field stays filled on failure — clearing it here would
                // hide the very key that did NOT save, with only a log line
                // to explain why it is gone.
                keyError = error.localizedDescription
            }
            isSaving = false
        }
    }

    func removeAPIKey() {
        keyError = nil
        Task {
            do {
                try await providerService.deleteAPIKey(providerType: provider.providerType)
                await onUpdate()
            } catch {
                providersViewLogger.error("Remove key failed: \(String(describing: error))")
                keyError = error.localizedDescription
            }
        }
    }

    func deleteModel(_ model: Components.Schemas.UserModelResponse) {
        Task {
            do {
                try await providerService.removeModel(providerId: provider.id, modelId: model.id)
                await loadModels()
            } catch {
                providersViewLogger.error("Delete model failed: \(String(describing: error))")
            }
        }
    }
}
