import Foundation

/// Move every id into one folder through the engine's audited `document.move`, as ONE undo step
/// ("Move 2 Items"). Each moved row is shown in its new place as the engine answers, with no
/// reload; a failure stops the batch and the rows already moved stay one step. The sidebar drop,
/// the Library cell drop and the Move to Folder menu all come here.
@MainActor
func moveLibraryItemsIntoFolder(
    _ ids: [String],
    folderId: String,
    library: LibraryManager.LibraryReference,
    steps: WindowSteps?
) async -> LibraryItemDropOutcome {
    guard !ids.isEmpty else { return .applied }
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
                if !store.applyMoveLocally(id, toParent: folderId) { unresolved = true }
                return [auditId]
            }
        )
    } catch {
        await store.refresh()  // the rows the engine moved before the failure
        return .failed(error.localizedDescription)
    }
    if unresolved { await store.refresh() }
    return .applied
}

/// Copy every id into one folder through the audited `document.duplicate`, as ONE undo step ("Copy 2 Items"). The
/// engine enforces the cycle and lock rules; a failure stops the batch and the copies already made stay one step.
@MainActor
func copyLibraryItemsIntoFolder(
    _ ids: [String],
    folderId: String,
    library: LibraryManager.LibraryReference,
    steps: WindowSteps?
) async -> LibraryItemDropOutcome {
    guard !ids.isEmpty else { return .applied }
    do {
        try await UndoableChange.batch(
            ids,
            named: { UndoableChange.named("Copy", count: $0, one: "Item", many: "Items") },
            service: library.actionsService, steps: steps,
            change: { id in
                let auditId = try await library.actionsService.invokeAction(
                    name: "document.duplicate", params: DocumentDuplicateActionParams(docId: id, parentId: folderId)
                ).auditId
                return [auditId]
            }
        )
    } catch {
        return .failed(error.localizedDescription)
    }
    return .applied
}

/// What `applyLibraryDrop` did: the ids it attempted, the refusals it counted, the failure reasons.
struct LibraryDropResult {
    var ids: [String] = []
    var skips = SidebarDropSkipSummary()
    var failures: [String] = []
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
        if case .failed(let reason) = await moveLibraryItemsIntoFolder(
            plan.ids, folderId: intoFolderId, library: library, steps: steps
        ) {
            result.failures = [reason]
        }
        return result
    }
    result.ids = draggedIds.filter { !sidebarDropIsSelfTarget(draggedId: $0, targetId: intoFolderId) }
    result.skips.selfDrop = draggedIds.count - result.ids.count
    if operation == .copy {
        if case .failed(let reason) = await copyLibraryItemsIntoFolder(
            result.ids, folderId: intoFolderId, library: library, steps: steps
        ) {
            result.failures = [reason]
        }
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
