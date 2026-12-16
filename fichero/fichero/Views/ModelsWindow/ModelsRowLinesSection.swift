import SwiftUI

/// The Inspector's lines for one selected row: its own, its place's (where its data goes, credit, calls) or its trained
/// counts, and Show in Activity while it is in use or failed (#6588).
struct ModelsRowLinesSection: View {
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

#Preview("A cloud row with its place") {
    Form {
        ModelsRowLinesSection(
            row: ActivityModelEntry(id: "c", name: "claude", place: .cloud, provider: "Anthropic", usingNow: ["kraken-lines"]),
            trained: [],
            places: [ActivityModelEntry.SetUp(place: .cloud, provider: "Anthropic", egress: .provider, callsInFlight: 2,
                                              callsCap: 4)],
            showInActivity: {})
    }
    .formStyle(.grouped)
    .frame(width: 320, height: 420)
}
