import FicheroAPIClient
import SwiftUI

struct StorageDisplayImageCanvas: View {
    let documentId: String
    var onNavigateToDocument: ((String) -> Void)?
    var isEditing: Binding<Bool>?
    var highlightBoxes: [[Double]] = []
    var focusRegion: [Double]?
    var onContainmentStep: ((Int) -> Bool)?

    @Environment(StorageService.self) private var storageService
    /// Optional: hosts without a store (isolated previews) skip the
    /// grant-prompt path; the degraded-thumbnail capsule still renders.
    @Environment(DocumentStore.self) var documentStore: DocumentStore?
    @Environment(WindowState.self) var windowState: WindowState?
    @Environment(RenditionService.self) private var renditionService: RenditionService?
    @State private var image: PlatformImage?
    /// The rendition whose pixels `image` holds, when the preferred-first
    /// path won — handed down so the preview does NOT re-fetch them.
    @State private var renderedRenditionId: String?
    @State var loadError: Error?
    /// Set with `loadError` when the original is refused for its folder (#7038): the words and the Grant Access button.
    @State var folderAccess: SourceFolderAccess?
    /// Monotonic token: each load claims a generation and only the latest may
    /// publish. Guards the rapid page-flip race — an older page's slower fetch
    /// must not land AFTER the current page's image and replace it.
    @State private var loadGeneration = 0

    /// The pixels the live Source view draws: the display image, else the grid's cached thumbnail (#7101).
    private var shownImage: PlatformImage? {
        image ?? storageService.cachedThumbnailPixels(for: documentId)
    }

    /// The engine's reason the original cannot be read, said on the stand-in thumbnail (#6306).
    private var unreachableWords: String? {
        guard let loadError, case StorageServiceError.originalUnreachable = loadError else { return nil }
        return loadError.localizedDescription
    }

    private var mounted: DocumentCanvas.SourceFrame {
        DocumentCanvas.sourceFrame(hasFullImage: image != nil, hasThumbnail: shownImage != nil, failed: loadError != nil)
    }

    var body: some View {
        VStack(spacing: 0) {
            interimContent
            // The reader toolbar mounts inside ZoomableImagePreview, which needs pixels: without them the bar
            // "flipped in" when the image arrived (Daniel, 2026-08-23). An inert ReaderToolbar of identical geometry
            // holds the bottom edge until then. A cached thumbnail is pixels: the real bar is up (#7101).
            if mounted.showsStandInBar {
                Divider()
                // Quiet style: the placeholder holds the same bottom edge the live quiet bar occupies.
                ReaderToolbar(
                    style: .quiet,
                    pageNav: nil,
                    scalePercent: 100,
                    zoomIn: {}, zoomOut: {}, fitToWindow: {}, actualSize: {}
                )
                .disabled(true)
            }
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        // Cross-fade the branch swap as the first pixels replace the skeleton.
        .animation(FrameAnimation.crossfade, value: shownImage == nil)
        .task(id: documentId) { await loadImage() }
    }

    @ViewBuilder
    private var interimContent: some View {
        ZStack {
            switch mounted {
            case .live(let sayingUnavailable):
                // The whole Source view over whatever pixels are in hand (#7101): with only the thumbnail (#4583:
                // shown at once, the display image replacing it in place) the toolbar, the overlays, drawn in
                // the page's own normalized frame, and Edit Segments all work.
                DocumentCanvas(
                    content: .imageRendered(
                        image: shownImage,
                        documentId: documentId,
                        renditionId: image == nil ? nil : renderedRenditionId
                    ),
                    onNavigateToDocument: onNavigateToDocument,
                    isEditing: isEditing,
                    highlightBoxes: highlightBoxes,
                    focusRegion: focusRegion,
                    onContainmentStep: onContainmentStep
                )
                // Degrade to the THUMBNAIL, not a dead pane (user, 2026-08-20: "just load the thumbnail, and if you
                // can't find the original, flag it briefly — the user can keep working"): a compact banner with the
                // retry, at the TOP, because the pane's mini toolbar owns the bottom edge.
                .overlay(alignment: .top) {
                    if sayingUnavailable, let loadError {
                        HStack(spacing: 8) {
                            Image(systemName: "exclamationmark.triangle")
                            Text(folderAccess?.message ?? unreachableWords
                                 ?? String(localized: "Showing thumbnail — original unavailable"))
                                .font(.caption)
                            failureButtons.controlSize(.small)
                        }
                        .padding(.horizontal, 12)
                        .padding(.vertical, 6)
                        .background(.regularMaterial, in: Capsule())
                        .padding(.top, 10)
                        .help(loadError.localizedDescription)
                    }
                }
                // The stand-in is the small copy, marked on the preview only, never on the grid's own tiles (#6306).
                .overlay(alignment: .topTrailing) {
                    if mounted.marksSmallCopy {
                        Text("Small copy", comment: "Badge on a preview: the thumbnail stands in for an unreadable original.")
                            .font(.caption2.weight(.medium))
                            .padding(.horizontal, 6)
                            .padding(.vertical, 2)
                            .background(.regularMaterial, in: Capsule())
                            .padding(.top, 44)
                            .padding(.trailing, 10)
                            .accessibilityIdentifier("preview.smallCopy")
                    }
                }
            case .failed:
                // No fallback pixels at all: surface the failure with a
                // message + Retry instead of a mute icon (#3210).
                ContentUnavailableView {
                    Label("Couldn't load image", systemImage: "photo")
                } description: {
                    Text(folderAccess?.message ?? loadError?.localizedDescription ?? "")
                } actions: {
                    failureButtons
                }
            case .skeleton:
                // ★ EVERY FRAME PERFECT (#3616): a sized skeleton, not a bare spinner, so the page cross-fades in.
                SkeletonPlaceholder()
            }
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
    }

    func loadImage() async {
        // ★ EVERY FRAME PERFECT (#18/#113 page-turn flash): do NOT nil the
        // current image while the next page loads. Nil-first meant every page
        // flip dropped to the white skeleton for the fetch+decode window; the
        // previous page now stays up and the new one replaces it in place
        // (instant on a cache/prefetch hit). The skeleton still shows on
        // FIRST load, when there is nothing older to hold.
        loadGeneration += 1
        let claimed = loadGeneration
        loadError = nil
        folderAccess = nil
        // Bounded retry (2026-09-02, search-results 404): the storage
        // endpoints GENERATE a missing rendition on request, but shed a
        // transient 404 when the generation semaphore is saturated — the
        // normal state right after an import, and exactly when search
        // results show fresh documents. Two quiet retries with backoff
        // absorb the shed; a real failure still surfaces, once.
        for attempt in 0 ..< 3 {
            do {
                try await loadImageOnce(claimed: claimed)
                return
            } catch {
                guard claimed == loadGeneration else { return }
                if attempt < 2, Self.isTransientStorageMiss(error) {
                    try? await Task.sleep(for: .milliseconds(600 * (attempt + 1)))
                    continue
                }
                // A failed load must not silently keep showing the WRONG page.
                image = nil
                loadError = error
                folderAccess = SourceFolderAccess(error: error, sourcePath: sourcePath)
                promptForSourceAccessIfMissing()
                return
            }
        }
    }

    /// A shed 404 from the storage endpoints ("no thumbnail/display image
    /// generated yet") — worth a quiet retry; anything else is not.
    static func isTransientStorageMiss(_ error: Error) -> Bool {
        // The engine said why the original cannot be read (#6306): asking again changes nothing.
        if case StorageServiceError.originalUnreachable = error { return false }
        let text = String(describing: error).lowercased()
        return text.contains("404") || text.contains("not found")
            || text.contains("no thumbnail")
    }

    private func loadImageOnce(claimed: Int) async throws {
        do {
            // PREFERRED RENDITION FIRST (Daniel, 2026-08-24: "it should just
            // load background removed"): a sibling step used to fetch the
            // base display image, show it, and THEN the preview fetched the
            // sticky rendition and swapped again — three images per swipe.
            // Resolve the preference before any pixel fetch; the base
            // display is now the FALLBACK, not a step.
            if let renditionService {
                _ = await renditionService.load(documentId: documentId)
                let displayable = renditionService.displayable(documentId: documentId)
                // Rendition flip (sticky preference) is macOS-only today; iOS
                // always takes the engine's primary via the base display path,
                // so the whole preferred-fetch branch compiles out there — the
                // iOS build's `preferred = 0` constant made it provably dead
                // and Xcode 27 said so ("will never be executed").
                #if os(macOS)
                let sticky = EngineConfig.defaults.string(
                    forKey: ZoomableImagePreview.stickyRenditionRoleKey
                )
                let preferred = preferredRenditionIndex(in: displayable, stickyRole: sticky)
                // Index 0 is the engine's primary — the base display image
                // serves that (cheaper, cached). Only a preferred FLIP
                // target is worth the rendition fetch here.
                if preferred != 0, displayable.indices.contains(preferred) {
                    let target = displayable[preferred]
                    let data = try await renditionService.contentData(
                        documentId: documentId, renditionId: target.id
                    )
                    if let loaded = PlatformImage(data: data) {
                        guard claimed == loadGeneration else { return }
                        image = loaded
                        renderedRenditionId = target.id
                        InteractionProfile.end(.siblingStepToImage, detail: documentId)
                        return
                    }
                }
                #else
                _ = displayable
                #endif
            }
            let loaded = try await storageService.getDisplayPlatformImage(documentId)
            guard claimed == loadGeneration else { return }  // a newer flip won
            image = loaded
            renderedRenditionId = nil
            InteractionProfile.end(.siblingStepToImage, detail: documentId)
        } catch {
            // The retry loop in loadImage owns failure handling.
            throw error
        }
    }
}

#Preview("Loading") {
    StorageDisplayImageCanvas(documentId: "preview-doc")
        .environment(StorageService(ficheroClient: FicheroClient(libraryPath: nil)))
        .frame(width: 400, height: 300)
}
