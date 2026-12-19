import SwiftUI

/// What the menu bar's Edit › Segments ▸ acts on (#5229; was the Segment menu, #5652): the focused Preview's Edit Segments state, its
/// selection, and its OWN verbs -- the same audited calls its toolbar and context menu make, so the
/// menu is one more way in, never a second implementation.
///
/// Equatable on what the menu shows and acts on, not on the closures (they capture the same view): a fresh value on
/// every Preview body pass was published as a new focused value each time, SwiftUI's "FocusedValue update tried to
/// update multiple times per frame". `identity` names the page and its boxes, so a closure over another page republishes.
struct SegmentMenuTarget: Equatable {
    /// The page shown and how many boxes it has: the closures act on that page's snapshot.
    var identity = ""
    let isEditing: Bool
    let selectionCount: Int
    let toggleEditing: () -> Void
    let canSelectAll: Bool
    let selectAll: () -> Void
    /// Select Same Kind (⌘⇧A): every segment of a kind the selection holds (`segment-editor.select-shift-toggles`).
    var selectSameKind: () -> Void = {}
    /// Next Doubtful Line: the next line the engine is least sure of (`segment-editor.low-confidence-lens`).
    var nextDoubtful: () -> Void = {}
    let delete: () -> Void
    /// Duplicate (⌘D), Copy, Cut and Paste of segments (`SegmentClipboard`, #7111), and whether copied segments wait on the pasteboard.
    var duplicate: () -> Void = {}
    var copy: () -> Void = {}
    var cut: () -> Void = {}
    var paste: () -> Void = {}
    /// Asked when the menu is validated, never while the pane draws: it reads the pasteboard.
    var canPaste: () -> Bool = { false }
    let join: () -> Void
    /// Join Lines in the Same Row (⌥⇧⌘J): the selection's lines, or the page's when none is selected, one line per row.
    var joinRows: () -> Void = {}
    /// Whether every selected line has a baseline to redraw its outline from (`segment-editor.edge.no-baseline`).
    let selectionHasBaselines: Bool
    let redraw: () -> Void
    /// Split Line at Point (⌘⇧K): the one selected line, cut at right angles to its baseline where it was last clicked.
    var splitAtPoint: () -> Void = {}
    /// Simplify Outline: fewer points on the selection's outlines and baselines.
    var simplify: () -> Void = {}
    /// Convert to Box (⌥⌘B): the selected polygons become their bounding rectangles.
    var convertToBox: () -> Void = {}
    /// Convert to Line / Convert to Region: the selection changes level (`segment-editor.convert-level`).
    var convertToLine: () -> Void = {}
    var convertToRegion: () -> Void = {}
    /// Add Line (one selected region) or Add Word (one selected line): the polygon tool armed at that level (#7083).
    var addVerb: SegmentShapes.DrawnLevel?
    var addDrawn: () -> Void = {}
    /// Whether Change Kind acts: every selected segment is a region or a line (`SegmentShapes.offersChangeKind`).
    var canChangeKind = false
    /// Make Region from Lines (⌘G) and Ungroup Region (no chord: ⇧⌘G shows or hides Items).
    var makeRegion: () -> Void = {}
    var ungroupRegion: () -> Void = {}
    /// Cut Words (⇧⌘W): the selected lines' readings cut into word segments.
    var cutWords: () -> Void = {}
    /// Cut Characters: the selected words cut into characters at their positions (`segment-editor.cut-characters`).
    var cutCharacters: () -> Void = {}
    /// Cut into Words / Cut into Characters on regions, lines or words (`source.editor.cut-into-words-or-characters`):
    /// the levels the selection can be cut into, and the cut.
    var cutIntoLevels: [SegmentCutter.Level] = []
    var cutInto: (SegmentCutter.Level) -> Void = { _ in }
    /// Whether the last Cut Words found words broken at a line's end, and Join Broken Words, which joins them.
    var hasBrokenWords = false
    var joinBrokenWords: () -> Void = {}
    /// Rotate 90°: each selected line's text orientation plus 90, one undoable edit (`source.segment.text-orientation`).
    var rotate90: () -> Void = {}
    /// Add Baseline: a proposed baseline on each selected line that has none.
    var addBaseline: () -> Void = {}
    /// The region types the engine offers for the shown page, for the Type submenu.
    var types: [RegionTypeChoice] = []
    /// Attribute to Last Hand (⌃⌘H) and Remove Hand: the selection's hand, through `HandAssignment` (#5161).
    var attributeToLastHand: () -> Void = {}
    var removeHand: () -> Void = {}
    let apply: (SegmentEdit.Attribute) -> Void

    static func == (lhs: Self, rhs: Self) -> Bool {
        lhs.identity == rhs.identity && lhs.isEditing == rhs.isEditing && lhs.selectionCount == rhs.selectionCount
            && lhs.canSelectAll == rhs.canSelectAll && lhs.selectionHasBaselines == rhs.selectionHasBaselines
            && lhs.addVerb == rhs.addVerb && lhs.canChangeKind == rhs.canChangeKind
            && lhs.hasBrokenWords == rhs.hasBrokenWords && lhs.types == rhs.types
    }
}

extension FocusedValues {
    @Entry var segmentMenu: SegmentMenuTarget?
}

/// Edit › Segments ▸' items (were Page › Segments, #6413). Each disabled item's reason is shown under it, as the issue asks: a menu
/// that greys out with no word is how Delete went undiscovered.
struct SegmentMenuContent: View {
    @FocusedValue(\.segmentMenu) private var target
    @FocusedValue(\.focusedPaneKind) private var focusedPane

    var body: some View {
        let editing = target?.isEditing == true
        let count = target?.selectionCount ?? 0
        Button(editing ? "Stop Editing Shape" : "Edit Shape") { target?.toggleEditing() }
            .disabled(target == nil)
        if let reason = Self.reason(hasPage: target != nil, selected: count) {
            Text(reason)
        }
        Divider()
        Button("Select All Segments") { target?.selectAll() }
            .disabled(target?.canSelectAll != true)
        Button("Select Same Kind") { target?.selectSameKind() }
            .keyboardShortcut("a", modifiers: [.command, .shift])
            .disabled(count == 0)
        // No chord yet: the spec's ⌘⌥N is the markup row's Note (`PreviewMarkupToolsRow`).
        Button("Next Doubtful Line") { target?.nextDoubtful() }
            .disabled(target == nil)
        // No chord of its own: Edit › Delete (⌘⌫) is the one keyed home and takes the segments when the Preview holds them
        // (`SegmentDeleteRoute`). A bare ⌫ here would take the key from every text field.
        Button(Self.deleteTitle(count), role: .destructive) { target?.delete() }
            .disabled(!Self.canDelete(selected: count))
        // ⌘D only while the Preview or the outline holds the focus: every other pane keeps its own (`SegmentClipboardRoute`).
        Button(SegmentClipboard.duplicateTitle(count)) { target?.duplicate() }
            .keyboardShortcut("d", modifiers: [.command])
            .disabled(!SegmentClipboardRoute.takesSelection(focusedPane: focusedPane, selectedSegments: count))
        // ⌘C, ⌘X and ⌘V are the Preview's own copy commands (`ZoomableImagePreviewMac`), so no chord here.
        Button("Copy Segments") { target?.copy() }
            .disabled(count == 0)
        Button("Cut Segments") { target?.cut() }
            .disabled(count == 0)
        Button("Paste Segments") { target?.paste() }
            .disabled(target?.canPaste() != true)
        Button(Self.joinTitle(count)) { target?.join() }
            .keyboardShortcut("j", modifiers: [.command, .option])
            .disabled(!Self.canJoin(selected: count))
        Button("Join Lines in the Same Row") { target?.joinRows() }
            .keyboardShortcut("j", modifiers: [.command, .option, .shift])
            .disabled(target == nil)
        // No chord yet: the spec's ⌘⇧R is Run Workflow on Selection's (`FocusedCommandButtons+Workflow`).
        Button("Redraw Outline from Baseline") { target?.redraw() }
            .disabled(Self.redrawReason(selected: count, hasBaselines: target?.selectionHasBaselines == true) != nil)
        if count > 0, let reason = Self.redrawReason(selected: count, hasBaselines: target?.selectionHasBaselines == true) {
            Text(reason)
        }
        Button("Split Line at Point") { target?.splitAtPoint() }
            .keyboardShortcut("k", modifiers: [.command, .shift])
            .disabled(!Self.canSplitAtPoint(selected: count, hasBaselines: target?.selectionHasBaselines == true))
        // No chord yet: the spec's ⌥⌘S is the markup row's (`PreviewMarkupToolsRow`).
        Button("Simplify Outline") { target?.simplify() }
            .disabled(count == 0)
        Button("Convert to Box") { target?.convertToBox() }
            .keyboardShortcut("b", modifiers: [.command, .option])
            .disabled(count == 0)
        Button(target?.addVerb == .word ? "Add Word" : "Add Line") { target?.addDrawn() }
            .disabled(target?.addVerb == nil)
        Menu("Change Kind") {
            Button("Region") { target?.convertToRegion() }
            Button("Line") { target?.convertToLine() }
        }
        .disabled(target?.canChangeKind != true)
        Button("Convert to Line") { target?.convertToLine() }
            .disabled(count == 0)
        Button("Convert to Region") { target?.convertToRegion() }
            .disabled(count == 0)
        Button("Make Region from Lines") { target?.makeRegion() }
            .keyboardShortcut("g", modifiers: [.command])
            .disabled(count < 2)
        Button("Ungroup Region") { target?.ungroupRegion() }
            .disabled(count == 0)
        Button("Rotate 90°") { target?.rotate90() }
            .disabled(count == 0)
        Button("Add Baseline") { target?.addBaseline() }
            .disabled(count == 0 || target?.selectionHasBaselines != false)
        Button("Cut Words") { target?.cutWords() }
            .keyboardShortcut("w", modifiers: [.command, .shift])
            .disabled(count == 0 || target?.selectionHasBaselines != true)
        Button("Cut Characters") { target?.cutCharacters() }
            .disabled(count == 0)
        ForEach(SegmentCutter.Level.allCases, id: \.self) { level in
            Button(level.title) { target?.cutInto(level) }
                .disabled(target?.cutIntoLevels.contains(level) != true)
        }
        Button("Join Broken Words") { target?.joinBrokenWords() }
            .disabled(target?.hasBrokenWords != true)
        Menu("Hand") {
            // No chord: ⌃⌘H is Hide Source's; the shortcut table assigns tools a free chord later.
            Button("Attribute to Last Hand") { target?.attributeToLastHand() }
            Button("Remove Hand") { target?.removeHand() }
        }
        .disabled(count == 0)
        Divider()
        SegmentAttributeMenu.Items(apply: { target?.apply($0) }, types: target?.types ?? [])
            .disabled(count == 0)
    }

    static func deleteTitle(_ count: Int) -> String { count > 1 ? "Delete \(count) Segments" : "Delete Segment" }

    /// Join says how many it joins, as Delete does.
    static func joinTitle(_ count: Int) -> String { count >= 2 ? "Join \(count) Segments" : "Join" }

    /// Delete needs a selection and no mode (#6413: the gate is going).
    static func canDelete(selected: Int) -> Bool { selected > 0 }

    /// Join needs two or more: one line joined to itself is not an edit (`segment-editor.merge-lines`).
    static func canJoin(selected: Int) -> Bool { selected >= 2 }

    /// Why Redraw Outline from Baseline cannot act; nil when it can. A line with no baseline is said, not
    /// guessed around: Add Baseline is the way on (`segment-editor.edge.no-baseline`).
    static func redrawReason(selected: Int, hasBaselines: Bool) -> String? {
        if selected == 0 { return "Select lines to redraw" }
        return hasBaselines ? nil : "Lines with no baseline cannot be redrawn: choose Add Baseline first"
    }

    /// Split Line at Point acts on ONE line with a baseline (`segment-editor.split-at-a-point`).
    static func canSplitAtPoint(selected: Int, hasBaselines: Bool) -> Bool { selected == 1 && hasBaselines }

    /// Why the segments' verbs cannot act, said once under Edit Segments; nil when they can.
    static func reason(hasPage: Bool, selected: Int) -> String? {
        if !hasPage { return "Show a page in \(SourcePane.name) to edit its segments" }
        return selected == 0 ? "Select segments on the page" : nil
    }
}

/// Whether Edit › Delete (⌘⌫) deletes segments instead of items: the Preview holds the focus and has segments selected.
enum SegmentDeleteRoute {
    static func takesDelete(focusedPane: PaneFocus?, selectedSegments: Int) -> Bool {
        focusedPane == .preview && selectedSegments > 0
    }
}

/// Edit › Segments ▸: the page's segments on the focused Preview's selection (#5229; was the Segment menu, then Page › Segments,
/// #6413), then a line's and a segment's verbs on the focused list's selection (#5652 slice 4, group 3).
struct SegmentsEditMenu: View {
    var body: some View {
        Menu("Segments") {
            SegmentMenuContent()
            Divider()
            FocusedLineVerbButtons()
        }
    }
}
