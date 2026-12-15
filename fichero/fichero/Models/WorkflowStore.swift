import FicheroAPIClient
import Foundation
import Observation
import OSLog

// Store for managing workflows with backend persistence
@MainActor
@Observable
final class WorkflowStore: ChangeEventConsumer {
    var workflows: [WorkflowSidebarItem] = []
    var directlyRunnableWorkflows: [WorkflowSidebarItem] {
        workflows.filter(\.canRunDirectly)
    }
    var selectedWorkflow: WorkflowSidebarItem?
    var isLoading = false
    var isSaving = false
    var isConnected = false
    var error: Error?
    /// True once `loadWorkflows` has read the list; a failed or cancelled load leaves it false so the next ask retries (#5228).
    private(set) var workflowsLoaded = false

    /// Cached backend tool metadata, keyed by lowercased tool name. Populated
    /// by `loadWorkflows()` so the canvas's `WorkflowNodeView` can render the
    /// correct icon/color for any registered tool — palette and graph share
    /// one source of truth (#725). Empty until first successful load; views
    /// fall back to a hardcoded dictionary for unknown tools.
    var toolRegistry: [String: ToolInfo] = [:]
    /// Folder presentation as the engine describes it — the order verbs
    /// appear in and their glyphs. Empty until loaded; the bar falls back
    /// to its built-in route so it is never scrambled in that window.
    var folderPresentation: [String: WorkflowBarPolicy.FolderPresentation] = [:]

    /// Steps + resolved prompts per workflow id, filled on demand by
    /// `loadSteps(for:)`. Observable so a popover redraws when its fetch
    /// lands; see WorkflowStore+Steps.
    var workflowStepCache: [String: [WorkflowStepPreview]] = [:]
    /// In-flight step fetches, so reopening a popover mid-fetch does not
    /// start a second one.
    var workflowStepsLoading: Set<String> = []

    /// Bumped when a `workflow.*` change event arrives so interested views can
    /// invalidate their cached workflow-dependent UI.
    var changeToken: Int = 0

    /// Node ids currently selected on the workflow canvas, mirrored here by
    /// WorkflowCanvasView so sibling surfaces (the inspector's add-node
    /// placement, #4323) can anchor on the selection without new plumbing
    /// through every intermediate view.
    var canvasSelectedNodeIds: Set<String> = []

    let logger = Logger(subsystem: "app.fichero.fichero", category: "WorkflowStore")
    let workflowService: WorkflowService
    let ficheroClient: FicheroClient
    // Empty: backend ships the canonical default workflows (Transcribe,
    // Catalogue, Catalogue (composable)) via JSON in
    // fichero-server/.../resources/default_workflows. The Swift-side
    // `Default · Transcribe Files` / `Default · Transcribe Collection`
    // duplicated backend's Transcribe — removed in #722.
    // Note: there used to be a Swift-defined `defaultWorkflowTemplates`
    // array of `DefaultWorkflowTemplate` here. Defaults now live in the
    // backend's JSON files and are re-seeded by `reinstallDefaults` on
    // every session start. Removed in #722 to stop creating duplicates.

    // @ObservationIgnored: a lazily-built transport, not observable UI state.
    // @Observable would otherwise try to wrap this `lazy var` in an init
    // accessor, which is illegal on a computed/lazy property.
    @ObservationIgnored
    lazy var executionService: WorkflowExecutionService = {
        WorkflowExecutionService(ficheroClient: ficheroClient)
    }()

    init(ficheroClient: FicheroClient) {
        self.ficheroClient = ficheroClient
        self.workflowService = WorkflowService(ficheroClient: ficheroClient)
    }

    // MARK: - ChangeEventConsumer

    /// `provider` rides along with `workflow` (#4276): providers are app-wide
    /// and the engine broadcasts `provider.*` to every library's stream when
    /// one is added/keyed/modeled from ANY surface (this window, another
    /// window, another device, the CLI). The store is already a registered
    /// consumer, so it is the natural place to drop the provider-derived
    /// Run Workflow submenu cache.
    nonisolated var changeDomains: Set<String> { ["workflow", "provider"] }

    func apply(_ event: ChangeEvent) {
        if event.domain == "provider" {
            // The next Run Workflow menu mount refetches the provider list —
            // a freshly added provider appears without a restart (#4276).
            WorkflowRunProviderCache.shared.invalidate()
            return
        }
        // A workflow EDIT changes what its steps are and what they prompt, so
        // the popover must not keep showing the graph from before the edit.
        // Run-lifecycle events (workflow.run from Shortcuts/CLI) change no
        // graph — wiping on them refetched every open popover per run for
        // nothing (review, 2026-08-29).
        if event.verb != "run" {
            workflowStepCache.removeAll()
        }
        changeToken &+= 1
    }

    func resync() async {
        // Reconnect: provider mutations may have been missed while the SSE
        // connection was down — drop the cache alongside the reload (#4276).
        WorkflowRunProviderCache.shared.invalidate()
        await loadWorkflows()
    }
}

// MARK: - Error Types

enum WorkflowStoreError: Error, LocalizedError {
    case notFound(String)
    case saveFailed(String)
    case executionFailed(String)
    case templateInstallFailed(String)

    var errorDescription: String? {
        switch self {
        case .notFound(let message):
            return "Not found: \(message)"
        case .saveFailed(let message):
            return "Save failed: \(message)"
        case .executionFailed(let message):
            return "Execution failed: \(message)"
        case .templateInstallFailed(let message):
            return "Template install failed: \(message)"
        }
    }
}

// Removed: `DefaultWorkflowTemplate` enum (Transcribe Files / Transcribe Collection)
// — replaced by backend-shipped JSON workflows. See #722.
