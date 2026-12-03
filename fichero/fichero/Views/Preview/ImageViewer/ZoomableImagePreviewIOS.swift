import FicheroAPIClient
import OSLog
import SwiftUI

#if !os(macOS)

struct ZoomableImagePreview: View {
    var url: URL?
    var documentId: String?
    var renderedImage: PlatformImage?
    /// Fired when the user steps to a sibling image in the folder image viewer.
    var onNavigateToDocument: ((String) -> Void)?
    /// API parity with the macOS variant so the shared `DocumentCanvas` call
    /// site compiles on every platform. The image editor is macOS-only, so this
    /// is unused here. (#2421)
    var isEditing: Binding<Bool>?
    /// Entry-source highlight boxes (preview-layers M1, #27). API parity with
    /// the macOS variant; drawn over the image below.
    var highlightBoxes: [[Double]] = []
    /// API parity with macOS (entry ladder, 2026-08-23). The iOS viewer opens
    /// fitted and has no swipe-axis grammar yet, so both are accepted and
    /// unused — the shared DocumentCanvas call site compiles on every
    /// platform, and the iOS ladder lands with the touch grammar pass.
    var focusRegion: [Double]?
    var onContainmentStep: ((Int) -> Bool)?

    init(
        url: URL? = nil,
        documentId: String? = nil,
        renderedImage: PlatformImage? = nil,
        onNavigateToDocument: ((String) -> Void)? = nil,
        isEditing: Binding<Bool>? = nil,
        highlightBoxes: [[Double]] = [],
        focusRegion: [Double]? = nil,
        onContainmentStep: ((Int) -> Bool)? = nil
    ) {
        self.url = url
        self.documentId = documentId
        self.renderedImage = renderedImage
        self.onNavigateToDocument = onNavigateToDocument
        self.isEditing = isEditing
        self.highlightBoxes = highlightBoxes
        self.focusRegion = focusRegion
        self.onContainmentStep = onContainmentStep
    }

    @Environment(DocumentStore.self) var documentStore
    @Environment(StorageService.self) var storageService
    @Environment(\.horizontalSizeClass) var horizontalSizeClass
    @Environment(WindowState.self) var windowState: WindowState?

    @State var scale: CGFloat = 1.0
    @State var cursorPosition: CGPoint = CGPoint(x: 0.5, y: 0.5)
    @State var imageSize: CGSize = .zero
    @State var visibleRect: CGRect = .zero
    @State var loupeMagnification: CGFloat = 3.0
    @State var loupeSize: CGFloat = 150.0
    @State var loupeEnabled: Bool = false
    @State var loupeLocked: Bool = false
    @State var imageCoordinator: ImageWithCursorTracking.Coordinator?

    /// Drives the iPhone true-full-screen presentation (#2607). Compact only.
    @State var showingFullScreen = false
    /// The document whose image is drawn. The canvas hands down the next page's id at once and its image when it has
    /// loaded; until then the spinner shows (#6559), whichever way the page was turned.
    @State var shownDocumentId: String?

    var isTurningPage: Bool {
        PageSwipe.isLoadingPage(requested: documentId, shown: shownDocumentId)
    }

    let minScale: CGFloat = 0.01
    let maxScale: CGFloat = 10.0

    var isCompact: Bool {
        horizontalSizeClass == .compact
    }

    var hasImage: Bool {
        renderedImage != nil || url != nil
    }

    /// Image/page siblings in the current folder, in display order.
    var siblingImageDocs: [Document] {
        guard documentId != nil else { return [] }
        return documentStore.currentDocuments.filter { $0.fileType == .image || $0.docType == .page }
    }

    var currentImageIndex: Int? {
        guard let documentId else { return nil }
        return siblingImageDocs.firstIndex(where: { $0.id == documentId })
    }

    var previousAction: (() -> Void)? {
        guard let onNavigateToDocument,
              let index = currentImageIndex,
              index > 0 else { return nil }
        let target = siblingImageDocs[index - 1]
        return { onNavigateToDocument(target.id) }
    }

    var nextAction: (() -> Void)? {
        guard let onNavigateToDocument,
              let index = currentImageIndex,
              index < siblingImageDocs.count - 1 else { return nil }
        let target = siblingImageDocs[index + 1]
        return { onNavigateToDocument(target.id) }
    }

    /// Document ids in the +/-`radius` window around `currentId`, excluding `currentId` itself.
    /// Static so it can be called in unit tests without a live view (#2469).
    static func preloadIds(from docs: [Document], currentId: String, radius: Int = 3) -> [String] {
        guard let index = docs.firstIndex(where: { $0.id == currentId }) else { return [] }
        let start = max(0, index - radius)
        let end = min(docs.count - 1, index + radius)
        guard start <= end else { return [] }
        return (start...end).compactMap { idx in idx == index ? nil : docs[idx].id }
    }

    var body: some View {
        body0
            // The iPhone's item pages stop paging while the picture is zoomed (`ios.item.zoom-wins-over-paging`).
            // `initial`: the page is lazy, so it can come back still zoomed with `scale` unchanged.
            .onChange(of: scale, initial: true) {
                // Written only when it changes: a pinch changes `scale` every frame.
                let zoomed = PageSwipe.isZoomedIn(scale: scale, fitScale: imageCoordinator?.calculateFitScale())
                if windowState?.compactImageZoomed != zoomed { windowState?.compactImageZoomed = zoomed }
            }
            .onDisappear { windowState?.compactImageZoomed = false }
    }

    private var body0: some View {
        VStack(spacing: 0) {
            imageArea
            // Bottom-anchored mini-toolbar (#3060 / #2670): matches the macOS
            // ReaderToolbar and every other pane bar — content above, bar below.
            Divider()
            bottomBar
        }
        .task(id: documentId) { await preloadImages() }
        // The page arrived (or the load gave up and this view goes): the spinner goes.
        .onAppear { shownDocumentId = documentId }
        .onChange(of: renderedImageID) { shownDocumentId = documentId }
        .onChange(of: url) { shownDocumentId = documentId }
        .fullScreenCover(isPresented: $showingFullScreen) { fullScreenCover }
    }

    private var imageArea: some View {
        ZStack(alignment: .bottom) {
            imageContent
            .frame(maxWidth: .infinity, maxHeight: .infinity)
            .background(Color(white: 0.88, opacity: 1.0))
            // Tap the image to go true full-screen on iPhone and iPad
            // (#2607; extended to iPad regular width for #2520).
            .contentShape(Rectangle())
            .onTapGesture {
                if hasImage {
                    showingFullScreen = true
                }
            }
            // At regular width a horizontal swipe on a fitted page turns to the previous or next image
            // (#6559, `onPageStep` above, read on the image's own scroll view); it replaced the blue prev/next
            // buttons (#2420). VoiceOver's way to the same steps, now that the buttons are gone. Its own modifier: two
            // chained accessibilityAction(named:) were ambiguous, and an inline block was too much for this body's type check.
            .modifier(PageStepAccessibilityActions(previous: previousAction, next: nextAction))
            .overlay { if isTurningPage { PageTurnSpinner() } }
    }
    }

    /// The swipe's page step; nil inside the iPhone's item pages, where the recogniser never begins.
    private var pageStep: ((Int) -> Void)? {
        if isCompact { return nil }
        return { step in turnPage(step) }
    }

    private var imageContent: some View {
        Group {
            if renderedImage != nil || url != nil {
                ImageWithCursorTracking(
                    url: url,
                    overrideImage: renderedImage,
                    scale: $scale,
                    cursorPosition: $cursorPosition,
                    imageSize: $imageSize,
                    visibleRect: $visibleRect,
                    minScale: minScale,
                    maxScale: maxScale,
                    loupeEnabled: loupeEnabled,
                    loupeLocked: loupeLocked,
                    loupeMagnification: $loupeMagnification,
                    loupeSize: $loupeSize,
                    coordinator: $imageCoordinator,
                    // Nil inside the iPhone's item pages: the recogniser never begins there.
                    onPageStep: pageStep
                )
            } else {
                ContentUnavailableView(
                    "Image Preview",
                    systemImage: "photo",
                    description: Text("The image could not be loaded.")
                )
            }
        }
    }

    private var bottomBar: some View {
        MiniToolbar {
            Spacer(minLength: 0)
            if isCompact {
                Text("\(Int(scale * 100))%")
                    .font(.caption)
                    .monospacedDigit()
                    .foregroundStyle(.secondary)

                if hasImage {
                    Button {
                        showingFullScreen = true
                    } label: {
                        Image(systemName: "arrow.up.left.and.arrow.down.right")
                    }
                    .buttonStyle(.plain)
                    .padding(.leading, 8)
                    .accessibilityIdentifier("enterFullScreenImage")
                    .accessibilityLabel("View Full Screen")
                }
            } else {
                Button(action: zoomOut) {
                    Image(systemName: "minus.magnifyingglass")
                }
                .buttonStyle(.plain)
                .help("Zoom Out")
                .accessibilityLabel("Zoom Out")

                Text("\(Int(scale * 100))%")
                    .font(.caption)
                    .monospacedDigit()
                    .frame(width: 50)

                Button(action: zoomIn) {
                    Image(systemName: "plus.magnifyingglass")
                }
                .buttonStyle(.plain)
                .help("Zoom In")
                .accessibilityLabel("Zoom In")

                Divider()
                    .frame(height: 16)

                Button(action: fitToWindow) {
                    Image(systemName: "arrow.up.left.and.arrow.down.right")
                }
                .buttonStyle(.plain)
                .help("Fit to Window")
                .accessibilityLabel("Fit to Window")

                Button(action: actualSize) {
                    Image(systemName: "1.square")
                }
                .buttonStyle(.plain)
                .help("Actual Size (100%)")
                .accessibilityLabel("Actual Size (100%)")

                // Immersive full-screen entry on iPad regular width too, not
                // just iPhone-compact. Reuses the #2607 FullScreenImagePreview
                // cover (black background, page-only, zoom) — no parallel
                // viewer (#2520; #2487 is a duplicate of this).
                if hasImage {
                    Divider()
                        .frame(height: 16)

                    Button {
                        showingFullScreen = true
                    } label: {
                        Image(systemName: "viewfinder")
                    }
                    .buttonStyle(.plain)
                    .help("View Full Screen")
                    .accessibilityIdentifier("enterFullScreenImageRegular")
                    .accessibilityLabel("View Full Screen")
                }
            }

            Spacer()
    }
    }

    /// The picture the page shows, by identity: a new render resets the spinner.
    private var renderedImageID: ObjectIdentifier? {
        renderedImage.map { ObjectIdentifier($0) }
    }

    private var fullScreenCover: some View {
        FullScreenImagePreview(url: url, renderedImage: renderedImage, onPageStep: { turnPage($0) }, isTurningPage: isTurningPage)
    }

    /// A sideways swipe's step (`PageSwipe`): -1 for the previous image in the folder, +1 for the next; at either end
    /// of the folder nothing happens.
    func turnPage(_ step: Int) {
        (step < 0 ? previousAction : nextAction)?()
    }

    // MARK: - Event Handlers

    private func preloadImages() async {
        guard let docId = documentId else { return }
        let neighbors = Self.preloadIds(from: siblingImageDocs, currentId: docId)
        guard !neighbors.isEmpty else { return }
        await storageService.prefetchDisplayImages(neighbors)
    }
}

// MARK: - Zoom actions (extension, 2026-08-23: type_body_length)
extension ZoomableImagePreview {

    func zoomIn() {
        imageCoordinator?.markManualZoom()
        withAnimation(.easeInOut(duration: 0.2)) {
            scale = min(scale * 1.25, maxScale)
        }
    }

    func zoomOut() {
        imageCoordinator?.markManualZoom()
        withAnimation(.easeInOut(duration: 0.2)) {
            // Not past the fitted size, as a pinch can't go (#6559).
            let floor = PageSwipe.minimumZoom(fitScale: imageCoordinator?.calculateFitScale(), minScale: minScale)
            scale = max(scale / 1.25, floor)
        }
    }

    func fitToWindow() {
        // Fit hands the zoom back to the automatic policy, so a later pane
        // resize keeps the image fitted (#4279).
        imageCoordinator?.resetZoomOwnershipForNewItem()
        if let fitScale = imageCoordinator?.calculateFitScale() {
            // Applied here: with the automatic fit owning the zoom again, the binding no longer drives it.
            imageCoordinator?.scrollView?.zoomScale = fitScale
            scale = fitScale
            imageCoordinator?.noteAutoFitApplied()
            DispatchQueue.main.async {
                imageCoordinator?.centerContent()
            }
        }
    }

    func actualSize() {
        imageCoordinator?.markManualZoom()
        scale = 1.0
        DispatchQueue.main.async {
            imageCoordinator?.centerContent()
        }
    }
}

#endif

/// VoiceOver's Previous image and Next image actions on the Source picture (#6559, #2420).
private struct PageStepAccessibilityActions: ViewModifier {
    let previous: (() -> Void)?
    let next: (() -> Void)?

    func body(content: Content) -> some View {
        content.accessibilityActions {
            Button { previous?() } label: { Text("Previous image") }
            Button { next?() } label: { Text("Next image") }
        }
    }
}
