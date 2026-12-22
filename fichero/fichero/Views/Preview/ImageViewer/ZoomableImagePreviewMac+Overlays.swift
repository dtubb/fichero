#if os(macOS)
import SwiftUI

extension ZoomableImagePreview {
    /// Both box overlays, framed to the DRAWN image rect — never the pane.
    /// Pane-spanning overlays put boxes in the letterbox (2026-08-12 bbox
    /// repro). `geometry.visible` and `geometry.drawnFrame` describe the same
    /// crop and arrive in one write, so the mapping stays consistent while
    /// panning — it used to be two independent writes, and the pair could
    /// disagree mid-gesture (2026-08-20 bbox review, D3).
    @ViewBuilder
    var boxOverlays: some View {
        // Nothing renders until a layout pass has measured BOTH rects
        // (2026-08-20 bbox review, D5). The old unit-rect fallback left the
        // overlay unframed before the first measurement — spanning the whole
        // pane — and mapped boxes against the full image, flashing them across
        // the pane on every image load. An unmeasured viewport is not a
        // viewport showing the whole image; drawing nothing for one frame is
        // the honest answer, and the Every Frame Perfect one.
        if geometry.isMeasured {
            ZStack(alignment: .topLeading) {
                // The entry-source wash and the Reader-linked words are drawn by the document
                // overlay, inside the scroll view, with the boxes (#5020, #5142).
                // Saved annotations, rendered BY KIND (Daniel, 2026-08-30:
                // a highlight is a wash, an underline a bar, a check a ✓ in
                // the margin — markup should LOOK like what it is).
                // Two switches over ONE layer (2026-08-31): `annotationsEnabled`
                // gates the whole set, `regionsEnabled` drops just the untyped
                // region boxes — the `default:` branch of the mark layer's
                // per-kind switch. Filtering HERE keeps AnnotationMarkRendering
                // a pure renderer with no display policy in it.
                let shownMarks = shownAnnotationMarks
                if !shownMarks.isEmpty {
                    AnnotationMarkLayer(
                        marks: shownMarks,
                        visible: geometry.visible,
                        // The inspector's annotation row lights its mark on
                        // the page (2026-09-03) — the annotation twin of
                        // `RegionSelection` driving the region overlay.
                        selectedId: FocusedAnnotation.shared.id,
                        // Tap a note to edit it IN PLACE (Daniel, 2026-09-04).
                        onNoteTap: { inlineNoteEditingId = $0 },
                        drawsGeometricMarks: false  // inside the scroll view now (#5142)
                    )
                }
                // The region-DRAW plumbing moved to the pointer feed
                // (2026-09-02): `BoundingBoxOverlay`'s full-frame SwiftUI
                // DragGesture was the LAST gesture riding over the scroll
                // view — the hit-claiming shape that starved pan/pinch, and
                // the one drag path whose boxes could land away from the
                // cursor. `RegionInteractionLayer` now owns annotation bands
                // via `isAnnotating`/`onAnnotate`.
                // OCR text boxes from the transcription pass (#4309),
                // toggled from the reader toolbar. FRAME GATE (2026-08-23,
                // entry-scoped runs): a box set naming a rendition_id was
                // measured on THAT rendition's pixels — drawing it over any
                // other image places plausible boxes in the wrong frame, the
                // same defect class as the misplaced spread band. nil means
                // the document's own image; non-nil draws only when that
                // exact rendition is what's on screen.
                if ocrBoxesEnabled, let drawn = drawnGeometry {
                    OCRGeometryOverlay(
                        geometry: drawn,
                        visible: geometry.visible,
                        drawsBoxes: false,  // drawn inside the scroll view now (#5020, #5142)
                        drawsInlineText: false,
                        labelDirection: { box in
                            guard let id = box.segmentId, let documentId, let segmentService else { return nil }
                            return SegmentStore.shared(for: segmentService).direction(of: id, documentId: documentId)
                        }
                    )
                }
                // The bar's Filter, found on the page (owner 2026-11-27): whatever the box toggles show, under the
                // same frame gate as the boxes.
                if let drawn = drawnGeometry {
                    PageFindHighlightOverlay(boxes: PageFind.matches(drawn.boxes, query: pageFindQuery), visible: geometry.visible)
                }
                // Regions as first-class (2026-08-29): the INTERACTIVE layer
                // — click-to-select, ⇧-click, drag-to-move, rubber-band add,
                // marquee display. Above the inert canvas; builds views only
                // for the few SELECTED boxes, so the one-Canvas perf fix
                // stands.
                regionInteractionLayer
                // The note being typed, INLINE at its anchor (Daniel,
                // 2026-09-04: "like a margin note on the page, not a
                // popover"). Sits above the interaction layer so the field
                // gets the clicks while it is up.
                inlineNoteEntry
            }
            .frame(width: geometry.drawnFrame.width, height: geometry.drawnFrame.height)
            // Boxes never bleed past the drawn image into the letterbox or the
            // neighbouring panes (user, 2026-08-20: "they draw over the image
            // and sometimes into other views").
            .clipped()
            .offset(x: geometry.drawnFrame.minX, y: geometry.drawnFrame.minY)
        }
    }

    /// The inline note field, positioned AT the note's anchor rect — just
    /// under it, clamped so it never leaves the drawn image. Nothing renders
    /// when no entry is armed or the armed id names a note this page is not
    /// showing.
    @ViewBuilder
    private var inlineNoteEntry: some View {
        if let noteId = inlineNoteEditingId,
           let annotation = annotationStore.annotations.first(where: { $0.id == noteId }),
           let box = annotation.regionRect,
           let rect = BoundingBoxGeometry.viewRect(
               normalized: box, in: geometry.drawnFrame.size, visible: geometry.visible
           ) {
            InlineNoteEditor(
                annotationId: noteId,
                initialText: annotation.text ?? "",
                onDismiss: { inlineNoteEditingId = nil }
            )
            .offset(
                x: max(0, min(rect.minX, geometry.drawnFrame.width - 192)),
                y: max(0, min(rect.maxY + 2, geometry.drawnFrame.height - 28))
            )
        }
    }
}

extension ZoomableImagePreview {
    // Moved from the main file 2026-08-23 (file/type length): same member.
    // QUIET since 2026-08-29 (Daniel): paging/renditions live in the pane
    // head, markup in the head's slide-out row, and the magnification family
    // in the floating cluster beside the mini-map. This bar keeps only the
    // regions toggle — the ⓘ went too (2026-08-30: it only toggled the
    // inspector, which has its own affordances).
    /// The source's stored Show Image, else the workspace's, else what the pane had (#6657). Writes nothing.
    func adoptSourceImageVisibility() {
        let stored = documentId.flatMap { documentStore?.resolveDocument($0) }
            .flatMap { SourceViewSettings.showImage(in: $0.metadata) }
        imageVisible = SourceViewSettings.startValue(
            stored: stored, workspace: panePreviewLayers?.image, fallback: true
        )
    }

    /// The What-to-show toggle: the one place Show Image is written, onto the source (#6657).
    var imageVisibleBinding: Binding<Bool> {
        Binding(
            get: { imageVisible },
            set: { visible in
                imageVisible = visible
                guard let id = documentId, let store = documentStore,
                      let doc = store.resolveDocument(id) else { return }
                let payload = SourceViewSettings.metadata(settingShowImage: visible, in: doc.metadata)
                Task { @MainActor in
                    // A metadata-only change: every cached copy takes it, the outline's included (#6657).
                    if let saved = try? await store.documentService.updateDocument(id, metadataPayload: payload) {
                        store.refreshLocalContent(saved)
                    }
                }
            }
        )
    }

    var readerToolbar: some View {
        ReaderToolbar(
            style: .quiet,
            onShowInfo: {
                NotificationCenter.default.post(name: .previewShowInfo, object: nil)
            },
            scalePercent: Int(scale * 100),
            zoomIn: zoomIn,
            zoomOut: zoomOut,
            fitToWindow: fitToWindow,
            actualSize: actualSize,
            textBoxesEnabled: $ocrBoxesEnabled,
            imageEnabled: imageVisibleBinding,
            annotationsEnabled: $annotationsEnabled,
            regionsEnabled: $regionsEnabled,
            linesEnabled: $linesEnabled,
            baselinesEnabled: $baselinesEnabled,
            selectionEnabled: $selectionEnabled,
            inlineTextEnabled: $inlineTextEnabled,
            orderNumbersEnabled: $showOrderNumbers,
            boundingBoxesEnabled: $showBoundingBoxes,
            shadeByOrderEnabled: $shadeByOrder,
            segmentEditingEnabled: windowState.map { state in
                Binding(get: { state.isEditingSegments }, set: { state.isEditingSegments = $0 })
            },
            regionLegend: RegionColours.legend(of: ocrGeometry?.boxes.compactMap(\.tone) ?? []),
            segmentsFilter: $sourceFilter,
            segmentsFilterOptions: sourceFilterOptions,
            segmentsFilterCount: SegmentsFilter.count(of: sourceFilterResult, total: sourceFilterTotal),
            filterText: $pageFindQuery
        )
    }
}

extension ZoomableImagePreview {
    /// The main canvas: tracking image + box overlays + the magnification
    /// family cluster (mini-map / zoom pill / loupe + magnifier toggles,
    /// bottom-right — Daniel, 2026-08-29) + the magnifier strip. Extracted
    /// from `body` (2026-08-29) for the type-length budget.
    var canvasArea: some View {
        // Main content area. The reader toolbar (zoom / magnifier / loupe /
        // edit / annotation) now lives at the BOTTOM of the canvas via the
        // shared ReaderToolbar (#2423), so the image and PDF readers present
        // one identical, persistent bar.
        // The strip lies along the page's lines (#5411): a row under the page, or a column beside it.
        // One AnyLayout, so turning it never rebuilds the image view.
        let stripAxis: Axis = magnifierEnabled ? magnifierAxis : .horizontal
        let stack: AnyLayout = stripAxis == .vertical
            ? AnyLayout(HStackLayout(spacing: 0)) : AnyLayout(VStackLayout(spacing: 0))
        return ZStack(alignment: .bottomTrailing) {
            stack {
                // An AI redraw is TEXT, so it renders in WebKit rather than
                // through the image canvas (#4329's `WebContentCanvas`, which
                // already draws sanitized SVG with scripts disabled). It has
                // its own frame, so no OCR box or region overlay is drawn over
                // it — `overlayFrameMatches` skips them, which is the honest
                // answer for a picture that never had those coordinates.
                if let svgRenditionMarkup {
                    WebContentCanvas(content: svgRenditionMarkup, kind: .svg)
                        .frame(maxWidth: .infinity, maxHeight: .infinity)
                } else if let svgRenditionError {
                    ContentUnavailableView(
                        "Couldn't show this redraw",
                        systemImage: "exclamationmark.triangle",
                        description: Text(svgRenditionError)
                    )
                } else if renderedImage != nil || url != nil {
                    ImageWithCursorTracking(
                        url: url,
                        // A backend-rendered rendition WINS over the
                        // high-res source (2026-08-20 bbox review, D2).
                        // The old `highResImage ?? renderedImage` let the
                        // zoom-triggered source fetch replace the very
                        // rendition the user chose to look at — different
                        // pixels, and for a crop/rotate/deskew/split
                        // rendition a different FRAME, which moves every
                        // box on the page.
                        overrideImage: renditionOverrideImage ?? renderedImage ?? highResImage,
                        // Rendition index in the key: a flip counts as
                        // an ITEM change so the view refits — renditions
                        // have different pixel sizes, and preserving
                        // apparent width left one at 70% and the next at
                        // 26% (Daniel, 2026-08-22).
                        itemKey: "\(documentId ?? "")#r\(renditionIndex)",
                        focusRegion: focusRegion,
                        scale: $scale,
                        cursorPosition: $cursorPosition,
                        imageSize: $imageSize,
                        geometry: $geometry,
                        minScale: minScale,
                        maxScale: maxScale,
                        loupeEnabled: loupeIsOn,
                        loupeLocked: loupeLocked,
                        loupeMagnification: Binding(
                            get: { CGFloat(loupeMagnification) },
                            set: { loupeMagnification = Double($0) }
                        ),
                        loupeSize: Binding(
                            get: { CGFloat(loupeSize) },
                            set: { loupeSize = Double($0) }
                        ),
                        coordinator: $imageCoordinator,
                        onPointer: { pointerFeed.publish($0) },
                        imageVisible: imageVisible,
                        doubleClickZooms: !SegmentShapes.clicksPlacePoints(
                            kind: windowState?.shapeKind ?? .box, isEditing: windowState?.isEditingSegments == true
                        ),
                        reportsCursor: magnifierEnabled,
                        documentOverlay: PreviewPointerProfile.timingOverlay { documentOverlay }
                    )
                    .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .center)
                    .overlay(alignment: .topLeading) {
                        boxOverlays
                    }
                } else {
                    ProgressView()
                        .controlSize(.small)
                        .frame(maxWidth: .infinity, maxHeight: .infinity)
                }

                // The magnifier strip, along the page's lines (#5411): under the page, or beside it
                if magnifierEnabled, let img = image {
                    Divider()
                    MagnifierPanelView(
                        image: img,
                        cursorPosition: magnifierPosition,
                        imageSize: imageSize,
                        magnification: Binding(
                            get: { CGFloat(panelMagnification) },
                            set: { panelMagnification = Double($0) }
                        ),
                        panelHeight: Binding(
                            get: { CGFloat(panelHeight) },
                            set: { panelHeight = Double($0) }
                        ),
                        isLocked: $magnifierLocked,
                        onLockToggle: {
                            if !magnifierLocked {
                                // Locking - save the current magnifier position
                                lockedPosition = cursorPosition
                            }
                            magnifierLocked.toggle()
                        },
                        placement: magnifierPlacement,
                        axis: stripAxis
                    )
                    .frame(width: stripAxis == .vertical ? CGFloat(panelHeight) : nil,
                           height: stripAxis == .vertical ? nil : CGFloat(panelHeight))
                }
            }
            .background(Color(nsColor: .windowBackgroundColor))

            // The magnification family, TOP-right (Daniel, 2026-08-30 —
            // moved up from the bottom corner): mini-map on top, zoom pill
            // under it, loupe + magnifier-bar toggles below.
            //
            // The map follows the user's EXPLICIT open/close — the cluster's
            // chevron (`miniMapVisible`) — not the zoom level (Daniel,
            // 2026-09-06: "if the map is open keep it open as we swipe left
            // and right or up and down"). The old `isActuallyZoomed ||
            // loupeIsOn` content gate hid the map on every swipe, because a
            // sibling step re-fits the image to whole-window (`pendingFitOn-
            // NextImage`) so `visible` widens back to ~1 and the page no
            // longer reads as "actually zoomed". #771's auto-hide yields to
            // the explicit user-open; the chevron (persisted) is how the map
            // is dismissed.
            PreviewZoomMapCluster(
                scalePercent: Int(scale * 100),
                zoomIn: zoomIn,
                zoomOut: zoomOut,
                fitToWindow: fitToWindow,
                actualSize: actualSize,
                loupeEnabled: $loupeEnabled,
                magnifierEnabled: $magnifierEnabled,
                map: {
                if let img = image {
                    NavigatorMiniMap(
                        image: img,
                        visibleRect: geometry.visible,
                        onRectangleDragged: { normalizedOrigin in
                            imageCoordinator?.scrollToNormalizedPosition(normalizedOrigin)
                        }
                    )
                    .frame(width: 150, height: 100)
                }
            })
            // Pin to the TOP-right corner regardless of the ZStack's
            // bottom-anchored alignment (the magnifier strip still slides
            // from the bottom edge, so the cluster no longer needs to
            // dodge it).
            .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topTrailing)
            // A strip beside the page (#5411) would sit under the cluster: keep the cluster on the page.
            .padding(.trailing, stripAxis == .vertical ? CGFloat(panelHeight) : 0)
        }
        .overlay(alignment: .bottom) {
            // The quiet refusal (Daniel, 2026-09-04): a box-gated mark that
            // found no box says WHY, briefly, and goes away on its own.
            if let notice = windowState?.markupNotice {
                Text(notice)
                    .font(.caption)
                    .foregroundStyle(.secondary)
                    .padding(.horizontal, 10)
                    .padding(.vertical, 5)
                    .background(.regularMaterial, in: Capsule())
                    .padding(.bottom, 14)
                    .transition(.opacity)
                    .allowsHitTesting(false)
                    .accessibilityIdentifier("previewMarkupNotice")
            }
        }
        .onHover { inside in
            hoveringCanvas = inside
            applyMarkupCursor()
        }
    }
}

extension ZoomableImagePreview {
    /// The armed tool's cursor, applied while the pointer is over the canvas
    /// (Daniel, 2026-08-30: "when we change tools for markup, the cursor
    /// changes"). `.set()` rather than push/pop — tool changes mid-hover
    /// would unbalance a stack.
    func applyMarkupCursor() {
        guard hoveringCanvas else { return }
        switch windowState?.activeMarkupTool {
        case .textSelect, .note: NSCursor.iBeam.set()
        case .check: NSCursor.pointingHand.set()
        // Select is the DEFAULT tool now (2026-09-02) — the plain pointer,
        // not a crosshair over every page.
        case .select: NSCursor.arrow.set()
        case .drawRegion, .line, .highlight, .wordSelect: NSCursor.crosshair.set()
        default: NSCursor.arrow.set()
        }
    }
}

#endif
