import FicheroAPIClient
import Foundation
import Observation
import OSLog

/// Observable domain store for the global audit log (#2085).
///
/// Surfaces the action-registry "who changed what" trail (#1848 / #2023 actor /
/// #2043 inverse chain) that the backend exposes at `GET /api/actions/audit`,
/// and reverses a row through `POST /api/actions/audit/{audit_id}/undo`. This is
/// the per-entity `EntityDetailView+Audit` pattern lifted to a *global* viewer:
/// one store, one networking path, the generated OpenAPI client only — no
/// hand-rolled URLs.
///
/// One instance per library (registered on `LibraryReference`), shared across
/// that library's windows. A view never calls the client directly: it reads the
/// state below and dispatches `load()` / `undo(_:)`.
@MainActor
@Observable
final class AuditStore {
    // ─── Published domain state (views read these directly) ───
    private(set) var entries: [Components.Schemas.AuditLogEntry] = []
    private(set) var isLoading = false
    private(set) var loadError: String?
    /// The audit row currently being reversed (drives the row spinner).
    private(set) var undoingId: String?
    /// Transient result message for the most recent undo.
    private(set) var statusMessage: String?

    // ─── Transport: the generated client, used directly (the audit routes
    //     ARE in openapi.json, unlike /api/actions/invoke) ───
    private let client: FicheroClient
    private let log = Logger(subsystem: "app.fichero.fichero", category: "AuditStore")

    init(client: FicheroClient) {
        self.client = client
    }

    // MARK: - Load

    /// Fetch the most recent audit rows (newest first, per the backend).
    func load(limit: Int = 100) async {
        isLoading = true
        loadError = nil
        defer { isLoading = false }
        do {
            let response = try await client.api.listAuditLogApiActionsAuditGet(
                query: .init(limit: limit)
            )
            switch response {
            case .ok(let okResponse):
                entries = try okResponse.body.json.items
                log.debug("Loaded \(self.entries.count, privacy: .public) audit rows")
            case .unprocessableContent(let error):
                let detail = try? error.body.json
                loadError = detail?.detail?.description ?? "Validation error"
            case .undocumented(let statusCode, let payload):
                loadError = await EngineErrorDetail.message(from: payload) ?? "Unexpected response (\(statusCode))"
            }
        } catch {
            if error.isCancellationError { return }   // superseded — not a failure
            loadError = error.localizedDescription
            log.error("load() failed: \(error.localizedDescription, privacy: .public)")
        }
    }

    /// Re-fetch (post-undo / reconnect resync).
    func reload() async {
        await load()
    }

    // MARK: - Undo (maps 1:1 to the audited action layer, #1848)

    /// Reverse a recorded action by replaying its inverse. The undo changes two
    /// rows, the step (now undone) and the new row the engine wrote for the undo
    /// (the answer's `audit_id`): both are read by id and spliced.
    @discardableResult
    func undo(_ auditId: String) async -> Bool {
        undoingId = auditId
        defer { undoingId = nil }
        do {
            let response = try await client.api.undoActionApiActionsAuditAuditIdUndoPost(
                path: .init(auditId: auditId),
                headers: .init()
            )
            switch response {
            case .ok(let done):
                statusMessage = "Undo complete"
                let written = try done.body.json.auditId
                await splice([auditId, written])
                return true
            case .unprocessableContent(let error):
                let detail = try? error.body.json
                statusMessage = detail?.detail?.description ?? "Undo failed"
                return false
            case .notFound(let refusal):
                statusMessage = (try? refusal.body.json)?.detail ?? "This step is no longer in the project's history."
                return false
            case .conflict(let refusal):
                statusMessage = (try? refusal.body.json)?.detail ?? "This step cannot be taken back now."
                return false
            case .undocumented(let statusCode, let payload):
                statusMessage = await EngineErrorDetail.message(from: payload) ?? "Undo failed (\(statusCode))"
                return false
            }
        } catch {
            if error.isCancellationError { return false }   // superseded — not a failure
            statusMessage = "Undo failed"
            log.error("undo(\(auditId, privacy: .public)) failed: \(error.localizedDescription, privacy: .public)")
            return false
        }
    }

    /// Read the named rows and put each in its place: a row already listed is
    /// replaced where it is, a new one goes first (the list is newest first).
    /// A failed read keeps the rows and says so in `loadError`.
    private func splice(_ ids: [String]) async {
        do {
            let rows = try await client.api.listAuditLogApiActionsAuditGet(query: .init(ids: ids)).ok.body.json.items
            // Oldest first, so several new rows end up newest first.
            for row in rows.reversed() {
                if let index = entries.firstIndex(where: { $0.id == row.id }) {
                    entries[index] = row
                } else {
                    entries.insert(row, at: 0)
                }
            }
        } catch {
            if error.isCancellationError { return }
            loadError = error.localizedDescription
            log.error("splice failed: \(error.localizedDescription, privacy: .public)")
        }
    }

    /// Whether a row can be reversed right now: the backend marks it `undoable`
    /// and it hasn't already been undone.
    func canUndo(_ entry: Components.Schemas.AuditLogEntry) -> Bool {
        entry.undoable && !entry.undone
    }
}
