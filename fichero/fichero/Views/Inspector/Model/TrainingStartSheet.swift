import SwiftUI

/// The start sheet (`compute.tune.start-sheet`, #5440), opened by Fine-tune… on a trained model: the recipe, the base
/// model and the set's size, then every place a run could go (this Mac, Hugging Face, the cluster), each with the
/// time and cost of this project's newest finished training there, and, for a place the app does not allow, why not.
/// On the dev tier each allowed place also has a Start button (#5941, #6588, #7819): the run is the engine's training
/// job on the pages the model was taught on, watched here and in Activity, stopped with Stop, and scored on the
/// held-out pages when it ends. Loading: a spinner until the one answer arrives. Error: the note, over the last answer when
/// there is one.
struct TrainingStartSheet: View {
    let store: TrainedModelsStore
    let modelId: String

    @Environment(\.dismiss) private var dismiss
    /// The place whose Start waits for the person's yes to send the pages to Hugging Face.
    @State private var askingAbout: String?

    private var teaches: Bool { TrainingRunFacts.isShown(on: FeatureManager.shared.activeBuildTier) }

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
                                } else if teaches, let sheet = store.startSheets[modelId],
                                          TrainingRunFacts.startAction(recipe: sheet.recipe, place: place.id) != nil {
                                    Button("Start") { start(place.id) }
                                        .disabled(running)
                                        .accessibilityIdentifier("\(Self.accessibilityId).start.\(place.id)")
                                }
                            }
                            .accessibilityElement(children: .contain)
                        }
                    }
                    if teaches { runSection }
                } else if store.startSheetNotes[modelId] == nil {
                    ProgressView().controlSize(.small)
                }
            }
            .formStyle(.grouped)
            .confirmationDialog(
                "Send these pages to Hugging Face?", isPresented: Binding(
                    get: { askingAbout != nil }, set: { if !$0 { askingAbout = nil } }
                ), titleVisibility: .visible
            ) {
                Button("Send and Train") {
                    if let place = askingAbout { Task { await store.startTraining(modelId, place: place, pagesMayLeave: true) } }
                    askingAbout = nil
                }
            } message: {
                Text("The pages this model was taught on leave this Mac to train there.")
            }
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
        .task(id: store.trainingRuns[modelId]?.jobId) { if teaches { await store.watchTraining(modelId) } }
    }

    private var running: Bool { store.trainingRuns[modelId].map { !$0.isFinished } ?? false }

    private func start(_ place: String) {
        if TrainingRunFacts.sendsPagesAway(place: place) {
            askingAbout = place
        } else {
            Task { await store.startTraining(modelId, place: place, pagesMayLeave: false) }
        }
    }

    /// The run: its words, Stop while it goes, and the held-out score at the end.
    @ViewBuilder private var runSection: some View {
        if let note = store.trainingNotes[modelId] {
            Label(note, systemImage: "exclamationmark.triangle").foregroundStyle(.secondary)
        }
        if let run = store.trainingRuns[modelId] {
            Section("Training") {
                HStack {
                    if !run.isFinished { ProgressView().controlSize(.small) }
                    Text(run.words)
                    Spacer()
                    if !run.isFinished {
                        Button("Stop") { Task { await store.stopTraining(modelId) } }
                            .accessibilityIdentifier("\(Self.accessibilityId).stop")
                    }
                }
                if run.isDone {
                    LabeledContent("Held-Out Score", value: store.trainingScore(modelId) ?? TrainingStartSheetFacts.notMeasured)
                }
            }
        }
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
