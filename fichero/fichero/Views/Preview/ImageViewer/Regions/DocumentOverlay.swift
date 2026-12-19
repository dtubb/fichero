import CoreGraphics

/// How a saved mark is drawn on the page: a wash, a bar under or through the words, a line, a box.
/// Top level for SwiftLint's nesting rule (it was `DocumentOverlay.Mark.Shape`).
enum DocumentOverlayMarkShape: Equatable { case wash, underline, strike, line, box }

/// What the one-transform overlay draws (#5020, #5142): the page's boxes and the selection, as
/// plain values, so the view only draws and this decides.
struct DocumentOverlay: Equatable {
    struct Box: Equatable {
        /// `[x, y, w, h]`, normalized, top-left origin.
        let bbox: [Double]
        let confidence: Double?
        /// The recognised words, drawn IN the box when `showsText` (the inline-text switch, and a
        /// machine sure enough of where the word is).
        var text: String = ""
        var showsText = false
        /// The segment's own shapes (polygon, path, point, baseline), drawn instead of the box when
        /// present (`SegmentShapes`).
        var shapes: [SegmentShapes.Drawn] = []
        /// No reading: drawn dashed and hollow, so what has no text yet can be seen and picked.
        var noReading = false
        /// The segment drawn, and its kind: what the box is called as an accessibility element (#5192).
        var segmentId: String?
        var kind = ""
        /// The segment it sits in: how a selection lights its children and shows its parent (#5426).
        var parentSegmentId: String?
        /// Its region's hue and its shade along the reading order (`RegionColours.Tone`); nil draws plain.
        var tone: RegionColours.Tone?
        /// A line's reading number, drawn when `showsOrderNumbers`.
        var orderNumber: Int?
        /// The segment's resolved direction (`SegmentStore`, from the page text), so its inline reading is
        /// set the way the line is written (#5411). Nil: not resolved.
        var direction: String?
    }

    var boxes: [Box] = []
    /// The library's transcription family for the inline words (#5438); nil draws in the system font.
    var transcriptionFamily: String?
    /// "Show Order Numbers" (Display menu): a small number on each line's box.
    var showsOrderNumbers = false
    /// "Show Bounding Box" (Display menu): the box around a polygon or baseline, drawn beside it, dashed and faint.
    var showsBoundingBoxes = false

    /// Whether a box's RECTANGLE is drawn. "Show Bounding Box" off hides every segment rectangle, plain boxes
    /// included (a box with shapes keeps its polygon or baseline; only the rectangle beside it goes).
    func drawsRectangle(of box: Box) -> Bool {
        Self.drawsRectangle(hasShapes: !box.shapes.isEmpty, showsBoundingBoxes: showsBoundingBoxes)
    }

    /// The one rule, for the image's overlay and the PDF page's annotations alike.
    static func drawsRectangle(hasShapes: Bool, showsBoundingBoxes: Bool) -> Bool { hasShapes || showsBoundingBoxes }

    /// The box BESIDE a shape: drawn only with Show Bounding Box on.
    var drawsRectangleBesideShapes: Bool { showsBoundingBoxes }

    /// "Shade by Reading Order" off: every box at full strength in its hue (`Tone.shaded`).
    mutating func shadeBoxes(byOrder: Bool) {
        for index in boxes.indices { boxes[index].tone = boxes[index].tone?.shaded(byOrder) }
    }

    /// Show ▸ Baselines and Show ▸ Selection. Baselines off: no baseline is drawn, on a box or on a selection. Selection
    /// off: nothing of the selection is drawn (no outline, no linked words, no dimming of the rest), except in Edit
    /// Segments, where the selection's handles are the editing.
    mutating func show(baselines: Bool, selection: Bool) {
        if !baselines {
            let keep = { (shape: SegmentShapes.Drawn) in shape.target != .baseline }
            for index in boxes.indices { boxes[index].shapes = boxes[index].shapes.filter(keep) }
            selectedShapes = selectedShapes.map { $0.filter(keep) }
        }
        if !selection, !isEditing {
            selected = []
            selectedSegmentIds = []
            selectedShapes = []
            selectedPoint = nil
            linkedWashes = []
        }
    }

    /// The finest level drawn: read once per draw, not once per box. Only it sets its reading inline.
    var finestLevel: SegmentHierarchy.Level { SegmentHierarchy.finestLevel(boxes.map(\.kind)) }

    /// Whether a box of `kind` sets its reading inline (#5411, `source.editor.inline-text-fits-its-box`):
    /// only the finest level drawn does. A region under lines does not -- its words are its lines', and its
    /// reading is every line joined, which drawn at the region's size ran off the page -- and with every level
    /// drawn at once (#5426) a line under its words does not set its reading over them.
    static func setsTextInline(kind: String, finest: SegmentHierarchy.Level) -> Bool {
        SegmentHierarchy.Level(kind: kind) >= finest
    }

    /// Each box's emphasis under the selection (`SegmentHierarchy.emphasis`), by segment id: selecting a parent
    /// lights its children and dims the rest; selecting a child shows its parent. Empty with no selection.
    var emphasis: [String: SegmentHierarchy.Emphasis] {
        guard !selectedSegmentIds.isEmpty else { return [:] }
        var parents: [String: String] = [:]
        for box in boxes {
            if let id = box.segmentId, let parent = box.parentSegmentId { parents[id] = parent }
        }
        return SegmentHierarchy.emphasis(
            of: boxes.compactMap(\.segmentId), parents: parents, selected: selectedSegmentIds
        )
    }

    /// The index of the smallest rect containing `point`, or nil (#5411, `source.editor.hover-picks-the-line`):
    /// the hover's rule, the same "smallest wins" a click uses, so a line inside a region is the line.
    static func smallestContaining(_ point: CGPoint, in rects: [CGRect]) -> Int? {
        rects.indices
            .filter { rects[$0].contains(point) }
            .min { rects[$0].width * rects[$0].height < rects[$1].width * rects[$1].height }
    }

    /// A saved annotation mark whose look is pure geometry -- a wash, a bar, a line, a box. The
    /// glyph and text marks (a check in the margin, a note, a star) and anything tappable stay in
    /// SwiftUI: there are few of them, and a note must stay tappable.
    struct Mark: Equatable {
        let shape: DocumentOverlayMarkShape
        let bbox: [Double]
        /// The person's chosen colour (data, not chrome), or nil for the default.
        let color: AnnotationRGBA?

        /// The shape an annotation draws as here, or nil when it is drawn elsewhere.
        static func shape(for kind: AnnotationKind) -> DocumentOverlayMarkShape? {
            switch kind {
            case .highlight: .wash
            case .underline: .underline
            case .strikethrough: .strike
            case .line: .line
            case .rating, .note, .bookmark: nil
            default: .box
            }
        }
    }

    /// The selected boxes' rects, normalized. Drawn in the SAME view and pass as the boxes, so a
    /// highlight can never sit a transform away from the box it marks.
    var selected: [[Double]] = []
    /// The selected boxes' segments: what lights their children and shows their parents (#5426).
    var selectedSegmentIds: Set<String> = []
    /// Each selected box's shapes, parallel to `selected`: outlined as themselves, and in Edit
    /// Segments given a handle per point and one per side to add a point (Reshape).
    var selectedShapes: [[SegmentShapes.Drawn]] = []
    /// The shape point the arrow keys nudge, normalized: its handle is drawn filled.
    var selectedPoint: [Double]?
    /// The entry-source highlight: a soft wash BEHIND the words (the passage a claim or a search
    /// hit came from). Drawn first.
    var entryWashes: [[Double]] = []
    /// Words lit by the Reader's text selection, sharper than the entry wash.
    var linkedWashes: [[Double]] = []
    /// Saved annotation marks drawn as geometry (`Mark`), frame-gated and switched by the host.
    var marks: [Mark] = []
    /// The annotation the Inspector has selected, drawn in the selection's own style.
    var selectedMark: [Double]?
    /// Ephemeral marquees (run scopes, not segments): dashed; the picked one solid. Their name
    /// badges are buttons and stay in SwiftUI.
    var marquees: [[Double]] = []
    var pickedMarquee: Int?
    /// Edit Segments is on: a selection shows its resize handles (never while reading).
    var isEditing = false
    /// This pane's selection is the window's focused one (`WindowState.focusedRegionSelection`):
    /// with a key window, the selection is emphasized; otherwise it dims, as Finder's does.
    var isFocusedPane = false
    /// The page these boxes are drawn on: the overlay view is named `SegmentPage-<id>` to accessibility,
    /// so `describe window` groups the drawn boxes by page (#5193).
    var documentId: String?

    static let empty = DocumentOverlay()

    /// The boxes a redraw of `dirty` (document coordinates) must paint, each with its document rect.
    /// AppKit asks for only the newly exposed strip when the page scrolls, and a box outside it is
    /// already on screen or not visible at all -- so a scroll of a 4,525-box page paints a handful.
    /// The order overlay's arrows (`segment-editor.order-overlay`): from each numbered line's start (its box's top-left,
    /// where its number sits) to the next number's, in number order. Page fractions.
    func orderArrows() -> [(from: [Double], to: [Double])] {
        let numbered = boxes.compactMap { box in box.orderNumber.map { ($0, box.bbox) } }
            .filter { $0.1.count >= 2 }.sorted { $0.0 < $1.0 }
        return zip(numbered, numbered.dropFirst()).compactMap { this, next in
            next.0 == this.0 + 1 ? (Array(this.1.prefix(2)), Array(next.1.prefix(2))) : nil
        }
    }

    func boxes(in dirty: CGRect, imageRect: CGRect) -> [(box: Box, rect: CGRect)] {
        boxes.compactMap { box in
            guard let rect = DocumentBoxMapping.rect(normalized: box.bbox, imageRect: imageRect),
                  rect.intersects(dirty) else { return nil }
            return (box, rect)
        }
    }

    /// Each selected rect's region tone, parallel to `selected(in:imageRect:)`: a selection is drawn in its region's hue
    /// (#6422, `colour.selection-takes-its-region-hue`); nil for a rect no box is drawn at (an artifact's geometry).
    func selectedTones(in dirty: CGRect, imageRect: CGRect) -> [RegionColours.Tone?] {
        let toneByBox = Dictionary(boxes.map { ($0.bbox, $0.tone) }, uniquingKeysWith: { first, _ in first })
        return selected.compactMap { bbox -> RegionColours.Tone?? in
            guard let rect = DocumentBoxMapping.rect(normalized: bbox, imageRect: imageRect), rect.intersects(dirty)
            else { return nil }
            return .some(toneByBox[bbox] ?? nil)
        }
    }

    /// The region boxes that light with the hovered and selected segments (#6422): each segment's nearest region
    /// ancestor drawn on the page, once each; a region itself lights nothing more.
    func litRegions(for segmentIds: [String]) -> [Box] {
        guard !segmentIds.isEmpty else { return [] }
        let byId = Dictionary(boxes.compactMap { box in box.segmentId.map { ($0, box) } }, uniquingKeysWith: { first, _ in first })
        var seen: Set<String> = []
        var lit: [Box] = []
        for id in segmentIds {
            var cursor = byId[id]?.parentSegmentId
            var hops = 0
            while let current = cursor, hops < 16 {
                if let box = byId[current], box.kind == "region" {
                    if seen.insert(current).inserted { lit.append(box) }
                    break
                }
                cursor = byId[current]?.parentSegmentId
                hops += 1
            }
        }
        return lit
    }

    /// The selected rects a redraw of `dirty` must paint.
    func selected(in dirty: CGRect, imageRect: CGRect) -> [CGRect] {
        Self.rects(selected, in: dirty, imageRect: imageRect)
    }

    /// Any list of normalized rects, reduced to those a redraw of `dirty` must paint.
    static func rects(_ list: [[Double]], in dirty: CGRect, imageRect: CGRect) -> [CGRect] {
        list.compactMap { bbox in
            guard let rect = DocumentBoxMapping.rect(normalized: bbox, imageRect: imageRect),
                  rect.intersects(dirty) else { return nil }
            return rect
        }
    }
}
