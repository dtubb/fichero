import SwiftUI

/// One cluster's page in the Models & Providers window (`models.providers.settings-links-here`, #6588, #5740): its name and host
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
