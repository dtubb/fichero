import Foundation

/// Sends a `SegmentEdit.Call` through the audited choke point and registers ⌘Z for it by its own
/// audit id. The boxes show the result when the engine's change stream reaches `SegmentStore`.
@MainActor
struct SegmentEditRunner {
    let actionsService: ActionsService
    let store: SegmentStore

    /// Answers the audit id the edit wrote.
    @discardableResult
    func run(
        _ call: SegmentEdit.Call, documentId: String, actionName: String, steps: WindowSteps?,
        afterChange: @escaping @MainActor () async -> Void = {}
    ) async throws -> String {
        try await runAnswering(call, documentId: documentId, actionName: actionName, steps: steps, afterChange: afterChange)
            .auditId
    }

    /// `run`, answering the engine's whole result (the Knife says how many lines it cut and left alone).
    func runAnswering(
        _ call: SegmentEdit.Call, documentId: String, actionName: String, steps: WindowSteps?,
        afterChange: @escaping @MainActor () async -> Void = {}
    ) async throws -> ActionInvokeResult {
        let result = try await AuditedAction.run(
            call.action, params: call.params, actionName: actionName, actionsService: actionsService, steps: steps,
            afterChange: afterChange
        )
        // A line whose shape changed is read again by itself, after a pause (`SegmentReread`).
        store.noteShapeEdited(SegmentReread.affectedIds(call))
        return result
    }
}
