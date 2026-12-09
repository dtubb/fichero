@testable import Fichero
import Testing

/// `models.settings.window-replaces-ai-panes` (#6588): nothing a person could do in Settings' AI panes is lost, because every
/// tab is drawn in exactly one place, and Settings keeps a link to the window.
struct AISettingsPlacementTests {
    @Test("Settings draws every AI tab once; the window draws none")
    func everyTabHasOnePlace() {
        let shown = AISettingsPlacement.settings.tabs(modelsTabEnabled: true)
        #expect(shown == [.defaults, .providers, .downloads, .advanced])
        #expect(Set(shown).count == shown.count)
        #expect(AISettingsTab.allCases.map(\.resolved).allSatisfy { shown.contains($0) })
    }

    @Test("the dropped Local LLM tab still resolves to the providers tab")
    func oldSelectionResolves() {
        #expect(AISettingsTab.localLLM.resolved == .providers)
        #expect(AISettingsPlacement.settings.tabs(modelsTabEnabled: true).contains(AISettingsTab.localLLM.resolved))
    }

    @Test("with the build tier's models-tab gate off, Settings draws Defaults and Advanced only")
    func gateOff() {
        #expect(AISettingsPlacement.settings.tabs(modelsTabEnabled: false) == [.defaults, .advanced])
    }
}
