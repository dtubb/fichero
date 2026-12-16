import SwiftUI

/// One cluster's page in the Models & Providers window (`models.providers.settings-links-here`, `models.cluster.add-a-model`,
/// #6588, #5740): its name and host, Sign in (the second factor is answered in the sheet), Replace Key
/// (`crypto.ssh.replace-key`), and the models chosen for it as
/// cards with the Mac's + / − beneath: + lists the models the engine says can run there; − or Delete takes one off.
struct ModelsClusterPage: View {
    let cluster: HpcSignInService.Cluster
    let service: HpcSignInService
    /// The project's finder, whose candidates say where each can run; nil with no project open.
    var finder: ModelFinderStore?
    @Binding var selection: ModelsCard?
    @State private var signingIn = false
    @State private var replacingKey = false
    @State private var chosen: [String] = []
    @State private var adds = false

    var body: some View {
        let candidates = finder?.candidates ?? []
        Form {
            Section("Cluster") {
                LabeledContent("Name", value: cluster.name)
                LabeledContent("Host", value: cluster.host)
            }
            Section {
                Button("Sign in…") { signingIn = true }
                    .accessibilityIdentifier("models.cluster.signIn")
                Button("Replace Key…") { replacingKey = true }
                    .accessibilityIdentifier("models.cluster.replaceKey")
            }
            ModelsCardGrid(cards: ModelsClusterRules.cards(chosen, candidates: candidates), selection: $selection,
                           add: { adds = true }, remove: remove,
                           emptyWords: "No model added to \(cluster.name) yet. Add one with the + button.")
        }
        .formStyle(.grouped)
        .frame(minWidth: 320, maxWidth: .infinity, maxHeight: .infinity)
        .task(id: cluster.id) { chosen = await service.clusterModels(clusterId: cluster.id) }
        .sheet(isPresented: $signingIn) {
            HpcSignInSheet(clusterId: cluster.id, clusterName: cluster.name, service: service)
        }
        .background {
            Color.clear.sheet(isPresented: $replacingKey) {
                ReplaceKeySheet(clusterName: cluster.name, service: service,
                                model: ReplaceKeyModel(service: service, clusterId: cluster.id))
            }
        }
        .background {
            Color.clear.sheet(isPresented: $adds) {
                ModelsClusterAddSheet(cluster: cluster.name,
                                      candidates: ModelsClusterRules.runnable(candidates, on: cluster.name, chosen: chosen),
                                      add: add) { adds = false }
            }
        }
        .accessibilityIdentifier("models.cluster.page")
    }

    private func add(_ cardId: String) {
        Task { if let now = await service.addClusterModel(clusterId: cluster.id, cardId: cardId) { chosen = now } }
    }

    private func remove(_ removal: ModelsCard.Removal) {
        guard case .chosen(let cardId) = removal else { return }
        Task { if let now = await service.removeClusterModel(clusterId: cluster.id, cardId: cardId) { chosen = now } }
    }
}

#Preview("A cluster's page") {
    ModelsClusterPage(cluster: .init(id: "hpc-1", name: "Cedar", host: "cedar.example.org"), service: AppState().hpcSignInService,
                      selection: .constant(nil))
        .frame(width: 480, height: 400)
}
