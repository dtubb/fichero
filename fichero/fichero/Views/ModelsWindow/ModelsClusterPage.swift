import SwiftUI

/// One cluster's page in the Models & Cluster window (`models.providers.settings-links-here`, #6588, #5740): its name and host
/// and Sign in (the second factor is answered in the sheet). It replaces the Clusters list that sat in Settings.
struct ModelsClusterPage: View {
    let cluster: HpcSignInService.Cluster
    let service: HpcSignInService
    @State private var signingIn = false

    var body: some View {
        Form {
            Section("Cluster") {
                LabeledContent("Name", value: cluster.name)
                LabeledContent("Host", value: cluster.host)
            }
            Section {
                Button("Sign in…") { signingIn = true }
                    .accessibilityIdentifier("models.cluster.signIn")
            }
        }
        .formStyle(.grouped)
        .frame(minWidth: 320, maxWidth: .infinity, maxHeight: .infinity)
        .sheet(isPresented: $signingIn) {
            HpcSignInSheet(clusterId: cluster.id, clusterName: cluster.name, service: service)
        }
        .accessibilityIdentifier("models.cluster.page")
    }
}

#Preview("A cluster's page") {
    ModelsClusterPage(cluster: .init(id: "hpc-1", name: "Cedar", host: "cedar.example.org"), service: AppState().hpcSignInService)
        .frame(width: 480, height: 300)
}

/// Hugging Face Jobs' page in the Models & Cluster window (owner 2026-12-09): a cluster, not a cloud provider, since a whole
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
