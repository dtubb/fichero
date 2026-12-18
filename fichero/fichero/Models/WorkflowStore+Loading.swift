import FicheroAPIClient
import Foundation
import OSLog

extension WorkflowStore {
    func checkConnection() async {
        do {
            // Try to list tools as a connection test
            _ = try await workflowService.listTools()
            isConnected = true
            error = nil
        } catch {
            if error.isCancellationError { return }   // superseded — keep state, not a failure
            isConnected = false
            self.error = error
        }
    }

    /// Loads the list when nothing has read it yet. The launch no longer loads workflows (#5228), so a surface that
    /// reads `workflows` (the document Run Workflow menu, the workflow bar) asks through this when it appears.
    func loadWorkflowsIfNeeded() async {
        guard !workflowsLoaded, !isLoading else { return }
        await loadWorkflows()
    }

    func loadWorkflows() async {
        isLoading = true
        error = nil

        do {
            // NEVER auto-reinstall defaults on loadWorkflows — that wiped
            // user edits to preset workflows (Transcribe provider/model)
            // on every navigation AND every app launch. (#780 root cause)
            // Updated presets after a Sparkle update reach old libraries
            // via the explicit "Reset Defaults" button (#722). The backend
            // also demotes is_template=False on user PUT so even if the
            // reinstall does fire, edited presets survive.

            // Hydrate the tool registry alongside workflows so the canvas
            // can render correct icons for non-hardcoded tools (#725).
            // Failures are non-fatal — fall back to hardcoded icon dict.
            //
            // ONCE per store, not per load (2026-08-28). The registry is 389 KB
            // for 124 tools — every tool's ports, config schema and default
            // prompt — and it is STATIC for an engine build: nothing a user
            // does changes it. Re-fetching it on every loadWorkflows() was the
            // larger half of the sidebar spin, and it survived the summary-
            // payload fix precisely because it is a different call. Re-running
            // this on a cache miss also self-heals a first load that raced the
            // engine coming up.
            if toolRegistry.isEmpty, let registry = try? await loadToolRegistry() {
                toolRegistry = registry
            }

            // Folder order + glyphs, served (2026-08-28). Same once-per-store
            // rule as the registry: it is presentation metadata, not per-run
            // state. A failure leaves the map empty and the bar uses its
            // built-in route, so an older engine still draws a sane toolbar.
            if folderPresentation.isEmpty,
               let folders = try? await workflowService.listWorkflowFolders() {
                folderPresentation = Dictionary(
                    folders.map { ($0.familyKey, WorkflowBarPolicy.FolderPresentation(
                        sortOrder: $0.sortOrder, icon: $0.icon
                    )) },
                    uniquingKeysWith: { first, _ in first }
                )
            }

            // Summary payload: the sidebar draws labels and a node count, and
            // never touches the graphs. Pulling all 50 presets' nodes and
            // edges through AnyCodable to do that is the spin when a workflow
            // folder opens (2026-08-28).
            let response = try await workflowService.listWorkflows(summary: true)
            workflows = response.map { workflow in
                WorkflowSidebarItem(
                    id: workflow.id,
                    name: workflow.name,
                    description: workflow.description,
                    nodeCount: workflow.effectiveNodeCount,
                    isEnabled: true,
                    folderPath: workflow.folderPath,
                    sortOrder: workflow.sortOrder,
                    isSystem: workflow.isSystem,
                    isUntested: workflow.isUntested,
                    isDirectlyRunnable: workflow.directRunnable ?? true,
                    acceptsModelOverride: workflow.acceptsModelOverride ?? true,
                    acceptedInputs: workflow.acceptedInputs ?? ["documents"],
                    createdAt: Date(),  // Backend doesn't return these yet
                    updatedAt: Date(),
                    requiresVision: workflow.requiresVision,
                    visionIsUnknown: workflow.visionIsUnknown
                )
            }
            isConnected = true
            workflowsLoaded = true
        } catch {
            // Superseded/cancelled load is not a failure — keep state and skip
            // logging, but still clear `isLoading` below.
            if !error.isCancellationError {
                self.error = error
                isConnected = false
                logger.error("Failed to load workflows: \(String(describing: error))")
            }
        }

        isLoading = false
    }

    func loadToolRegistry() async throws -> [String: ToolInfo] {
        let tools = try await workflowService.listTools()
        return Dictionary(uniqueKeysWithValues: tools.map { ($0.name.lowercased(), $0) })
    }
}
