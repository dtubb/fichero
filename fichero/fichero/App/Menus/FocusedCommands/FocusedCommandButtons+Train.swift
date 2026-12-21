import SwiftUI

// MARK: - Project › Train (#5652 slice 1, `menus.context-matches-bar`)

// Train a Model… opens the Recipes window on the project's recipe (#7708); Set Up's train offers stay and open the step there. A trained model's verb, Make Available in Every Project, is ONE item that
// Project › Train, the Models node's row menu and the model's Inspector all render, on the one target `make(…)`
// builds over `TrainedModelsStore.makeAvailableEverywhere`. Fine-tune… (`FineTuneModelMenuItem`, #5440) is the same
// target's second verb: it opens the start sheet for the selected model.

/// One trained model, as its verbs see it: Equatable on what they show, never on the closure.
struct TrainedModelMenuTarget: Equatable {
    let modelId: String
    let modelName: String
    /// It lives only in this project, so it can still be made available in every project.
    let livesOnlyHere: Bool
    /// Make Available in Every Project is under way for it.
    let isMakingGlobal: Bool
    let makeGlobal: @MainActor () -> Void
    /// Its card names the base it was trained from, so it can be trained again (Fine-tune…).
    var hasBase = true
    /// Fine-tune…: open the start sheet for this model in its project's window.
    var openStartSheet: @MainActor () -> Void = {}

    static func == (lhs: Self, rhs: Self) -> Bool {
        lhs.modelId == rhs.modelId && lhs.modelName == rhs.modelName
            && lhs.livesOnlyHere == rhs.livesOnlyHere && lhs.isMakingGlobal == rhs.isMakingGlobal
            && lhs.hasBase == rhs.hasBase
    }

    /// The one way a model's target is made; nil when the store does not list it.
    @MainActor static func make(modelId: String, store: TrainedModelsStore) -> Self? {
        guard let model = store.models.first(where: { $0.id == modelId }) else { return nil }
        return Self(
            modelId: modelId, modelName: model.name,
            livesOnlyHere: store.livesOnlyHere(modelId),
            isMakingGlobal: store.makingGlobal.contains(modelId),
            makeGlobal: { Task { await store.makeAvailableEverywhere(modelId) } },
            hasBase: model.base != nil,
            openStartSheet: { store.startSheetModelId = modelId }
        )
    }
}

/// Train a Model…, as ONE item: Project › Train and the Models node's row menu. Opens the Recipes window on the project's
/// recipe, where each step's Teach tab trains (`recipes-window.teach.train-a-model-opens-here`).
struct TrainModelMenuItem: View {
    let projectId: UUID?
    @Environment(\.openWindow) private var openWindow

    var body: some View {
        Button {
            Self.run(projectId: projectId, show: { RecipesWindowRequest.shared.show($0) })
            if projectId != nil { openWindow(id: RecipesWindowModel.windowID) }
        } label: {
            Label(Self.title, systemImage: "graduationcap")
        }
        .disabled(projectId == nil)
    }

    static let title = "Train a Model…"

    /// The press: ask for the project's recipe in the Recipes window; nothing without a project.
    static func run(projectId: UUID?, show: (RecipesWindowModel.Row) -> Void) {
        guard let projectId else { return }
        show(RecipesWindowModel.recipeRow(libraryId: projectId))
    }
}

/// Make Available in Every Project, as ONE item: Project › Train, the Models node's row menu and the Inspector.
struct MakeModelGlobalMenuItem: View {
    let target: TrainedModelMenuTarget?

    var body: some View {
        Button {
            target?.makeGlobal()
        } label: {
            Label(Self.title, systemImage: "square.and.arrow.up.on.square")
        }
        .disabled(FocusedTrainButtons.makeGlobalDisabledReason(target) != nil)
    }

    static let title = "Make Available in Every Project"
}

/// Project › Train: Train a Model… for the key window's project, and Make Available in Every Project for the model
/// selected in its Models node. Each is disabled with its reason under it (the Segment menu's pattern). No chords:
/// neither is a muscle-memory verb.
struct FocusedTrainButtons: View {
    @FocusedValue(\.projectMenu) private var target

    var body: some View {
        TrainModelMenuItem(projectId: target?.projectId)
        if let reason = Self.trainDisabledReason(hasProject: target != nil) {
            Text(reason)
        }
        MakeModelGlobalMenuItem(target: target?.trainedModel)
        // With no project, the one reason under Train a Model… says so for both.
        if target != nil, let reason = Self.makeGlobalDisabledReason(target?.trainedModel) {
            Text(reason)
        }
        FineTuneModelMenuItem(target: target?.trainedModel)
        // With no model selected, the reason under Make Available… says so for both.
        if target?.trainedModel != nil, let reason = FineTuneModelMenuItem.disabledReason(target?.trainedModel) {
            Text(reason)
        }
    }

    /// Why Train a Model… cannot act, or nil when it can.
    static func trainDisabledReason(hasProject: Bool) -> String? {
        hasProject ? nil : "Open a project to train a model"
    }

    /// Why Make Available in Every Project cannot act, or nil when it can.
    static func makeGlobalDisabledReason(_ target: TrainedModelMenuTarget?) -> String? {
        guard let target else { return "Select a model in the Models node" }
        if target.isMakingGlobal { return "Making it available in every project…" }
        return target.livesOnlyHere ? nil : "It is already available in every project"
    }
}
