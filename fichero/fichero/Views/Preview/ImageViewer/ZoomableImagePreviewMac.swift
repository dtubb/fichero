#if canImport(AppKit)
import AppKit
#endif
import FicheroAPIClient
import OSLog
import SwiftUI
import UniformTypeIdentifiers

#if os(macOS)

// MARK: - Zoomable Image Preview (with controls and magnifier)

struct ZoomableImagePreview: View {
    /// Local file URL. Required for the plain-preview path; ignored when
    /// `renderedImage` is provided (editor / backend-rendered preview mode).
    var url: URL?
    var documentId: String?
    /// Backend-rendered NSImage (editor mode). When non-nil, takes precedence
    /// over `url` for display — the URL is still used as a stable identity key
    /// but image data comes from this override (#1402).
    var renderedImage: NSImage?
    /// The rendition `renderedImage`'s pixels already ARE (preferred-first
    /// canvas path, 2026-08-24) — loadRenditions lands here without a fetch.
    var renderedRenditionId: String?
    /// Optional callback fired when the user steps to a sibling image. macOS
    /// relies on the window-level sibling navigation (#593); the parameter is
    /// kept for API parity with the iOS overlay buttons (#2420).
    var onNavigateToDocument: ((String) -> Void)?
    /// Drives the host's view↔edit toggle from the unified reader toolbar's edit
    /// button. `nil` greys the edit tool out (e.g. a context without an editor).
    /// Threading it here removes the floating edit toggle that used to overlap
    /// the split control (#2421).
    var isEditing: Binding<Bool>?
    /// Entry-source highlight: normalized `[x,y,w,h]` boxes drawn with the
    /// saved-region layer (preview-layers M1, #27). Display-only.
    var highlightBoxes: [[Double]] = []
    /// Entry ladder (2026-08-23, "we should only show the bounding box"):
    /// when set, the image OPENS zoomed to this normalized rect instead of
    /// fit-to-window.
    var focusRegion: [Double]?
    /// Entry ladder: the host's containment step (region → page → spread).
    /// Vertical swipes/arrows call this FIRST; a `true` return consumes the
    /// step, `false` falls through to the rendition flip — so on an entry the
    /// vertical axis walks the containment ladder, on a plain page it keeps
    /// flipping renditions.
    var onContainmentStep: ((Int) -> Bool)?

    init(
        url: URL? = nil,
        documentId: String? = nil,
        renderedImage: NSImage? = nil,
        renderedRenditionId: String? = nil,
        onNavigateToDocument: ((String) -> Void)? = nil,
        isEditing: Binding<Bool>? = nil,
        highlightBoxes: [[Double]] = [],
        focusRegion: [Double]? = nil,
        onContainmentStep: ((Int) -> Bool)? = nil
    ) {
        self.url = url
        self.documentId = documentId
        self.renderedImage = renderedImage
        self.renderedRenditionId = renderedRenditionId
        self.onNavigateToDocument = onNavigateToDocument
        self.isEditing = isEditing
        self.highlightBoxes = highlightBoxes
        self.focusRegion = focusRegion
        self.onContainmentStep = onContainmentStep
    }

    /// One vertical step: the containment ladder when the host provides one,
    /// the rendition flip otherwise.
    private func verticalStep(_ step: Int) {
        if let onContainmentStep, onContainmentStep(step) { return }
        // Say WHY nothing happened (Daniel, 2026-09-02: "up/down swipe not
        // working") — on a page with one rendition the axis has nowhere to
        // go, and a silent no-op is indistinguishable from a broken gesture.
        guard renditions.count > 1 else {
            Self.logger.info(
                "verticalStep ignored: page has \(renditions.count) rendition(s)"
            )
            return
        }
        flipRendition(to: renditionIndex + step)
    }

    static let logger = Logger(subsystem: "app.fichero.fichero", category: "ZoomableImagePreview")
    /// The segment editor's tool keys (Knife, Marker, Order, Brush, Paintbrush, Expand Vertically V, Expand Horizontally H,
    /// the brushes' `[` `]`).
    static let segmentToolKeys: Set<KeyEquivalent> = ["k", "m", "o", "b", "p", "v", "h", "[", "]"]

    /// Document ids in the +/-`radius` window around `currentId`, excluding `currentId` itself.
    /// Static so it can be called in unit tests without a live view (#2469).
    static func preloadIds(from docs: [Document], currentId: String, radius: Int = 3) -> [String] {
        guard let index = docs.firstIndex(where: { $0.id == currentId }) else { return [] }
        let start = max(0, index - radius)
        let end = min(docs.count - 1, index + radius)
        guard start <= end else { return [] }
        return (start...end).compactMap { idx in idx == index ? nil : docs[idx].id }
    }

    // These settings persist across image changes using AppStorage
    // The magnifier and loupe switches belong to THIS pane only (#5015): two Previews used to share one flag.
    @PaneOnlyStorage("imagePreview.magnifierEnabled", remembers: true) var magnifierEnabled = false
    @PaneOnlyStorage("imagePreview.loupeEnabled", remembers: true) var loupeEnabled = false
    @AppStorage("imagePreview.loupeMagnification") var loupeMagnification: Double = 3.0
    @AppStorage("imagePreview.loupeSize") var loupeSize: Double = 150.0
    @AppStorage("imagePreview.panelMagnification") var panelMagnification: Double = 4.0
    @AppStorage("imagePreview.panelHeight") var panelHeight: Double = 120.0
    /// Where the person put the magnifier strip, each pane's own choice only
    /// (`magnifier.strip-placement-is-the-persons`); no shared value, so a new pane starts on Automatic.
    @AppStorage(MagnifierStrip.placementMapKey) var magnifierStripPlacements = "{}"
    @Environment(\.paneLeafId) var paneLeafId
    @PaneOnlyStorage("imagePreview.magnifierLocked") var magnifierLocked = false
    @PaneOnlyStorage("imagePreview.loupeLocked") var loupeLocked = false

    @Environment(StorageService.self) var storageService
    @Environment(AnnotationStore.self) var annotationStore: AnnotationStore
    /// Optional so previews / hosts without the service stay safe; the text-box
    /// toggle simply loads nothing without it.
    @Environment(ArtifactService.self) var artifactService: ArtifactService?
    /// The segments seam (#4954, `source.app.overlays-draw-from-the-seam`). Optional
    /// for the same reason as `artifactService`: a preview or a host without the
    /// library environment must not trap, it simply draws from the artifact path.
    @Environment(SegmentService.self) var segmentService: SegmentService?
    /// The page's reading orders, for the Order tool's one call (`segment-editor.order-by-clicking`).
    @Environment(ReadingOrderService.self) var readingOrderService: ReadingOrderService?
    /// ⌘Z for region edits (`source.editor.system-undo`, #4941). The system undo manager
    /// the window provides, and the action store whose service asks the engine to invert
    /// an audited row. Both optional: a host without them simply offers no undo.
    @Environment(WindowSteps.self) var windowSteps: WindowSteps?
    @Environment(ActionStore.self) var actionStore: ActionStore?
    /// Optional so previews / hosts without the service stay safe; the
    /// rendition control simply stays hidden without it.
    @Environment(RenditionService.self) var renditionService: RenditionService?
    /// Optional for the same reason; without it the page arrows hide and
    /// sibling stepping stays swipe-only.
    @Environment(DocumentStore.self) var documentStore: DocumentStore?
    /// The library's transcription family, for the inline words (#5438).
    @Environment(TranscriptionFontStore.self) var transcriptionFont: TranscriptionFontStore?
    /// Optional: geometry reloads when a run finishes (2026-08-25 — a fresh
    /// Detect Regions run wrote 52 good boxes and the overlay kept showing
    /// the stale ones until the document was switched). This is the
    /// CLIENT-TRACKED-execution signal; `artifactEntityRevision` below
    /// (#4890) is the OTHER signal, for runs this observer never sees, e.g.
    /// Kraken's auto-run-at-import.
    @Environment(WorkflowExecutionObserver.self) var executionObserver: WorkflowExecutionObserver?
    /// Optional: per-window ephemeral marquee seam (2026-08-29). Previews and
    /// hosts without a WindowState simply have no marquee surface.
    @Environment(WindowState.self) var windowState: WindowState?

    // Bounding-box annotation state (#2458). `isDrawingRegion` arms the overlay
    // drag; `pendingAnnotationTool` carries the tool kind into the saved box.
    @State var isDrawingRegion = false
    /// The note being typed/edited INLINE at its anchor (Daniel, 2026-09-04:
    /// no popover). Set by the canvas's save path and by tapping a note mark;
    /// cleared when the inline field commits or cancels.
    @State var inlineNoteEditingId: String?
    @State var pendingAnnotationTool: ReaderAnnotationTool = .highlight

    /// The pane head's chrome seam (Daniel, 2026-08-29): paging + renditions
    /// publish here so the head renders them. Optional — headless hosts skip.
    @Environment(PreviewPaneChrome.self) var paneChrome: PreviewPaneChrome?
    // A SECONDARY preview pane (a workspace's second preview, e.g. Compare) must not co-publish
    // the window-scoped \.imageZoomActions / \.previewSelectAll keys — one publisher per key, or
    // the scene loops (spec panes.instance-safe). The applied-workspace renderer sets this for
    // every duplicate leaf (PaneSpec.paneNodeView).
    @Environment(\.isSecondarySplitPane) private var isSecondarySplitPane

    /// Cursor feedback for the armed markup tool (Daniel, 2026-08-30).
    @State var hoveringCanvas = false

    /// The loupe the tracking view actually shows. #5022: only the explicit toggle;
    /// a bare modifier (⌥) never turns a tool on.
    var loupeIsOn: Bool { loupeEnabled }

    // OCR text-box overlay (#4309): the transcription pass's word/line boxes
    // rendered over the page image, fetched from the artifact API on demand.
    // The loader lives in OCRGeometryOverlay.swift to keep this body lean.
    /// ON by default (#4418). Apple Vision is wrong on roughly two characters
    /// in five of this material and cannot be tuned better (#4497), so the
    /// boxes are how a reader sees WHICH two — a page with no boxes over half
    /// its text is a page the transcription never read. Shipping that
    /// default-off left a switch nobody would find, which the standing rule
    /// calls worse than absent.
    /// PER PANE ONLY (#5504): each pane remembers its own choice, so a split can
    /// show boxes on one side only, and a pane with no saved choice starts ON. It
    /// used to start from the app-wide key, which a removed toggle had left off,
    /// so every new pane drew a bare image.
    @PaneOnlyStorage("imagePreview.ocrBoxesEnabled") var ocrBoxesEnabled = true
    /// Annotation overlays show/hide (what-to-show menu, 2026-08-30). ON by
    /// default (Daniel, 2026-08-31): his container had this key stuck at 0,
    /// so every mark the markup row drew saved correctly and then rendered
    /// invisible — indistinguishable from markup that doesn't work. The
    /// dead-simple-UX rule settles it: the feature is on.
    @PaneStorage("preview.annotationsEnabled") var annotationsEnabled = true
    /// Saved region marks show/hide (2026-08-31) — the untyped/legacy boxes
    /// in the mark layer, as distinct from the typed markup kinds. Separate
    /// from `annotationsEnabled` because "hide my highlights" and "hide the
    /// region grid" are different questions.
    @PaneStorage("preview.regionsEnabled") var regionsEnabled = true
    /// Show Lines: the line segments (`SegmentHierarchy.shows`); Show Regions draws the region segments too.
    @PaneStorage("preview.linesEnabled") var linesEnabled = true
    /// Draw each recognised word's text inside its box (2026-08-31). The
    /// display lives in `OCRGeometryOverlay`, which reads the same key.
    @PaneStorage("imagePreview.inlineTextEnabled") var inlineTextEnabled = false
    /// "Show Order Numbers" (Display menu, #6482): the reading number on each line's box. Off by default.
    @PaneStorage("imagePreview.showOrderNumbers") var showOrderNumbers = false
    /// "Show Bounding Box": every segment rectangle. A NEW pane-only key, on by default: the old
    /// `imagePreview.showBoundingBoxes` meant only the box beside a polygon, and a stored off there would blank
    /// every page of plain boxes (#5504's failure).
    @PaneOnlyStorage("imagePreview.showSegmentRectangles") var showBoundingBoxes = true
    /// "Show Baselines": the baseline under each line's writing (`DocumentOverlay.show`). On, as before; per pane.
    @PaneStorage("preview.baselinesEnabled") var baselinesEnabled = true
    /// "Show Selection": the page's highlight of what is selected, the Reader's selection included. On, as before; per pane.
    @PaneStorage("preview.selectionEnabled") var selectionEnabled = true
    /// "Shade by Reading Order": each line's strength along its region; off, every line is full strength. Per pane, applied
    /// at draw time (`Tone.shaded`), so the page redraws at once.
    @PaneOnlyStorage("imagePreview.shadeByReadingOrder") var shadeByOrder = true
    /// The image layer (ruled 2026-09-27, Q2). On by default: a page with its picture hidden
    /// is a deliberate view, never where a person should land by accident.
    /// The SOURCE's own setting (#6657, `SourceViewSettings`), else the pane's workspace
    /// (`panePreviewLayers`), else on. The old app-wide key is not read: it kept a stale off.
    @State var imageVisible = true
    /// What the bar's Filter finds on this page; the matching lines are highlighted (`PageFind`).
    @State var pageFindQuery = ""
    @Environment(\.panePreviewLayers) var panePreviewLayers
    @State var ocrGeometry: OCRGeometry?
    /// The page's segments' boxes in the shown rendition's pixels (#6420), for the rendition named by `id`.
    @State var renditionBoxes: (id: String, answer: SegmentBoxesOnRendition)?
    @State var mappedGeometryCache: OCRGeometry?
    /// The Source bar's filter (#7102), the Segments pane's rule, and what it leaves on this page; nil while it is off.
    @State var sourceFilter = SegmentsFilter()
    @State var sourceFilterResult: SegmentsFilter.Result?
    @State var sourceFilterOptions = SegmentsFilter.Options()
    @State var sourceFilterTotal = 0
    /// THIS pane's region selection (#5020): never another pane's. The window's focus points at it
    /// once the pane is used (`WindowState.focusedRegionSelection`).
    @State var regionSelection = RegionSelection()
    /// WHICH artifact the displayed geometry came from (2026-08-29, regions
    /// as first-class): the curation verbs — move / delete / add / combine —
    /// must address the artifact whose boxes are on screen, so the id rides
    /// with the boxes instead of being re-guessed at commit time.
    @State var ocrGeometryArtifactId: String?
    /// What a selection of the shown boxes is scoped to: `ocrGeometryArtifactId`, or the shown pass
    /// when it has no artifact (an imported page, #5152). Selecting and highlighting use this; the
    /// edit verbs keep the real artifact id above.
    @State var ocrGeometrySelectionScope: String?
    /// The pass the shown boxes came from, with or without an artifact: where a drawing is sent (#6412).
    @State var ocrGeometryPassId: String?
    /// The boxes drawn are the last good read, kept after a reload failed (`source.app.overlays-keep-on-failed-reload`).
    @State var ocrGeometryStale = false
    /// The document the drawn boxes were read for: a failed read keeps them only on that same page.
    @State var ocrGeometryDocumentId: String?
    /// Rubber-band add mode: drags draw EPHEMERAL marquees (per-window seam
    /// `WindowState.previewMarquees`) — nothing persists until the user
    /// promotes them to regions or runs a workflow scoped to the crops.
    @State var isAddingRegion = false
    /// AppKit → region-layer pointer seam (2026-09-01): the image view's
    /// clicks and drags, normalized to image space, so the SwiftUI region
    /// layer never has to own a gesture (which starved the scroll view).
    @State var pointerFeed = PreviewPointerFeed()

    // Renditions of the current page (2026-08-20 bbox review). `renditions`
    // arrives in ENGINE order — primary first, then role preference — so this
    // view never re-sorts; doing so would recreate the disagreement about
    // what "next" means that ordering server-side exists to prevent.
    @State var renditions: [DocumentRendition] = []
    @State var renditionIndex: Int = 0
    /// The flipped-to rendition's pixels. MUST outrank `renderedImage` in the
    /// override chain: the flip used to write `image`, which rendered-mode
    /// ignores — the engine served each rendition's distinct bytes (200s in
    /// the log) and the view kept showing the display JPEG, reading as "no
    /// difference between original, enhanced, and background removed"
    /// (Daniel, 2026-08-21). Cleared on document change.
    @State var renditionOverrideImage: NSImage?
    /// The SVG markup of the rendition on screen, when the flip has landed on
    /// an AI redraw (Daniel, 2026-09-04). Non-nil replaces the image canvas
    /// with `WebContentCanvas` — a redraw's bytes are text, not pixels.
    @State var svgRenditionMarkup: String?
    /// Why an SVG rendition could not be shown. A malformed or missing redraw
    /// says so on the canvas; it never leaves the previous page's pixels up
    /// pretending the flip worked.
    @State var svgRenditionError: String?

    @State var scale: CGFloat = 1.0
    /// S6 (Daniel, 2026-08-23): a sibling step resets to FIT-ALL — a tall
    /// item must not arrive overflowing at the previous item's scale. Armed
    /// on document change, consumed when the new image lands.
    @State var pendingFitOnNextImage = false
    @State var minScale: CGFloat = 0.01
    @State var maxScale: CGFloat = 10.0
    @State var cursorPosition: CGPoint = CGPoint(x: 0.5, y: 0.5)  // Current cursor position over image
    @State var lockedPosition: CGPoint = CGPoint(x: 0.5, y: 0.5)  // Position when locked
    @State var imageSize: CGSize = .zero
    @State var image: NSImage?
    /// Visible window + drawn image rect, measured together by the scroll
    /// coordinator (2026-08-20 bbox review, D3). Overlays frame to
    /// `drawnFrame`, never the whole pane — at fit-with-letterbox a
    /// pane-spanning overlay drew normalized boxes into the gray margins
    /// below the image (2026-08-12 bbox repro) — and map through `visible`.
    /// One value because the two are only correct together.
    @State var geometry: PreviewImageGeometry = .unmeasured
    @State var imageCoordinator: ImageWithCursorTracking.Coordinator?
    // Full-resolution source image fetched lazily when zoom exceeds 1.5× (#2427).
    @State var highResImage: NSImage?
    @State var isLoadingHighRes = false
    /// Word boxes lit by the READER's text selection (2026-08-23 linking) —
    /// transient, cleared when the selection clears or the item changes.
    @State var linkedSelectionBoxes: [[Double]] = []

    // Zoom actions: +ZoomActions.swift; opening-zoom rule:
    // PreviewInitialZoomPolicy.swift (extracted for the type-body budget).

    /// Split into bounded layer properties: two lanes' merged modifier chain
    /// blew the type-checker budget — the same pathology the library window
    /// hit — and each layer keeps its chain small enough to check.
    var body: some View {
        previewFocusPublishes(on: keyboardLayer.commandScrollZoom { scrollZoom($0) })
    }

    /// Publish the preview's window-scoped focus keys — ONLY from the PRIMARY preview pane. Two
    /// previews in one window (Compare) each mount their own pane; without this gate both publish
    /// \.imageZoomActions / \.previewSelectAll every frame and the scene graph loops (spec
    /// panes.instance-safe). Mirrors the library/reader primary-only guard.
    @ViewBuilder
    private func previewFocusPublishes(on content: some View) -> some View {
        if isSecondarySplitPane {
            content
        } else {
            content
                .focusedSceneValue(\.imageZoomActions, ImageZoomActions(
                    zoomIn: zoomIn,
                    zoomOut: zoomOut,
                    actualSize: actualSize,
                    zoomToFit: fitToWindow,
                    canZoomIn: scale < maxScale,
                    canZoomOut: scale > minScale,
                    magnifier: ImageZoomActions.Switches(
                        isOn: magnifierEnabled, isLocked: magnifierLocked,
                        toggle: { magnifierEnabled.toggle() }, toggleLock: { magnifierLocked.toggle() }
                    ),
                    loupe: ImageZoomActions.Switches(
                        isOn: loupeEnabled, isLocked: loupeLocked,
                        toggle: { loupeEnabled.toggle() }, toggleLock: { loupeLocked.toggle() }
                    )
                ))
                // ⌘A over the preview (Daniel, 2026-08-31): the armed tool decides
                // — text tool selects every WORD, select tool every displayed box.
                // Published, not key-handled: `SelectAllButton` owns the chord.
                .focusedSceneValue(
                    \.previewSelectAll,
                    FocusedLibraryAction(
                        isEnabled: ocrGeometry?.boxes.isEmpty == false,
                        run: { selectAllGeometryForArmedTool() }
                    )
                )
        }
    }

    /// Layer 1: content + lifecycle (tasks, appear/disappear, chrome publish).
    private var lifecycleLayer: some View {
        VStack(spacing: 0) {
            // Canvas (image + overlays + magnification cluster + magnifier
            // strip) — extracted to +Overlays.swift 2026-08-29 (length budget).
            canvasArea

            Divider()

            readerToolbar
        }
        .task(id: url) { await handleImageURLChanged() }
        .task(
            // FocusedArtifact.shared.id is part of the task identity so
            // selecting an artifact in the inspector re-runs the geometry
            // load — the selection now drives which artifact's boxes render.
            id: "\(documentId ?? "")|\(ocrBoxesEnabled)"
                + "|\(executionObserver?.activeExecutions.count ?? 0)"
                // Auto-show (Daniel, 2026-09-06: regions "don't appear when
                // done, I had to open artifacts"). activeExecutions.count moves
                // when a run STARTS and STOPS, and the stop can beat the
                // artifact's write-back — so the reload fetched before the boxes
                // were persisted and nothing retriggered until the inspector set
                // FocusedArtifact. fileCompletedCount / workflowCompletedCount
                // are the POST-persist SSE signals the inspectors and the reader
                // already refresh on; keying on them makes a Detect Regions (or
                // Align Transcript) result appear on the page on its own.
                + "|\(executionObserver?.fileCompletedCount ?? 0)"
                + "|\(executionObserver?.workflowCompletedCount ?? 0)"
                + "|\(FocusedArtifact.shared.id ?? "")"
                // #4890 (spec: segment.overlay.refreshes-when-segmentation-
                // finishes): `ArtifactEntityStore`'s per-document generation
                // counter, bumped by the engine's "artifact.updated" event on
                // EVERY finished workflow run — including Kraken's
                // auto-run-at-import, which `executionObserver` above never
                // sees (it only tracks CLIENT-initiated executions).
                + "|\(artifactEntityRevision)"
                // ⌘Z on a region edit emits a SEGMENT event, not an artifact one: the
                // store patched its row and the page kept drawing the undone edit.
                + "|\(segmentRevision)"
        ) {
            await loadOCRGeometry()
            // The geometry is what the search hit's passage was waiting for.
            adoptLatchedPassageAnchor()
        }
        .task(id: documentId) {
            await loadRenditions()
            publishHeadChrome()
        }
        .onAppear {
            handleViewAppeared()
            publishHeadChrome()
            windowState?.offerRegionSelection(regionSelection)
            // The workspace's layer defaults, per pane (Q2). Nil fields leave the remembered value.
            adoptSourceImageVisibility()
            if let wordBoxes = panePreviewLayers?.wordBoxes { ocrBoxesEnabled = wordBoxes }
        }
        .onChange(of: renditionIndex) { _, _ in publishHeadChrome() }
    }

    // Its own short chain, so the type-checker copes.
    private var renditionLayer: some View {
        lifecycleLayer
            .onChange(of: displayedRenditionId) { _, _ in loadRenditionBoxes() }
            .overlay(alignment: .topTrailing) {
                if ocrGeometryStale {
                    Text("Boxes may be stale")
                        .font(.caption)
                        .padding(.horizontal, 8).padding(.vertical, 3)
                        .background(.regularMaterial, in: Capsule())
                        .padding(8)
                        .accessibilityIdentifier("preview.boxes-stale")
                }
            }
            .onChange(of: ocrGeometry) { _, _ in refreshMappedGeometry() }
    }

    /// Layer 2: notification + change observation.
    private var observationLayer: some View {
        renditionLayer
            // The head's markup row (Daniel, 2026-08-29): highlight and note
            // arm the same region-draw path the bottom bar's buttons used to.
            .onReceive(NotificationCenter.default.publisher(for: .previewAnnotateTool)) { note in
                guard let raw = note.object as? String,
                      let tool = PreviewMarkupTool(rawValue: raw) else { return }
                switch tool {
                // Ruling 5 (Daniel, 2026-08-31): with word boxes SELECTED,
                // Highlight paints THEM now — select-words → Highlight — and
                // only falls back to arming a drag when nothing is picked.
                case .highlight:
                    if !highlightSelectedBoxes() { requestAnnotation(.highlight) }
                case .note: requestAnnotation(.note)
                case .star: requestAnnotation(.bookmark)
                case .line: requestAnnotation(.line)
                // Ruling 4: a check attaches to the selected text/words when
                // there is a selection; with none it returns false and the
                // sticky tool keeps waiting for a click beside a line.
                case .check: _ = checkSelectedBoxes()
                case .textSelect, .select, .wordSelect, .drawRegion:
                    break  // preview-regions interactions / reader-only
                }
            }
            // The head's Delete and Combine (and ⌘⌥C) posted this and NOTHING observed it
            // until #5114: two buttons that did nothing. The mode decides; see
            // `SegmentEditingMode`.
            .onReceive(NotificationCenter.default.publisher(for: .previewRegionVerb)) { note in
                handleRegionVerb(note)
            }
            // The menu bar's Segment menu acts on this pane while its window is key (#5229).
            .focusedSceneValue(\.segmentMenu, segmentMenuTarget)
            // ⌘C, ⌘X and ⌘V follow the responder chain, so a text field keeps its own (`SegmentClipboard`, #7111).
            .segmentClipboardCommands(self)
            .onChange(of: documentId) { _, _ in handleDocumentIDChanged() }
            .onReceive(NotificationCenter.default.publisher(for: .readerTextSelection)) { note in
                handleReaderTextSelection(note)
            }
            .onChange(of: annotationStore.changeToken) { _, _ in loadAnnotations() }
            .onChange(of: renderedImage) { _, newImg in handleRenderedImageChanged(newImg) }
            .onChange(of: scale) { _, newScale in handleScaleChanged(newScale) }
            .onChange(of: documentId) { _, _ in handleDocumentIDChangedForHighRes() }
            // A pane that never chose starts from the last choice, then keeps its own (#5015).
            .onAppear { _magnifierEnabled.adoptSeed(); _loupeEnabled.adoptSeed() }
            .onChange(of: magnifierLocked) { wasLocked, isLocked in
                handleMagnifierLockChanged(wasLocked, isLocked)
            }
            // Using this pane's selection makes it the one the Inspector and the markup row act on.
            .onChange(of: regionSelection.indices) { _, _ in
                windowState?.focusRegionSelection(regionSelection)
            }
            .onDisappear { windowState?.releaseRegionSelection(regionSelection) }
            // A line revealed from the Order tab, the Order pane or the Reader (#5424): zoom to it.
            .onChange(of: regionSelection.revealCount) { _, _ in
                if let rect = regionSelection.revealRect { imageCoordinator?.zoomToNormalizedRegion(rect) }
            }
            // Show Image is the SOURCE's own setting (#6657): read when the source changes, written only by the
            // person's toggle (`imageVisibleBinding`), never by arriving here.
            .onChange(of: documentId) { _, _ in adoptSourceImageVisibility() }
            // Sticky markup tool (Daniel, 2026-08-30): arming highlight/note
            // in the bar arms the draw layer; disarming (or switching to a
            // non-drawing tool) stands it down. Cursor follows.
            .onChange(of: windowState?.activeMarkupTool) { _, tool in
                switch tool {
                case .highlight: pendingAnnotationTool = .highlight; isDrawingRegion = true
                case .note: pendingAnnotationTool = .note; isDrawingRegion = true
                case .line: pendingAnnotationTool = .line; isDrawingRegion = true
                case .star: pendingAnnotationTool = .bookmark; isDrawingRegion = true
                // The bar's Draw Region arms the SAME rubber-band add mode
                // the context menu's "Add Region…" uses (Daniel, 2026-08-31:
                // "draw region doesn't do anything") — drawn marquees are the
                // existing ephemeral-region flow, ▶ crops them into nodes.
                case .drawRegion:
                    isDrawingRegion = false
                    isAddingRegion = true
                default: isDrawingRegion = false
                }
                if tool != .drawRegion { isAddingRegion = false }
                applyMarkupCursor()
            }
            // ↑/↓ = the RENDITION axis when this page has more than one
            // (Daniel's ruling: up/down flips renditions, ←/→ walks pages).
            .onReceive(NotificationCenter.default.publisher(for: .previewRenditionSwipe)) { note in
                guard let step = note.object as? Int else { return }
                verticalStep(step)
            }
    }
}

// MARK: - The keyboard layer

extension ZoomableImagePreview {
    /// The Source bar's filter (#7102), its own short chain: what it leaves is worked out when it or the page's
    /// segments change, never per draw; a new page starts unfiltered, as the Segments pane does.
    private var sourceFilterLayer: some View {
        observationLayer
            .onChange(of: sourceFilter) { _, _ in refreshSourceFilter() }
            // `initial`: a page whose geometry is already loaded when the view appears fills the menu's values too.
            .onChange(of: ocrGeometry, initial: true) { _, _ in refreshSourceFilter() }
            .onChange(of: documentId) { _, _ in sourceFilter = SegmentsFilter() }
    }

    /// Layer 3: keyboard grammar (zoom keys, region verbs, arrow navigation).
    private var keyboardLayer: some View {
        sourceFilterLayer
            // Esc dismisses the loupe (Daniel, 2026-08-29).
            .onKeyPress(.escape, phases: .down) { _ in
                guard loupeEnabled else { return .ignored }
                loupeEnabled = false
                return .handled
            }
            .onKeyPress(.init("+"), phases: .down) { _ in zoomIn(); return .handled }
            .onKeyPress(.init("="), phases: .down) { _ in zoomIn(); return .handled }
            .onKeyPress(.init("-"), phases: .down) { _ in zoomOut(); return .handled }
            .onKeyPress(.init("0"), phases: .down) { _ in actualSize(); return .handled }
            .onKeyPress(.init("9"), phases: .down) { _ in fitToWindow(); return .handled }
            // Regions as first-class (2026-08-29): Delete removes the picked
            // marquee first (most recent, most ephemeral), else the selected
            // persisted regions; Esc clears every ephemeral region state.
            .onDeleteCommand { handleRegionDeleteKey() }
            .onExitCommand { clearEphemeralRegionState() }
            .onKeyPress(.return, phases: .down) { _ in finishShapeDrawingFromKey() }
            // Hold K for the Knife, M for the Marker, one stroke; a tap chooses the tool (`segment-editor.split-knife`,
            // `segment-editor.marker`).
            .onKeyPress(keys: Self.segmentToolKeys, phases: [.down, .up]) { press in holdSpringTool(press) }
            // Daniel's ruling (2026-08-10, audit 3c): left/right mean
            // PREVIOUS/NEXT item, up/down pan the current image. ←/→ pan
            // only when the zoomed image can actually travel horizontally;
            // otherwise they step siblings via the trackpad-swipe seam.
            .onKeyPress(.leftArrow, phases: .down) { press in
                // ⌥ grows the selected boxes' left edge, ⌃⌥ shrinks it (`segment-editor.edges-move-by-key`).
                if press.modifiers.contains(.option), resizeSelectedByKey(
                    side: .left, outward: !press.modifiers.contains(.control), fast: press.modifiers.contains(.shift)
                ) { return .handled }
                // Edit Segments with a shape point selected: the arrow nudges it (1 px, ⇧ 10).
                if nudgeSelectedShapePoint(-1, 0, fast: press.modifiers.contains(.shift)) { return .handled }
                if canPanHorizontally { panLeft() } else {
                    NotificationCenter.default.post(name: .previewSiblingSwipe, object: -1)
                }
                return .handled
            }
            .onKeyPress(.rightArrow, phases: .down) { press in
                // ⌥ grows the selected boxes' right edge, ⌃⌥ shrinks it (`segment-editor.edges-move-by-key`).
                if press.modifiers.contains(.option), resizeSelectedByKey(
                    side: .right, outward: !press.modifiers.contains(.control), fast: press.modifiers.contains(.shift)
                ) { return .handled }
                // Edit Segments with a shape point selected: the arrow nudges it (1 px, ⇧ 10).
                if nudgeSelectedShapePoint(1, 0, fast: press.modifiers.contains(.shift)) { return .handled }
                if canPanHorizontally { panRight() } else {
                    NotificationCenter.default.post(name: .previewSiblingSwipe, object: 1)
                }
                return .handled
            }
            .onKeyPress(.upArrow, phases: .down) { press in
                // ⌥ grows the selected boxes' up edge, ⌃⌥ shrinks it (`segment-editor.edges-move-by-key`).
                if press.modifiers.contains(.option), resizeSelectedByKey(
                    side: .top, outward: !press.modifiers.contains(.control), fast: press.modifiers.contains(.shift)
                ) { return .handled }
                // Edit Segments with a shape point selected: the arrow nudges it (1 px, ⇧ 10).
                if nudgeSelectedShapePoint(0, -1, fast: press.modifiers.contains(.shift)) { return .handled }
                if stepSegmentSelection(-1, extend: press.modifiers.contains(.shift)) { return .handled }
                if canPanVertically { panUp() } else {
                    verticalStep(-1)
                }
                return .handled
            }
            .onKeyPress(.downArrow, phases: .down) { press in
                // ⌥ grows the selected boxes' down edge, ⌃⌥ shrinks it (`segment-editor.edges-move-by-key`).
                if press.modifiers.contains(.option), resizeSelectedByKey(
                    side: .bottom, outward: !press.modifiers.contains(.control), fast: press.modifiers.contains(.shift)
                ) { return .handled }
                // Edit Segments with a shape point selected: the arrow nudges it (1 px, ⇧ 10).
                if nudgeSelectedShapePoint(0, 1, fast: press.modifiers.contains(.shift)) { return .handled }
                if stepSegmentSelection(1, extend: press.modifiers.contains(.shift)) { return .handled }
                if canPanVertically { panDown() } else {
                    verticalStep(1)
                }
                return .handled
            }
    }
}

// MARK: - Head chrome (Daniel, 2026-08-29). Same-file extension:
// `private` stays visible; the struct body stays under its length budget.

extension ZoomableImagePreview {
    /// Publish paging + renditions to the head's chrome seam (mount and
    /// document/rendition change) — last-writer-wins across splits, same as
    /// the focused zoom actions.
    func publishHeadChrome() {
        guard let paneChrome else { return }
        paneChrome.pageNav = imagePageNav
        paneChrome.renditionNames = uniqueRenditionLabels(renditions)
        paneChrome.renditionIndex = renditionIndex
        paneChrome.selectRendition = { index in self.flipRendition(to: index) }
        paneChrome.canEditSegments = true
        paneChrome.segmentVerbs = .all
    }
}

#endif
