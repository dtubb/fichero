import SwiftUI

/// What the run sheet was asked to run, and on which project (`segment-actions.run-sheet-from-the-outline`, #7112).
struct RunSheetItem: Identifiable, Equatable {
    let id = UUID()
    let libraryId: UUID
    let scope: RunSheetScope
}

/// The one presenter every entry point calls; the library window shows the sheet for its own project.
@MainActor
@Observable
final class RunSheetPresenter {
    static let shared = RunSheetPresenter()
    var item: RunSheetItem?

    /// Open the sheet; false when the entry has nothing to run on.
    @discardableResult
    func present(_ entry: RunSheetEntry, libraryId: UUID) -> Bool {
        guard let scope = entry.scope else { return false }
        item = RunSheetItem(libraryId: libraryId, scope: scope)
        return true
    }
}

/// The run sheet: a step, the reading to read (segments only), a model with its price, and Run. Sends one
/// `POST /api/recipes/project/start` through `RecipeSetupStore.start`.
struct RunSheet: View {
    let item: RunSheetItem
    let library: LibraryManager.LibraryReference
    @Environment(AppState.self) private var appState
    @Environment(\.openWindow) private var openWindow
    @Environment(\.dismiss) private var dismiss

    @State private var stepIndex = 0
    @State private var reading: String?
    @State private var modelId = ""  // "" keeps the recipe's own
    @State private var catalog: [String: ModelInfo] = [:]
    @State private var running = false

    private var store: RecipeSetupStore { library.recipeSetupStore }
    private var steps: [Components.Schemas.RedoStep] { store.redoSteps }
    private var models: [SharedModelChoice] {
        SharedModelListBuilder.build(providers: WorkflowRunProviderCache.shared.providers, tierDefaults: [])
            .filter { !isModelAliasProviderId($0.provider) }
    }
    private var readings: [RunInputReadingChoice] {
        RunInputReadingChoice.list(levels: RecipeJobAnswers.normaliseLevels.map { .init(id: $0.id, title: $0.title) })
    }
    private var chosenModel: SharedModelChoice? { models.first { $0.id == modelId } }

    var body: some View {
        Form {
            Text("Run on \(item.scope.countLine)").font(.headline)
            Picker("Step", selection: $stepIndex) {
                ForEach(Array(steps.enumerated()), id: \.offset) { Text($0.element.name).tag($0.offset) }
            }
            if item.scope.choosesInputReading {
                Picker("Read", selection: $reading) {
                    ForEach(readings) { Text($0.title).tag($0.value) }
                }
            }
            Picker("Model", selection: $modelId) {
                Text("The recipe's own").tag("")
                ForEach(models) { Text($0.displayName).tag($0.id) }
            }
            if let chosenModel {
                Text(RunSheetCost.line(isLocal: catalog[chosenModel.id]?.isLocal ?? false, pricing: pricing(of: chosenModel)))
                    .font(.footnote).foregroundStyle(.secondary)
            }
            HStack {
                Button("Cancel", role: .cancel) { dismiss() }.keyboardShortcut(.cancelAction)
                Button("Run") { Task { await run() } }
                    .keyboardShortcut(.defaultAction).disabled(running || steps.isEmpty)
            }
        }
        .padding()
        .frame(minWidth: 380)
        .task(id: modelId) { await loadPrice() }
    }

    private func loadPrice() async {
        guard let choice = chosenModel, catalog[choice.id] == nil,
              let infos = try? await appState.providerService.listAvailableModels(providerType: choice.provider) else { return }
        guard let info = infos.first(where: { $0.modelId == choice.model }) else { return }
        catalog[choice.id] = info
    }

    /// The catalog's price; absent when it carries none (absent beats invented).
    private func pricing(of choice: SharedModelChoice) -> SharedModelPricing? {
        guard let info = catalog[choice.id], info.inputCostPerMillion > 0 || info.outputCostPerMillion > 0 else { return nil }
        return SharedModelPricing(inputPerMillion: info.inputCostPerMillion, outputPerMillion: info.outputCostPerMillion)
    }

    private func run() async {
        guard steps.indices.contains(stepIndex) else { return }
        running = true
        defer { running = false }
        let request = RunSheetRequest(steps: steps[stepIndex].steps, scope: item.scope, inputReading: reading, model: chosenModel?.id)
        let started = await store.start(
            redo: request.redo, documents: request.documents, steps: request.segments == nil ? nil : request.steps,
            segments: request.segments, inputReading: request.inputReading, model: request.model)
        guard started else {
            RunRefusalAlert.show(RunRefusalAlert.words(startError: store.errorMessage, planRefusals: []))
            return
        }
        dismiss()
        #if os(macOS)
        if let selection = FirstRunWindow.startedRunSelection(jobId: store.startedRunJobId, projectId: library.id) {
            ActivityWindowSelectionState.shared.select(selection)
            openWindow(id: ActivityWindowSelectionState.monitorWindowID)
        }
        #endif
    }
}

/// Page › Run Step…: the sheet on the pages the key window has selected (`segment-actions.run-sheet-from-the-outline`, #7112).
struct FocusedRunSheetButton: View {
    @FocusedValue(\.projectMenu) private var target

    var body: some View {
        let entry = RunSheetEntry.selectedPages(target?.findDocumentsScope ?? [])
        Button("Run Step…") {
            if let target { RunSheetPresenter.shared.present(entry, libraryId: target.projectId) }
        }
        .keyboardShortcut("r", modifiers: [.command, .option])
        .disabled(target == nil || entry.scope == nil)
    }
}
