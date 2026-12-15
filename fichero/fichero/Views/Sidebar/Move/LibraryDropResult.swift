import Foundation

/// Move every id into one folder through the engine's audited `document.move`, as ONE undo step
/// ("Move 2 Items"). Each moved row is shown in its new place as the engine answers, with no
/// reload; a failure stops the batch and the rows already moved stay one step. The sidebar drop,
/// the Library cell drop and Move To all come here.
@MainActor
func moveLibraryItemsIntoFolder(
    _ ids: [String],
    folderId: String,
    library: LibraryManager.LibraryReference,
    steps: WindowSteps?
) async -> LibraryItemDropOutcome {
    let outcome = await moveLibraryItemsBatch(ids, folderId: folderId, library: library, steps: steps)
    if let reason = outcome.failure { return .failed(reason) }
    return .applied
}

/// The same batch, with how many items the engine moved before it stopped.
@MainActor
func moveLibraryItemsBatch(
    _ ids: [String],
    folderId: String,
    library: LibraryManager.LibraryReference,
    steps: WindowSteps?
) async -> LibraryBatchOutcome {
    var outcome = LibraryBatchOutcome()
    guard !ids.isEmpty else { return outcome }
    let store = library.documentStore
    var unresolved = false
    do {
        try await UndoableChange.batch(
            ids,
            named: { UndoableChange.named("Move", count: $0, one: "Item", many: "Items") },
            service: library.actionsService, steps: steps,
            afterEach: { await store.refresh() },  // after an undo or redo of the step
            change: { id in
                let auditId = try await library.actionsService.invokeAction(
                    name: "document.move", params: DocumentMoveActionParams(docId: id, parentId: folderId)
                ).auditId
                outcome.done += 1
                if !store.applyMoveLocally(id, toParent: folderId) { unresolved = true }
                return [auditId]
            }
        )
    } catch {
        await store.refresh()  // the rows the engine moved before the failure
        outcome.failure = error.localizedDescription
        return outcome
    }
    if unresolved { await store.refresh() }
    return outcome
}

/// Copy every id into one folder (nil = the library root) through the audited `document.duplicate`, as ONE undo step
/// ("Copy 2 Items"; one item stays "Copy"). The engine enforces the cycle and lock rules; a failure stops the batch,
/// the copies already made stay one step, and `done` says how many that was.
@MainActor
func copyLibraryItemsIntoFolder(
    _ ids: [String],
    folderId: String?,
    library: LibraryManager.LibraryReference,
    steps: WindowSteps?
) async -> LibraryBatchOutcome {
    await copyBatch(ids, folderId: folderId, service: library.actionsService, steps: steps) { params in
        try await library.actionsService.invokeAction(name: "document.duplicate", params: params).auditId
    }
}

/// The batch itself, with the engine call passed in: each id duplicated in turn, the audit ids registered as one step.
@MainActor
func copyBatch(
    _ ids: [String],
    folderId: String?,
    service: (any UndoSetEngine)?,
    steps: WindowSteps?,
    duplicate: @MainActor (DocumentDuplicateActionParams) async throws -> String
) async -> LibraryBatchOutcome {
    var outcome = LibraryBatchOutcome()
    guard !ids.isEmpty else { return outcome }
    do {
        try await UndoableChange.batch(
            ids,
            named: { $0 == 1 ? "Copy" : UndoableChange.named("Copy", count: $0, one: "Item", many: "Items") },
            service: service, steps: steps,
            change: { id in
                let auditId = try await duplicate(
                    DocumentDuplicateActionParams(docId: id, parentId: folderId, toRoot: folderId == nil)
                )
                outcome.done += 1
                return [auditId]
            }
        )
    } catch {
        outcome.failure = error.localizedDescription
    }
    return outcome
}

/// What `applyLibraryDrop` did: the ids it attempted, the refusals it counted, the failure reasons.
struct LibraryDropResult {
    var ids: [String] = []
    var skips = SidebarDropSkipSummary()
    var failures: [String] = []
    /// How many items a move or copy batch finished before it stopped; nil for the per-item operations.
    var done: Int?
}

/// Apply one resolved operation to every dragged id for a Library folder drop. A move is ONE batch
/// (`libraryMovePlan`, `moveLibraryItemsIntoFolder`); a copy is one batch too (`copyLibraryItemsIntoFolder`),
/// an alias runs per id; both skip a drop onto itself.
@MainActor
func applyLibraryDrop(
    _ operation: SidebarDropOperation,
    draggedIds: [String],
    intoFolderId: String,
    library: LibraryManager.LibraryReference,
    steps: WindowSteps?
) async -> LibraryDropResult {
    var result = LibraryDropResult()
    if operation == .move {
        let plan: LibraryMovePlan = libraryMovePlan(
            draggedIds: draggedIds, intoFolderId: intoFolderId,
            documents: sidebarAllCachedDocuments(in: library.documentStore)
        )
        result.ids = plan.ids
        result.skips = plan.skips
        let outcome = await moveLibraryItemsBatch(
            plan.ids, folderId: intoFolderId, library: library, steps: steps
        )
        result.done = outcome.done
        if let reason = outcome.failure { result.failures = [reason] }
        return result
    }
    result.ids = draggedIds.filter { !sidebarDropIsSelfTarget(draggedId: $0, targetId: intoFolderId) }
    result.skips.selfDrop = draggedIds.count - result.ids.count
    if operation == .copy {
        let outcome = await copyLibraryItemsIntoFolder(
            result.ids, folderId: intoFolderId, library: library, steps: steps
        )
        result.done = outcome.done
        if let reason = outcome.failure { result.failures = [reason] }
        return result
    }
    for id in result.ids {
        if case .failed(let reason) = await applyLibraryItemDropOperation(
            operation, documentId: id, intoFolderId: intoFolderId, library: library, steps: steps
        ) {
            result.failures.append(reason)
        }
    }
    return result
}
