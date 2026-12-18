import FicheroAPIClient
import Foundation
import Observation
import OSLog

/// Observable domain store for library snapshots (#2087).
///
/// Surfaces the point-in-time snapshot trail the backend exposes under
/// `GET/POST/DELETE /api/storage/snapshots` (create / list / restore / delete),
/// backed by `fichero-server/storage_snapshots.py`. Mirrors `AuditStore`: one
/// store per library (registered on `LibraryReference`), the generated OpenAPI
/// client only — no hand-rolled URLs.
///
/// A view never calls the client directly: it reads the state below and
/// dispatches `load()` / `create(reason:)` / `restore(_:)` / `delete(_:)`.
///
/// ponytail: holds `Components.Schemas.LibrarySnapshot` directly (no mirror
/// struct) and lists ALL snapshots (no `library_name` filter) — the simplest
/// thing that shows the snapshots. There is no schedule endpoint to drive a
/// schedule control, so the UI omits scheduling; the only background snapshotter
/// is the engine's internal daily task (`start_periodic_snapshot_task`),
/// which is not user-configurable over HTTP.
@MainActor
@Observable
final class BackupStore {
    // ─── Published domain state (views read these directly) ───
    private(set) var snapshots: [Components.Schemas.LibrarySnapshot] = []
    private(set) var isLoading = false
    private(set) var loadError: String?
    /// True while a snapshot is being created (drives the Create button spinner).
    private(set) var isCreating = false
    /// The snapshot currently being restored (drives the row spinner).
    private(set) var restoringId: String?
    /// The snapshot currently being deleted (drives the row spinner).
    private(set) var deletingId: String?
    /// Transient result message for the most recent create / restore / delete.
    private(set) var statusMessage: String?

    // ─── Transport: the generated client, used directly (the snapshot routes
    //     ARE in openapi.json) ───
    private let client: FicheroClient
    private let log = Logger(subsystem: "app.fichero.fichero", category: "BackupStore")

    init(client: FicheroClient) {
        self.client = client
    }

    // MARK: - Why and when

    /// Why a snapshot was taken. The engine sends prose, not a kind: the daily task's
    /// "scheduled periodic snapshot" is daily; any reason starting "Before " (Empty Trash,
    /// a permanent delete, an orphan cleanup, a migration) is taken ahead of a destructive
    /// step; "before restoring" is the one a restore takes of the project as it was; anything
    /// else was taken by hand.
    static func origin(ofReason reason: String) -> LocalizedStringResource {
        if reason == "scheduled periodic snapshot" { return "Daily" }
        if reason == "before restoring" { return "Before restoring" }
        if reason.hasPrefix("Before ") { return "Before a destructive step" }
        return "By hand"
    }

    /// The daily task skips a project until a day has passed since its newest snapshot.
    static func nextDailyDue(newestSnapshot: Date?) -> Date? {
        newestSnapshot?.addingTimeInterval(86_400)
    }

    // MARK: - Load

    /// Fetch all snapshots (newest first, per the backend).
    func load() async {
        isLoading = true
        loadError = nil
        defer { isLoading = false }
        do {
            let response = try await client.api.getSnapshotsApiStorageSnapshotsGet(
                query: .init(includeExpired: false)
            )
            switch response {
            case .ok(let okResponse):
                snapshots = try okResponse.body.json.snapshots
                log.debug("Loaded \(self.snapshots.count, privacy: .public) snapshots")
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

    // MARK: - Create

    /// Create a point-in-time snapshot of the current library. The backend writes
    /// a new snapshot row, so it is inserted at the top of `snapshots` (newest first).
    @discardableResult
    func create(reason: String = "") async -> Bool {
        guard let libraryPath = client.currentLibraryPath, !libraryPath.isEmpty else {
            statusMessage = "No project open"
            return false
        }
        isCreating = true
        defer { isCreating = false }
        do {
            let response = try await client.api.createSnapshotApiStorageSnapshotsPost(
                query: .init(libraryPath: libraryPath, reason: reason)
            )
            switch response {
            case .ok(let okResponse):
                let created = try okResponse.body.json
                snapshots.removeAll { $0.id == created.id }
                snapshots.insert(created, at: 0)
                statusMessage = "Snapshot created"
                return true
            case .unprocessableContent(let error):
                let detail = try? error.body.json
                statusMessage = detail?.detail?.description ?? "Create failed"
                return false
            case .undocumented(let statusCode, let payload):
                statusMessage = await EngineErrorDetail.message(from: payload) ?? "Create failed (\(statusCode))"
                return false
            }
        } catch {
            if error.isCancellationError { return false }   // superseded — not a failure
            statusMessage = "Create failed"
            log.error("create() failed: \(error.localizedDescription, privacy: .public)")
            return false
        }
    }

    // MARK: - Restore (destructive — overwrites the live library)

    /// Restore a snapshot into its original library package. Destructive: the
    /// live DuckDB / LanceDB are overwritten; the backend first takes a "before restoring" snapshot.
    @discardableResult
    func restore(_ snapshotId: String) async -> Bool {
        restoringId = snapshotId
        defer { restoringId = nil }
        do {
            let response = try await client.api.restoreLibrarySnapshotApiStorageSnapshotsSnapshotIdRestorePost(
                path: .init(snapshotId: snapshotId)
            )
            switch response {
            case .ok(let okResponse):
                let result = try okResponse.body.json
                statusMessage = result.note
                // `undo.steps-end`: the rows the windows' steps name are no longer the project's.
                WindowSteps.endSteps(forProject: result.libraryPath)
                return true
            case .unprocessableContent(let error):
                let detail = try? error.body.json
                statusMessage = detail?.detail?.description ?? "Restore failed"
                return false
            case .undocumented(let statusCode, let payload):
                statusMessage = await EngineErrorDetail.message(from: payload) ?? "Restore failed (\(statusCode))"
                return false
            }
        } catch {
            if error.isCancellationError { return false }   // superseded — not a failure
            statusMessage = "Restore failed"
            log.error(
                "restore(\(snapshotId, privacy: .public)) failed: \(error.localizedDescription, privacy: .public)"
            )
            return false
        }
    }

    // MARK: - Delete

    /// Delete a snapshot and its data files. Removes the row on success.
    @discardableResult
    func delete(_ snapshotId: String) async -> Bool {
        deletingId = snapshotId
        defer { deletingId = nil }
        do {
            let response = try await client.api.removeSnapshotApiStorageSnapshotsSnapshotIdDelete(
                path: .init(snapshotId: snapshotId)
            )
            switch response {
            case .ok:
                snapshots.removeAll { $0.id == snapshotId }
                statusMessage = "Snapshot deleted"
                return true
            case .unprocessableContent(let error):
                let detail = try? error.body.json
                statusMessage = detail?.detail?.description ?? "Delete failed"
                return false
            case .undocumented(let statusCode, let payload):
                statusMessage = await EngineErrorDetail.message(from: payload) ?? "Delete failed (\(statusCode))"
                return false
            }
        } catch {
            if error.isCancellationError { return false }   // superseded — not a failure
            statusMessage = "Delete failed"
            log.error("delete(\(snapshotId, privacy: .public)) failed: \(error.localizedDescription, privacy: .public)")
            return false
        }
    }
}
