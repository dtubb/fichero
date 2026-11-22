import SwiftUI

// The pure workflow-change decisions and the workflow bar's run-state accessors, apart from the ContentView body.
extension ContentView {
    /// The ONE decision both `sourceRevealDocument`-clearing `onChange`
    /// handlers (`ContentView+RootLayout.swift`) call — pure, so it is
    /// testable with real inputs, not a source scan (spec:
    /// kg.read.sentence-opens-source-highlighted, #4834).
    ///
    /// Rule: while a reveal is in flight (`revealingClaimId != nil`), an
    /// entity change is that SAME reveal's own `focusClaim` call setting the
    /// entity it is revealing (or preserving the one already focused) — it
    /// must never clear the reveal it is in the middle of. A claim change
    /// while a reveal is in flight clears UNLESS the new claim is the one
    /// the in-flight reveal itself just set (the exact same-reveal case).
    /// With no reveal in flight, either kind of change clears, as before
    /// `revealingClaimId` existed — a focus change with nothing revealed has
    /// nothing to protect.
    static func shouldClearSourceReveal(
        newClaimId: String?,
        revealingClaimId: String?,
        entityChanged: Bool
    ) -> Bool {
        guard let revealingClaimId else { return true }
        if entityChanged { return false }
        return newClaimId != revealingClaimId
    }

    /// #4882 (spec: workflows.selection.library-row-opens-editor): whether
    /// `activeWorkflowItem` changing from `old` to `new` should autosave
    /// `old`'s edited content — the SAME decision whichever route moved the
    /// selection away (a different Library row, nothing selected, or the
    /// sidebar's mode changing). Replaces the old `viewMode`-only
    /// `shouldAutoSaveWorkflow` local closure (`ContentView+StatePreview
    /// .swift`), which never fired for a Library-driven active workflow at
    /// all — the bug that made the first delivery of this fix lose edits.
    ///
    /// Rule: nothing to save if nothing was active (`old == nil`); nothing
    /// to save if the active item hasn't actually changed (`old.id ==
    /// new?.id` — e.g. a sidebar rename refresh); nothing to save unless the
    /// EDITOR ACTUALLY HOLDS `old`'s content (`editingWorkflowId ==
    /// old.id`) — HOLE 2, 2026-09-19: `autoSaveWorkflow`'s real save target
    /// is `editingWorkflow.id` (`Workflow.toAPIFormat().id`, read by
    /// `WorkflowStore.updateWorkflow`/`WorkflowService.updateWorkflow(_:workflow:)`
    /// — confirmed by reading both), NOT the `workflowId` parameter passed
    /// in for logging/canonical-lookup only. If `old`'s own load never
    /// completed (slow network, stale-discarded, in flight) `editingWorkflow`
    /// still holds a DIFFERENT workflow's content, and `isDirty` can be
    /// `true` on a `nil` baseline for a workflow the user never touched —
    /// without this guard, that content would silently save under whatever
    /// id it actually carries, not under `old`. NEVER save without a
    /// baseline (`hasBaseline`) — HOLE 3, 2026-09-19: `lastSyncedWorkflow ==
    /// nil` means `old` was never successfully loaded, so there is nothing
    /// of the user's to save; the id-match guard alone does not catch a
    /// FAILED load specifically, because the failure path's placeholder
    /// (`Workflow(id: item.id, name: item.name, description: ...)`, empty
    /// nodes/edges) keeps `old`'s own id — without this rule that near-empty
    /// placeholder could silently overwrite real content already on the
    /// server. Otherwise save ONLY if there are unsaved edits (`isDirty`) —
    /// reusing the existing baseline dirty-tracking (`lastSyncedWorkflow`,
    /// see `MainContentModifiers`), not re-saving unchanged content on every
    /// selection move.
    /// #4902: `nonisolated` is load-bearing — ShouldAutoSaveWorkflowTests is a
    /// non-@MainActor Swift Testing suite calling this directly; pure over its
    /// own parameters, no actor-isolated state read.
    nonisolated static func shouldAutoSaveWorkflow(
        old: WorkflowSidebarItem?,
        new: WorkflowSidebarItem?,
        isDirty: Bool,
        editingWorkflowId: String,
        hasBaseline: Bool
    ) -> Bool {
        guard let old else { return false }
        guard old.id != new?.id else { return false }
        guard editingWorkflowId == old.id else { return false }
        guard hasBaseline else { return false }
        return isDirty
    }

    /// #4882 HOLE 1, 2026-09-19: `WorkflowSidebarItem`'s synthesized
    /// `Equatable` covers ALL 16 stored fields (name, description,
    /// nodeCount, edgeCount, isEnabled, folderPath, sortOrder, isSystem,
    /// isUntested, isDirectlyRunnable, acceptsModelOverride, acceptedInputs,
    /// createdAt, updatedAt, requiresVision, visionIsUnknown — besides `id`), so
    /// `activeWorkflowItem` can change on a SAME-id rename/nodeCount bump/
    /// `updatedAt` refresh from `workflowStore.workflows` — the Library
    /// path derives its item from that live list, so any store refresh can
    /// fire `.onChange(of: activeWorkflowItem)` with the SAME workflow.
    /// Reloading on every such change would overwrite unsaved local edits
    /// with the server's last-saved content — this decides which reaction
    /// fits: a genuine id change loads; a same-id field change only aligns
    /// the editor's display metadata (name/description — `resyncActive
    /// WorkflowGraph`, gated on `workflowStore.changeToken` and
    /// `WorkflowSync.decide`'s baseline check, already owns reconciling the
    /// GRAPH itself and already refuses to clobber unsaved edits); no
    /// change does nothing.
    enum WorkflowChangeAction: Equatable {
        case load
        case alignMetadataOnly
        case none
    }

    // #4902: `nonisolated` is load-bearing — WorkflowChangeActionTests is a
    // non-@MainActor Swift Testing suite calling this directly; pure over its
    // own parameters, no actor-isolated state read.
    nonisolated static func workflowChangeAction(oldId: String?, newId: String?) -> WorkflowChangeAction {
        guard let newId else { return .none }
        if oldId == newId { return .alignMetadataOnly }
        return .load
    }

    var isRunningStagedChain: Bool {
        get { runState.isRunningStagedChain }
        nonmutating set { runState.isRunningStagedChain = newValue }
    }
    /// Engine id of the persisted "Workflow Bar" chain, once known.
    var workflowBarChainId: String? {
        get { runState.workflowBarChainId }
        nonmutating set { runState.workflowBarChainId = newValue }
    }
    /// One restore attempt per window lifetime — a rail the user then
    /// clears must STAY cleared, not respawn on the next re-render.
    var workflowBarChainRestoreAttempted: Bool {
        get { runState.workflowBarChainRestoreAttempted }
        nonmutating set { runState.workflowBarChainRestoreAttempted = newValue }
    }
    /// The documents the LAST chain run acted on, frozen at press time.
    /// Opening a finished step's result must show what the run wrote to —
    /// not whatever the selection has wandered to since (review, 2026-08-29).
    var lastChainRunTargets: [String] {
        get { runState.lastChainRunTargets }
        nonmutating set { runState.lastChainRunTargets = newValue }
    }
    /// Which chain step is executing, for the rail's progress.
    var runningStagedStepIndex: Int? {
        get { runState.runningStagedStepIndex }
        nonmutating set { runState.runningStagedStepIndex = newValue }
    }
    /// The Task driving the current staged-chain run, held so a Stop press can
    /// cancel it (Daniel, 2026-09-06). Cancelling the driver stops the chain
    /// from advancing to its next step; `stopStagedChain` also cancels the step
    /// already in flight on the engine, so Stop is a real stop, not a hidden
    /// spinner.
    var stagedChainRunTask: Task<Void, Never>? {
        get { runState.stagedChainRunTask }
        nonmutating set { runState.stagedChainRunTask = newValue }
    }
    /// Runs launched from the bar that are still executing — PARALLEL, not a
    /// queue (Daniel, 2026-09-07: "it stays in activity. not queued behind
    /// vision. it can run in parallel"). A run detaches the instant it launches
    /// and runs concurrently with the others, each tracked in Activity; this is
    /// the bar's view of that set, for the "N running" status. Empty leaves the
    /// single-run path untouched.
    var workflowRunRegistry: WorkflowRunRegistry {
        get { runState.workflowRunRegistry }
        nonmutating set { runState.workflowRunRegistry = newValue }
    }
    /// The driver Task of each detached run, by run id, so a run can be
    /// cancelled individually (from Activity) and cleaned up when it settles.
    var detachedRunTasks: [UUID: Task<Void, Never>] {
        get { runState.detachedRunTasks }
        nonmutating set { runState.detachedRunTasks = newValue }
    }
    /// True once "New" has DETACHED the bar's own running chain from the
    /// editable rail: the run keeps executing (tracked in Activity), the bar
    /// clears to a fresh composition, and its inline chips/Stop give way to the
    /// compact "N running" status. Reset when that run settles.
    var barChainDetached: Bool {
        get { runState.barChainDetached }
        nonmutating set { runState.barChainDetached = newValue }
    }
    /// The registry id of the bar's own chain once "New" detaches it, so its
    /// settling (the attached driver's completion) deregisters it from the
    /// running set. nil while the bar's chain is attached or idle.
    var attachedRunRegistryId: UUID? {
        get { runState.attachedRunRegistryId }
        nonmutating set { runState.attachedRunRegistryId = newValue }
    }
    /// Explicit run-scope chosen from the subject chip's menu (Daniel,
    /// 2026-08-29). Outranks the automatic ladder while what it names is
    /// still visible; nil (the menu's "Automatic") follows the ladder.
    var workflowScopeOverride: WorkflowBarPolicy.RunScope? {
        get { runState.workflowScopeOverride }
        nonmutating set { runState.workflowScopeOverride = newValue }
    }
    /// Cost of the staged chain — a per-step breakdown plus the aggregate the
    /// chip states. nil while there is nothing to price (no chain, or no
    /// targets). A step that cannot be priced travels as an unpriced line, so
    /// the chip can say "unpriced" or "≥ $X" rather than ever reading a miss
    /// as a US$0.00 charge.
    var stagedChainCost: StagedChainCost? {
        get { runState.stagedChainCost }
        nonmutating set { runState.stagedChainCost = newValue }
    }
    /// The chain's ACTUAL cost once it has run — one line per step, read from
    /// each step's recorded run accounting (`RunUsage.costUsd`, the same number
    /// Activity shows). nil before a run, and cleared the moment the chain's
    /// structure changes so a re-plan can never wear the last run's actuals.
    /// Present alongside `stagedChainCost`, the chip shows "est $X → $Y".
    var stagedChainActualCost: StagedChainCost? {
        get { runState.stagedChainActualCost }
        nonmutating set { runState.stagedChainActualCost = newValue }
    }
    /// AI defaults, cached for the bar's per-step model menu. Nothing holds
    /// these in a shared observable, so the window keeps its own copy and
}

extension ContentView {
    var folderCanvasFocus: Document? {
        get { folderCanvasPick.focus }
        nonmutating set { folderCanvasPick.focus = newValue }
    }
    /// Every card selected on that canvas, for Group (#5303).
    var folderCanvasSelection: [Document] {
        get { folderCanvasPick.selection }
        nonmutating set { folderCanvasPick.selection = newValue }
    }

    // MARK: - Auth chrome (#4359)

    /// Presents the auth sheet only for a RESOLVED gate: the backend answered
    /// and said sign-in (or first-run owner setup / invite redemption) is
    /// genuinely required. `.checking` — including probes that FAILED — never
    /// presents: unknown is not signed-out (#4348 class). Setter ignores
    /// dismissal; the sheet leaves when the session state resolves it.
    var authSheetPresented: Binding<Bool> {
        Binding(
            get: {
                appState.isBackendRunning
                    && (appState.sessionStore.requiresAuthUI
                        || appState.sessionStore.pendingInviteToken != nil)
            },
            set: { _ in }
        )
    }
}
