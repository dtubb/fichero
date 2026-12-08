@testable import Fichero
import Foundation
import Testing

/// The bars' labels follow the window toolbar's own text mode (Daniel,
/// 2026-08-31: "when the top toolbar has show text on, they should also show
/// text"). `ToolbarTextModeSync` is an `NSViewRepresentable` over AppKit KVO,
/// so what is testable is the WIRING: it must be mounted by BOTH bars — a bar
/// shown alone still has to follow — and it must read the toolbar's display
/// mode as "anything but icon-only means labels".
struct ToolbarTextModeSyncMountGuardTests {
    private func workflowBarSource() throws -> String {
        let url = try AppSource.root().appendingPathComponent(
            "Views/Shell/ContentView/Layout/ContentView+WorkflowBar.swift"
        )
        return try String(contentsOf: url, encoding: .utf8)
    }

    @Test("both the annotation bar and the workflow bar mount the sync")
    func bothBarsMountIt() throws {
        let source = try workflowBarSource()
        let mounts = source.components(
            separatedBy: ".background { ToolbarTextModeSync(showsLabels: $showWorkflowBarLabels) }"
        ).count - 1
        #expect(mounts == 2, "one bar lost the toolbar sync (\(mounts) mounts)")
        // Both insets are the mount points; neither may quietly drop it.
        #expect(source.contains("func annotationBarInset(sourceShowsPage: Bool) -> some View"))
        #expect(source.contains("AnnotationBar("))
        #expect(source.contains("showsLabels: showWorkflowBarLabels"))
    }

    @Test("anything but icon-only means labels, on attach and on every change")
    func displayModeMapsToLabels() throws {
        // The observer lives in its own file (file-length budget); the
        // mounts stay in ContentView+WorkflowBar.swift.
        let url = try AppSource.root().appendingPathComponent(
            "Views/Shell/ContentView/Layout/ToolbarTextModeSync.swift"
        )
        let source = try String(contentsOf: url, encoding: .utf8)
        // KVO callback (the pull) + the one mapping both pushes use: attach (#5275: the stored
        // flag wins on attach) and apply(showsLabels:) from the bars' context menu (2026-09-02).
        // Losing either desyncs a direction.
        #expect(source.contains("onChange?(toolbar.displayMode != .iconOnly)"))
        let pushes = source.components(separatedBy: "toolbarDisplayMode(forStoredLabels: showsLabels").count - 1
        #expect(pushes == 2, "a push site was lost (\(pushes))")
        // String KVO: Swift 6 refuses a key path to the main-actor property.
        #expect(source.contains("addObserver(self, forKeyPath: Self.keyPath"))
        // Idempotent: re-attaching to the same toolbar must not stack observers.
        #expect(source.contains("guard let toolbar, toolbar !== observedToolbar else { return }"))
        #expect(source.contains("if showsLabels != labelled { showsLabels = labelled }"))
    }
}

/// Markup-row shortcuts (Daniel, 2026-08-31): every tool gets ⌘⌥ + a mnemonic.
/// SwiftUI resolves duplicate shortcuts SILENTLY — the loser simply stops
/// working — so the letters must be unique, and none may be "l", which
/// `ImagePreviewMenuCommands` already spends on the Loupe over this very
/// surface.
struct PreviewMarkupShortcutUniquenessTests {
    /// Every single-character key literal following `marker`.
    private func letters(after marker: String, in source: String) -> [String] {
        var found: [String] = []
        var search = source.startIndex..<source.endIndex
        while let range = source.range(of: marker, range: search) {
            let rest = source[range.upperBound...]
            if let first = rest.first, rest.dropFirst().first == "\"" {
                found.append(String(first))
            }
            search = range.upperBound..<source.endIndex
        }
        return found
    }

    /// The markup ROW, where the tools, their keys and their tooltips live. This read
    /// `PreviewHeadControls.swift` and so found nothing since the row moved out of the head
    /// (2026-08-30) -- corrected 2026-09-28, as `editVerbsFollowTheSelection` was on 2026-09-27.
    private func headSource() throws -> String {
        try String(
            contentsOf: AppSource.root().appendingPathComponent(
                "Views/Shell/PaneHead/PreviewMarkupToolsRow.swift"
            ), encoding: .utf8
        )
    }

    @Test("no two preview-head controls claim the same ⌘⌥ letter")
    func lettersAreUnique() throws {
        let source = try headSource()
        // `key:` args feed toolButton's shortcut; the highlight split-button
        // and the zoom-controls toggle bind theirs directly.
        let keys = letters(after: "key: \"", in: source)
            + letters(after: ".keyboardShortcut(\"", in: source)
        #expect(keys.count >= 9, "the markup row lost its shortcuts (\(keys.count))")
        let duplicates = Set(keys.filter { key in keys.filter { $0 == key }.count > 1 })
        #expect(duplicates.isEmpty, "duplicate ⌘⌥ letters collide silently: \(duplicates.sorted())")
    }

    @Test("no markup shortcut is \"l\" — the Loupe owns it on this surface")
    func loupeLetterIsReserved() throws {
        let source = try headSource()
        let keys = letters(after: "key: \"", in: source)
            + letters(after: ".keyboardShortcut(\"", in: source)
        #expect(!keys.contains("l"))

        // The reservation is only meaningful while the Loupe still binds it.
        let menus = try String(
            contentsOf: AppSource.root().appendingPathComponent(
                "App/Menus/ImagePreviewMenuCommands.swift"
            ), encoding: .utf8
        )
        #expect(menus.contains(".keyboardShortcut(\"l\", modifiers: [.command, .option])"))
    }
}

/// The annotation bar's SHAPE (Daniel, 2026-08-31): the three selection tools
/// first — text, rectangular, words — then Draw Region, then the marks that
/// put something on the page, then the edit verbs. Order is a ruling, not a
/// preference, so a later edit that reshuffles the row has to argue with a
/// test rather than land quietly.
struct PreviewMarkupRowOrderGuardTests {
    /// The markup ROW, where the tools, their keys and their tooltips live. This read
    /// `PreviewHeadControls.swift` and so found nothing since the row moved out of the head
    /// (2026-08-30) -- corrected 2026-09-28, as `editVerbsFollowTheSelection` was on 2026-09-27.
    private func headSource() throws -> String {
        try String(
            contentsOf: AppSource.root().appendingPathComponent(
                "Views/Shell/PaneHead/PreviewMarkupToolsRow.swift"
            ), encoding: .utf8
        )
    }

    @Test("the markup row lists its tools in the ruled order")
    func ruledOrder() throws {
        let source = try headSource()
        // Marks as they appear in `body` — identifiers for the plain tool
        // buttons, property names for the three composed ones. Each name's
        // FIRST occurrence is its call site in `body`; the declarations
        // follow further down the file.
        let ordered = [
            "previewMarkupTextSelect",
            "previewMarkupSelect",
            "previewMarkupWordSelect",
            "previewMarkupDrawRegion",
            "previewMarkupLine",
            "highlightSplitButton",
            "noteButton",
            "previewMarkupStar",
            "previewMarkupCheck",
            "editVerbs"
        ]
        var previous = source.startIndex
        for name in ordered {
            guard let found = source.range(of: name, range: previous..<source.endIndex) else {
                Issue.record("the markup row lost \(name), or it moved out of order")
                return
            }
            previous = found.upperBound
        }
    }

    @Test("Select Words says it marquees WORDS, not pixels")
    func wordSelectTooltipIsHonest() throws {
        let source = try headSource()
        // Daniel: "select words is really rectangular selection…" — both
        // rectangular tools are marquees, so the tooltip must name what this
        // one comes away holding.
        #expect(source.contains("Select Words — marquee a rectangle"))
        #expect(source.contains("WORD boxes"))
    }

    @Test("Delete and Join appear only while regions are selected")
    func editVerbsFollowTheSelection() throws {
        // The markup row, where the verbs live. This read `PreviewHeadControls.swift` and so had
        // been failing since the row moved out of the head (2026-08-30): corrected 2026-09-27.
        let source = try String(
            contentsOf: AppSource.root().appendingPathComponent(
                "Views/Shell/PaneHead/PreviewMarkupToolsRow.swift"
            ), encoding: .utf8
        )
        // The verbs act on the selection, so the bar must not offer them
        // against nothing (ruling 2). Join additionally needs two.
        // The FOCUSED pane's selection (#5020): never an app-wide one.
        #expect(source.contains("let selection = windowState?.focusedRegionSelection ?? RegionSelection()"))
        // The gate moved into SegmentVerbs.offered, which the row shows as given: pin the rule itself.
        #expect(source.contains("SegmentVerbs.offered("))
        #expect(!SegmentVerbs.offered(.all, isEditing: true, selectionCount: 0).contains("previewMarkupDelete"))
        #expect(SegmentVerbs.offered(.all, isEditing: true, selectionCount: 1).contains("previewMarkupDelete"))
        #expect(!SegmentVerbs.offered(.all, isEditing: true, selectionCount: 1).contains("previewMarkupCombine"))
        #expect(SegmentVerbs.offered(.all, isEditing: true, selectionCount: 2).contains("previewMarkupCombine"))
        #expect(SegmentVerbs.offered(.all, isEditing: false, selectionCount: 2) == ["previewMarkupDelete", "previewMarkupCombine"], "no mode: the verbs follow the selection (#6413)")
        #expect(SegmentVerbs.offered(.all, isEditing: false, selectionCount: 0).isEmpty, "nothing selected, no tool: nothing offered")
    }
}

/// Text Note, Check and Highlight over a SELECTION (Daniel, 2026-08-31,
/// rulings 3–5). Each is a wiring the row and the canvas must agree on, and
/// each was reported as "doesn't work" precisely because one end was missing.
struct PreviewMarkupSelectionVerbGuardTests {
    private func source(_ path: String) throws -> String {
        try String(
            contentsOf: AppSource.root().appendingPathComponent(path), encoding: .utf8
        )
    }

    /// The CONTRACT, not the mechanism that used to carry it.
    ///
    /// This pinned a notification seam — `.previewNoteTextEntry` posted by the
    /// canvas, a popover on the markup bar subscribing with `publisher(for:)`.
    /// `InlineNoteEditor` replaced all of it on 2026-09-04 (Daniel: "adding a
    /// note should create/edit it inline at the anchor, like a margin note on
    /// the page, not open a popover"), so the guard was scanning for plumbing
    /// that was deliberately removed — and the thing it was protecting is
    /// still true, and truer: the editor also keeps an EXISTING note's words
    /// on cancel, which the popover could not.
    ///
    /// So it is rewritten against the invariants rather than deleted: a note
    /// with words commits them through the one audited write, and a note that
    /// never got words is removed instead of being left blank on the page.
    @Test("a saved note keeps its text, and a note that never got words is deleted")
    func noteTextEntryIsWired() throws {
        let editor = try source("Views/Preview/ImageViewer/InlineNoteEditor.swift")

        // Committed text goes through the SAME audited annotation write.
        #expect(editor.contains("annotationStore.updateText(id: id, text: value)"))
        // Return commits; Esc cancels; losing focus behaves like Return.
        #expect(editor.contains(".onSubmit(commit)"))
        #expect(editor.contains(".onExitCommand(perform: cancel)"))
        #expect(editor.contains("if !focused, !finished { commit() }"))
        // A note that never had words is not a note — and one that DID keeps
        // them, which is the half the popover never got right.
        #expect(editor.contains("guard initialText.isEmpty, let annotationStore else { return }"))
        #expect(editor.contains("annotationStore.delete(id: id)"))
        // Committing twice (Return, then the focus loss it causes) must write
        // once.
        #expect(editor.contains("guard !finished else { return }"))

        // And the editor is actually MOUNTED — a contract nothing renders is
        // the same dead end the retired popover became.
        let overlays = try source("Views/Preview/ImageViewer/ZoomableImagePreviewMac+Overlays.swift")
        #expect(overlays.contains("InlineNoteEditor("))
    }

    @Test("Check and Highlight act on the selection before falling back")
    func selectionVerbsComeFirst() throws {
        let viewer = try source("Views/Preview/ImageViewer/ZoomableImagePreviewMac.swift")
        // Ruling 5: selected words are painted; only an empty selection arms
        // the drag. Ruling 4: a check lands on the selection when there is
        // one, else the sticky tool waits for a click.
        #expect(viewer.contains("if !highlightSelectedBoxes() { requestAnnotation(.highlight) }"))
        #expect(viewer.contains("case .check: _ = checkSelectedBoxes()"))
        // The check button has to POST for the canvas to hear it at all —
        // sticky-mode-only was why checks needed a separate click.
        // The markup row (it left the head on 2026-08-30).
        let row = try source("Views/Shell/PaneHead/PreviewMarkupToolsRow.swift")
        #expect(row.contains("object: PreviewMarkupTool.check.rawValue"))
    }

    @Test("selection marks snap to one strip per line, from either selection seam")
    func selectionResolvesLikeHighlight() throws {
        let canvas = try source(
            "Views/Preview/ImageViewer/Regions/Zoomable/ZoomableImagePreviewMac+Annotations.swift"
        )
        // Region selection first, reader text selection second — the two
        // seams a highlight already knew about.
        #expect(canvas.contains("let selection = regionSelection"))
        #expect(canvas.contains("return linkedSelectionBoxes.map {"))
        // Per-line strips, via the helper the drag path and word-promotion
        // both use — not one page-blotting union.
        #expect(canvas.contains("AnnotationWordSnap.snappedRects("))
        // The check cycle is the CLICK path's cycle, not a second one.
        #expect(canvas.contains("RegionInteractionLayer.sameExtent("))
    }
}

/// The page's display switches have ONE owner, Pane Options ▸ Show ▸ in the pane menu (#6741; the quiet bar's
/// what-to-show menu of 2026-08-31 before it). Four entries, exact wording, and the annotation
/// switch on by default — Daniel's container had the key stuck at 0, so every
/// mark the markup row drew saved correctly and rendered invisible.
struct PreviewWhatToShowMenuGuardTests {
    /// Five since 2026-09-27 (Q2, ruled: the switches are LAYERS -- the image on or off, the overlays
    /// on or off; af98d696b added Show Image). Seven with Show Bounding Box and Show Order Numbers; eight with Show Lines, one switch per segment level
    /// (`source.editor.two-switches`, #6674); ten with Show Baselines and Show Selection
    /// (segment-editor.md, "Source overlay readability").
    @Test("the menu offers exactly the ten display switches: the image and the nine overlays")
    func fiveSwitchesByName() throws {
        let toolbar = try String(
            contentsOf: AppSource.root().appendingPathComponent(
                "Views/Shell/PaneHead/Source/SourceShowMenu.swift"
            ), encoding: .utf8
        )
        for title in [
            "Show Image", "Show Annotations", "Show Word Bounding Boxes", "Show Regions", "Show Text Inline",
            "Show Bounding Box", "Show Order Numbers", "Show Lines", "Show Baselines", "Show Selection"
        ] {
            #expect(toolbar.contains("Toggle(\"\(title)\", isOn:"), "missing \(title)")
        }
        let toggles = toolbar.components(separatedBy: "Toggle(\"Show ").count - 1
        #expect(toggles == 10, "the what-to-show menu grew or lost a switch (\(toggles))")
    }

    @Test("annotation overlays default to ON")
    func annotationsDefaultOn() throws {
        let viewer = try String(
            contentsOf: AppSource.root().appendingPathComponent(
                "Views/Preview/ImageViewer/ZoomableImagePreviewMac.swift"
            ), encoding: .utf8
        )
        #expect(viewer.contains("@PaneStorage(\"preview.annotationsEnabled\") var annotationsEnabled = true"))  // per pane, #5280
    }

    @Test("no file owns both the image and the PDF word-box switch")
    func noCrossCanvasDesync() throws {
        // The head's old "regions" button wrote BOTH keys while the bottom
        // menu wrote one, so the two chromes disagreed about which switch was
        // which. Each key gets exactly one declaring owner, and never the same.
        let root = try AppSource.root()
        var imageOwners: [String] = []
        var pdfOwners: [String] = []
        let enumerator = FileManager.default.enumerator(
            at: root, includingPropertiesForKeys: nil
        )
        while let url = enumerator?.nextObject() as? URL {
            guard url.pathExtension == "swift",
                  let source = try? String(contentsOf: url, encoding: .utf8) else { continue }
            let name = url.lastPathComponent
            // Both switches are per pane only since #5504 (`@PaneStorage(paneOnly:)`); the declaration owns each key.
            if source.contains("@PaneOnlyStorage(\"imagePreview.ocrBoxesEnabled\")") { imageOwners.append(name) }
            if source.contains("@PaneOnlyStorage(\"pdfPreview.ocrBoxesEnabled\")") { pdfOwners.append(name) }
        }
        #expect(imageOwners.count == 1, "image word-box switch has \(imageOwners.count) owners: \(imageOwners)")
        #expect(pdfOwners.count == 1, "PDF word-box switch has \(pdfOwners.count) owners: \(pdfOwners)")
        #expect(
            Set(imageOwners).isDisjoint(with: Set(pdfOwners)),
            "one file drives both canvases' word boxes — that is the desync bug"
        )
    }
}

/// JOIN, not Combine (ruled 2026-09-27, the wireframes' Q4): the verb that merges selected regions
/// is called one thing on the page, in the Inspector, in the context menu and in the Undo menu.
/// Three names for one verb is how a person comes to think they are three different things.
/// A source guard because the four strings live in four views no unit test renders together.
struct JoinIsTheOneNameGuardTests {
    private static let files = [
        "Views/Shell/PaneHead/PreviewMarkupToolsRow.swift",
        "Views/Inspector/Artifacts/ArtifactPanel+Regions.swift",
        "Views/Preview/ImageViewer/Regions/Zoomable/ZoomableImagePreviewMac+Regions.swift",
        "Views/Reader/ReaderToolbar.swift"
    ]

    @Test("no visible string still says Combine")
    func noVisibleCombine() throws {
        for file in Self.files {
            let source = try String(
                contentsOf: AppSource.root().appendingPathComponent(file), encoding: .utf8
            )
            #expect(!source.contains("\"Combine"), "a label still says Combine in \(file)")
            #expect(!source.contains("actionName: \"Combine"), "an Undo name still says Combine in \(file)")
        }
    }

    @Test("the markup row, the Inspector, the context menu and Undo all say Join")
    func everyPlaceSaysJoin() throws {
        let row = try String(contentsOf: AppSource.root().appendingPathComponent(Self.files[0]), encoding: .utf8)
        let inspector = try String(contentsOf: AppSource.root().appendingPathComponent(Self.files[1]), encoding: .utf8)
        let canvas = try String(contentsOf: AppSource.root().appendingPathComponent(Self.files[2]), encoding: .utf8)
        #expect(row.contains("label: \"Join \\(selection.count)\""))
        #expect(inspector.contains("Button(\"Join\")"))
        #expect(inspector.contains("actionName: \"Join Regions\""))
        #expect(canvas.contains("Button(\"Join \\(selection.count) Regions\")"))
        #expect(canvas.contains("actionName: \"Join Regions\""))
    }
}

/// The WIRING, which no unit test can render: the Mac image canvas draws its boxes and its selection
/// through the document overlay and has the SwiftUI layers stop drawing them. A source guard, and
/// named as one -- the behaviour is pinned by the pure tests above; this stops a later edit quietly
/// putting the boxes back on the SwiftUI path, which is where the lag (#5142) and the second
/// transform (#5020) came from.
struct DocumentOverlayWiringGuardTests {
    private func source(_ path: String) throws -> String {
        try String(contentsOf: AppSource.root().appendingPathComponent(path), encoding: .utf8)
    }

    @Test("the Mac canvas feeds the document overlay and turns the SwiftUI box drawing off")
    func boxesAreDrawnInsideTheScrollView() throws {
        let overlays = try source("Views/Preview/ImageViewer/ZoomableImagePreviewMac+Overlays.swift")
        #expect(overlays.contains("documentOverlay: PreviewPointerProfile.timingOverlay { documentOverlay }"))
        #expect(overlays.contains("drawsBoxes: false"))
        #expect(overlays.contains("drawsGeometricMarks: false"))
        #expect(overlays.contains("drawsInlineText: false"))
        let regions = try source("Views/Preview/ImageViewer/Regions/Zoomable/ZoomableImagePreviewMac+Regions.swift")
        #expect(regions.contains("drawsSelection: false"))
        let tracking = try source("Views/Preview/ImageViewer/CursorTracking/ImageWithCursorTrackingMac.swift")
        #expect(tracking.contains("syncDocumentOverlay(documentOverlay, in: trackingView)"))
    }
}
