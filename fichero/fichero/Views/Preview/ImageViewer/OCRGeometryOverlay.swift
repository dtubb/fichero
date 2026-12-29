import SwiftUI

/// Draws the transcription's word/line boxes over the page image (#4309).
///
/// A sibling of `BoundingBoxOverlay` (user annotation regions): this layer
/// renders the OCR geometry captured on the vision pass — normalized
/// top-left-origin `[x, y, w, h]` rects — inside the currently visible
/// zoom/pan window — showing where the transcription believes text is, which
/// is what makes it checkable rather than merely trusted.
struct OCRGeometryOverlay: View {
    let geometry: OCRGeometry
    /// Normalized sub-rect of the image currently visible (zoom/pan window).
    let visible: CGRect
    /// Whether this SwiftUI layer draws the boxes' washes and strokes. False on the Mac image
    /// canvas since the document overlay draws them inside the scroll view (#5020, #5142); this
    /// layer then keeps only what has not moved yet -- inline words and the hover readout.
    var drawsBoxes: Bool = true
    /// Whether this layer draws the inline words. False on the Mac image canvas since the document
    /// overlay draws them on the page (#5142); this layer then keeps only the hover readout.
    var drawsInlineText: Bool = true
    /// A box's resolved direction, for its hover label (#5199); nil lays every label out as isolated text.
    var labelDirection: ((OCRGeometryBox) -> String?)?
    /// The selected segments: selecting a parent lights its children and dims the rest, selecting a child
    /// shows its parent (`SegmentHierarchy`, #5426). Empty: every box at rest.
    var selectedSegmentIds: Set<String> = []

    /// Draw each word's recognised text INSIDE its box (Daniel, 2026-08-31).
    /// The hover readout answers "what does this ONE box say"; this answers
    /// "what does the machine think the whole page says" without leaving the
    /// image — which is the only way to see a bad page at a glance.
    @PaneStorage("imagePreview.inlineTextEnabled") private var inlineTextEnabled = false

    @State private var hoverPoint: CGPoint?
    /// Where the pointer last came to rest: the hover label waits for it (`HoverReadout.restDelay`, #6422).
    @State private var restedPoint: CGPoint?
    /// The Display menu's readout switches (#6422), observed so turning one on shows at once.
    @AppStorage(HoverReadout.hoverKey) private var showsOnHover = false
    @AppStorage(HoverReadout.selectionKey) private var showsSelection = false
    @Environment(\.colorScheme) private var colorScheme

    /// Every level at once, each lighter than its parent (hierarchy A, #5426). The set lives on
    /// `OCRGeometry.displayIndexedBoxes` so the interactive region layer
    /// hit-tests EXACTLY the boxes this canvas draws (2026-08-29).
    private var boxes: [OCRGeometryBox] {
        geometry.displayIndexedBoxes.map(\.box)
    }

    var body: some View {
        GeometryReader { geo in
            ZStack(alignment: .topLeading) {
                // ONE Canvas, not one view per box (2026-08-28). This was a
                // `ForEach` building a RoundedRectangle with stroke,
                // background, frame, offset and an accessibility node PER BOX
                // — hundreds of views on a dense page, all re-laid-out every
                // frame because `geo.size` changes as you scroll or zoom.
                // Daniel: "when there are a lot of bounding boxes on words in
                // preview, scrolling is really slow if two fingers are used to
                // drag." A Canvas draws the same rectangles in a single pass
                // with no layout and no accessibility tree.
                //
                // Per-box VoiceOver labels go with it, deliberately: arrowing
                // through 400 unlabelled rectangles was never usable. The
                // hover readout still speaks individual words, and the layer
                // carries a summary instead.
                Canvas { context, size in
                    // Inline text needs GROUND to read against (Daniel,
                    // 2026-08-31: "you need to fade, or make the word
                    // bounding box less transparent, so we can see it") —
                    // a theme-matched plate under each word. Lightened to 0.6
                    // (Daniel, 2026-09-01): the word has to be legible, but
                    // the SCAN underneath it has to stay checkable — that is
                    // the whole point of drawing the transcription in place.
                    let plate = (colorScheme == .dark ? Color.black : Color.white)
                        .opacity(InlineWordText.plateOpacity)
                    // Nothing to draw at all: no per-tick mapping of every box for nothing.
                    guard drawsBoxes || (inlineTextEnabled && drawsInlineText) else { return }
                    let finest = SegmentHierarchy.finestLevel(boxes.map(\.level))
                    let emphasis = Self.emphasis(of: boxes, selected: selectedSegmentIds)
                    for box in boxes {
                        guard let rect = BoundingBoxGeometry.viewRect(
                            normalized: box.bbox, in: size, visible: visible
                        ) else { continue }
                        let path = Path(roundedRect: rect, cornerRadius: 1.5)
                        // How sure the machine is about WHERE this word is
                        // (2026-09-04). `confidence` had been decoded and read
                        // by nothing, so a 0.30 box was drawn exactly as
                        // firmly as a 1.0 one — over a library where most
                        // boxes are the former. Recessive stroke plus a dash,
                        // so an uncertain box is still findable and no longer
                        // an assertion. Opacity and dash are THIS axis;
                        // provenance (measured / aligned / interpolated) is a
                        // different one and keeps the channels it has left.
                        let uncertain = OCRBoxConfidence.isUncertain(box)
                        // Each level inside its parent and lighter than it (hierarchy A, #5426): the ONE colour
                        // path (#5467) gives the hue, `SegmentHierarchy` the strength, width and region wash.
                        let level = SegmentHierarchy.Level(kind: box.level)
                        let shown = box.segmentId.flatMap { emphasis[$0] } ?? .rest
                        let hue = box.tone.map { RegionColours.Tone(hue: $0.hue, strength: 1) }
                        let strength = SegmentHierarchy.strokeOpacity(
                            level: level, toneStrength: box.tone?.strength ?? 1, emphasis: shown
                        )
                        let stroke = Color(platformColor: SelectionStyle.regionColour(
                            hue, opacity: OCRBoxConfidence.strokeOpacity(box.confidence) * strength
                        ))
                        let wash = Color(platformColor: SelectionStyle.regionColour(
                            hue, opacity: SegmentHierarchy.washOpacity(level: level, emphasis: shown)
                        ))
                        // Only the finest level drawn sets its reading inline (#5411, #5426).
                        let drawsText = drawsInlineText && inlineTextEnabled && !box.text.isEmpty
                            && OCRBoxConfidence.drawsInlineText(box.confidence)
                            && DocumentOverlay.setsTextInline(kind: box.level, finest: finest)
                        if drawsText {
                            context.fill(path, with: .color(plate))
                        } else if drawsBoxes {
                            context.fill(path, with: .color(wash))
                        }
                        if drawsBoxes {
                            context.stroke(
                                path,
                                with: .color(stroke),
                                style: StrokeStyle(
                                    lineWidth: SegmentHierarchy.widthFactor(level), dash: uncertain ? [3, 2] : []
                                )
                            )
                        }
                        // Inline text rides the SAME Canvas pass — the whole
                        // point of the 2026-08-28 one-Canvas fix was that a
                        // dense page must not become hundreds of laid-out
                        // views, and a per-word `Text` view would undo it.
                        if drawsText {
                            // FILL the box (Daniel, 2026-09-01). A fixed
                            // `.caption` overflowed a short box and rattled
                            // around in a tall one; the word should look like
                            // the word it replaces, so the size comes from the
                            // box itself.
                            context.draw(
                                InlineWordText.fitted(box.text, in: rect, context: context),
                                in: rect
                            )
                        }
                    }
                }
                .frame(width: geo.size.width, height: geo.size.height)
                .allowsHitTesting(false)
                .accessibilityHidden(boxes.isEmpty)
                .accessibilityLabel(Self.accessibilitySummary(for: boxes))

                // Hover-only tracking (2026-08-12: "no way to see what the
                // text is in each bbox"). AppKit tracking areas deliver
                // mouseMoved by geometry, independent of hit-testing, so this
                // reads the cursor WITHOUT ever entering event routing.
                #if os(macOS)
                HoverPositionReader { point in hoverPoint = point }
                    .frame(width: geo.size.width, height: geo.size.height)
                #endif

                // Show Text of the Selection (Display menu, #6422): the selected boxes' words, no hover needed.
                ForEach(Array(HoverReadout.labelledSelection(
                    boxes, selected: selectedSegmentIds, enabled: showsSelection,
                    id: \.segmentId, text: \.text
                ).enumerated()), id: \.offset) { _, box in
                    if let rect = BoundingBoxGeometry.viewRect(normalized: box.bbox, in: geo.size, visible: visible) {
                        readout(box, at: rect)
                    }
                }
                // Show Text on Hover (Display menu, off by default, #6422): once the pointer rests.
                if HoverReadout.showsHover(enabled: showsOnHover, pointer: hoverPoint, rested: restedPoint),
                   let hit = hoveredBox(at: hoverPoint, in: geo.size),
                   !hit.box.text.isEmpty, !(showsSelection && hit.box.segmentId.map(selectedSegmentIds.contains) == true) {
                    readout(hit.box, at: hit.rect)
                }
            }
            // Top-leading: the hover label is placed by `.offset` from the origin (#5214's class).
            .frame(width: geo.size.width, height: geo.size.height, alignment: .topLeading)
        }
        // The pointer rests: after a help tag's wait, the hover label may show where it stopped.
        .task(id: hoverPoint) {
            restedPoint = nil
            guard hoverPoint != nil, showsOnHover else { return }
            try? await Task.sleep(for: HoverReadout.restDelay)
            if !Task.isCancelled { restedPoint = hoverPoint }
        }
        // The layer is ON by default (#4418). On a dense page the boxes cover
        // most of the image, and each has an opaque `.background`, so an
        // interactive overlay would swallow every drag meant for pan or for
        // drawing a region — this layer must stay OUT of hit-testing. The
        // hover text above doesn't violate that: `HoverPositionReader`'s
        // NSView returns nil from hitTest (event-transparent) and reads the
        // cursor via an NSTrackingArea, which AppKit delivers by geometry
        // regardless of hit-testing.
        .allowsHitTesting(false)
    }

    /// One box's words in a small label: a column's beside it, reading down; a row's above it.
    private func readout(_ box: OCRGeometryBox, at rect: CGRect) -> some View {
        let label = SegmentLabel.layout(box.text, direction: labelDirection?(box))
        return Text(label.text)
            .font(BundledFonts.shared.font(.caption))
            .multilineTextAlignment(label.vertical ? .center : (label.rightToLeft ? .trailing : .leading))
            .environment(\.layoutDirection, label.rightToLeft ? .rightToLeft : .leftToRight)
            .padding(.horizontal, 6)
            .padding(.vertical, 3)
            .background(.regularMaterial, in: RoundedRectangle(cornerRadius: 4))
            .fixedSize()
            .offset(x: label.vertical ? rect.maxX + 4 : rect.minX,
                    y: label.vertical ? rect.minY : max(0, rect.minY - 26))
    }

    private func hoveredBox(
        at point: CGPoint?, in size: CGSize
    ) -> (box: OCRGeometryBox, rect: CGRect)? {
        guard let point else { return nil }
        // The SMALLEST box under the pointer, as the drawn hover and a click pick (#5411): the first one
        // was the region around every line, so resting on a line named the region.
        var hits: [(box: OCRGeometryBox, rect: CGRect)] = []
        for box in boxes {
            if let rect = BoundingBoxGeometry.viewRect(
                normalized: box.bbox, in: size, visible: visible
            ), rect.insetBy(dx: -2, dy: -2).contains(point) {
                hits.append((box, rect))
            }
        }
        return DocumentOverlay.smallestContaining(point, in: hits.map { $0.rect.insetBy(dx: -2, dy: -2) })
            .map { hits[$0] }
    }

    /// Each box's emphasis under `selected`, from the boxes' own parent ids (`SegmentHierarchy.emphasis`).
    nonisolated static func emphasis(
        of boxes: [OCRGeometryBox], selected: Set<String>
    ) -> [String: SegmentHierarchy.Emphasis] {
        guard !selected.isEmpty else { return [:] }
        var parents: [String: String] = [:]
        for box in boxes {
            if let id = box.segmentId, let parent = box.parentSegmentId { parents[id] = parent }
        }
        return SegmentHierarchy.emphasis(of: boxes.compactMap(\.segmentId), parents: parents, selected: selected)
    }

    /// What the layer says to VoiceOver. The per-box nodes went away with the
    /// one-Canvas fix (2026-08-28), so this ONE label is the whole layer's
    /// account of itself — and a count that hides how much of it is guesswork
    /// is the same omission the uniform stroke was.
    static func accessibilitySummary(for boxes: [OCRGeometryBox]) -> String {
        let base = "^[\(boxes.count) recognized text region](inflect: true)"
        guard let doubt = OCRBoxConfidence.summary(for: boxes) else { return base }
        return "\(base), \(doubt)"
    }
}

#if os(macOS)
/// Reads the cursor position over its bounds WITHOUT participating in event
/// routing: `hitTest` returns nil so clicks and drags pass straight through
/// to the scroll view below, while an `NSTrackingArea` still delivers
/// mouseMoved by geometry. This is the "hover-only hit region" the inert-layer
/// rule above calls for.
private struct HoverPositionReader: NSViewRepresentable {
    /// Point in this view's top-left-origin coordinates; nil on exit.
    let onMove: (CGPoint?) -> Void

    func makeNSView(context: Context) -> HoverTrackingNSView {
        let view = HoverTrackingNSView()
        view.onMove = onMove
        return view
    }

    func updateNSView(_ view: HoverTrackingNSView, context: Context) {
        view.onMove = onMove
    }

    final class HoverTrackingNSView: NSView {
        var onMove: ((CGPoint?) -> Void)?

        override var isFlipped: Bool { true }  // top-left origin, matching SwiftUI

        override func hitTest(_ point: NSPoint) -> NSView? { nil }

        override func updateTrackingAreas() {
            super.updateTrackingAreas()
            trackingAreas.forEach(removeTrackingArea)
            addTrackingArea(
                NSTrackingArea(
                    rect: bounds,
                    options: [.mouseMoved, .mouseEnteredAndExited, .activeInKeyWindow],
                    owner: self,
                    userInfo: nil
                )
            )
        }

        override func mouseMoved(with event: NSEvent) {
            onMove?(convert(event.locationInWindow, from: nil))
        }

        override func mouseExited(with event: NSEvent) {
            onMove?(nil)
        }
    }
}
#endif

#if os(macOS)
extension ZoomableImagePreview {
    /// `ArtifactEntityStore`'s per-document generation counter for
    /// `documentId` (#4890, spec
    /// `segment.overlay.refreshes-when-segmentation-finishes`). `0` (no
    /// `documentId`/`artifactService` in scope, or no event yet) is a
    /// stable, harmless default. An image page IS its own document (unlike
    /// a PDF page child), so no parent/page-child mismatch applies here —
    /// this key always matches what the engine reports.
    var artifactEntityRevision: Int {
        guard let documentId, let artifactService else { return 0 }
        return ArtifactEntityStore.shared(for: artifactService).revision(for: documentId)
    }

    /// The segment store's generation for this document, for the same `.task(id:)` key:
    /// a region edit's ⌘Z arrives as a SEGMENT event, which moves this and not the
    /// artifact revision above.
    var segmentRevision: Int {
        guard let documentId, let segmentService else { return 0 }
        return SegmentStore.shared(for: segmentService).revision(for: documentId)
    }

    /// This page's boxes, from the ONE seam (#4954, `source.app.overlays-draw-from-the-seam`): one
    /// engine call returns the page's passes and segments, and `SegmentDisplay.selected` names the pass
    /// to draw -- the engine's working pass, or the next with shapes (#5467). There is no second path:
    /// the artifact ladder that used to run when the seam had nothing (and its inspector-focus override)
    /// is gone, because the seam already serves every unconverted result as a pass. No pass, no boxes.
    ///
    /// Lives here so the (large) preview struct body stays under the type-body-length budget.
    func loadOCRGeometry() async {
        // Loads regardless of the boxes TOGGLE (2026-08-23): the reader's
        // word-selection linking needs the geometry even when the full box
        // layer is off — the toggle gates drawing that layer, not knowing.
        guard let documentId, let segmentService else {
            ocrGeometry = nil
            ocrGeometryArtifactId = nil
            ocrGeometrySelectionScope = nil
            ocrGeometryPassId = nil
            ocrGeometryStale = false
            ocrGeometryDocumentId = nil
            return
        }
        let store = SegmentStore.shared(for: segmentService)
        // The boxes already drawn stay until a read succeeds (`source.app.overlays-keep-on-failed-reload`, #8463);
        // one failed read is tried once more before they are marked stale.
        await store.load(documentId: documentId, seeingArtifactRevision: artifactEntityRevision)
        if store.loadError(documentId: documentId) != nil {
            try? await Task.sleep(nanoseconds: 1_500_000_000)
            guard !Task.isCancelled else { return }
            await store.load(documentId: documentId, force: true)
        }
        let failure = store.loadError(documentId: documentId)
        if let failure {
            Self.logger.error("Segments load failed for \(documentId): \(failure)")
        }
        let kept = ocrGeometry.flatMap { geometry in
            ocrGeometryPassId.map {
                SegmentDisplay.Selected(geometry: geometry, artifactId: ocrGeometryArtifactId, passId: $0)
            }
        }
        let after = SegmentDisplay.afterReload(
            kept: kept, keptDocumentId: ocrGeometryDocumentId, documentId: documentId, loadFailed: failure != nil, loaded: SegmentDisplay.selected(for: documentId, store: store)
        )
        ocrGeometryStale = after.stale
        if failure != nil, after.shown == nil {
            // The boxes held were another page's: none are drawn, and no edit verb keeps their ids.
            ocrGeometry = nil
            ocrGeometryArtifactId = nil
            ocrGeometrySelectionScope = nil
            ocrGeometryPassId = nil
            ocrGeometryDocumentId = nil
        }
        guard failure == nil else { return }
        guard let selected = after.shown else {
            // No pass, no boxes.
            ocrGeometry = nil
            ocrGeometryArtifactId = nil
            ocrGeometrySelectionScope = nil
            ocrGeometryPassId = nil
            ocrGeometryDocumentId = nil
            return
        }
        ocrGeometryDocumentId = documentId
        ocrGeometry = selected.geometry
        // The artifact the DRAWN pass came from, so the curation verbs address the rows whose boxes
        // are on screen (2026-08-29) -- from the same answer as the geometry, never looked up again.
        ocrGeometryArtifactId = selected.artifactId
        ocrGeometryPassId = selected.passId
        // What a click selects in: the artifact, or the pass itself when it has none (#5152).
        ocrGeometrySelectionScope = SegmentDisplay.selectionScope(
            artifactId: selected.artifactId, passId: selected.passId
        )
    }
}
#endif

// MARK: - Inline word text

/// Sizing for the transcription drawn INSIDE each word box.
///
/// File-scoped rather than static members on the view: a `View`'s statics
/// inherit the type's `@MainActor` isolation, and these are read from the
/// `Canvas` draw closure.
private enum InlineWordText {
    /// Plate under an inline word — theme-matched, deliberately translucent
    /// (Daniel, 2026-09-01): legible word, still-checkable scan underneath.
    static let plateOpacity: Double = 0.6
    /// Below this the glyphs are mush; above it a one-letter box shouts.
    static let minFontSize: CGFloat = 5
    static let maxFontSize: CGFloat = 64
    /// Leaves a hairline of plate above and below the cap height.
    static let heightFillRatio: CGFloat = 0.82

    /// Resolves `string` at the largest size that fits `rect` in BOTH axes:
    /// take the size from the box HEIGHT (clamped), measure, then shrink by
    /// the width-overflow ratio when the word is too long for its box.
    /// Up to two corrective passes (Daniel, 2026-09-02: "never has
    /// ellipses"): font metrics are not perfectly linear, so the single
    /// ratio pass could land a hair over the box and the draw truncated
    /// with "…" — the one thing an in-place word must never do.
    static func fitted(
        _ string: String, in rect: CGRect, context: GraphicsContext
    ) -> GraphicsContext.ResolvedText {
        let unbounded = CGSize(
            width: CGFloat.greatestFiniteMagnitude,
            height: CGFloat.greatestFiniteMagnitude
        )
        var size = clamp(rect.height * heightFillRatio)
        var resolved = context.resolve(Text(string).font(BundledFonts.font(size: size, cascade: BundledFonts.loadedCascade)))
        var measured = resolved.measure(in: unbounded)
        var passes = 0
        while measured.width > rect.width, measured.width > 0,
              size > minFontSize, passes < 3 {
            // 0.98: bias UNDER the box so metric nonlinearity can't push the
            // corrected size back over the edge it was correcting for.
            size = clamp(size * (rect.width / measured.width) * 0.98)
            resolved = context.resolve(Text(string).font(BundledFonts.font(size: size, cascade: BundledFonts.loadedCascade)))
            measured = resolved.measure(in: unbounded)
            passes += 1
        }
        return resolved
    }

    private static func clamp(_ value: CGFloat) -> CGFloat {
        min(max(value, minFontSize), maxFontSize)
    }
}

#if DEBUG
/// A page of two regions, the first holding three lines and the first line its words (#5426): every level at
/// once, each inside its parent and lighter than it.
private func hierarchyFixture() -> OCRGeometry {
    func box(_ id: String, _ kind: String, _ bbox: [Double], parent: String?, _ tone: RegionColours.Tone) -> OCRGeometryBox {
        var box = OCRGeometryBox(text: id, bbox: bbox, level: kind, confidence: nil)
        box.segmentId = id
        box.parentSegmentId = parent
        box.tone = tone
        return box
    }
    let body = RegionColours.Tone(hue: 0, strength: 1)
    return OCRGeometry(text: "", provider: "preview", model: nil, boxes: [
        box("body", "region", [0.05, 0.05, 0.9, 0.5], parent: nil, body),
        box("line 1", "line", [0.08, 0.08, 0.84, 0.12], parent: "body", body),
        box("line 2", "line", [0.08, 0.24, 0.84, 0.12], parent: "body", .init(hue: 0, strength: 0.725)),
        box("line 3", "line", [0.08, 0.40, 0.84, 0.12], parent: "body", .init(hue: 0, strength: 0.45)),
        box("In", "word", [0.10, 0.09, 0.15, 0.10], parent: "line 1", body),
        box("the", "word", [0.28, 0.09, 0.15, 0.10], parent: "line 1", body),
        box("note", "region", [0.05, 0.65, 0.9, 0.25], parent: nil, .init(hue: 1, strength: 1)),
        box("note line", "line", [0.08, 0.70, 0.84, 0.15], parent: "note", .init(hue: 1, strength: 1))
    ], renditionId: nil)
}

#Preview("Hierarchy: region, lines, words") {
    OCRGeometryOverlay(geometry: hierarchyFixture(), visible: CGRect(x: 0, y: 0, width: 1, height: 1))
        .frame(width: 400, height: 300)
        .background(.background)
}

#Preview("Hierarchy: the first region selected") {
    OCRGeometryOverlay(
        geometry: hierarchyFixture(), visible: CGRect(x: 0, y: 0, width: 1, height: 1), selectedSegmentIds: ["body"]
    )
    .frame(width: 400, height: 300)
    .background(.background)
}
#endif
