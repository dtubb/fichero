import SwiftUI

/// Settings › AI (`models.providers.settings-links-here`, #6588): the link that opens the Models & Providers window, where the
/// AI defaults, the downloads, the clusters and every provider are sidebar rows. The providers list below goes with step
/// models-providers-5, once the provider pages carry the local runtimes' own controls.
struct SettingsAIView: View {
    @Environment(AppState.self) private var appState
    @Environment(\.openWindow) private var openWindow

    nonisolated static let linkTitle = "Open Models & Providers…"

    /// The providers list stays behind the build tier's gate (`FeatureManager.isSettingsModelsTabEnabled`), as its tab did.
    nonisolated static func showsProviders(modelsTabEnabled: Bool) -> Bool { modelsTabEnabled }

    var body: some View {
        VStack(spacing: 0) {
            HStack {
                Text("Defaults, downloads, clusters and every provider are rows in the Models & Providers window.")
                    .font(.callout)
                    .foregroundStyle(.secondary)
                Spacer()
                Button(Self.linkTitle) { openWindow(id: ModelsWindowModel.windowID) }
                    .accessibilityIdentifier("settings.ai.openModelsWindow")
            }
            .padding(.horizontal)
            .padding(.vertical, 8)
            if Self.showsProviders(modelsTabEnabled: FeatureManager.shared.isSettingsModelsTabEnabled) {
                ProvidersView()
                    .environment(appState.providerService)
                    .environment(appState.modelService)
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
            } else {
                Spacer()
            }
        }
    }
}

#Preview("Settings AI") {
    SettingsAIView()
        .environment(AppState())
        .frame(width: 560, height: 420)
}
