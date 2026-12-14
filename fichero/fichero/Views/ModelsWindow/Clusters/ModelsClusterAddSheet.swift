import FicheroAPIClient
import SwiftUI

/// Add a Model to a cluster (`models.cluster.add-a-model`, #6588): the finder's models that the engine says can run
/// there, as cards; clicking one adds it at once. Done or Esc closes.
struct ModelsClusterAddSheet: View {
    let cluster: String
    let candidates: [Components.Schemas.ModelCandidate]
    let add: (String) -> Void
    let onDone: () -> Void

    var body: some View {
        VStack(spacing: 0) {
            Text("Add a Model to \(cluster)").font(.headline).padding(.top, 16)
            Form {
                if candidates.isEmpty {
                    Text("No other model can run on \(cluster). Search for one with the window's search field.")
                        .foregroundStyle(.secondary)
                } else {
                    LazyVGrid(columns: [GridItem(.adaptive(minimum: 170), spacing: 10)], spacing: 10) {
                        ForEach(candidates, id: \.id) { candidate in
                            ModelsCardTileView(card: ModelsCardRules.card(candidate), isSelected: false)
                                .onTapGesture { add(candidate.id) }
                                .accessibilityIdentifier("models.cluster.add.\(candidate.id)")
                        }
                    }
                }
            }
            .formStyle(.grouped)
            HStack {
                Spacer()
                Button("Done", action: onDone).keyboardShortcut(.defaultAction)
            }
            .padding(16)
        }
        .frame(width: 640, height: 480)
        #if os(macOS)
        .onExitCommand(perform: onDone)
        #endif
        .accessibilityIdentifier("models.cluster.add")
    }
}

#Preview("Add a model to a cluster, none can run there") {
    ModelsClusterAddSheet(cluster: "ACENET", candidates: [], add: { _ in }, onDone: {})
}
