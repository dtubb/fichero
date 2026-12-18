import FicheroAPIClient
import Foundation

/// A statement's versions and going back to one (`etp.screen.a-statements-history-is-seen-and-reverted`, #7972):
/// the claim's revisions with the statement itself, and the revert (an audited, undoable action in the engine).
extension StatementService {
    func history(claimId: String) async throws -> (revisions: [StatementHistory.Revision], current: [String: StatementHistory.JSONValue]) {
        let listed = try await client.api.listClaimRevisionsApiClaimsClaimIdRevisionsGet(path: .init(claimId: claimId))
        let revisions: Components.Schemas.StatementRevisionList
        switch listed {
        case .ok(let okResponse): revisions = try okResponse.body.json
        case .unprocessableContent(let error):
            throw SegmentServiceError.serverError((try? error.body.json)?.detail?.description ?? "The history was refused")
        case .undocumented(let statusCode, let payload):
            throw await SegmentServiceError.refused(statusCode, payload)
        }
        let read = try await client.api.getClaimApiClaimsClaimIdGet(path: .init(claimId: claimId))
        let claim: Components.Schemas.KnowledgeClaim
        switch read {
        case .ok(let okResponse): claim = try okResponse.body.json
        case .unprocessableContent(let error):
            throw SegmentServiceError.serverError((try? error.body.json)?.detail?.description ?? "The statement was refused")
        case .undocumented(let statusCode, let payload):
            throw await SegmentServiceError.refused(statusCode, payload)
        }
        return (
            try revisions.items.map(StatementHistory.Revision.init),
            try StatementHistory.JSONValue.fields(of: claim)
        )
    }

    /// "Revert to This Version": the statement goes back to the version before `revisionId`. Answers the audit row the
    /// engine wrote, which the window's UndoManager reverses (`UndoableChange.register`).
    func revert(claimId: String, revisionId: String) async throws -> String? {
        let response = try await client.api.revertClaimApiClaimsClaimIdRevertPost(
            path: .init(claimId: claimId), query: .init(revisionId: revisionId)
        )
        switch response {
        case .ok(let okResponse): return try okResponse.body.json.auditId
        case .unprocessableContent(let error):
            throw SegmentServiceError.serverError((try? error.body.json)?.detail?.description ?? "The statement was not reverted")
        case .undocumented(let statusCode, let payload):
            throw await SegmentServiceError.refused(statusCode, payload)
        }
    }
}

extension StatementHistory.JSONValue {
    /// The fields of a generated type, as the engine sent them (the generated keys are the engine's own).
    static func fields(of value: some Encodable) throws -> [String: StatementHistory.JSONValue] {
        try JSONDecoder().decode([String: StatementHistory.JSONValue].self, from: JSONEncoder().encode(value))
    }
}

extension StatementHistory.Revision {
    init(_ revision: Components.Schemas.StatementRevision) throws {
        self.init(
            id: revision.id ?? "", claimId: revision.claimId, kind: revision.kind?.rawValue ?? "edit",
            before: try StatementHistory.JSONValue.fields(of: revision.before),
            changedBy: revision.changedBy, changedByKind: revision.changedByKind?.rawValue,
            model: revision.model, promptVersion: revision.promptVersion, verdict: revision.verdict,
            reasonCode: revision.reasonCode, reasonText: revision.reasonText,
            createdAt: revision.createdAt.map { ISO8601DateFormatter().string(from: $0) } ?? ""
        )
    }
}
