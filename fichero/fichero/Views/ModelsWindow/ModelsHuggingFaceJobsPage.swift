import SwiftUI

/// Hugging Face Jobs' page in the Models & Providers window (owner 2026-12-09): a cluster, not a cloud provider, since a whole
/// recipe is sent there and its results come back. It signs in with the Hugging Face provider's key, set on that page.
struct ModelsHuggingFaceJobsPage: View {
    /// The catalog type whose key Hugging Face Jobs uses.
    static let providerType = "huggingface"
    /// The Hugging Face provider's row, when the catalog names it.
    let keyRow: ModelsProviderRules.Row?
    let openKey: () -> Void

    var body: some View {
        Form {
            Section("Hugging Face Jobs") {
                Text(ModelsWindowModel.Section.clusters.hint ?? "")
                LabeledContent("Pages", value: "Sent to Hugging Face; you are asked before any are sent.")
                LabeledContent("Key", value: keyRow.map { $0.isAdded ? $0.state.words : "Not added" } ?? "—")
            }
            Section {
                Button("Hugging Face Key…", action: openKey)
                    .disabled(keyRow == nil)
                    .accessibilityIdentifier("models.huggingFaceJobs.key")
            }
        }
        .formStyle(.grouped)
        .frame(minWidth: 320, maxWidth: .infinity, maxHeight: .infinity)
        .accessibilityIdentifier("models.huggingFaceJobs.page")
    }
}

#Preview("Hugging Face Jobs, no key row") {
    ModelsHuggingFaceJobsPage(keyRow: nil, openKey: {})
        .frame(width: 480, height: 320)
}
