import SwiftUI

/// The start sheet (`compute.tune.start-sheet`, #5440), opened by Fine-tune… on a trained model: the recipe, the base
/// model and the set's size, then every place a run could go (this Mac, Hugging Face, the cluster), each with the
/// time and cost of this project's newest finished training there, and, for a place the app does not allow, why not.
/// It starts nothing. Loading: a spinner until the one answer arrives. Error: the note, over the last answer when
/// there is one.
struct TrainingStartSheet: View {
    let store: TrainedModelsStore
    let modelId: String

    @Environment(\.dismiss) private var dismiss

    static let title = "Fine-tune"
    static let accessibilityId = "training-window.start-sheet"

    var body: some View {
        NavigationStack {
            Form {
                if let note = store.startSheetNotes[modelId] {
                    Label(note, systemImage: "exclamationmark.triangle").foregroundStyle(.secondary)
                }
                if let facts = store.startSheets[modelId] {
                    Section {
                        LabeledContent("Recipe", value: facts.recipe)
                        LabeledContent("Base Model", value: facts.baseModel)
                        LabeledContent("Training Set", value: facts.setSize)
                    }
                    Section("Where It Can Train") {
                        ForEach(facts.places) { place in
                            VStack(alignment: .leading) {
                                Text(place.name).font(.headline)
                                LabeledContent("Time", value: place.time)
                                LabeledContent("Cost", value: place.cost)
                                if let refusal = place.refusal {
                                    Label(refusal, systemImage: "lock").font(.caption).foregroundStyle(.secondary)
                                }
                            }
                            .accessibilityElement(children: .combine)
                        }
                    }
                } else if store.startSheetNotes[modelId] == nil {
                    ProgressView().controlSize(.small)
                }
            }
            .formStyle(.grouped)
            .navigationTitle(Self.title)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("Done") { dismiss() }
                }
            }
        }
        .frame(minWidth: 420, minHeight: 380)
        .accessibilityIdentifier(Self.accessibilityId)
        .task(id: modelId) { await store.loadStartSheet(modelId) }
    }
}

extension View {
    /// Presents the start sheet over this window while its project's store names a model for it (Fine-tune…).
    func trainingStartSheet(store: TrainedModelsStore?) -> some View {
        modifier(TrainingStartSheetModifier(store: store))
    }
}

private struct TrainingStartSheetModifier: ViewModifier {
    let store: TrainedModelsStore?

    func body(content: Content) -> some View {
        content.sheet(isPresented: Binding(
            get: { store?.startSheetModelId != nil },
            set: { if !$0 { store?.startSheetModelId = nil } }
        )) {
            if let store, let modelId = store.startSheetModelId {
                TrainingStartSheet(store: store, modelId: modelId)
            }
        }
    }
}

#Preview("Start sheet: the places, one not allowed") {
    let store = TrainedModelPreviewFixtures.store(client: LibraryPreviewFixtures.library.ficheroClient)
    store.startSheets[TrainedModelPreviewFixtures.readerId] = TrainingStartSheetFacts(json: [
        "recipe": "kraken-reader", "base_model": "kraken-mccatmus", "set": ["pages": 8, "lines": 210],
        "places": [
            ["place": "this-mac", "label": "this Mac", "allowed": true],
            ["place": "huggingface", "label": "Hugging Face", "minutes": 40.0, "cost_usd": 0.6, "allowed": true],
            ["place": "acenet", "label": "the cluster", "allowed": false,
             "refusal": "Your places do not include the cluster, so no pages are sent there."]
        ]
    ])
    return TrainingStartSheet(store: store, modelId: TrainedModelPreviewFixtures.readerId)
}
