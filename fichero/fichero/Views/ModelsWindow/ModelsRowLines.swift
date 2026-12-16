import SwiftUI

/// The Inspector's lines for one selected row: its own, its place's (where its data goes, credit, calls) or its trained
/// counts, and Show in Activity while it is in use or failed (#6588).
struct ModelsRowLines: View {
    let row: ActivityModelEntry
    let trained: [ActivityModelEntry.Trained]
    let places: [ActivityModelEntry.SetUp]
    let showInActivity: () -> Void

    var body: some View {
        ForEach(ModelsWindowModel.inspectorLines(for: row), id: \.label) { line in
            LabeledContent(line.label, value: line.value)
        }
        if let model = trained.first(where: { $0.id == row.id }) {
            LabeledContent("Trained on", value: model.groundTruthWords)
        } else {
            ForEach(ModelsWindowModel.placeLines(for: row, in: places), id: \.label) { line in
                LabeledContent(line.label, value: line.value)
            }
        }
        if !row.usingNow.isEmpty || row.lastFailed != nil {
            Button("Show in Activity", action: showInActivity).accessibilityIdentifier("models.inspector.show-in-activity")
        }
    }
}

/// The store's refusal in red, else what the last Unload gave back.
struct ModelsStoreNote: View {
    let store: ModelsWindowStore

    var body: some View {
        if let message = store.errorMessage {
            Text(message).foregroundStyle(.red).padding(6)
        } else if let notice = store.notice {
            Text(notice).foregroundStyle(.secondary).padding(6)
        }
    }
}
