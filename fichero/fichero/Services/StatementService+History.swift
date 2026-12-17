import FicheroAPIClient
import Foundation

/// A statement's versions and going back to one (`etp.screen.a-statements-history-is-seen-and-reverted`, #7972):
/// `GET /api/claims/{id}/revisions` with the statement itself, and `POST /api/claims/{id}/revert` (an audited,
/// undoable action in the engine).
extension StatementService {
    func history(claimId: String) async throws -> (revisions: [StatementHistory.Revision], current: [String: StatementHistory.JSONValue]) {
        let list = try await client.requestData(path: "/api/claims/\(claimId)/revisions")
        let claim = try await client.requestData(path: "/api/claims/\(claimId)")
        guard (200...299).contains(list.status), (200...299).contains(claim.status) else {
            throw SegmentServiceError.serverError("The history could not be read")
        }
        return (try StatementHistory.decode(list.data).items, try StatementHistory.decodeStatement(claim.data))
    }

    /// "Revert to This Version": the statement goes back to the version before `revisionId`.
    func revert(claimId: String, revisionId: String) async throws {
        let (status, _) = try await client.requestData(
            path: "/api/claims/\(claimId)/revert", method: "POST",
            queryItems: [URLQueryItem(name: "revision_id", value: revisionId)]
        )
        guard (200...299).contains(status) else {
            throw SegmentServiceError.serverError("The statement was not reverted")
        }
    }
}
