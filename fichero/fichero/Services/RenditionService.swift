import FicheroAPIClient
import FicheroCore
import Foundation
import Observation
import OSLog

private let logger = Logger(subsystem: "app.fichero.fichero", category: "RenditionService")

/// One page's alternative pixels — the archival original, a contrast-enhanced
/// pass, a background-removed copy (2026-08-20 bbox review).
///
/// A rendition never changes WHAT the page is, only how it looks. Anything
/// that changes which content is shown — a split half, a cropped map section —
/// is a different node, not a rendition. That rule is what makes a bounding
/// box portable: a box normalized to the node's frame is valid on every
/// rendition of it, with no arithmetic.
///
/// `transform` is the honest exception. The staging pipeline's `enhanced` pass
/// really is cropped and deskewed relative to the original, so it says so
/// rather than silently moving every box. `nil` is the common case.
struct DocumentRendition: Identifiable, Hashable, Sendable {
    let id: String
    let documentId: String
    /// `original` | `enhanced` | `background_removed` | `rotated` | `crop` |
    /// `thumbnail` | … Free-form: the staging pipeline names new roles
    /// without waiting for a client release.
    let role: String
    let path: String
    let isPrimary: Bool
    let pixelWidth: Int?
    let pixelHeight: Int?
    /// False when the row references bytes that were never written. Kept as a
    /// knowable state rather than a path that fails at render time.
    let isMaterialized: Bool
    /// True when this rendition is NOT in the node's frame (cropped, rotated,
    /// deskewed). A viewer flipping onto it must expect a different shape, and
    /// boxes anchored to the node's frame do not apply unchanged.
    let hasOwnFrame: Bool
    let note: String?

    /// Title-case label for the chrome: `background_removed` → "Background
    /// Removed". Derived rather than tabled so a role the pipeline invents
    /// still renders as words instead of falling through to a raw identifier.
    var displayName: String {
        // Acronym roles read wrong under generic title-casing ("svg" → "Svg"),
        // so name them explicitly; everything else title-cases its
        // underscore-separated words.
        if let acronym = Self.acronymRoleNames[role] { return acronym }
        return role
            .split(separator: "_")
            .map { $0.prefix(1).uppercased() + $0.dropFirst() }
            .joined(separator: " ")
    }

    /// Roles whose label is an acronym, not a title-cased word.
    static let acronymRoleNames: [String: String] = ["svg": "SVG"]

    /// A way the whole page looks, not one segment's own picture (the engine's `SEGMENT_PICTURE_ROLE`,
    /// `media/segment_pictures.py`). Only these join the page's renditions menu and up/down flip (#6482).
    var isWholePage: Bool { role != "segment-picture" }
}

/// Fetches a document's renditions through the generated OpenAPI client.
///
/// Display ORDER is the engine's, not this type's: the response arrives
/// already sorted (primary first, then role preference, then a deterministic
/// tiebreak) so the preview and any other surface agree what "next" means.
/// Re-sorting here would recreate exactly the disagreement the engine-side
/// decision exists to prevent.
enum RenditionServiceError: Error {
    /// The engine 404ed the bytes — a referenced-but-absent rendition, or a
    /// stale id. Distinct from "no renditions" so the flip can say why.
    case contentUnavailable(renditionId: String)
    case unexpectedResponse
}

@MainActor
@Observable
final class RenditionService {
    /// Internal, not private: `RenditionService+EditStates` renders the
    /// original↔edited flip through the same generated client.
    let client: FicheroClient

    private(set) var renditionsByDocument: [String: [DocumentRendition]] = [:]
    private(set) var loadingDocuments: Set<String> = []

    /// In-flight `load` per document, so two callers that open the same page in
    /// the same frame share ONE `/renditions` round-trip instead of racing the
    /// (async) cache and both hitting the network. On a sibling swipe the
    /// display canvas and the preview's own `loadRenditions` both call `load`
    /// before either has populated `renditionsByDocument` — the engine log
    /// showed the doubled `GET …/renditions` this coalesces away.
    private var loadTasks: [String: Task<[DocumentRendition], Never>] = [:]

    /// In-flight `contentData` per rendition id — same coalescing for the
    /// byte fetch, which the log showed doubled as `GET …/renditions/<id>/content`.
    private var contentTasks: [String: Task<Data, Error>] = [:]

    init(ficheroClient: FicheroClient) {
        self.client = ficheroClient
    }

    /// One whose caches `storage` clears with its own, so every door that refreshes a thumbnail refreshes the Preview.
    convenience init(ficheroClient: FicheroClient, clearedWith storage: StorageService) {
        self.init(ficheroClient: ficheroClient)
        storage.renditionService = self
    }

    convenience init(apiClient: APIClient) {
        // Share the library's own client (a reference type), never a new one on the app-wide host: a library pinned to
        // a paired Mac keeps dialling that Mac (`sharing.guest.library-pinned-to-its-host`, #6360).
        self.init(ficheroClient: apiClient.client)
    }

    /// This document's renditions, in engine order.
    ///
    /// A 404 means the document does not exist and is distinct from a node
    /// that simply has none — folders have none, and so does a node whose
    /// bytes were never materialised. Both surface as an empty list to the
    /// caller, but only the first is logged as a fault, so an empty flip strip
    /// caused by a bad id is diagnosable rather than silent.
    @discardableResult
    func load(documentId: String, forceRefresh: Bool = false) async -> [DocumentRendition] {
        if !forceRefresh, let cached = renditionsByDocument[documentId] {
            return cached
        }
        // Coalesce concurrent loads of the same page onto one round-trip. A
        // forced refresh always runs fresh (it is deliberately bypassing the
        // cache), but still shares its result with any plain caller that lands
        // while it is in flight.
        if !forceRefresh, let inflight = loadTasks[documentId] {
            return await inflight.value
        }
        let task = Task<[DocumentRendition], Never> {
            await self.fetchRenditions(documentId: documentId)
        }
        loadTasks[documentId] = task
        let result = await task.value
        // Only clear if this is still the task we installed — a forceRefresh
        // may have replaced it while we awaited.
        if loadTasks[documentId] == task {
            loadTasks[documentId] = nil
        }
        return result
    }

    /// The actual `/renditions` fetch, split out so `load` can coalesce
    /// concurrent callers onto a single in-flight task.
    private func fetchRenditions(documentId: String) async -> [DocumentRendition] {
        loadingDocuments.insert(documentId)
        defer { loadingDocuments.remove(documentId) }

        do {
            let response = try await client.api
                .listRenditionsApiDocumentsDocumentIdRenditionsGet(
                    path: .init(documentId: documentId)
                )
            switch response {
            case .ok(let okResponse):
                let list = try okResponse.body.json
                // A saved edit chain is two more ways this page looks, so it
                // joins the flip sequence (Daniel, 2026-09-03).
                let items = await appendingEditStates(
                    to: list.items.map(Self.convert),
                    documentId: documentId
                )
                renditionsByDocument[documentId] = items
                return items
            case .notFound:
                logger.error(
                    "Renditions requested for a document that does not exist: \(documentId)"
                )
            case .unprocessableContent(let error):
                let detail = try? error.body.json
                logger.error(
                    "Rendition list rejected for \(documentId): \(detail?.detail?.description ?? "validation error")"
                )
            case .undocumented(let status, _):
                logger.error("Rendition list for \(documentId) returned \(status)")
            }
        } catch {
            // Reported, never swallowed: no renditions and a failed fetch look
            // identical on screen, and only one of them is the truth.
            logger.error(
                "Rendition list failed for \(documentId): \(String(describing: error))"
            )
        }
        // A failed fetch is not "no renditions": caching [] would pin the failure for the session (#8261).
        return []
    }

    /// Cached renditions whose bytes are expected to exist, in engine order.
    /// The flip sequence uses this so a referenced-but-absent rendition does
    /// not show the viewer a placeholder every second press.
    func displayable(documentId: String) -> [DocumentRendition] {
        (renditionsByDocument[documentId] ?? []).filter(\.isMaterialized)
    }

    /// One rendition's image bytes — the flip's fetch (up/down axis). Cached
    /// per rendition id: flipping back and forth between two renditions of a
    /// page must not refetch either.
    private let contentCache = ByteCappedCache<CachedBytes>(byteLimit: 128 * 1024 * 1024)

    /// This rendition's bytes are in memory: showing it needs no fetch (#5462, `SiblingStep.isWarm`).
    func hasContent(renditionId: String) -> Bool { contentCache[renditionId] != nil }

    /// Forgets everything cached for one document — the rendition LIST and the
    /// bytes of each of its renditions.
    ///
    /// Editing an image rewrites those bytes under the same rendition ids, and
    /// `contentCache` is keyed by rendition id with no expiry, so without this
    /// the preview kept showing the pre-edit picture after Done (Daniel,
    /// 2026-09-01). `StorageService.invalidateImageCache` cannot reach these:
    /// the display canvas prefers a rendition and returns before it ever
    /// consults the storage caches.
    func invalidate(documentId: String) {
        if let cached = renditionsByDocument[documentId] {
            for rendition in cached {
                contentCache.remove(rendition.id)
                // Drop any in-flight byte fetch so a caller landing after the
                // edit does not join a pre-edit round-trip and receive stale
                // pixels (the same reason the byte cache is cleared here).
                contentTasks.removeValue(forKey: rendition.id)
            }
        }
        renditionsByDocument.removeValue(forKey: documentId)
        loadTasks.removeValue(forKey: documentId)
    }

    func contentData(documentId: String, renditionId: String) async throws -> Data {
        if let cached = contentCache[renditionId] { return cached.data }
        // Coalesce concurrent byte fetches for the same rendition id onto one
        // round-trip (the doubled `…/content` GET in the engine log): a sibling
        // swipe can ask for the same preferred rendition from more than one
        // surface before the cache fills.
        if let inflight = contentTasks[renditionId] {
            return try await inflight.value
        }
        let task = Task<Data, Error> {
            try await self.fetchContentData(documentId: documentId, renditionId: renditionId)
        }
        contentTasks[renditionId] = task
        defer { if contentTasks[renditionId] == task { contentTasks[renditionId] = nil } }
        return try await task.value
    }

    private func fetchContentData(documentId: String, renditionId: String) async throws -> Data {
        // An edit STATE has no row and no stored bytes — the engine renders it
        // from the chain. Named by its id, never guessed at.
        if let role = DocumentRendition.editStateRole(of: renditionId) {
            let data = try await editStateContent(documentId: documentId, role: role)
            contentCache.set(CachedBytes(data), for: renditionId, cost: data.count)
            return data
        }
        let response = try await client.api
            .getRenditionContentApiDocumentsDocumentIdRenditionsRenditionIdContentGet(
                .init(path: .init(documentId: documentId, renditionId: renditionId))
            )
        switch response {
        case .ok(let okResponse):
            let body = try okResponse.body.image_Ast_
            // 128MB: archival TIFF-derived renditions run large; the display
            // path's cap is sized for JPEGs and would truncate them.
            let data = try await Data(collecting: body, upTo: 128 * 1024 * 1024)
            contentCache.set(CachedBytes(data), for: renditionId, cost: data.count)
            return data
        case .notFound:
            throw RenditionServiceError.contentUnavailable(renditionId: renditionId)
        default:
            throw RenditionServiceError.unexpectedResponse
        }
    }

    private static func convert(_ item: Components.Schemas.Rendition) -> DocumentRendition {
        DocumentRendition(
            id: item.id ?? UUID().uuidString,
            documentId: item.documentId,
            role: item.role,
            path: item.path,
            isPrimary: item.isPrimary ?? false,
            pixelWidth: item.pixelWidth,
            pixelHeight: item.pixelHeight,
            isMaterialized: item.materialized ?? true,
            // A rendition whose frame is UNPROVEN (marked by the re-anchor
            // pass, bbox step 4) counts as having its own frame: node-frame
            // boxes must SKIP it — blank beats boxes on pixels whose frame
            // nobody can vouch for. Same match-or-skip matrix, one more way
            // to fail closed.
            hasOwnFrame: item.transform != nil || item.frameStatus == "unknown",
            note: item.note
        )
    }
}
