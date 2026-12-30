import FicheroAPIClient
import Foundation

/// The three reads a view used to make through `…Client.api` itself (`observable.views-never-call-endpoints-directly`, #8801):
/// the view asks one of these, so no `api.` call sits in `Views/`.
public extension FicheroClient {
    /// The library's own counts (`GET /api/stats`); nil when the engine answers with anything but 200.
    func libraryStats() async throws -> Components.Schemas.LibraryStatsResponse? {
        guard case .ok(let success) = try await api.getStatsApiStatsGet() else { return nil }
        return try success.body.json
    }

    /// The engine process now running, by health's `engine_pid`; nil when health does not answer or names none.
    func engineHealthPID() async -> Int? {
        guard let response = try? await api.healthCheckApiHealthGet(headers: .init()),
              case .ok(let okResponse) = response else { return nil }
        return (try? okResponse.body.json)?.enginePid
    }

    /// The batch-prepare preview (first, middle and last page with the correction applied); nil when the engine answers
    /// with anything but 200.
    func batchPreparePreview(_ body: Components.Schemas.BatchPrepareRequest) async throws
        -> (previews: [Components.Schemas.BatchPreparePreviewItem], pages: Int)? {
        guard case .ok(let answer) = try await api.batchPreparePreviewApiImagesBatchPreparePreviewPost(body: .json(body)) else {
            return nil
        }
        let result = try answer.body.json
        return (result.previews, result.pages)
    }
}
