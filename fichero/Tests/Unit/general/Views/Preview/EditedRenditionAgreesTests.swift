import CoreGraphics
@testable import Fichero
import FicheroAPIClient
import ImageIO
import UniformTypeIdentifiers
import XCTest

/// Owner bug (2026-11-28): after editing an image its thumbnail showed the edit and the Preview showed the image
/// unchanged. The engine cuts the thumbnail from the edit chain's head (`db/storage.ensure_thumbnail`, keyed by the
/// chain's `updated_at`); the Preview showed a rendition chosen and cached in the app under an id that never changed
/// (`edit:edited:<doc>`), refreshed only by the callers that remembered to clear `RenditionService` too (the Source
/// pane's Enhance cleared the storage caches alone), and a sticky role outranked the page's own edits.
///
/// Runs the REAL `StorageService` and `RenditionService` against an engine stub that answers the routes the canvas
/// reads. The thumbnail's rendition is the chain head at the engine's chain version; the Preview's is the one
/// `preferredRenditionIndex` lands on.
@MainActor
final class EditedRenditionAgreesTests: XCTestCase {
    private final class Engine: URLProtocol {
        nonisolated(unsafe) static var version = "2026-11-28T10:00:00Z"
        nonisolated(unsafe) static var pngs: [String: Data] = [:]
        private static let lock = NSLock()

        // swiftlint:disable:next static_over_final_class
        override class func canInit(with request: URLRequest) -> Bool {
            request.url?.host == "edited.agrees.test"
        }
        // swiftlint:disable:next static_over_final_class
        override class func canonicalRequest(for request: URLRequest) -> URLRequest { request }

        override func startLoading() {
            let parts = (request.url?.path ?? "").split(separator: "/").map(String.init)
            let (body, type) = Self.lock.withLock { Self.answer(parts) }
            let response = HTTPURLResponse(
                url: request.url!, statusCode: 200, httpVersion: nil, headerFields: ["Content-Type": type]
            )!
            client?.urlProtocol(self, didReceive: response, cacheStoragePolicy: .notAllowed)
            client?.urlProtocol(self, didLoad: body)
            client?.urlProtocolDidFinishLoading(self)
        }

        override func stopLoading() {}

        private static func answer(_ parts: [String]) -> (Data, String) {
            if parts.count == 4, parts[1] == "documents", parts[3] == "renditions" {
                let id = parts[2]
                let json = """
                {"count":2,"items":[
                 {"id":"\(id)-o","document_id":"\(id)","role":"original","path":"o.png","is_primary":true},
                 {"id":"\(id)-bg","document_id":"\(id)","role":"background_removed","path":"bg.png"}]}
                """
                return (Data(json.utf8), "application/json")
            }
            if parts.count == 4, parts[1] == "images", parts[3] == "edits" {
                let json = #"{"document_id":"\#(parts[2])","operations":[{"op":"enhance","params":{}}],"updated_at":"\#(version)"}"#
                return (Data(json.utf8), "application/json")
            }
            // `/api/images/{id}/preview?apply_edits=true`: the chain's pixels at this version.
            return (pngs[version] ?? Data(), "image/png")
        }
    }

    private var storage: StorageService!
    private var renditions: RenditionService!
    private var client: FicheroClient!

    override func setUp() {
        super.setUp()
        // The reader parked on background-removed: before the fix this outranked the page's own edits.
        EngineConfig.defaults.set("background_removed", forKey: ZoomableImagePreview.stickyRenditionRoleKey)
        Engine.version = "2026-11-28T10:00:00Z"
        Engine.pngs = ["2026-11-28T10:00:00Z": Self.png(side: 8), "2026-11-28T10:05:00Z": Self.png(side: 9)]
        let configuration = URLSessionConfiguration.ephemeral
        configuration.protocolClasses = [Engine.self]
        client = FicheroClient(
            baseURL: URL(string: "https://edited.agrees.test")!,
            libraryPath: "/tmp/edited-agrees.fichero",
            session: URLSession(configuration: configuration)
        )
        storage = StorageService(ficheroClient: client)
        renditions = RenditionService(ficheroClient: client, clearedWith: storage)  // as LibraryManager makes it
    }

    override func tearDown() {
        EngineConfig.defaults.removeObject(forKey: ZoomableImagePreview.stickyRenditionRoleKey)
        super.tearDown()
    }

    private static func png(side: Int) -> Data {
        let context = CGContext(
            data: nil, width: side, height: side, bitsPerComponent: 8, bytesPerRow: 0,
            space: CGColorSpaceCreateDeviceRGB(), bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue
        )!
        let out = NSMutableData()
        let dest = CGImageDestinationCreateWithData(out, UTType.png.identifier as CFString, 1, nil)!
        CGImageDestinationAddImage(dest, context.makeImage()!, nil)
        CGImageDestinationFinalize(dest)
        return out as Data
    }

    /// The rendition the engine's thumbnail is cut from: the chain's head at the chain's version.
    private func thumbnailRenditionId(_ doc: String) -> String {
        let date = ISO8601DateFormatter().date(from: Engine.version)
        return DocumentRendition.editStateId(
            role: DocumentRendition.editedRole, documentId: doc, version: DocumentRendition.chainVersion(date)
        )
    }

    /// The rendition the Preview lands on, and its bytes, as `DocumentCanvas.loadImageOnce` picks them.
    private func previewRendition(_ doc: String, service: RenditionService) async throws -> (String, Data) {
        await service.load(documentId: doc)
        let shown = service.displayable(documentId: doc)
        let sticky = EngineConfig.defaults.string(forKey: ZoomableImagePreview.stickyRenditionRoleKey)
        let target = shown[preferredRenditionIndex(in: shown, stickyRole: sticky)]
        return (target.id, try await service.contentData(documentId: doc, renditionId: target.id))
    }

    func testThePreviewShowsTheThumbnailsRenditionAfterAnEditAndAfterReopening() async throws {
        let (before, _) = try await previewRendition("p1", service: renditions)
        XCTAssertEqual(before, thumbnailRenditionId("p1"), "a page with edits opens on them, whatever kind is sticky")

        // An edit through a door that clears only the storage caches (the Source pane's Enhance, the window's Undo).
        Engine.version = "2026-11-28T10:05:00Z"
        storage.invalidateImageCache(for: "p1")

        let (after, bytes) = try await previewRendition("p1", service: renditions)
        XCTAssertEqual(after, thumbnailRenditionId("p1"), "the Preview shows the thumbnail's rendition after the edit")
        XCTAssertNotEqual(after, before, "a new chain version is a new rendition id, so no cached bytes stand in for it")
        XCTAssertEqual(bytes, Engine.pngs["2026-11-28T10:05:00Z"], "and its pixels are the edited chain's")

        // Reopening: a fresh service (a new window, a relaunch) lands on the same rendition.
        let (reopened, _) = try await previewRendition("p1", service: RenditionService(ficheroClient: client))
        XCTAssertEqual(reopened, thumbnailRenditionId("p1"), "and after reopening")
    }
}
