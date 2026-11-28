import SwiftUI

// MARK: - Preview pane head ↔ canvas chrome seam (Daniel, 2026-08-29)
//
// The Preview restructure moves paging and the renditions switcher out of the
// bottom ReaderToolbar and into the pane HEAD (pages ‹ › left of the
// breadcrumb; renditions as a head menu, the reader's transcript/translation
// grammar). The head lives on ContentView while the state lives deep inside
// ZoomableImagePreview / PDFPageWithToolbar, so the canvas PUBLISHES its
// chrome into this observable and the head renders from it.
//
// One instance per ContentView (per window). With split preview panes both
// sides write here and the last active writer wins — the same
// last-writer-wins the focused-value zoom actions already accept.

/// What the preview head needs to know about the mounted canvas.
@MainActor
@Observable
final class PreviewPaneChrome {
    /// Page/sibling stepping for the head's ‹ › cluster. Supplied by the PDF
    /// page controller or the image viewer's sibling walk; nil hides count.
    var pageNav: ReaderPageNav?

    /// Display names of the shown page's renditions, engine order. Empty (or
    /// a single entry) hides the head's renditions menu — a menu with nothing
    /// to switch to is the menu lying.
    var renditionNames: [String] = []
    var renditionIndex: Int = 0
    /// Flips the canvas to the chosen rendition index.
    var selectRendition: ((Int) -> Void)?

    /// Whether the mounted canvas has segments to edit, so the head shows the Edit Segments
    /// switch (ruled 2026-09-27, Q3: in the head AND in What to show). Only the image canvas
    /// publishes it today; a PDF or a workflow canvas leaves it false and the head shows nothing.
    var canEditSegments = false
    /// Which segment verbs the mounted canvas ACTS on while editing segments. The head offers only these
    /// (`SegmentVerbs.offered`): a control that does nothing is not shown.
    var segmentVerbs: SegmentVerbs = .all
    /// The page's display switches, for the pane menu's Pane Options ▸ Show ▸ (#6741); nil before a canvas publishes.
    var showSwitches: SourceShowSwitches?

    /// Clears everything a departing canvas published, so a pane that swaps
    /// from image to PDF (or to a non-visual document) doesn't keep serving
    /// the old canvas's controls.
    func reset() {
        pageNav = nil
        renditionNames = []
        renditionIndex = 0
        selectRendition = nil
        canEditSegments = false
        segmentVerbs = .all
        showSwitches = nil
    }
}

/// The segment verbs a canvas acts on in Edit Segments. An image page acts on all of them; a PDF page
/// (2026-09-28) selects and reshapes, and draws, moves, deletes and joins nothing yet -- so its head
/// offers none of those (`source.editor.reshape`'s Not yet names each one).
struct SegmentVerbs: OptionSet, Equatable {
    let rawValue: Int
    /// The Shape tool's kind menu: Polygon, Baseline -- drawing new segments.
    static let draw = SegmentVerbs(rawValue: 1 << 0)
    static let delete = SegmentVerbs(rawValue: 1 << 1)
    static let join = SegmentVerbs(rawValue: 1 << 2)
    static let reshape = SegmentVerbs(rawValue: 1 << 3)
    static let all: SegmentVerbs = [.draw, .delete, .join, .reshape]
    /// A PDF page: select and reshape only.
    static let pdfPage: SegmentVerbs = [.reshape]

    /// The head controls offered, by accessibility identifier, in the row's order: the one rule the
    /// markup row draws from and its test reads.
    static func offered(_ verbs: SegmentVerbs, isEditing: Bool, selectionCount: Int) -> [String] {
        var out: [String] = []
        if isEditing, verbs.contains(.draw) { out.append("previewMarkupShapeKind") }
        if selectionCount > 0, verbs.contains(.delete) { out.append("previewMarkupDelete") }
        if selectionCount >= 2, verbs.contains(.join) { out.append("previewMarkupCombine") }
        return out
    }
}

// MARK: - Notification seams

extension Notification.Name {
    /// The head's markup row picked an annotation tool. `object` is a
    /// `PreviewMarkupTool` raw value. The image/PDF canvases observe this the
    /// way they observe `.previewSiblingSwipe`.
    static let previewAnnotateTool = Notification.Name("previewAnnotateTool")

    /// The head's markup row invoked a REGION verb (select / draw-region /
    /// delete / combine). `object` is a `PreviewRegionVerb` raw value.
    /// SEAM for the preview-regions lane: the region hit-testing/move/delete/
    /// combine work observes this; nothing consumes it here by design.
    static let previewRegionVerb = Notification.Name("previewRegionVerb")

    /// The quiet bottom bar's info/metadata button. ContentView observes and
    /// toggles the inspector sidebar for this window.
    static let previewShowInfo = Notification.Name("previewShowInfo")
}

/// The markup tools of the head's slide-out row (Daniel, 2026-08-29:
/// Preview.app's markup bar is the model).
enum PreviewMarkupTool: String, CaseIterable, Identifiable {
    /// Text selection — Preview.app's A| tool, FIRST in the bar (Daniel,
    /// 2026-08-30). Arms selecting recognised/transcribed text on surfaces
    /// that have it; no consumer yet (reader text is the first).
    case textSelect
    case select
    /// Word-boundary marquee (Daniel, 2026-08-30, ruling 2): a drag selects
    /// the recognised WORD boxes it touches — select words, not pixels — so
    /// region boxes can be deleted or promoted at word granularity.
    case wordSelect
    case drawRegion
    case line
    case highlight
    case note
    /// Star/bookmark — "star anything" (Daniel, 2026-08-30); persists as
    /// the bookmark annotation kind on whatever surface consumes it.
    case star
    /// Check a paragraph/line to come back to it (Daniel, 2026-08-30, the
    /// iPad reading discipline): click by a line, ✓; again ✓✓; again ✓✓✓;
    /// again clears. Persists as the rating kind (1–3).
    case check

    var id: String { rawValue }

    var icon: String {
        switch self {
        case .textSelect: "character.cursor.ibeam"
        case .select: "cursorarrow"
        case .wordSelect: "text.viewfinder"
        case .drawRegion: "rectangle.dashed"
        case .line: "line.diagonal"
        case .highlight: "highlighter"
        case .note: "note.text"
        case .star: "star"
        case .check: "checkmark"
        }
    }

    var label: String {
        switch self {
        case .select: "Select"
        case .wordSelect: "Select Words"
        // The one Shape tool (ruled 2026-09-27, Q1): Draw Region merged into it.
        case .drawRegion: "Shape"
        case .line: "Line"
        case .textSelect: "Select Text"
        case .highlight: "Highlight"
        case .note: "Text Note"
        case .star: "Star"
        case .check: "Check"
        }
    }

    /// Tools the annotation machinery already persists (highlight/note draw a
    /// region and save via AnnotationStore). The rest are the preview-regions
    /// lane's verbs or future drawing kinds.
    var mapsToAnnotationKind: Bool {
        self == .highlight || self == .note
    }
}

/// Region-curation verbs (delete/combine act on the selection the
/// preview-regions lane owns; select/drawRegion arm its interactions).
enum PreviewRegionVerb: String {
    case select
    case draw
    case delete
    case combine
}

// MARK: - Highlight style (split-button state, Daniel 2026-08-29)

/// The highlight split-button's persistent state: one of five colors, or an
/// underline/strikethrough mode — Preview.app's highlight menu. The COLOR
/// persists to the engine on each saved highlight (`addNote(color:)` already
/// carries it); underline and strikethrough save as their OWN annotation kinds
/// (`AnnotationBar`, `ZoomableImagePreviewMac+Annotations`), uncoloured.
enum PreviewHighlightStyle: String, CaseIterable, Identifiable {
    case yellow, green, blue, pink, purple
    case underline, strikethrough

    var id: String { rawValue }

    /// The five color cases, menu order.
    static var colors: [PreviewHighlightStyle] { [.yellow, .green, .blue, .pink, .purple] }

    var isColor: Bool { Self.colors.contains(self) }

    var label: String {
        switch self {
        case .yellow: "Yellow"
        case .green: "Green"
        case .blue: "Blue"
        case .pink: "Pink"
        case .purple: "Purple"
        case .underline: "Underline"
        case .strikethrough: "Strikethrough"
        }
    }

    /// The dot swatch / tint the control renders.
    var tint: Color {
        switch self {
        case .yellow: .yellow
        case .green: .green
        case .blue: .blue
        case .pink: .pink
        case .purple: .purple
        case .underline, .strikethrough: .secondary
        }
    }

    /// The engine-persisted color for a saved highlight — HEX, because the
    /// engine's `validate_annotation_color` accepts only `#RRGGBB[AA]` and
    /// would 422 a name. Apple system palette values. nil for the mode cases
    /// (they save an uncolored highlight until a backing kind exists).
    var persistedColor: String? {
        switch self {
        case .yellow: "#FFD60A"
        case .green: "#30D158"
        case .blue: "#0A84FF"
        case .pink: "#FF375F"
        case .purple: "#BF5AF2"
        case .underline, .strikethrough: nil
        }
    }

    /// The AppStorage key the split button and the canvases share.
    static let storageKey = "preview.highlightStyle"
}
