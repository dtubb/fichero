import Foundation

extension ClaimStore {
    /// `kg.clear` preview (read-only) and the clear itself; a clear bumps `changeToken` like the prune does.
    func clearPreview(folderId: String?, includeEdits: Bool) async throws -> (claims: Int, entities: Int) {
        try await kgCurationService.clearPreview(folderId: folderId, includeEdits: includeEdits)
    }

    /// The clear is one step on `steps`, the window's stack, so ⌘Z takes the graph back (#5658).
    func clearGraph(
        folderId: String?, includeEdits: Bool, actions: ActionLibraryService, steps: WindowSteps?
    ) async throws {
        try await UndoableChange.run(
            named: "Clear Graph", service: actions, steps: steps,
            afterEach: { [weak self] in self?.changeToken &+= 1 },
            { try await kgCurationService.clearGraph(folderId: folderId, includeEdits: includeEdits) },
            auditIds: { $0.map { [$0] } ?? [] }
        )
        changeToken &+= 1
    }
}
