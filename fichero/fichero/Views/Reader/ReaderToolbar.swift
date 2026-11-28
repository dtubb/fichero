import SwiftUI

// MARK: - Icon hit target (#4479)

extension View {
    /// The house hit target for a `.buttonStyle(.plain)` icon button.
    ///
    /// `.plain` strips the default padding and background, so a bare
    /// `Image(systemName:)` label is clickable only where the glyph is DRAWN —
    /// about 13pt for a default SF Symbol. That is Daniel's "you can't properly
    /// click on an icon": the button works when hit, it is simply a fifth of the
    /// area it looks, so aiming fails rather than clicking.
    ///
    /// 28pt on Mac / 44pt on touch is not a value chosen here — it is
    /// `MiniToolbar.touchTargetSide`, the policy the sidebar's bottom toolbar
    /// and this file's own collapse buttons already use. 24 buttons across six
    /// reader files missed it, including thirteen in `ReaderToolbar+Controls`,
    /// the same toolbar as the two that had it.
    ///
    /// Applied to the LABEL, not the Button, and last in the chain: it must
    /// wrap whatever tint/scale/font modifiers the icon already carries, and
    /// those differ across the 24 sites.
    ///
    /// `contentShape` makes the whole frame clickable rather than just the
    /// opaque glyph pixels inside it — without it the frame enlarges the layout
    /// and not the target, which would look like a fix and change nothing.
    func readerIconTarget() -> some View {
        frame(
            minWidth: MiniToolbar<EmptyView, EmptyView>.touchTargetSide,
            minHeight: MiniToolbar<EmptyView, EmptyView>.touchTargetSide
        )
        .contentShape(Rectangle())
    }
}

// MARK: - ReaderToolbar

/// One unified, persistent reader toolbar shared by the image viewer and the PDF
/// viewer (#2423 / #2421). It sits at the **bottom** of the canvas and renders
/// every tool section for every document type, **disabling (greying)** the tools
/// that don't apply to the current document instead of hiding them — so the bar
/// is stable and the user always sees the full capability set.
///
/// Capability is expressed by which inputs the host passes:
///   • `pageNav == nil`           → page navigation greyed (e.g. a single image)
///   • `magnifierEnabled == nil`  → magnifier-panel toggle greyed (e.g. a PDF page)
///   • `loupe* == nil`            → loupe greyed
///   • `isEditing == nil`         → image-edit greyed (e.g. a PDF page)
///   • `onAnnotate == nil`        → annotation section greyed
///
/// Split-axis (h/v) buttons are injected automatically by `MiniToolbar` from the
/// `\.splitAxisActions` environment, so split keeps working for both viewers.
///
/// The control sections live in `ReaderToolbar+Controls.swift` and the overflow /
/// layout menus in `ReaderToolbar+Overflow.swift`; the shared value types are in
/// `ReaderToolbarTypes.swift`. This file owns the layout spine (`body`), the
/// cluster wiring, and the collapsible-cluster helper.
/// How much the bar shows (Daniel, 2026-08-29: "the bottom bar goes quiet").
/// `.full` keeps the historical everything-bar (iOS still uses it); `.quiet`
/// is the library-bottom grammar — what-to-show / info / page layout / pin
/// only. On the Mac preview surfaces, zoom+loupe+magnifier moved to the
/// floating cluster beside the mini-map, paging+renditions to the pane head,
/// and annotation to the head's slide-out markup row — and every "…" overflow
/// menu is gone ("I hate that").
enum ReaderToolbarStyle {
    case full
    case quiet
}

struct ReaderToolbar: View {
    // On compact width (iPhone) the desktop-centric zoom in/out + fit/actual-size
    // controls are dropped — pinch-zoom is the platform idiom there, so the
    // explicit scaling buttons are clutter (#2549). macOS reports `nil` and
    // iPad-regular reports `.regular`, so both keep the full control set; only
    // `.compact` (iPhone) hides zoom/fit. Page navigation is kept on every size
    // class — a reader still needs to turn pages.
    @Environment(\.horizontalSizeClass) private var horizontalSizeClass
    // `internal` (not `private`) so `closePane` in ReaderToolbar+Controls.swift
    // can read it — a `private` member is invisible to an extension in another file.
    @Environment(\.splitAxisActions) var splitAxisActions
    @AppStorage("readerToolbar.pageNavExpanded") private var pageNavExpanded = false
    @AppStorage("readerToolbar.zoomExpanded") private var zoomExpanded = false
    @AppStorage("readerToolbar.toolsExpanded") private var toolsExpanded = false

    private var isCompact: Bool { horizontalSizeClass == .compact }

    // ─── Style (Daniel, 2026-08-29) ───
    var style: ReaderToolbarStyle = .full

    // ─── Info/metadata (quiet style; nil ⇒ hidden) ───
    /// The quiet bar's ⓘ — toggles the metadata surface (the inspector).
    var onShowInfo: (() -> Void)?

    // ─── Pane chrome (the PDF reader supplies these; the image viewer leaves nil) ───
    var title: String?
    var onClose: (() -> Void)?
    /// True when the pane is inside an active split — the × collapses the split.
    var isInSplit: Bool = false

    // ─── Page navigation (nil ⇒ greyed) ───
    var pageNav: ReaderPageNav?

    // ─── Rendition navigation (nil, or a single rendition ⇒ hidden) ───
    // A different axis from pages: pages change WHAT you read, renditions
    // change how the same page looks (2026-08-20 bbox review). Hidden rather
    // than greyed when there is nothing to switch between — an always-visible
    // control that never does anything is the clutter the dead-simple-UX rule
    // forbids, and page nav is greyed only because a reader always expects it.
    var renditionNav: ReaderRenditionNav?

    // ─── Page layout (#2090; nil ⇒ picker hidden — nothing to arrange) ───
    var pageLayout: Binding<PageLayoutMode>?

    // ─── Zoom (always available for both image + PDF) ───
    var scalePercent: Int
    var zoomIn: () -> Void
    var zoomOut: () -> Void
    var fitToWindow: () -> Void
    var actualSize: () -> Void

    // ─── Magnifier panel (image only; nil ⇒ greyed) ───
    var magnifierEnabled: Binding<Bool>?

    // ─── OCR text boxes overlay (#4309; image only, nil ⇒ greyed) ───
    /// Toggles the word/line bounding boxes captured by the transcription pass
    /// as an overlay on the page image.
    var textBoxesEnabled: Binding<Bool>?
    /// The IMAGE layer (ruled 2026-09-27, Q2): the page's pixels on or off, the overlays left as
    /// they are -- "overlays without the image" is a view the maintainer wants. nil where the
    /// canvas has no image to hide.
    var imageEnabled: Binding<Bool>?
    /// Annotation overlays show/hide (what-to-show menu, 2026-08-30).
    var annotationsEnabled: Binding<Bool>?
    /// Saved region marks show/hide (what-to-show menu, 2026-08-31).
    var regionsEnabled: Binding<Bool>?
    /// Show Lines: the line segments on the page (`SegmentHierarchy.shows`).
    var linesEnabled: Binding<Bool>?
    /// Draw each recognised word's text INSIDE its box (2026-08-31).
    var inlineTextEnabled: Binding<Bool>?
    /// "Show Order Numbers": the reading number on each line (the Preview's Display menu).
    var orderNumbersEnabled: Binding<Bool>?
    /// "Show Bounding Box": the box beside a polygon or baseline (the Preview's Display menu).
    var boundingBoxesEnabled: Binding<Bool>?
    /// "Shade by Reading Order": this pane's switch; nil hides it.
    var shadeByOrderEnabled: Binding<Bool>?
    /// The segment-editing MODE (#5114). Lives in this menu because the ruling put it
    /// with the view's other options. nil where there are no segments to edit.
    var segmentEditingEnabled: Binding<Bool>?
    /// The page's region hues, in region reading order: the menu's legend, each region's swatch with its
    /// gradient (`source.editor.hierarchy.legend`, #5426). Empty: no legend.
    var regionLegend: [Int] = []
    /// The page's segment filter (#7102): the Segments pane's bar, the app's one filter field, in this bar. nil
    /// where the canvas has no segments to filter; then the bar has no field.
    var segmentsFilter: Binding<SegmentsFilter>?
    var segmentsFilterOptions = SegmentsFilter.Options()
    var segmentsFilterCount: (matched: Int, total: Int)?

    /// The quiet bar's Filter text (`panes.chrome.one-filter-pattern`): what to find on the page image; its matches are
    /// highlighted there (`PageFind`). Nil where the surface has nothing to find in, and the field is then inert.
    var filterText: Binding<String>?

    // ─── Loupe (image + PDF; nil ⇒ greyed) ───
    var loupeEnabled: Binding<Bool>?
    var loupeLocked: Binding<Bool>?
    var loupeMagnification: Binding<Double>?

    // ─── Image editing (image only; nil ⇒ greyed) ───
    /// Drives the host's view↔edit toggle. Lives here — at the bottom, on the same
    /// baseline as the zoom/loupe icons — instead of floating over the split
    /// control, which is the #2421 overlap this bar removes.
    var isEditing: Binding<Bool>?

    // ─── Annotation (image + PDF; nil ⇒ greyed) ───
    var onAnnotate: ((ReaderAnnotationTool) -> Void)?

    // ─── Pin (PDF only; nil ⇒ hidden, it is pane chrome not a tool) ───
    var isPinned: Binding<Bool>?
    var onTogglePin: (() -> Void)?

    // Primary controls (chrome / page-nav / zoom / fit) stay inline; the
    // secondary tools (magnifier / loupe / edit / annotation) collapse into a
    // trailing '…' menu when the pane is too narrow to show them — e.g. two PDF
    // panes side by side (#2488). `ViewThatFits` picks the inline row when it
    // fits and falls back to the overflow menu otherwise, so the bar never
    // wraps or crams. Mirrors the content-rail overflow pattern (#1733).
    var body: some View {
        switch style {
        case .full:
            fullBody
        case .quiet:
            quietBody
        }
    }

    private var fullBody: some View {
        MiniToolbar(content: {
            chromeSection
            pageNavCluster
            renditionSection
            pageLayoutSection
            Spacer(minLength: 0)
            adaptiveToolsRow
            Spacer()
        }, trailing: {
            pinButton
        })
    }

    /// The QUIET bar (Daniel, 2026-08-29): the library-bottom grammar —
    /// what-to-show, metadata, page layout. No zoom, no magnifier/loupe, no
    /// annotation entries, no "…" overflow. Every control that left this bar
    /// landed per the spec: paging + renditions in the pane head, markup in
    /// the head's slide-out row, the magnification family in the floating
    /// cluster beside the mini-map.
    private var quietBody: some View {
        MiniToolbar(content: {
            chromeSection
            if let segmentsFilter {
                SegmentsFilterBar(filter: segmentsFilter, options: segmentsFilterOptions, count: segmentsFilterCount)
                    .frame(maxWidth: 360)
            }
            Spacer(minLength: 0)
            pageLayoutSection
            Spacer()
        }, trailing: {
            pinButton
            // Metadata · Filter at the far right, the shared controls of every bar (`panes.chrome.one-filter-pattern`,
            // owner 2026-11-27). The Filter is the segments bar in the middle when the page has segments (#7102); the
            // find-on-page field stands in where it has none.
            whatToShowMenu
            if segmentsFilter == nil { filterField }
        })
    }

    /// What-to-show (Daniel, 2026-08-31): the library bottom bar's METADATA
    /// glyph — `switch.2`, the same one `LibraryRowAttributesButton` uses —
    /// not an eye, so "choose what this surface displays" reads the same in
    /// both windows. Four display switches, nothing else: the ⓘ entry went
    /// because the inspector has its own affordances.
    /// Whether the What to show menu has anything to switch: false on the placeholder bar of a page still loading (or whose
    /// original failed to load), which holds the bar's geometry with the glyph in place, greyed
    /// (`source.preview.what-to-show-always-there`, #6010).
    nonisolated static func whatToShowHasSwitches(hasTextBoxes: Bool, hasAnnotations: Bool, hasImage: Bool) -> Bool {
        hasTextBoxes || hasAnnotations || hasImage
    }

    private var whatToShowHasSwitches: Bool {
        Self.whatToShowHasSwitches(hasTextBoxes: textBoxesEnabled != nil, hasAnnotations: annotationsEnabled != nil,
                                   hasImage: imageEnabled != nil)
    }

    private var whatToShowMenu: some View {
        PaneMetadataButton {
            if !whatToShowHasSwitches { Text("Nothing to display yet") }
            if let imageEnabled {
                Toggle("Show Image", isOn: imageEnabled)
                    .help("Off, only the overlays are drawn -- boxes, lines and marks on a blank page")
                    .accessibilityIdentifier("previewShowImage")
                Divider()
            }
            if let annotationsEnabled {
                Toggle("Show Annotations", isOn: annotationsEnabled)
            }
            if let textBoxesEnabled {
                Toggle("Show Word Bounding Boxes", isOn: textBoxesEnabled)
            }
            if let regionsEnabled {
                Toggle("Show Regions", isOn: regionsEnabled)
            }
            if let linesEnabled {
                Toggle("Show Lines", isOn: linesEnabled)
                    .accessibilityIdentifier("previewShowLines")
            }
            if let inlineTextEnabled {
                Toggle("Show Text Inline", isOn: inlineTextEnabled)
            }
            if let boundingBoxesEnabled {
                Toggle("Show Bounding Box", isOn: boundingBoxesEnabled)
                    .accessibilityIdentifier("previewShowBoundingBoxes")
            }
            if textBoxesEnabled != nil || regionsEnabled != nil { TextReadoutToggles() }
            // The transcription font (#7103): it left the pane menu's Pane Options for the bars' options menus.
            if whatToShowHasSwitches { TranscriptionFontMenu() }
            if let orderNumbersEnabled {
                Toggle("Show Order Numbers", isOn: orderNumbersEnabled)
                    .accessibilityIdentifier("previewShowOrderNumbers")
            }
            if !regionLegend.isEmpty {
                Divider()
                // The legend (#5426): each region's hue, its gradient from first line to last.
                Section("Region Colours") {
                    ForEach(Array(regionLegend.enumerated()), id: \.offset) { position, hue in
                        Label {
                            Text("Region \(position + 1)")
                        } icon: {
                            SelectionStyle.regionLegendSwatch(hue: hue)
                        }
                    }
                    if let shadeByOrderEnabled {
                        Toggle("Shade by Reading Order", isOn: shadeByOrderEnabled)
                            .accessibilityIdentifier("previewShadeByOrder")
                    }
                }
            }
        }
        .help("Choose what this page displays — the image, annotations, word boxes, regions, inline text")
        .accessibilityLabel("What to show")
        .accessibilityIdentifier("previewWhatToShow")
        .disabled(!whatToShowHasSwitches)
    }

    /// Filter: what to find on the page; the lines that hold it are highlighted on the image (`PageFind`, owner
    /// 2026-11-27: "the filter is the find in document"). Inert where the surface gives no text to bind.
    private var filterField: some View {
        PaneFilterField(text: filterText ?? .constant(""), accessibilityID: "previewFilterField") {
            Text(filterText == nil ? "Nothing to filter yet" : "The lines that match are highlighted on the page")
        }
        .frame(minWidth: 90, maxWidth: 200)
        .disabled(filterText == nil)
        .help("Find on this page: the matching lines are highlighted")
    }

    @ViewBuilder
    private var infoButton: some View {
        if let onShowInfo {
            Button(action: onShowInfo) {
                Image(systemName: "info.circle")
                    .foregroundStyle(.secondary)
                    .readerIconTarget()
            }
            .buttonStyle(.plain)
            .help("Show metadata in the inspector")
            .accessibilityLabel("Show metadata")
            .accessibilityIdentifier("previewInfoButton")
        }
    }

    // `internal` (not `private`) so the control sections in
    // ReaderToolbar+Controls.swift and the menus in ReaderToolbar+Overflow.swift
    // can reuse it — a `private` member is invisible to an extension in another file.
    var sectionDivider: some View {
        Divider().frame(height: 16)
    }

    // MARK: - Clusters

    @ViewBuilder
    private var pageNavCluster: some View {
        if pageNav != nil {
            ReaderToolbarCluster(
                isExpanded: $pageNavExpanded,
                collapsedIcon: "chevron.left.chevron.right",
                collapsedHelp: "Show page controls"
            ) {
                pageNavSection
            }
        }
    }

    @ViewBuilder
    private var zoomCluster: some View {
        ReaderToolbarCluster(
            isExpanded: $zoomExpanded,
            collapsedIcon: "magnifyingglass",
            collapsedHelp: "Show zoom controls"
        ) {
            zoomSection
            fitSection
        }
    }

    @ViewBuilder
    private var secondaryToolsCluster: some View {
        ReaderToolbarCluster(
            isExpanded: $toolsExpanded,
            collapsedIcon: "ellipsis.circle",
            collapsedHelp: "Show reader tools"
        ) {
            inlineSecondaryTools
        }
    }

    /// The shared adaptive row keeps the reader on the same mini-toolbar
    /// budget/overflow policy as the library and sidebar surfaces (#3201).
    private var adaptiveToolsRow: some View {
        AdaptiveMiniToolbarRow {
            // Zoom/fit are desktop-centric; on compact width pinch-zoom handles
            // scaling, so we drop them to de-clutter the bar (#2549).
            if !isCompact {
                zoomCluster
            }
        } secondary: {
            secondaryToolsCluster
        } overflowMenu: {
            overflowMenu
        }
    }
}
