import FicheroAPIClient
import Foundation
import Observation
import OSLog

/// Observable domain store for workflow batch runs (#3536). The single endpoint
/// accessor for batches — views observe `batches` and dispatch the actions
/// below; the store owns the fetch/create via `BatchService`.
///
/// The headline capability: run one workflow across many folders SEPARATELY —
/// one batch item per folder (each scoped to that folder's documents via
/// `selected_doc_ids`), so each folder is its own run tracked in Activity.
@MainActor
@Observable
final class BatchStore {
    private(set) var batches: [Components.Schemas.BatchResponse] = []
    private(set) var isLoading = false
    private(set) var lastError: String?

    private let batchService: BatchService
    private let log = Logger(subsystem: "app.fichero.fichero", category: "BatchStore")

    init(batchService: BatchService) {
        self.batchService = batchService
    }

    /// Load recent batches.
    func load() async {
        isLoading = true
        defer { isLoading = false }
        do {
            batches = try await batchService.listBatches()
            lastError = nil
        } catch {
            if error.isCancellationError { return }   // superseded — not a failure
            lastError = error.localizedDescription
            log.error("batch list failed: \(error.localizedDescription)")
        }
    }

    /// #4024: pure builder for the per-folder create-batch items, extracted so tests can
    /// verify the folder→selected_doc_ids mapping directly — the generated client sends the
    /// POST body as a URLSession upload task whose body a URLProtocol stub cannot read.
    /// `runFolderBatch` calls this unchanged; behavior is identical.
    ///
    /// STILL UNTYPED, deliberately, and it is the one path #4414 could not
    /// close from the client (#4500). Two reasons, both server-side:
    ///
    ///   1. `CreateBatchRequest.items` is `list[dict[str, Any]]` — there is no
    ///      `selection` field to send. Adding one is a contract change.
    ///   2. `BatchManager.execute_batch` never builds an
    ///      `ExecuteWorkflowRequest`, so a batch item does not pass through
    ///      `_derive_selection` or `_reject_unread_target_keys` at all. Batch
    ///      runs get no scope validation of any kind.
    ///
    /// And this builder is the exact shape the typed contract exists to
    /// forbid: it expands each folder into `folder.documentIds` here, in the
    /// client, which is the division of labour #4396 was about. It cannot be
    /// fixed by relabelling — `kind=folder` with N ids is refused — only by
    /// letting the server expand the folder, which needs the field first.
    static func makeFolderItems(
        _ folders: [(id: String, documentIds: [String])]
    ) -> [[String: any Sendable]] {
        folders.map { folder in
            ["selected_doc_ids": folder.documentIds]
        }
    }

    /// Run `workflowId` across `folders` — ONE batch, one item per folder (each
    /// item scoped to that folder's document ids), then execute it. Each folder
    /// becomes a separate run that surfaces in Activity. Returns the created
    /// batch, or nil on failure.
    @discardableResult
    func runFolderBatch(
        workflowId: String,
        folders: [(id: String, documentIds: [String])]
    ) async -> Components.Schemas.BatchResponse? {
        let items = Self.makeFolderItems(folders)
        do {
            let batch = try await batchService.createBatch(workflowId: workflowId, items: items)
            try await batchService.executeBatch(batchId: batch.batchId)
            let current = try await batchService.getBatch(batchId: batch.batchId, includeItems: false)
            if let index = batches.firstIndex(where: { $0.batchId == current.batchId }) {
                batches[index] = current
            } else {
                batches.insert(current, at: 0)
            }
            lastError = nil
            return batch
        } catch {
            if error.isCancellationError { return nil }   // superseded — not a failure
            lastError = error.localizedDescription
            log.error("batch run failed: \(error.localizedDescription)")
            return nil
        }
    }

    /// Cancel-safe delete of a batch.
    func delete(batchId: String) async {
        do {
            try await batchService.deleteBatch(batchId: batchId)
            batches.removeAll { $0.batchId == batchId }
        } catch {
            if error.isCancellationError { return }   // superseded — not a failure
            lastError = error.localizedDescription
        }
    }
}
