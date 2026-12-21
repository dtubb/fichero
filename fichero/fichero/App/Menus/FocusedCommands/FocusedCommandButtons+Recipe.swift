import FicheroAPIClient
import OSLog
import SwiftUI

private let findDocumentsLogger = Logger(subsystem: "app.fichero.fichero", category: "FindDocuments")

// The Project menu's recipe verbs (menus-and-commands spec, ruled 2026-10-10): Set Up…, Start, and
// each stage's verbs. Every verb here is ONE component that the menu bar and any context menu render,
// so a verb has one label, one icon and one action wherever it appears (`menus.context-matches-bar`).
// A verb that cannot act is disabled and says why underneath, the Segment menu's pattern.

// MARK: - The recipe's stages, in order

/// The stages of a recipe, in the order the recipe runs them. The Project menu has one titled section per
/// stage, in this order; a stage shows only once it has a verb in the app.
enum ProjectMenuStage: String, CaseIterable, Identifiable {
    case read = "Read"
    case organise = "Organise"
    case structure = "Structure"
    case connect = "Connect"
    case train = "Train"

    var id: String { rawValue }
    var title: String { rawValue }
}

// MARK: - What the Project menu acts on

/// What the key window offers the Project menu: its project, and what Find the Documents would act on.
/// Published by `ContentView` (below). Equatable on the project and the scope only: the library
/// reference is the same object for one project id, so comparing it would only republish.
struct ProjectMenuTarget: Equatable {
    let projectId: UUID
    let library: LibraryManager.LibraryReference?
    /// The folders, or the pages, Find the Documents would look through; empty when nothing fits.
    let findDocumentsScope: [String]
    /// What Run the Recipe and Run Step act on: the selection, else the folder the window shows (#7223).
    var recipeScope: RecipeFolderScope.Scope = .init(folderId: nil, pages: [], count: 0)
    /// The trained model selected in this project's Models node, for Project › Train; nil when none is.
    var trainedModel: TrainedModelMenuTarget?

    static func == (lhs: Self, rhs: Self) -> Bool {
        lhs.projectId == rhs.projectId && lhs.findDocumentsScope == rhs.findDocumentsScope
            && lhs.recipeScope == rhs.recipeScope && lhs.trainedModel == rhs.trainedModel
    }
}

extension FocusedValues {
    @Entry var projectMenu: ProjectMenuTarget?
}

// MARK: - Set Up…

extension FocusedValues {
    /// Fichero › Set Up Fichero… as the key window runs it (#5821).
    @Entry var setUpAppAction: FocusedLibraryAction?
}

/// Fichero › Set Up Fichero…: the key window shows the app's welcome. With no library window key, the request waits
/// for the window that opens next (`appWelcomeIsDue`).
struct SetUpFicheroButton: View {
    let libraryManager: LibraryManager
    @FocusedValue(\.setUpAppAction) private var setUpAppAction

    var body: some View {
        Button("Set Up Fichero…") {
            if let setUpAppAction { setUpAppAction.run() } else { libraryManager.appSetUpRequested = true }
        }
    }
}

/// Set Up… for the key window's project: the same setup as Inspector › Recipe › Set Up…
/// (`source.onboard.reachable`, #5421).
struct FocusedSetUpButton: View {
    @FocusedValue(\.setUpProjectAction) private var setUpProjectAction

    var body: some View {
        Button("Set Up…") { setUpProjectAction?.run() }
            .disabled(setUpProjectAction == nil)
        if setUpProjectAction == nil {
            Text("Open a project to set it up")
        }
    }
}

/// Project › Edit Recipe…: the Recipes window on the key window's project's recipe (`recipes-window.way-in.project-menu`).
struct FocusedEditRecipeButton: View {
    @FocusedValue(\.projectMenu) private var target
    @Environment(\.openWindow) private var openWindow

    var body: some View {
        Button("Edit Recipe…") {
            guard let projectId = target?.projectId else { return }
            RecipesWindowRequest.shared.show(RecipesWindowModel.recipeRow(libraryId: projectId))
            openWindow(id: RecipesWindowModel.windowID)
        }
        .disabled(target == nil)
    }
}

// MARK: - Cloud

/// the project switch for the key window's project (`ai.cloud.switch-in-the-project`, #6022 place 1): the
/// same switch as the Inspector's Cloud section, one audited action (`RecipeSetupStore.allowCloud(allowed:)`).
struct FocusedCloudSwitchButton: View {
    @FocusedValue(\.projectMenu) private var target

    var body: some View {
        let store = target?.library?.recipeSetupStore
        Toggle(ProjectCloudSwitch.title, isOn: Binding(
            get: { store?.cloudAllowed ?? false },
            set: { allowed in if let store { Task { await store.allowCloud(allowed: allowed) } } }))
            .disabled(store == nil)
    }
}

// MARK: - Start

/// Start (⇧⌘↩): the first yes for the key window's project — the same call setup's Start makes
/// (`RecipeSetupStore.start`, `source.project.automatic-after-first-yes`). When the plan is not read yet,
/// the press reads it first; when the plan cannot start, Set Up… opens so its steps say why.
struct FocusedStartRecipeButton: View {
    @FocusedValue(\.projectMenu) private var target
    @FocusedValue(\.setUpProjectAction) private var setUpProjectAction
    @Environment(\.openWindow) private var openWindow

    var body: some View {
        let store = target?.library?.recipeSetupStore
        // A folder's plan (Run the Recipe on This Folder…) is not the project's: read as not read yet.
        let projectPlan = store?.startPlanFolderId == nil ? store?.startPlan : nil
        let reason = Self.disabledReason(hasProject: store != nil, plan: projectPlan)
        Button("Start") {
            guard let store, let projectId = target?.projectId else { return }
            Task { await start(store, projectId: projectId) }
        }
        .keyboardShortcut(.return, modifiers: [.command, .shift])
        .disabled(reason != nil)
        if let reason {
            Text(reason)
        }
    }

    /// Why Start cannot act, or nil when it can. A plan not read yet is not a reason: the press reads it.
    static func disabledReason(hasProject: Bool, plan: Components.Schemas.StartPlan?) -> String? {
        guard hasProject else { return "Open a project to start its recipe" }
        guard let plan else { return nil }
        if let refusal = plan.refusals.first { return refusal }
        if plan.workflows.isEmpty { return "Nothing to run yet — Set Up… chooses the steps" }
        return nil
    }

    private func start(_ store: RecipeSetupStore, projectId: UUID) async {
        let wasLimited = store.runFirstPages != nil
        store.runFirstPages = nil  // the menu's Start is the whole project, not a first-pages run left on Ready (#6295)
        if store.startPlan == nil || store.startPlanFolderId != nil || wasLimited { await store.loadStartPlan() }
        guard store.canStart else {
            RunRefusalAlert.show(RunRefusalAlert.words(startError: store.errorMessage, planRefusals: store.startPlan?.refusals ?? []))
            setUpProjectAction?.run()
            return
        }
        guard await store.start() else {
            RunRefusalAlert.show(RunRefusalAlert.words(startError: store.errorMessage, planRefusals: []))
            return
        }
        // Land on the run Start queued, as setup's Start does (#5576).
        #if os(macOS)
        if let selection = FirstRunWindow.startedRunSelection(jobId: store.startedRunJobId, projectId: projectId) {
            ActivityWindowSelectionState.shared.select(selection)
            openWindow(id: ActivityWindowSelectionState.monitorWindowID)
        }
        #endif
    }
}

// MARK: - Read › Run the Recipe on This Folder…

/// THE "Run the Recipe on This Folder…" item: one label and one action, rendered by the Project menu and by
/// the library's and the sidebar's folder context menus. It reads the folder's Start plan (`folder_id`) and,
/// when the plan can start, starts the run on that folder and opens it in Activity, as Start does; when it
/// cannot, Set Up… opens so the steps say why, as Start does.
struct RunRecipeOnFolderMenuItem: View {
    let scope: RecipeFolderScope.Scope
    let library: LibraryManager.LibraryReference?
    @FocusedValue(\.setUpProjectAction) private var setUpProjectAction
    @Environment(LibraryManager.self) private var libraryManager: LibraryManager?
    @Environment(\.openWindow) private var openWindow

    var body: some View {
        Button {
            guard let library else { return }
            Task { await run(scope, library: library) }
        } label: {
            Label(scope.recipeTitle, systemImage: "play.rectangle")
        }
        // Never off for the kind of selection (#7223): only with nothing selected or no project.
        .disabled(scope.isEmpty || library == nil)
        // One step run again on this folder (#6170, `source.recipe.step-rerun-on-folder`): Start on the folder with that
        // step to redo, as a new pass; the other steps skip what is done. The steps are the engine's `redo_steps`, read
        // with the project's setup at open, so no Start plan is read first.
        if let folderId = scope.folderId, let library {
            Menu("Run a Step Again on This Folder") {
                let steps = library.recipeSetupStore.redoSteps
                let names = RunStepAgainOnSelectionMenu.distinctNames(steps.map { (name: $0.name, steps: $0.steps) })
                ForEach(Array(steps.enumerated()), id: \.offset) { index, step in
                    Button(names[index]) {
                        Task { await run(folderId: folderId, library: library, redo: step.steps) }
                    }
                }
            }
            .disabled(library.recipeSetupStore.redoSteps.isEmpty)
            // The steps were read once at open; read them again as the menu appears, so a first read that came back
            // empty or failed does not hide the menu for good (#7327).
            .task { await library.recipeSetupStore.loadRedoSteps() }
        }
    }

    private func run(_ scope: RecipeFolderScope.Scope, library: LibraryManager.LibraryReference) async {
        if let folderId = scope.folderId {
            await run(folderId: folderId, documents: nil, library: library)
        } else if scope.pages.isEmpty {
            RunRefusalAlert.show("The selection has no pages to run the recipe on.")
        } else {
            await run(folderId: nil, documents: scope.pages, library: library)
        }
    }

    private func run(folderId: String, library: LibraryManager.LibraryReference, redo: [String]) async {
        await run(folderId: folderId, documents: nil, library: library, redo: redo)
    }

    /// One folder through the folder-scoped start; any other selection as the pages under it.
    private func run(folderId: String?, documents: [String]?, library: LibraryManager.LibraryReference, redo: [String] = []) async {
        let store = library.recipeSetupStore
        await store.loadStartPlan(folderId: folderId)
        guard store.canStart else {
            RunRefusalAlert.show(RunRefusalAlert.words(startError: store.errorMessage, planRefusals: store.startPlan?.refusals ?? []))
            setUp(library)
            return
        }
        guard await store.start(folderId: folderId, redo: redo, documents: documents) else {
            RunRefusalAlert.show(RunRefusalAlert.words(startError: store.errorMessage, planRefusals: []))
            setUp(library)
            return
        }
        #if os(macOS)
        if let selection = FirstRunWindow.startedRunSelection(jobId: store.startedRunJobId, projectId: library.id) {
            ActivityWindowSelectionState.shared.select(selection)
            openWindow(id: ActivityWindowSelectionState.monitorWindowID)
        }
        #endif
    }

    /// Set Up… for the folder's project: the same request the Project menu's Set Up… makes.
    private func setUp(_ library: LibraryManager.LibraryReference) {
        if let libraryManager {
            libraryManager.requestSetUp(for: library.id)
        } else {
            setUpProjectAction?.run()
        }
    }
}

/// Project › Read › Reading ▸ › Run the Recipe on This Folder… on the key window's one folder; disabled with why otherwise.
struct FocusedRunRecipeOnFolderButton: View {
    @FocusedValue(\.projectMenu) private var target

    var body: some View {
        // The pages are read here, in the item, from the sidebar's documents; the main window does not walk them.
        let scope = (target?.recipeScope ?? .init(folderId: nil, pages: [], count: 0))
            .resolved(in: target?.library?.documentStore.sidebarDocuments ?? [])
        RunRecipeOnFolderMenuItem(scope: scope, library: target?.library)
        RunStepAgainOnSelectionMenu(pages: scope.pages, library: target?.library)
        if let reason = Self.disabledReason(hasProject: target != nil, hasSelection: !scope.isEmpty) {
            Text(reason)
        }
    }

    /// Why Run the Recipe on This Folder… cannot act, or nil when it can.
    static func disabledReason(hasProject: Bool, hasSelection: Bool) -> LocalizedStringResource? {
        guard hasProject else {
            return LocalizedStringResource("Open a project to run its recipe", comment: "Why Run the Recipe is off: no project is open")
        }
        return hasSelection ? nil : RecipeFolderScope.noFolderReason
    }
}

// MARK: - Organise › Find the Documents

/// What Find the Documents looks through (#5550). Pure, so every surface agrees.
enum FindDocumentsScope {
    /// A context menu: the selection when the clicked item is one of several selected (Finder
    /// semantics), else the clicked folder; nothing for a lone page, which has no documents to find.
    static func forClick(on id: String, isFolder: Bool, selection: Set<String>) -> [String] {
        if selection.contains(id) && selection.count > 1 { return selection.sorted() }
        return isFolder ? [id] : []
    }

    /// The menu bar: several selected items; or the one selected folder; or, with nothing selected,
    /// the folder the window shows.
    static func forSelection(
        _ selection: Set<String>, shownFolderId: String?, isFolder: (String) -> Bool
    ) -> [String] {
        if selection.count > 1 { return selection.sorted() }
        if let only = selection.first { return isFolder(only) ? [only] : [] }
        if let shownFolderId, isFolder(shownFolderId) { return [shownFolderId] }
        return []
    }
}

/// THE Find the Documents item: the one label and the one action, rendered by the Project menu and by the
/// library's and the sidebar's context menus. One background job; Activity shows it, and the folder
/// updates as it accepts.
struct FindDocumentsMenuItem: View {
    let scopeIds: [String]
    let library: LibraryManager.LibraryReference?

    var body: some View {
        Button {
            Self.run(scopeIds: scopeIds, library: library)
        } label: {
            Label("Find the Documents", systemImage: "doc.on.doc")
        }
        .disabled(scopeIds.isEmpty || library == nil)
    }

    static func run(scopeIds: [String], library: LibraryManager.LibraryReference?) {
        guard let library, !scopeIds.isEmpty else { return }
        Task {
            do {
                _ = try await library.documentService.findDocuments(scopeIds: scopeIds)
            } catch {
                findDocumentsLogger.error("Find the Documents failed: \(error.localizedDescription, privacy: .public)")
                library.documentStore.error = error
            }
        }
    }
}

/// Project › Organise › Find the Documents (⇧⌘D) on the key window's selection. Not ⌥⌘K, which the
/// Preview's Check markup tool has (`PreviewMarkupToolsRow`). The chord is here, on the menu bar's
/// item, not on the shared item: a context menu shows no chords.
struct FocusedFindDocumentsButton: View {
    @FocusedValue(\.projectMenu) private var target

    var body: some View {
        let scope = target?.findDocumentsScope ?? []
        FindDocumentsMenuItem(scopeIds: scope, library: target?.library)
            .keyboardShortcut("d", modifiers: [.command, .shift])
        if target == nil {
            Text("Open a project to find its documents")
        } else if scope.isEmpty {
            Text("Select a folder, or several pages")
        }
    }
}

// MARK: - The publisher

extension ContentView {
    /// The Project menu's target for this window: its project, and Find the Documents' scope over the
    /// library selection, else the folder the sidebar shows.
    var projectMenuTarget: ProjectMenuTarget {
        let shownFolderId: String? = {
            if case .document(let id) = sidebarSelectionState.selectedDestination { return id }
            return nil
        }()
        let store = documentStore
        let isFolder = { (id: String) -> Bool in
            let document = store.currentDocuments.first { $0.id == id }
                ?? store.childrenCache.values.lazy.flatMap({ $0 }).first { $0.id == id }
            return document?.docType == .folder
        }
        let scope = FindDocumentsScope.forSelection(browserSelection, shownFolderId: shownFolderId, isFolder: isFolder)
        return ProjectMenuTarget(
            projectId: windowState.libraryId,
            library: libraryManager.getLibrary(id: windowState.libraryId),
            findDocumentsScope: scope,
            recipeScope: RecipeFolderScope.lightScope(
                selection: browserSelection, shownFolderId: shownFolderId, isFolder: isFolder),
            trainedModel: selectedTrainedModelTarget
        )
    }

    /// The model selected in this window's Models node, as Project › Train acts on it (#5652 slice 1).
    private var selectedTrainedModelTarget: TrainedModelMenuTarget? {
        guard let model = sidebarSelectionState.inspectedTrainedModel(browserSelection: browserSelection),
              model.libraryId == windowState.libraryId,
              let store = libraryManager.getLibrary(id: model.libraryId)?.trainedModelsStore else { return nil }
        return .make(modelId: model.modelId, store: store)
    }
}
