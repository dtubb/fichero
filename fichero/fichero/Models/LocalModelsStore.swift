import FicheroAPIClient
import Foundation
import Observation
import OpenAPIRuntime
import OSLog

private let localModelsStoreLogger = Logger(subsystem: "app.fichero.fichero", category: "LocalModelsStore")

enum LocalModelsError: LocalizedError {
    case requestFailed
    case unexpectedStatus(Int)
    /// The engine refused and said why: its `detail`, shown as it is.
    case refused(String)

    /// The error for an undocumented status: the engine's `detail` when it gave one, else the status alone.
    static func refused(_ statusCode: Int, _ payload: UndocumentedPayload) async -> LocalModelsError {
        guard let words = await EngineErrorDetail.message(from: payload) else { return .unexpectedStatus(statusCode) }
        return .refused(words)
    }

    var errorDescription: String? {
        switch self {
        case .refused(let words):
            return words
        case .requestFailed:
            return "Request failed"
        case .unexpectedStatus(let statusCode):
            return "Unexpected response: HTTP \(statusCode)"
        }
    }
}

struct LocalModelStatus: Codable, Identifiable {
    let modelId: String
    let modelType: String
    let displayName: String
    let sizeBytes: Int
    let isDownloaded: Bool
    let expectedSizeMb: Int
    let path: String?
    /// What the model is for, in one line.
    var note: String?
    /// Whether this row's buttons can actually do anything right now.
    /// Optional, not defaulted: Swift's synthesized decoder throws on a
    /// missing non-optional key, and an older engine sends none of these.
    var available: Bool?
    var unavailableReason: String?
    /// idle | downloading | failed | installed.
    var downloadState: String?
    var downloadError: String?

    var id: String { "\(modelType)/\(modelId)" }

    enum CodingKeys: String, CodingKey {
        case modelId = "model_id"
        case modelType = "model_type"
        case displayName = "display_name"
        case sizeBytes = "size_bytes"
        case isDownloaded = "is_downloaded"
        case expectedSizeMb = "expected_size_mb"
        case path
        case note
        case available
        case unavailableReason = "unavailable_reason"
        case downloadState = "download_state"
        case downloadError = "download_error"
    }
}

struct DiskUsageInfo: Codable {
    let whisper: Int
    let embeddings: Int
    let total: Int
}

/// Observable domain store for the Local Models settings pane (#5098's
/// observable-data-layer guard: `LocalModelsSettingsView` used to call
/// `client.api.*` directly, the same offence `KnowledgeSettingsStore` fixed for
/// the Knowledge settings pane — same template followed here).
///
/// Embeddings model management is **app-wide** (not library-scoped), but routes
/// through the generated client anyway for the bearer token + middleware
/// (`source: the view's own prior comment`). `configure(libraryManager:)` is
/// called once from the view's `.task` — the store cannot read `@Environment`
/// itself, so the view hands over the ONE thing it is allowed to decide (which
/// client to prefer), and every actual model call happens here.
@MainActor
@Observable
final class LocalModelsStore {
    private(set) var embeddingsModels: [LocalModelStatus] = []
    private(set) var diskUsage: DiskUsageInfo?
    private(set) var isLoading = true
    private(set) var errorMessage: String?

    private weak var libraryManager: LibraryManager?

    func configure(libraryManager: LibraryManager) {
        self.libraryManager = libraryManager
    }

    private var client: FicheroClient {
        libraryManager?.globalLibrary?.ficheroClient
            ?? FicheroClient(baseURL: EngineConfig.host, transportMode: EngineConfig.transportMode)
    }

    func loadModels() async {
        isLoading = true
        defer { isLoading = false }
        do {
            let modelsData = try await fetchLocalModels()
            embeddingsModels = modelsData.filter { $0.modelType == "embeddings" }
            diskUsage = try await fetchDiskUsage()
        } catch {
            localModelsStoreLogger.error("Failed to load local models: \(error.localizedDescription)")
            errorMessage = "Failed to load: \(error.localizedDescription)"
        }
    }

    /// A download asked for through the one path (`ModelDownloads`, #5620) finished: re-read that one row.
    func modelDownloaded(type: String, modelId: String) async {
        await refreshOneModel(type: type, modelId: modelId)
    }

    func deleteModel(type: String, modelId: String) async {
        do {
            let response = try await client.api.deleteModelApiLocalModelsModelTypeModelIdDelete(
                path: .init(modelType: type, modelId: modelId)
            )
            switch response {
            case .ok:
                await refreshOneModel(type: type, modelId: modelId)
            case .unprocessableContent, .undocumented:
                errorMessage = "Delete failed"
            }
        } catch {
            errorMessage = "Delete failed: \(error.localizedDescription)"
        }
    }

    /// Re-read the engine and replace the ONE row that changed.
    ///
    /// `downloadModel` and `deleteModel` both called `loadModels()`, which reassigns the whole
    /// `embeddingsModels` array and re-renders every row — the wholesale-reload rule exists
    /// because that loses scroll position, selection and row identity for a change to one model.
    ///
    /// It re-READS rather than patching locally, and that is deliberate: `isDownloaded`,
    /// `sizeBytes` and `path` are the engine's facts, and there is no per-model GET (the engine
    /// offers `/api/local-models` and nothing narrower), so the honest way to learn one row's
    /// new state is to ask for the list and take that row from it. The network cost is the same
    /// as before; what changes is that one element is replaced instead of all of them.
    ///
    /// `isLoading` is deliberately NOT set: this is a row-level refresh, and raising the
    /// whole-view spinner for it would undo the point of the change.
    private func refreshOneModel(type: String, modelId: String) async {
        let rowId = "\(type)/\(modelId)"
        do {
            let fresh = try await fetchLocalModels()
            if let updated = fresh.first(where: { $0.id == rowId }) {
                if let index = embeddingsModels.firstIndex(where: { $0.id == rowId }) {
                    embeddingsModels[index] = updated
                } else if updated.modelType == "embeddings" {
                    embeddingsModels.append(updated)
                }
            } else {
                // The engine no longer lists it at all: a delete that removed the entry rather
                // than flipping isDownloaded. Drop that one row, and only that one.
                embeddingsModels.removeAll { $0.id == rowId }
            }
            // A scalar, not a list — there is no row identity to lose here.
            diskUsage = try await fetchDiskUsage()
        } catch {
            localModelsStoreLogger.error(
                "Failed to refresh \(rowId, privacy: .public): \(error.localizedDescription)"
            )
            errorMessage = "Failed to refresh: \(error.localizedDescription)"
        }
    }

    private func fetchLocalModels() async throws -> [LocalModelStatus] {
        let response = try await client.api.listLocalModelsApiLocalModelsGet(query: .init())
        switch response {
        case .ok(let okResponse):
            return try okResponse.body.json.models.map { model in
                LocalModelStatus(
                    modelId: model.modelId,
                    modelType: model.modelType,
                    displayName: model.displayName,
                    sizeBytes: model.sizeBytes,
                    isDownloaded: model.isDownloaded,
                    expectedSizeMb: model.expectedSizeMb,
                    path: model.path,
                    note: model.note,
                    available: model.available,
                    unavailableReason: model.unavailableReason,
                    downloadState: model.downloadState,
                    downloadError: model.downloadError
                )
            }
        case .unprocessableContent:
            throw LocalModelsError.requestFailed
        case .undocumented(let statusCode, let payload):
            throw await LocalModelsError.refused(statusCode, payload)
        }
    }

    private func fetchDiskUsage() async throws -> DiskUsageInfo {
        let response = try await client.api.diskUsageApiLocalModelsDiskUsageGet()
        switch response {
        case .ok(let okResponse):
            let usage = try okResponse.body.json
            return DiskUsageInfo(whisper: usage.whisper, embeddings: usage.embeddings, total: usage.total)
        case .undocumented(let statusCode, let payload):
            throw await LocalModelsError.refused(statusCode, payload)
        }
    }
}
