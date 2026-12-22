import FicheroAPIClient
import FicheroCore
import Foundation
import ImageIO
import Observation
import OpenAPIRuntime
import OSLog
import SwiftUI

private let logger = Logger(subsystem: "app.fichero.fichero", category: "StorageService")

/// StorageService using the generated OpenAPI client.
/// Handles storage operations (thumbnails, previews, source files).
/// Note: Image and source bytes travel through the generated OpenAPI client
/// so auth, pinning, and library-path middleware stay central (#1710).
@MainActor
@Observable
class StorageService {
    // MARK: - Published State

    var isLoading: Bool = false
    var lastError: Error?

    private let client: FicheroClient
    private let configuredBaseURL: URL?

    /// The library's rendition caches, cleared with this one's (owner bug 2026-11-28): the Preview shows a rendition
    /// before it asks this service for the display image, so a caller that cleared only these caches (the Source
    /// pane's Enhance, the window's Undo) refreshed the thumbnail and left the Preview on the pre-edit picture.
    @ObservationIgnored weak var renditionService: RenditionService?

    /// In-memory cache keyed by `docId`. Prevents the "Loading thumbnail
    /// for document: X" storms the user was seeing — `.task` re-fires on
    /// every grid view identity reset (e.g., when filteredDocuments
    /// re-computes or LazyVGrid re-lays out), each firing a fresh
    /// network request + byte decode. With the cache, re-fires return
    /// instantly. Scoped to this service instance (one per library), so
    /// switching libraries naturally resets.
    private var thumbnailCache: [String: Image] = [:]
    // One in-flight task per image key (#4572): concurrent same-key loads
    // share the first task instead of each fetching. The engine log showed
    // EVERY thumbnail fetched exactly twice before this.
    private let thumbnailFlights = InFlightCoalescer<Image>()
    private let displayFlights = InFlightCoalescer<Image>()
    private let displayPlatformFlights = InFlightCoalescer<PlatformImage>()
    /// ONE fetch of a document's display bytes for both display paths (`getDisplayImage`, `getDisplayPlatformImage`): the
    /// grid's SwiftUI image and the canvas's platform image used to fetch and decode the same JPEG twice
    /// (`source.storage.one-picture-path`, #6021).
    private let displayDataFlights = InFlightCoalescer<Data>()
    private var displayBytes: [String: Data] = [:]
    private var displayBytesOrder: [String] = []
    /// A few recent pictures' bytes: enough for the grid-to-canvas hand-off, small enough to hold full-size JPEGs.
    static let displayBytesLimit = 8

    /// `ifEpoch`: the epoch read before the fetch; bytes fetched across an invalidate (an edit) are not stored (## 1047).
    func cacheDisplayBytes(_ data: Data, for docId: String, ifEpoch epoch: Int? = nil) {
        if let epoch, epoch != imageEpoch(for: docId) { return }
        if displayBytes[docId] == nil { displayBytesOrder.append(docId) }
        displayBytes[docId] = data
        while displayBytesOrder.count > Self.displayBytesLimit {
            displayBytes.removeValue(forKey: displayBytesOrder.removeFirst())
        }
    }

    func cachedDisplayBytes(for docId: String) -> Data? { displayBytes[docId] }
    /// Byte-capped (#8261): the cost of a decoded image is its encoded size, the nearest figure at hand.
    private final class CachedImage { let image: Image; init(_ image: Image) { self.image = image } }
    private let displayCache = ByteCappedCache<CachedImage>(byteLimit: 64 * 1024 * 1024)
    private var displayPlatformImageCache: [String: PlatformImage] = [:]
    private let sourceDataCache = ByteCappedCache<CachedBytes>(byteLimit: 128 * 1024 * 1024)
    private let sourceFlights = InFlightCoalescer<Data>()

    /// Upper bound on the thumbnail cache so opening a folder with thousands
    /// of images can't grow it without limit (#719). When exceeded, the
    /// oldest-inserted entries are evicted first (FIFO) — by the time the
    /// cache is this full the user has scrolled well past those rows.
    static let thumbnailCacheLimit = 1000
    /// Upper bound on the display-platform-image cache (#2469). 32, up from
    /// 12 (Daniel, 2026-08-10: page flips showed the OLD page then reloaded
    /// — cache misses on revisit): 12 entries meant a ±2 prefetch window
    /// plus a handful of displays evicted the page just left. ponytail:
    /// count-bounded FIFO stays; a byte budget is the upgrade if memory
    /// shows up in reviews.
    static let displayPlatformImageCacheLimit = 32
    static let maxImageBytes = 50 * 1024 * 1024
    static let maxSourceBytes = 500 * 1024 * 1024
    /// Insertion order of thumbnail-cache keys, oldest first. Drives FIFO
    /// eviction in `cacheThumbnail`.
    private var thumbnailCacheOrder: [String] = []
    /// Insertion order for `displayPlatformImageCache`. FIFO eviction.
    private var displayPlatformImageCacheOrder: [String] = []

    /// Number of cached thumbnails. Exposed for tests (#719 eviction).
    var thumbnailCacheCount: Int { thumbnailCache.count }

    /// Cached thumbnail for `docId`, if present. Exposed for tests (#719).
    func cachedThumbnail(for docId: String) -> Image? { thumbnailCache[docId] }

    /// Each cached thumbnail's decoded pixels as a platform image, kept beside its `Image` (#7101) for a canvas
    /// that draws a platform image. Filled by `cacheThumbnail` from the one off-main decode; never made on read.
    private var thumbnailPixels: [String: PlatformImage] = [:]

    /// The cached thumbnail as a platform image; nil without one.
    func cachedThumbnailPixels(for docId: String) -> PlatformImage? { thumbnailPixels[docId] }

    /// Number of cached display platform images. Exposed for tests (#2469).
    var displayPlatformImageCacheCount: Int { displayPlatformImageCache.count }

    /// Cached display platform image for `docId`, if present. Exposed for tests (#2469).
    func cachedDisplayPlatformImage(for docId: String) -> PlatformImage? { displayPlatformImageCache[docId] }

    private var baseURL: URL {
        configuredBaseURL ?? EngineConfig.apiBaseURL
    }

    /// Shared per-document PDF cache (#3209): one download + one decode of a
    /// PDF's source bytes, reused by the Preview viewer, loupe, and thumbnails
    /// instead of each fetching + decoding its own copy. Lazily created so a
    /// library that never opens a PDF pays nothing; fetches route back through
    /// `getSourceData` (storage HTTP endpoint, never a local path).
    @ObservationIgnored lazy var pdfCache: PDFDocumentCache = PDFDocumentCache(
        fetch: { [weak self] documentId in
            guard let self else { throw StorageServiceError.unexpectedResponse }
            return try await self.getSourceData(documentId)
        }
    )

    /// The library this service is scoped to, for callers that cache across
    /// services (e.g. `SpaceTextureCache` keys textures per-library so the
    /// same sourceId in two libraries can't collide). Empty = global/unscoped.
    var libraryScopeKey: String { client.currentLibraryPath ?? "" }

    init(ficheroClient: FicheroClient, baseURL: URL? = nil) {
        self.client = ficheroClient
        self.configuredBaseURL = baseURL
    }

    convenience init(apiClient: APIClient) {
        // Share the library's own client (a reference type), never a new one on the app-wide host: a library pinned to
        // a paired Mac keeps dialling that Mac (`sharing.guest.library-pinned-to-its-host`, #6360).
        self.init(ficheroClient: apiClient.client)
    }

    // MARK: - Image Loading

    /// Get thumbnail image for a document. Memoised per-service-instance.
    /// Bounds concurrent image fetches so scroll bursts can't starve the
    /// transport pool — see ImageFetchGate.
    let imageFetchGate = ImageFetchGate(slots: 12)

    func getThumbnail(_ docId: String) async throws -> Image {
        if let cached = thumbnailCache[docId] {
            return cached
        }
        return try await thumbnailFlights.run(Self.flightKey(docId, imageEpoch(for: docId))) { [weak self] in
            guard let self else { throw StorageServiceError.unexpectedResponse }
            if let cached = self.thumbnailCache[docId] { return cached }
            // .debug, not .info: fires per uncached thumbnail during hot scroll (#3870).
            logger.debug("Loading thumbnail for document: \(docId)")
            let epoch = self.imageEpoch(for: docId)
            await self.imageFetchGate.acquire()
            defer { self.imageFetchGate.release() }
            let data = try await self.thumbnailData(for: docId)
            // One off-main decode for both forms: the SwiftUI image the grid draws and the platform image the
            // Source canvas draws while the display image is not in hand (#7101).
            let cgImage = try await Self.decodeCGImage(from: data)
            let image = Image(decorative: cgImage, scale: 1.0)
            // An invalidate while this was in flight means these bytes are old: serve them once, never keep them.
            if self.imageEpoch(for: docId) == epoch {
                self.cacheThumbnail(image, for: docId, pixels: Self.platformImage(cgImage))
            }
            return image
        }
    }

    /// Insert a thumbnail into the cache, evicting the oldest entries (FIFO)
    /// once the cache exceeds `thumbnailCacheLimit`. Internal so the eviction
    /// bound can be unit-tested without a live backend. (#719)
    /// `pixels`: the same decode as a platform image; nil (a caller with none) leaves the thumbnail without pixels.
    func cacheThumbnail(_ image: Image, for docId: String, pixels: PlatformImage? = nil) {
        if thumbnailCache[docId] == nil {
            thumbnailCacheOrder.append(docId)
        }
        thumbnailCache[docId] = image
        thumbnailPixels[docId] = pixels
        while thumbnailCacheOrder.count > Self.thumbnailCacheLimit {
            let oldest = thumbnailCacheOrder.removeFirst()
            thumbnailCache.removeValue(forKey: oldest)
            thumbnailPixels.removeValue(forKey: oldest)
        }
    }

    /// Raw thumbnail bytes for `docId`, bypassing the decoded-`Image` cache.
    /// RealityKit's `TextureResource(contentsOf:)` needs a file on disk, so the
    /// Spatial 3D scene fetches undecoded bytes through this authenticated
    /// storage path instead of hand-building a URL and calling `URLSession`
    /// directly (#1902).
    func thumbnailData(for docId: String) async throws -> Data {
        let response = try await client.api.getThumbnailApiStorageThumbnailDocIdGet(.init(
            path: .init(docId: docId)
        ))
        switch response {
        case .ok(let okResponse):
            let body = try okResponse.body.jpeg
            return try await Data(collecting: body, upTo: Self.maxImageBytes)
        case .notFound:
            throw StorageServiceError.notFound(url: thumbnailURL(for: docId), contentType: "application/json")
        default:
            throw StorageServiceError.unexpectedResponse
        }
    }

    /// Get display-quality image for a document. Memoised per-service-instance.
    func getDisplayImage(_ docId: String) async throws -> Image {
        if let cached = displayCache[docId] {
            return cached.image
        }
        return try await displayFlights.run(Self.flightKey(docId, imageEpoch(for: docId))) { [weak self] in
            guard let self else { throw StorageServiceError.unexpectedResponse }
            if let cached = self.displayCache[docId] { return cached.image }
            logger.info("Loading display image for document: \(docId)")
            let epoch = self.imageEpoch(for: docId)
            await self.imageFetchGate.acquire()
            defer { self.imageFetchGate.release() }
            let data = try await self.displayData(for: docId)
            let image = try await Self.decodeImage(from: data)
            if self.imageEpoch(for: docId) == epoch {
                self.displayCache.set(CachedImage(image), for: docId, cost: data.count)
            }
            return image
        }
    }

    /// Get display-quality image for zoomable canvases.
    /// Uses the same generated storage endpoint as `getDisplayImage`, not the
    /// image-edit preview endpoint.
    func getDisplayPlatformImage(_ docId: String) async throws -> PlatformImage {
        if let cached = displayPlatformImageCache[docId] {
            return cached
        }
        return try await displayPlatformFlights.run(Self.flightKey(docId, imageEpoch(for: docId))) { [weak self] in
            guard let self else { throw StorageServiceError.unexpectedResponse }
            if let cached = self.displayPlatformImageCache[docId] { return cached }
            logger.info("Loading display image for document: \(docId)")
            let epoch = self.imageEpoch(for: docId)
            let data = try await self.displayData(for: docId)
            // Decode OFF the main actor — `PlatformImage(data:)` parses the
            // full bitmap synchronously, and doing it here on the MainActor
            // was the measured 959ms "Loading display image" stall
            // (2026-08-08 session; the exact #605 anti-pattern this file's
            // own decodeImage comment warns about). The bitmap is parsed in
            // the detached CGImage decode; wrapping it on main is cheap.
            let cgImage = try await Self.decodeCGImage(from: data)
            #if os(macOS)
            let image = PlatformImage(cgImage: cgImage, size: .zero)
            #else
            let image = PlatformImage(cgImage: cgImage)
            #endif
            if self.imageEpoch(for: docId) == epoch { self.cacheDisplayPlatformImage(image, for: docId) }
            return image
        }
    }

    /// Insert a display platform image into the bounded cache, evicting the
    /// oldest entries (FIFO) once the cache exceeds `displayPlatformImageCacheLimit`.
    /// Internal so the eviction bound can be unit-tested without a live backend. (#2469)
    func cacheDisplayPlatformImage(_ image: PlatformImage, for docId: String) {
        if displayPlatformImageCache[docId] == nil {
            displayPlatformImageCacheOrder.append(docId)
        }
        displayPlatformImageCache[docId] = image
        while displayPlatformImageCacheOrder.count > Self.displayPlatformImageCacheLimit {
            let oldest = displayPlatformImageCacheOrder.removeFirst()
            displayPlatformImageCache.removeValue(forKey: oldest)
        }
    }

    /// Warm the display-image cache for a batch of document ids (#2469).
    /// Fires concurrent fetches (max 4 at a time) only for uncached ids.
    /// Errors are swallowed — this is best-effort prefetch, not critical load.
    func prefetchDisplayImages(_ docIds: [String]) async {
        let uncached = docIds.filter { displayPlatformImageCache[$0] == nil }
        guard !uncached.isEmpty else { return }
        await withTaskGroup(of: Void.self) { group in
            var inFlight = 0
            for docId in uncached {
                if inFlight >= 4 {
                    await group.next()
                    inFlight -= 1
                }
                group.addTask { [weak self] in
                    guard let self else { return }
                    _ = try? await self.getDisplayPlatformImage(docId)
                }
                inFlight += 1
            }
        }
    }

    /// Fetch display image bytes via the generated OpenAPI client.
    private func displayData(for docId: String) async throws -> Data {
        if let cached = displayBytes[docId] { return cached }
        return try await displayDataFlights.run(Self.flightKey(docId, imageEpoch(for: docId))) { [weak self] in
            guard let self else { throw StorageServiceError.unexpectedResponse }
            if let cached = self.displayBytes[docId] { return cached }
            let epoch = self.imageEpoch(for: docId)
            let data = try await self.fetchDisplayData(for: docId)
            self.cacheDisplayBytes(data, for: docId, ifEpoch: epoch)
            return data
        }
    }

    private func fetchDisplayData(for docId: String) async throws -> Data {
        let response = try await client.api.getDisplayImageApiStorageDisplayDocIdGet(.init(
            path: .init(docId: docId)
        ))
        switch response {
        case .ok(let okResponse):
            let body = try okResponse.body.jpeg
            return try await Data(collecting: body, upTo: Self.maxImageBytes)
        case .notFound(let notFound):
            // The engine names why the original cannot be read (#6306); any other 404 is the plain one.
            if let body = try? notFound.body.json,
               let unreachable = OriginalUnreachable(reason: body.reason, detail: body.detail) {
                throw StorageServiceError.originalUnreachable(unreachable)
            }
            throw StorageServiceError.notFound(url: displayURL(for: docId), contentType: "application/json")
        default:
            throw StorageServiceError.unexpectedResponse
        }
    }

    /// Get original source-file bytes for a document. Memoised per-service
    /// instance so PDFKit surfaces can share one download.
    func getSourceData(_ docId: String) async throws -> Data {
        if let cached = sourceDataCache[docId] {
            return cached.data
        }
        // Concurrent callers share one request (#8285).
        return try await sourceFlights.run(docId) { [self] in
            if let cached = sourceDataCache[docId] { return cached.data }
            return try await fetchSourceData(docId)
        }
    }

    private func fetchSourceData(_ docId: String) async throws -> Data {
        logger.info("Loading source data for document: \(docId)")
        let response = try await client.api.getSourceFileApiStorageSourceDocIdGet(.init(
            path: .init(docId: docId)
        ))
        switch response {
        case .ok(let okResponse):
            let body = try okResponse.body.any
            let data = try await Data(collecting: body, upTo: Self.maxSourceBytes)
            sourceDataCache.set(CachedBytes(data), for: docId, cost: data.count)
            return data
        case .notFound:
            throw StorageServiceError.notFound(url: sourceURL(for: docId), contentType: "application/json")
        default:
            throw StorageServiceError.unexpectedResponse
        }
    }

    /// Warm the thumbnail cache for a batch of documents (#719).
    /// Fires concurrent fetches (max 6 at a time) only for uncached ids.
    /// Errors are swallowed — this is best-effort prefetch, not critical load.
    func prefetchThumbnails(_ docIds: [String]) async {
        let uncached = docIds.filter { thumbnailCache[$0] == nil }
        guard !uncached.isEmpty else { return }
        await withTaskGroup(of: Void.self) { group in
            var inFlight = 0
            for docId in uncached {
                if inFlight >= 6 {
                    await group.next()
                    inFlight -= 1
                }
                group.addTask { [weak self] in
                    guard let self else { return }
                    _ = try? await self.getThumbnail(docId)
                }
                inFlight += 1
            }
        }
    }

    /// How many times each document's images have been invalidated.
    ///
    /// Eviction alone does NOT refresh anything already on screen (Daniel,
    /// 2026-09-03: the library row kept the pre-edit picture after a
    /// background removal). `LibraryImageView` holds the decoded `Image` in
    /// its own `@State` and reloads only when its `.task(id:)` key changes —
    /// emptying a cache the view is no longer consulting changes nothing.
    /// This counter is that key's third component: bump it and every view
    /// showing that document reloads, and only those views (the
    /// one-item-in-place rule — a global token would restart every thumbnail
    /// in the folder).
    private(set) var imageCacheEpoch: [String: Int] = [:]

    /// The current epoch for `docId`; 0 until something invalidates it.
    func imageEpoch(for docId: String) -> Int { (imageCacheEpoch[docId] ?? 0) + imageGeneration }

    /// Bumped by `clearAll` (a host switch): every document's epoch moves with it, including one never invalidated, so a
    /// fetch in flight across the switch is never cached (## 1049).
    private(set) var imageGeneration = 0

    /// A flight is for one document at one epoch: a view reloading after an invalidate starts a fresh fetch instead of joining
    /// the old one and showing the old picture (## 1049).
    nonisolated static func flightKey(_ docId: String, _ epoch: Int) -> String { "\(docId)#\(epoch)" }
}

// MARK: - Cache, decoding and URLs

@MainActor extension StorageService {
    /// Evict a document's cached images — call when the user knows a
    /// thumbnail has changed (e.g., after a rebuild/reindex).
    func invalidateImageCache(for docId: String) {
        thumbnailCache.removeValue(forKey: docId)
        thumbnailPixels.removeValue(forKey: docId)
        displayCache.remove(docId)
        displayBytes.removeValue(forKey: docId)
        displayBytesOrder.removeAll { $0 == docId }
        displayPlatformImageCache.removeValue(forKey: docId)
        sourceDataCache.remove(docId)
        thumbnailCacheOrder.removeAll { $0 == docId }
        displayPlatformImageCacheOrder.removeAll { $0 == docId }
        imageCacheEpoch[docId] = (imageCacheEpoch[docId] ?? 0) + 1
        renditionService?.invalidate(documentId: docId)
    }

    /// Clear every in-memory byte/image cache, used when the app switches engine hosts.
    func clearAll() {
        // Every document's images are gone, so every epoch moves — a host
        // switch must not leave a stale picture on screen either.
        imageGeneration += 1
        thumbnailCache.removeAll()
        thumbnailPixels.removeAll()
        displayCache.removeAll()
        displayBytes.removeAll()
        displayBytesOrder.removeAll()
        displayPlatformImageCache.removeAll()
        sourceDataCache.removeAll()
        thumbnailCacheOrder.removeAll()
        displayPlatformImageCacheOrder.removeAll()
    }

    /// Decode image bytes into a SwiftUI `Image` off the main thread.
    ///
    /// `NSImage(data:)` and the underlying CGImageSource decode path both
    /// parse the full bitmap synchronously — a 2MB JPG can take 10-50 ms
    /// per image. Done on the main actor (where `LibraryImageView.task`
    /// runs), 250+ thumbnails per folder click stack up and block clicks
    /// + gestures for seconds. #605.
    ///
    /// `Task.detached` runs the decode on a background executor, then
    /// hands back a `Sendable` `Image` value. `Image(decorative:scale:)`
    /// wraps a CGImage for SwiftUI display; it's safe to construct off
    /// the main actor and the resulting `Image` can cross actor boundaries.
    /// Decode to a CGImage off-main — the bitmap parse happens detached; the
    /// caller wraps the (immutable, Sendable) CGImage in its platform type.
    nonisolated private static func decodeCGImage(from data: Data) async throws -> CGImage {
        try await Task.detached(priority: .userInitiated) {
            guard let source = CGImageSourceCreateWithData(data as CFData, nil),
                  let cgImage = CGImageSourceCreateImageAtIndex(source, 0, nil) else {
                throw StorageServiceError.invalidImageData
            }
            return cgImage
        }.value
    }

    /// A decoded bitmap as the platform's image type, at its pixel size.
    nonisolated static func platformImage(_ cgImage: CGImage) -> PlatformImage {
        #if os(macOS)
        PlatformImage(cgImage: cgImage, size: .zero)
        #else
        PlatformImage(cgImage: cgImage)
        #endif
    }

    nonisolated private static func decodeImage(from data: Data) async throws -> Image {
        try await Task.detached(priority: .userInitiated) {
            guard let source = CGImageSourceCreateWithData(data as CFData, nil),
                  let cgImage = CGImageSourceCreateImageAtIndex(source, 0, nil) else {
                throw StorageServiceError.invalidImageData
            }
            return Image(decorative: cgImage, scale: 1.0)
        }.value
    }

    // MARK: - URL Providers

    /// Transport-agnostic `fichero-res://` URLs (resolved through the generated
    /// client by the scheme adapters), so a URL handed to `AsyncImage`/WebKit/
    /// AVFoundation works over `.https`, `.uds`, and in-memory transports alike.
    /// These also back the human-readable `notFound` error strings below.

    func thumbnailURL(for docId: String) -> URL {
        StorageResourceRegistry.shared.url(for: client, kind: .thumbnail, documentId: docId)
    }

    func displayURL(for docId: String) -> URL {
        StorageResourceRegistry.shared.url(for: client, kind: .display, documentId: docId)
    }

    func sourceURL(for docId: String) -> URL {
        StorageResourceRegistry.shared.url(for: client, kind: .source, documentId: docId)
    }

    // MARK: - File Access

    /// Download the original source file
    func downloadSourceFile(_ docId: String) async throws -> URL {
        isLoading = true
        defer { isLoading = false }

        logger.info("Downloading source file for document: \(docId)")

        let response = try await client.api.getSourceFileApiStorageSourceDocIdGet(.init(
            path: .init(docId: docId)
        ))
        switch response {
        case .ok(let okResponse):
            let body = try okResponse.body.any
            let tempURL = FileManager.default.temporaryDirectory
                .appendingPathComponent(UUID().uuidString)
                .appendingPathExtension("fichero")
            FileManager.default.createFile(atPath: tempURL.path, contents: nil, attributes: nil)
            let handle = try FileHandle(forWritingTo: tempURL)
            defer { try? handle.close() }
            for try await chunk in body {
                handle.write(Data(chunk))
            }
            logger.info("Downloaded source file to: \(tempURL.path)")
            return tempURL
        case .notFound:
            throw StorageServiceError.notFound(url: sourceURL(for: docId), contentType: "application/json")
        default:
            throw StorageServiceError.unexpectedResponse
        }
    }

}

// MARK: - Error Types

// MARK: - Source file (#3726)

extension StorageService {
    /// The source file streamed to a temp path, plus the server's
    /// `Content-Disposition` (#3726). Same op as `downloadSourceFile`, but it
    /// surfaces the header — the preview cache names the file from it, and the
    /// extension is what selects the QuickLook renderer, so the caller cannot
    /// just invent a name.
    ///
    /// Non-2xx raises `SourceFileTransportError` carrying the status + raw body
    /// so the caller can surface the engine's JSON `detail` (#3206) rather than a
    /// bare status code. Bytes stream chunk-by-chunk — a scan or a large PDF is
    /// never held whole in memory.
    func fetchSourceFile(_ docId: String) async throws -> (fileURL: URL, contentDisposition: String?) {
        isLoading = true
        defer { isLoading = false }

        let response = try await client.api.getSourceFileApiStorageSourceDocIdGet(.init(
            path: .init(docId: docId)
        ))
        switch response {
        case .ok(let okResponse):
            let tempURL = FileManager.default.temporaryDirectory
                .appendingPathComponent(UUID().uuidString)
                .appendingPathExtension("fichero")
            FileManager.default.createFile(atPath: tempURL.path, contents: nil, attributes: nil)
            let handle = try FileHandle(forWritingTo: tempURL)
            defer { try? handle.close() }
            let body = try okResponse.body.any
            for try await chunk in body {
                handle.write(Data(chunk))
            }
            return (tempURL, okResponse.headers.contentDisposition)
        case .notFound(let notFound):
            // Re-encode the typed detail as the `{"detail": ...}` body the shared
            // message builder already parses, so 404 and every other status take
            // one path.
            let detail = (try? notFound.body.json.detail) ?? "Source file not available"
            let body = try? JSONSerialization.data(withJSONObject: ["detail": detail])
            throw SourceFileTransportError(statusCode: 404, body: body)
        case .unprocessableContent(let error):
            // A 422 means the request genuinely failed validation — it must surface
            // as a thrown, user-visible error, never a silent fallback. Same path as
            // 404 so the engine's detail reaches the error UI (#3206).
            let detail = (try? error.body.json)?.detail?.description ?? "Validation error"
            let body = try? JSONSerialization.data(withJSONObject: ["detail": detail])
            throw SourceFileTransportError(statusCode: 422, body: body)
        case .undocumented(let statusCode, let payload):
            var body: Data?
            if let payloadBody = payload.body {
                body = try? await Data(collecting: payloadBody, upTo: 64 * 1024)
            }
            throw SourceFileTransportError(statusCode: statusCode, body: body)
        }
    }

    // MARK: - Storage Stats

    /// Get storage statistics
    func getStats() async throws -> StorageStats {
        logger.info("Fetching storage stats")

        let response = try await client.api.storageStatsApiStorageStatsGet()

        switch response {
        case .ok(let okResponse):
            let container = try okResponse.body.json
            // Extract values from OpenAPIValueContainer
            guard let dict = container.value as? [String: Any] else {
                throw StorageServiceError.unexpectedResponse
            }
            let totalSize = (dict["total_size"] as? Int) ?? 0
            let fileCount = (dict["file_count"] as? Int) ?? 0
            let collectionCount = (dict["collection_count"] as? Int) ?? 0
            let linkedCount = (dict["linked_count"] as? Int) ?? 0
            let copiedCount = (dict["copied_count"] as? Int) ?? 0

            logger.info("Storage stats: \(totalSize) bytes, \(fileCount) files")
            return StorageStats(
                totalSize: Int64(totalSize),
                fileCount: fileCount,
                collectionCount: collectionCount,
                linkedCount: linkedCount,
                copiedCount: copiedCount
            )
        default:
            throw StorageServiceError.unexpectedResponse
        }
    }

    // MARK: - Error Handling

    /// Clear last error
    func clearError() {
        lastError = nil
    }
}

/// A non-2xx from the source-file op, carrying the status and the raw body so the
/// caller can surface the engine's JSON `detail` (#3206/#3726) instead of a bare
/// status code.
struct SourceFileTransportError: Error {
    let statusCode: Int
    let body: Data?
}

enum StorageServiceError: Error, LocalizedError {
    case invalidImageData
    case unexpectedResponse
    case notFound(url: URL, contentType: String)
    /// The page's original cannot be read, and the engine says why (#6306).
    case originalUnreachable(OriginalUnreachable)

    var errorDescription: String? {
        switch self {
        case .invalidImageData:
            return "Could not decode image data"
        case .unexpectedResponse:
            return "Unexpected response from storage service"
        case .notFound(let url, _):
            return "Storage 404 for \(url.lastPathComponent) (no thumbnail/display image generated yet)"
        case .originalUnreachable(let unreachable):
            return String(
                localized: "Original not reachable: \(unreachable.words)",
                comment: "Why a page's original is not shown; the argument is the engine's reason in words."
            )
        }
    }
}

/// Why a page's original cannot be read, as the engine's 404 says it (`media/image_reason.py`, #6306): the code, for
/// what the app offers, and the engine's words, which name a drive but never a path.
struct OriginalUnreachable: Equatable {
    let reason: String
    let words: String
}

extension OriginalUnreachable {
    /// The engine's codes for an original it cannot read; its other 404 reasons (no picture made yet) are not these.
    static let reasons: Set = ["no_recorded_file", "volume_not_mounted", "moved_or_deleted", "access_not_granted", "unreadable"]

    /// The engine may not read the original's folder: a grant of it is what helps.
    var accessIsNotGranted: Bool { reason == "access_not_granted" }
    /// The drive the original is on is not connected: no folder can be picked until it is.
    var driveIsNotConnected: Bool { reason == "volume_not_mounted" }

    /// Nil unless `reason` is one of `reasons`; the words are the detail after its first ": ".
    init?(reason: String?, detail: String) {
        guard let reason, Self.reasons.contains(reason) else { return nil }
        let words = detail.range(of: ": ").map { String(detail[$0.upperBound...]) } ?? detail
        self.init(reason: reason, words: words)
    }
}
