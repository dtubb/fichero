import Foundation

extension ClaimStore {
    /// `kg.clear` preview (read-only) and the clear itself; a clear bumps `changeToken` like the prune does.
    func clearPreview(folderId: String?, includeEdits: Bool) async throws -> (claims: Int, entities: Int) {
        try await kgCurationService.clearPreview(folderId: folderId, includeEdits: includeEdits)
    }

    func clearGraph(folderId: String?, includeEdits: Bool) async throws {
        try await kgCurationService.clearGraph(folderId: folderId, includeEdits: includeEdits)
        changeToken &+= 1
    }
}
