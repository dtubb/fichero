import SwiftUI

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
}
