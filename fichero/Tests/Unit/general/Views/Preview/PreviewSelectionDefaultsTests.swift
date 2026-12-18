//
//  PreviewSelectionDefaultsTests.swift
//  FicheroTests
//
//  Daniel, 2026-09-02 (build 2026.09.01.2 feedback): "Selection should
//  default on … select text, select, select words, and draw region are all
//  not working properly. They seem disconnected from bounding box process."
//
//  Root causes pinned here:
//   1. the select tool required opening the markup bar first — now armed
//      per-window from the first click;
//   2. a promoted (drawn) region VANISHED on the next geometry reload: the
//      authority ladder re-ranked artifacts and a newer transcription
//      outranked the regions artifact just written — focusing the written
//      artifact outranks the ladder;
//   3. selecting regions in the artifacts browser lit indices into an
//      artifact the preview wasn't displaying — nothing showed;
//   4. the bounding-box toggle was one global switch, so hiding boxes in one
//      split pane hid them in the other.
//

@testable import Fichero
import Foundation
import Testing

struct PreviewSelectionDefaultsTests {

    private func appSource(_ relativePath: String) throws -> String {
        try String(
            contentsOf: AppSource.root().appendingPathComponent(relativePath),
            encoding: .utf8
        )
    }

    // MARK: - Select is the default tool

    @Test("a window opens with the select tool armed")
    func selectDefaultsOn() throws {
        let state = try appSource("Models/WindowState.swift")
        #expect(state.contains("var activeMarkupTool: PreviewMarkupTool? = .select"),
                "select must be armed without opening the markup bar first")
    }

    @Test("the default tool keeps the plain pointer, not a crosshair")
    func selectKeepsArrowCursor() throws {
        let overlays = try appSource("Views/Preview/ImageViewer/ZoomableImagePreviewMac+Overlays.swift")
        #expect(overlays.contains("case .select: NSCursor.arrow.set()"),
                "the default tool must not put a crosshair over every page")
    }

    @Test("the select tool band-selects on empty ground")
    func selectBandSelects() throws {
        let layer = try appSource("Views/Preview/ImageViewer/Regions/RegionInteractionLayer.swift")
        #expect(layer.contains("var isBandSelecting: Bool"))
        #expect(layer.contains("func selectRegions(inBand band: [Double])"))
        // The degenerate band still deselects — click-away must keep working.
        #expect(layer.contains("handleTap(at: start, in: size)"))
    }

    @Test("double-clicking a marquee opens its naming popover")
    func doubleClickNamesMarquee() throws {
        let layer = try appSource("Views/Preview/ImageViewer/Regions/RegionInteractionLayer.swift")
        #expect(layer.contains("naming.arm(documentId: documentId, marqueeIndex: picked)"),
                "the pencil badge must not be the only way to name a drawn region")
    }

    // MARK: - Drawn regions stay visible

    @Test("promoting a marquee focuses the artifact it wrote")
    func promoteFocusesItsArtifact() throws {
        let regions = try appSource(
            "Views/Preview/ImageViewer/Regions/Zoomable/ZoomableImagePreview+RegionPromotion.swift"
        )
        let focusCalls = regions.components(
            separatedBy: "FocusedArtifact.shared.select("
        ).count - 1
        #expect(focusCalls >= 2,
                Comment(rawValue: "both promote paths must focus the written artifact, or the "
                + "authority ladder re-ranks it away on the next reload"))
    }

    @Test("selecting a region row in the artifacts browser focuses that artifact")
    func artifactRowFocuses() throws {
        let panel = try appSource("Views/Inspector/Artifacts/ArtifactPanel+Regions.swift")
        #expect(panel.contains("FocusedArtifact.shared.select("),
                Comment(rawValue: "row selection must point the preview at the artifact "
                    + "the indices belong to, or the selection lights nothing"))
        #expect(panel.contains("fullArtifact = full"))
    }

    // MARK: - Per-pane word boxes

    @Test("the image surface's box toggle is per pane only, starting on")
    func boxToggleIsPerPane() throws {
        let viewer = try appSource("Views/Preview/ImageViewer/ZoomableImagePreviewMac.swift")
        #expect(viewer.contains("@PaneOnlyStorage(\"imagePreview.ocrBoxesEnabled\") var ocrBoxesEnabled = true"))
        #expect(!viewer.contains("@AppStorage(\"imagePreview.ocrBoxesEnabled\")"),
                "shared storage is the desync: hiding boxes on the left split hid the right")
        // #5504: no app-wide default is remembered for the next pane — a stale one drew bare images.
        #expect(!viewer.contains("forKey: \"imagePreview.ocrBoxesEnabled\""))
    }

    // MARK: - The rendition axis is visible

    /// The owner, 2026-11-28: no ▲▼ in the head; the renditions menu is always there, so people learn what a rendition
    /// is, and says which one shows ("Original" when the page has no other).
    @Test("the head names the rendition shown, always, and has no ▲▼ steppers")
    func renditionAlwaysNamed() {
        #expect(PreviewHeadLensControls.renditionTitle(names: [], index: 0) == "Original")
        #expect(PreviewHeadLensControls.renditionTitle(names: ["Original"], index: 0) == "Original")
        #expect(PreviewHeadLensControls.renditionTitle(names: ["Original", "Enhanced"], index: 1) == "Enhanced")
        #expect(PreviewHeadLensControls.renditionTitle(names: ["Original"], index: 3) == "Original", "an index past the end")
    }

    @Test("up-to-parent no longer wears the bare up-chevron")
    func upToParentIsNotAChevron() throws {
        // Beside the page arrows the chevron read as "rendition up" — an
        // axis it isn't (Daniel, 2026-09-02).
        let controls = try appSource("Views/Shell/PaneHead/PreviewHeadControls.swift")
        #expect(controls.contains("arrow.turn.left.up"))
    }

    @Test("a dead vertical step says why in the log")
    func deadVerticalStepIsLogged() throws {
        let viewer = try appSource("Views/Preview/ImageViewer/ZoomableImagePreviewMac.swift")
        #expect(viewer.contains("verticalStep ignored"),
                "a silent no-op is indistinguishable from a broken gesture")
    }

    // MARK: - Loupe

    @Test("option-click parks the loupe at the click")
    func optionClickParksLoupe() throws {
        let tracking = try appSource("Views/Preview/ImageViewer/TrackingImageView.swift")
        let mouseDown = try #require(
            tracking.components(separatedBy: "override func mouseDown").last
        )
        #expect(mouseDown.contains("modifierFlags.contains(.option)"))
    }

    // Maintainer report: simply holding Option made a magnifier appear —
    // mouseMoved used to reveal/reposition the loupe on any hover with ⌥
    // down, whenever Loupe happened to still be enabled (an @AppStorage flag
    // that persists across launches). Reachability survives: the Loupe
    // menu/shortcut opens it at center and it drags/resizes by clicking it.
    @Test("merely holding Option over the page does not summon the loupe")
    func holdingOptionAloneDoesNotShowLoupe() throws {
        let tracking = try appSource("Views/Preview/ImageViewer/TrackingImageView.swift")
        let mouseMoved = try #require(
            tracking.components(separatedBy: "override func mouseMoved").last?
                .components(separatedBy: "override func").first
        )
        #expect(!mouseMoved.contains(".option"), "hovering alone must never move or reveal the loupe")
    }

    // MARK: - Search results own the sibling walk

    @Test("while search results show, the sibling swipe walks the results")
    func swipeWalksSearchResults() throws {
        let stepping = try appSource(
            "Views/Shell/ContentView/Actions/ContentView+SelectionStepping.swift"
        )
        #expect(stepping.contains("func stepWithinSearchResults"))
        #expect(stepping.contains("guard activeSearchQuery != nil"),
                "the walk must engage ONLY while results are the visible surface")
        #expect(!stepping.contains("displayOrdered(searchResultDocuments"),
                "relevance IS the results' order — re-sorting walks a list that isn't on screen")

        let nav = try appSource(
            "Views/Shell/ContentView/Actions/ContentView+ActionsNavigation.swift"
        )
        #expect(nav.contains("stepWithinSearchResults(forward: true"))
        #expect(nav.contains("stepWithinSearchResults(forward: false"))
    }

    // MARK: - Sidebar toggle is the SYSTEM one, not merged into Back/Forward

    /// #4970: a hand-placed toggle at `.navigation` placement shared that
    /// toolbar section with Back/Forward (ContentView+Toolbar.swift), so all
    /// three rendered as one capsule over the content area instead of living
    /// in the sidebar's own chrome. Removed in favour of NavigationSplitView's
    /// system-provided toggle, which the system slots correctly in both
    /// sidebar states without competing with Back/Forward for a placement.
    @Test("the sidebar toggle is the system's own, never hand-placed beside Back/Forward")
    func sidebarToggleIsNotHandRolled() throws {
        let layout = try appSource(
            "Views/Shell/ContentView/Layout/ContentView+RootLayout.swift"
        )
        #expect(!layout.contains(".toolbar(removing: .sidebarToggle)"),
                "removing the system item re-opens #4970 — nothing should hand-roll a replacement")
        #expect(!layout.contains(".ownSidebarToggle"))
        #expect(!layout.contains("sidebarToggleOwned"))
    }

    // MARK: - Transient storage 404s retry quietly

    @Test("a shed thumbnail 404 gets bounded quiet retries, not a dead-end banner")
    func transientStorageMissRetries() throws {
        // The storage endpoints generate a missing rendition on request but
        // shed a 404 when the generation semaphore is saturated — the normal
        // state right after an import (search-lane root cause, 2026-09-02).
        let canvas = try appSource("Views/Preview/StorageCanvas/StorageDisplayImageCanvas.swift")
        #expect(canvas.contains("isTransientStorageMiss"))
        #expect(canvas.contains("for attempt in 0 ..< 3"),
                "the retry must stay bounded")
        #expect(canvas.contains("Task.sleep"), "retries back off, never hammer")
    }

    // MARK: - Inline words never truncate

    @Test("the inline word fit corrects until it actually fits")
    func inlineWordsFitWithoutEllipses() throws {
        let overlay = try appSource("Views/Preview/ImageViewer/OCRGeometryOverlay.swift")
        #expect(overlay.contains("while measured.width > rect.width"),
                "the single ratio pass could land a hair over the box and truncate with …")
        #expect(overlay.contains("passes < 3"), "the correction must stay bounded — it runs per box, per frame")
    }
}

// MARK: - The picker reaches a staged preset (B6, 2026-09-02)

struct WorkflowPickerReachesPresetTests {
    private func item(
        accepts: Bool = true, requiresVision: Bool = true
    ) -> WorkflowSidebarItem {
        WorkflowSidebarItem(
            id: "wf1", name: "Detect Regions", description: nil,
            nodeCount: 1, edgeCount: 0, isEnabled: true,
            folderPath: "/Detect Regions", sortOrder: 10, isSystem: true,
            isUntested: false, isDirectlyRunnable: true,
            acceptsModelOverride: accepts,
            createdAt: Date(), updatedAt: Date(),
            requiresVision: requiresVision
        )
    }

    private func choice(_ provider: String, _ model: String) -> WorkflowBarModelChoice {
        WorkflowBarModelChoice(label: model, provider: provider, model: model)
    }

    @Test("a single staged vision preset rides the picker's choice")
    func singlePresetTakesPicker() {
        let step = StagedWorkflowStep(kind: .workflow(item()))
        let picked = WorkflowBarPolicy.workflowStepPickerOverride(
            for: step, stagedCount: 1,
            visionTier: choice("apple", "apple-vision"),
            selectionPrefersVision: true
        )
        #expect(picked?.provider == "apple")
    }

    @Test("a multi-step chain gets the bar's model on every step")
    func chainStepsTakeThePicker() {
        // REVERSED 2026-09-05, deliberately. This used to assert that a
        // multi-step chain got no run-wide override, to keep a preset's
        // cheap internal nodes off an expensive tier. Daniel's five-step
        // chain then ran "Extract entities" on Apple Intelligence while the
        // bar read claude-sonnet-latest: with nothing sent, the preset's
        // `$small` size-class alias resolved against the app defaults and
        // picked its own model. A step that chooses for itself is the bug;
        // the cost concern is the lesser one.
        let step = StagedWorkflowStep(kind: .workflow(item()))
        #expect(WorkflowBarPolicy.workflowStepPickerOverride(
            for: step, stagedCount: 2,
            visionTier: choice("apple", "apple-vision"),
            selectionPrefersVision: true
        )?.provider == "apple")
    }

    @Test("a preset that refuses overrides is never overridden")
    func declaredPinIsRespected() {
        let step = StagedWorkflowStep(kind: .workflow(item(accepts: false)))
        #expect(WorkflowBarPolicy.workflowStepPickerOverride(
            for: step, stagedCount: 1,
            visionTier: choice("apple", "apple-vision"),
            selectionPrefersVision: true
        ) == nil)
    }

    @Test("a workflow that takes no model override is sent none, pinned or not (#4963)")
    func noOverrideForAWorkflowThatRefusesIt() {
        func pinned(accepts: Bool) -> StagedWorkflowStep {
            var step = StagedWorkflowStep(kind: .workflow(item(accepts: accepts)))
            (step.providerOverride, step.modelOverride) = ("openrouter", "google/gemini-2.5-flash")
            return step
        }
        let sent = [false, true].map { WorkflowBarPolicy.stepAcceptsRunOverride(pinned(accepts: $0)) }
        #expect(sent == [false, true] && WorkflowBarPolicy.droppedPinNote(pinned(accepts: true)) == nil)
        #expect(WorkflowBarPolicy.droppedPinNote(pinned(accepts: false)) != nil, "a pin that is not sent is said")
        #expect(WorkflowBarPolicy.droppedPinNote(StagedWorkflowStep(kind: .workflow(item(accepts: false)))) == nil)
    }

    @Test("a pinned step keeps its pin")
    func pinWins() {
        var pinned = StagedWorkflowStep(kind: .workflow(item()))
        pinned.providerOverride = "openrouter"
        pinned.modelOverride = "google/gemini-2.5-flash"
        #expect(WorkflowBarPolicy.workflowStepPickerOverride(
            for: pinned, stagedCount: 1,
            visionTier: choice("apple", "apple-vision"),
            selectionPrefersVision: true
        ) == nil)
    }

    @Test("a text-only preset stays off the VISION picker")
    func textPresetUntouched() {
        let step = StagedWorkflowStep(kind: .workflow(
            item(requiresVision: false)
        ))
        #expect(WorkflowBarPolicy.workflowStepPickerOverride(
            for: step, stagedCount: 1,
            visionTier: choice("apple", "apple-vision"),
            selectionPrefersVision: false
        ) == nil, "an OCR route must never be sent to do text work")
    }

    @Test("a text preset rides the TEXT tier — the pick must not be swallowed")
    func textPresetTakesTheTextTier() {
        let step = StagedWorkflowStep(kind: .workflow(
            item(requiresVision: false)
        ))
        let picked = WorkflowBarPolicy.workflowStepPickerOverride(
            for: step, stagedCount: 1,
            textTier: choice("anthropic", "claude-opus-5"),
            visionTier: choice("apple", "apple-vision"),
            selectionPrefersVision: false
        )
        #expect(
            picked?.model == "claude-opus-5",
            """
            a text preset used to send NOTHING — the gate was requiresVision \
            || selectionPrefersVision — so the engine ran the preset's own \
            embedded model and a Paleographer Review went to \
            gemini-flash-lite under a claude-opus-5 chip (2026-09-04)
            """
        )
    }
}

// MARK: - Re-clicking the current folder exits search (B10)

struct SidebarReselectExitsSearchTests {
    private func appSource(_ path: String) throws -> String {
        try String(contentsOf: AppSource.root().appendingPathComponent(path), encoding: .utf8)
    }

    @Test("the sidebar posts on a no-reroute reselect; the shell exits search")
    func reselectExitsSearch() throws {
        let sidebar = try appSource("Views/Sidebar/Sections/SidebarView+ViewComponents.swift")
        #expect(sidebar.contains("sidebarReselectedCurrent"))
        let shell = try appSource("Views/Shell/ContentView/Layout/ContentView+RootLayout.swift")
        #expect(shell.contains(".sidebarReselectedCurrent"))
        #expect(shell.contains("if activeSearchQuery != nil { clearTransientSearch() }"))
    }
}

// MARK: - The reader's Showing submenu asks ITS OWN library (B12)

struct ReaderShowingMenuScopeTests {
    private func appSource(_ path: String) throws -> String {
        try String(contentsOf: AppSource.root().appendingPathComponent(path), encoding: .utf8)
    }

    @Test("the lens loader prefers the pane's injected artifact service")
    func lensLoaderUsesPaneService() throws {
        // `loadArtifactLensChoices` moved to ReaderArtifactLensContent.swift in the
        // #5113 file_length split (d483a8c45); same ReadingPaneView extension.
        let lens = try appSource("Views/Reader/Page/Lenses/ReaderArtifactLensContent.swift")
        #expect(lens.contains("paneArtifactService ?? library?.artifactService"),
                Comment(rawValue: "the app-global currentLibraryId pointer answered for the "
                + "wrong library in a multi-library window — empty submenu"))
        let pane = try appSource("Views/Reader/Page/ReadingPaneView.swift")
        #expect(pane.contains("var paneArtifactService: ArtifactService?"))
    }
}

// MARK: - Selecting a hit lights the matched passage (B3)

struct SearchPassageAnchorTests {
    private func appSource(_ path: String) throws -> String {
        try String(contentsOf: AppSource.root().appendingPathComponent(path), encoding: .utf8)
    }

    @Test("hit selection posts the excerpt anchor on the readerTextSelection seam")
    func selectionPostsAnchor() throws {
        // The selection and detail handlers moved to their own file in a file-length split.
        let events = try appSource("Views/Shell/ContentView/ContentView+SelectionAndDetailEvents.swift")
        #expect(events.contains("func postSearchPassageAnchor"))
        #expect(events.contains("guard activeSearchQuery != nil"),
                "the passage light must engage only while results show")
        #expect(events.contains(".readerTextSelection"))
        // Typed since 2026-09-03: the anchor rides ReaderPassageAnchor, and the
        // dict the notification still carries is built FROM it.
        #expect(events.contains("charStart: Int(excerpt.anchor.charStart)"))
        #expect(events.contains("ReaderPassageFocus.record(anchor)"))
        // Wired from the ONE detail-change seam, so every selection path
        // (click, swipe, arrow) lights the passage.
        #expect(events.contains("postSearchPassageAnchor(for: newDoc)"))
    }
}
