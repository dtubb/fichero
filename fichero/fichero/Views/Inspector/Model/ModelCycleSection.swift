import SwiftUI

/// The Model Cycle section (`compute.tune.loop-is-one-visible-cycle`, `training-window.stage.model-cycle-section`,
/// #5941): the loop as one visible cycle from one answer. The six facts (teacher, set, place, cost, the error per step
/// with its range, the switch), then the offered model with the A/B table and Take It, then Fine-tune… for the next
/// turn of the loop. Loading: a spinner until the one answer arrives. Error: the note, under the last answer and the
/// time it was read.
struct ModelCycleSection: View {
    let facts: ModelCycleFacts?
    /// Why the cycle could not be read, or the take did not happen.
    let note: String?
    let isTaking: Bool
    let take: () -> Void
    /// Fine-tune…: the same item Project › Train renders.
    let fineTune: TrainedModelMenuTarget?

    static let title = "Model Cycle"
    static let takeTitle = "Take It"
    static let takeHelp = "Use this model for the step; the recipe's version goes up by one, and you can undo it"
    static let takeAccessibilityId = "training-window.cycle.take"

    var body: some View {
        Section(Self.title) {
            if let facts {
                ForEach(facts.rows, id: \.label) { row in
                    LabeledContent(row.label, value: row.value)
                }
                if let offer = facts.offer {
                    Text(offer.words)
                    ForEach(offer.table, id: \.label) { row in
                        LabeledContent(row.label, value: row.value)
                    }
                    Button(Self.takeTitle, action: take)
                        .disabled(isTaking)
                        .help(Self.takeHelp)
                        .accessibilityIdentifier(Self.takeAccessibilityId)
                }
            } else if note == nil {
                ProgressView().controlSize(.small)
            }
            if let note {
                Label(note, systemImage: "exclamationmark.triangle").font(.caption).foregroundStyle(.secondary)
                if let facts {
                    Text("Last read \(facts.readAt.formatted(date: .abbreviated, time: .shortened))")
                        .font(.caption).foregroundStyle(.secondary)
                }
            }
            FineTuneModelMenuItem(target: fineTune)
                .labelStyle(.titleOnly)
        }
    }
}

#Preview("Model cycle: an offered model") {
    let facts = ModelCycleFacts(json: [
        "model": "kraken-trained-0f4e",
        "facts": [
            "teacher": "google/gemini-3-flash-preview", "set": ["pages": 8, "lines": 210],
            "place": "huggingface-jobs", "cost": 0.6,
            "score": ["error_per_step": 0.05, "range": [0.04, 0.06],
                      "base": ["model": "kraken-mccatmus", "error_per_step": 0.08]],
            "switch": "offered"
        ],
        "offer": ["step": "read", "model": "kraken-trained-0f4e", "words": "better by 3.0 points",
                  "table": [["model": "kraken-mccatmus", "error_per_step": 0.08],
                            ["model": "kraken-trained-0f4e", "error_per_step": 0.05]]]
    ], readAt: Date())
    return Form {
        ModelCycleSection(facts: facts, note: nil, isTaking: false, take: {}, fineTune: nil)
    }
    .formStyle(.grouped)
    .frame(width: 340, height: 420)
}

#Preview("Model cycle: the answer could not be read") {
    Form {
        ModelCycleSection(
            facts: nil, note: "Could not read this model's cycle (HTTP 500).", isTaking: false, take: {},
            fineTune: nil
        )
    }
    .formStyle(.grouped)
    .frame(width: 340, height: 200)
}
