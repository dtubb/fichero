import SwiftUI

/// Fine-tune…, as ONE item (`compute.tune.start-sheet`, #5440; `training-window.action.fine-tune`): Project › Train,
/// the Models node's row menu and the model Inspector's Model Cycle section. It opens the start sheet for the model:
/// every place a run could go, with its time and cost. Nothing is started by opening it.
struct FineTuneModelMenuItem: View {
    let target: TrainedModelMenuTarget?

    var body: some View {
        Button {
            target?.openStartSheet()
        } label: {
            Label(Self.title, systemImage: "slider.horizontal.3")
        }
        .disabled(Self.disabledReason(target) != nil)
        .help(Self.help)
        .accessibilityIdentifier(Self.accessibilityId)
    }

    static let title = "Fine-tune…"
    static let help = "Train this stage's model on your corrections"
    static let accessibilityId = "training-window.action.fine-tune"

    /// Why Fine-tune… cannot act, or nil when it can.
    static func disabledReason(_ target: TrainedModelMenuTarget?) -> String? {
        guard let target else { return "Select a model in the Models node" }
        return target.hasBase ? nil : "This model's card names no base model to train from"
    }
}

#Preview("Fine-tune…: a model with a base, and one without") {
    VStack(alignment: .leading) {
        FineTuneModelMenuItem(target: TrainedModelMenuTarget(
            modelId: "m1", modelName: "Notebook reader", livesOnlyHere: true, isMakingGlobal: false, makeGlobal: {}
        ))
        FineTuneModelMenuItem(target: TrainedModelMenuTarget(
            modelId: "m2", modelName: "From nothing", livesOnlyHere: true, isMakingGlobal: false, makeGlobal: {},
            hasBase: false
        ))
    }
    .padding()
}
