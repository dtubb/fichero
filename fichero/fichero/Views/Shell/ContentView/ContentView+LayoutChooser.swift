import OSLog
import SwiftUI

private let workspaceSnapshotLogger = Logger(subsystem: "app.fichero.fichero", category: "WindowWorkspace")

// MARK: - The Workspaces menu (Daniel, 2026-09-01)
//
// ONE toolbar button, not three. Split/New Tab, Workspaces and Layouts each
// had their own item, so "how this window is arranged" was spread across
// three menus that had to be found in the right order. They are now sections
// of a single "Workspaces" menu — layouts, split, saved arrangements, toolbar
// buttons — with every verb that was reachable before still reachable.
//
// Small named subviews per the type-checker budget; policy (serialisation,
// presets, split routing) lives in WindowWorkspace.swift as pure testable
// types.

extension ContentView {

    // MARK: Split / New Tab (⊞+)

    /// The focused pane's KIND, from real focus falling back to the last hint — the same signal
    /// the retired `SplitCommandRouting` used, minus the dead slot-id translation (#4685).
    private var focusedPaneKindForSplit: PaneKind? {
        (focusedPane ?? paneFocusHint)?.paneKind
    }

    /// The id of the FOCUSED leaf in the applied `PaneList` — the first top-level leaf of the
    /// focused kind (spec panes.split.focused-only route target, #4685). Menu Split routes
    /// through THIS id, mutating the model the way close already does via `removingLeaf`. `nil`
    /// when focus is on a surface that isn't in the list (sidebar/inspector) or the focused
    /// kind isn't currently mounted.
    ///
    /// Known residue (tracked, not this change): with two same-kind panes (Compare) this always
    /// resolves to the FIRST one, not necessarily the specific instance under the pointer —
    /// full per-instance precision is spec §"Migration order" increment 4. Every built-in
    /// workspace today has at most one leaf per kind, so this is exact for all of them.
    var focusedLeafID: UUID? {
        guard let kind = focusedPaneKindForSplit else { return nil }
        return activePaneList.leafIDs(of: kind).first
    }

    /// The id of the FOCUSED Library leaf specifically — `nil` when a different kind (or nothing
    /// eligible) is focused. Slice E (#4965, source-model panes recon, 2026-09-20): the View
    /// menu's layout commands write to THIS leaf's own `PaneConfig.libraryLayout` when present —
    /// a real per-pane setting, not `ViewSettings.libraryLayout`'s window-wide one — falling back
    /// to today's window-wide write otherwise ("if no Library pane is focused, the commands act
    /// as today", team-lead's own wording). Same "known residue" as `focusedLeafID` above:
    /// resolves to the FIRST Library leaf when more than one exists.
    var focusedLibraryLeafID: UUID? {
        guard focusedPaneKindForSplit == .library else { return nil }
        return focusedLeafID
    }

    /// Split the focused leaf along `axis` through the `PaneList` model (spec
    /// panes.split.focused-only) — the symmetric twin of `closeLeaf`/`removingLeaf`. A no-op
    /// when nothing eligible has focus.
    func splitFocusedLeaf(_ axis: SplitAxis) {
        guard let id = focusedLeafID else { return }
        activePaneList = activePaneList.splittingLeaf(id, axis: axis)
        // A split doesn't change the KIND set, but every `activePaneList` writer still ends in
        // the one funnel (#4686/#4687) — this is what makes a split's composition survive the
        // next launch.
        paneListDidChange()
    }

    /// Pure decision core for `canSplitFocusedLeaf` (#4968), over the two facts that decide it —
    /// `nonisolated static` so a non-@MainActor Swift Testing suite can drive the three cases
    /// directly (no focus, an ordinary focused leaf, a focused leaf AT ITS SPLIT CAP) without
    /// standing up a real `ContentView`.
    nonisolated static func canSplit(
        focusedLeafExists: Bool,
        focusedKind: PaneKind?,
        activeWorkflowShown: Bool
    ) -> Bool {
        guard focusedLeafExists else { return false }
        if focusedKind == .preview, activeWorkflowShown {
            return PaneSurface.workflowCanvas.allowsSplit
        }
        return true
    }

    /// #4968: whether the FOCUSED leaf can split right now — a real leaf must be focused, AND
    /// its own surface must allow a second instance. The workflow canvas is the one surface that
    /// refuses (`PaneSurface.workflowCanvas.allowsSplit == false`, #4705 increment 2 — two
    /// `WorkflowEditor`s on one `editingWorkflow` would race their autosave tasks); the pane
    /// head's own split "+" already enforces this (`ContentView+PreviewPaneHead.swift`'s
    /// `previewPaneCanSplit`), so the Workspaces menu's Split commands must agree with it rather
    /// than offering a split the head itself would refuse to draw.
    var canSplitFocusedLeaf: Bool {
        Self.canSplit(
            focusedLeafExists: focusedLeafID != nil,
            focusedKind: focusedPaneKindForSplit,
            activeWorkflowShown: activeWorkflowItem != nil
        )
    }

    // MARK: Workspaces (ONE button — Daniel, 2026-08-31)

    /// The single window-arrangement control (Daniel, 2026-09-01: "merge
    /// split, workspaces and layouts into ONE Workspaces button"). It was
    /// three toolbar items; it is now four sections of one menu — Layouts
    /// (which panes show), Split (new tab / split the focused pane), the
    /// built-in and saved arrangements.
    /// Nothing that was reachable before is gone.
    ///
    /// A workspace now carries the TOOLBAR too: which optional buttons show,
    /// and whether the workflow bar rides along. Three built-in arrangements
    /// ship with the app so the menu is useful before anything is saved.
    var workspacesMenu: some View {
        // #4968: the SAME shared body the View menu's `WorkspaceCommandsSection` renders — this
        // toolbar menu just supplies its own `windowLayoutCommands` directly (it already IS the
        // focused window's ContentView, unlike the View menu, which has to reach it through a
        // FocusedValue). The two can no longer differ in items, wording, order, shortcuts or
        // enabled state, because they are the same view rendering the same input shape.
        Menu {
            // The panes, each checked while visible (#6730).
            paneToggleMenuSection
            WorkspacesMenuBody(commands: windowLayoutCommands)
        } label: {
            Label("Workspaces", systemImage: "rectangle.grid.1x2")
        }
        .help("Apply, save, or delete a window arrangement — panes, splits, "
            + "the workflow and markup bars, and toolbar buttons")
        .accessibilityLabel("Workspaces")
        .alert("Save Workspace", isPresented: Bindable(chromeUX).showSaveWorkspacePrompt) {
            TextField("Name", text: Bindable(chromeUX).workspaceNameDraft)
            Button("Save") {
                WindowWorkspaceStore.shared.save(
                    name: chromeUX.workspaceNameDraft,
                    layout: captureLayoutSnapshot()
                )
            }
            Button("Cancel", role: .cancel) {}
        } message: {
            Text("Names this arrangement — panes, widths, splits, the workflow "
                + "and markup bars, and toolbar buttons — so you can apply it "
                + "later.")
        }
    }

    /// Apply a v2 workspace as the window's STORED pane list (spec §"v2 workspace design"). The
    /// ONE built-in workspace system (spec workspaces.one-system): applying one stores it as the
    /// window's pane list (`activePaneList`), which the centre renders directly.
    func applyWorkspaceLayout(_ layout: BuiltInWorkspaceLayout) {
        activePaneList = layout.panes
        // Remember it for the next launch (#4686/#4687) — the funnel every `activePaneList`
        // writer ends in.
        paneListDidChange()
    }

    /// A saved workspace is "active" when the window shows the chrome it
    /// names. Widths and splits are deliberately NOT compared — dragging a
    /// divider a few points should not un-check the workspace you are in.
    private func isActive(
        _ workspace: SavedWindowWorkspace,
        panes: PaneVisibilityPlan
    ) -> Bool {
        workspace.layout.panes == panes
            && workspace.layout.showWorkflowBar == showWorkflowBar
            && workspace.layout.showAnnotationBar == showAnnotationBar
    }

    // MARK: Capture / apply

    var currentPaneVisibilityPlan: PaneVisibilityPlan {
        // #4687 cascade: `showDocumentGrid`/`showDocumentCanvas`/`showReadingPane` are deleted —
        // this file wasn't in that task's allowed list, but leaving these three names unresolved
        // would not compile, so the same DERIVED substitution used everywhere else lands here too.
        let visibility = paneVisibility
        return PaneVisibilityPlan(
            showSidebar: showSidebar,
            showInspector: showInspectorSidebar,
            showLibraryPane: visibility.grid,
            showPreviewPane: visibility.canvas,
            showReaderPane: visibility.reading,
            showChatPane: showChatPane
        )
    }

    func captureLayoutSnapshot() -> WindowLayoutSnapshot {
        // `paneKindOverrides` is NOT populated here (#4685 leftover cleanup): nothing reads the
        // live `ContentView.paneKindOverrides` dict any more (the last reader,
        // `focusedSplitStorageKey`'s `SplitCommandRouting.storageKey(overrides:)`, was deleted
        // with #4685's split-routing fix), so a NEW snapshot leaves the field at its `[String:
        // String] = [:]` default. The field itself stays on `WindowLayoutSnapshot` — decode-only
        // now — purely so a snapshot saved BEFORE this change still decodes leniently.
        //
        // `splits` is NOT populated here either (step 2 of slice A's own deferred delete, source-
        // model panes recon, 2026-09-20): `PaneSplitCoordinator`'s counts went functionally inert
        // the moment slice A made every live pane pass-through (nothing records into it any
        // more), and `paneList` below has ALWAYS been the real composition — the two fields were
        // written in parallel, not as a fallback pair, so this was already redundant before
        // today. Same discipline as `paneKindOverrides`: the field stays on `WindowLayoutSnapshot`
        // for an OLD snapshot to decode leniently; a NEW one just never fills it.
        WindowLayoutSnapshot(
            panes: currentPaneVisibilityPlan,
            libraryPaneWidth: widescreenContentPaneWidth,
            readerPaneWidth: pageContentPaneWidth,
            chatPaneWidth: chatPaneWidth,
            viewDisplayMode: viewDisplayMode.rawValue,
            layoutMode: currentLayoutMode.rawValue,
            showWorkflowBar: showWorkflowBar,
            showAnnotationBar: showAnnotationBar,
            // #4686: the ACTUAL composition, not a re-derivation of the legacy Bools above —
            // this is what makes "Save Current as Workspace…" capture what is really on screen,
            // including a workspace's own splits (`activePaneList` already carries them).
            paneList: activePaneList
        )
    }

    /// Applies a full saved arrangement, with the same snappy animation the
    /// pane toggles use. Pane visibility routes through the existing setters
    /// so the #1696 ≥1-visible-pane invariant keeps holding.
    func applyLayoutSnapshot(_ snapshot: WindowLayoutSnapshot) {
        withAnimation(FrameAnimation.snappy) {
            applyPaneVisibilityPlan(snapshot.panes)
            widescreenContentPaneWidth = snapshot.libraryPaneWidth
            pageContentPaneWidth = snapshot.readerPaneWidth
            chatPaneWidth = snapshot.chatPaneWidth
            // `snapshot.paneKindOverrides` is NOT applied here (#4685 leftover cleanup, same
            // reasoning as `captureLayoutSnapshot`): nothing reads the live dict this would have
            // populated, so restoring it accomplishes nothing. Only relevant to an old snapshot
            // that HAS the field — which now just goes unused rather than round-tripped.
            if let mode = LayoutMode(rawValue: snapshot.layoutMode) {
                updateLayoutMode(mode)
            }
            if let display = ViewDisplayMode(rawValue: snapshot.viewDisplayMode) {
                updateViewDisplayMode(display)
            }
            showWorkflowBar = snapshot.showWorkflowBar
            showAnnotationBar = snapshot.showAnnotationBar
            // #4686: apply the REAL composition — before this, applying a saved workspace
            // never touched `activePaneList` at all, so it changed nothing visible.
            if let paneList = snapshot.paneList {
                activePaneList = paneList
                paneListDidChange()
            } else {
                // A snapshot saved before #4686 has no stored composition — falling back to
                // the Read default (rather than leaving `activePaneList` untouched, which would
                // silently keep showing whatever the window had) and saying so, per "prefer raise
                // over silent fallback": this IS a fallback, but a logged, deliberate one.
                workspaceSnapshotLogger.notice("""
                    Saved arrangement predates the pane-list model (#4686) — \
                    applying the Read default instead of its recorded composition.
                    """)
                activePaneList = BuiltInWorkspaceLayout.read.panes
                paneListDidChange()
            }
        }
        // `snapshot.splits` is NOT applied here (step 2 of slice A's own deferred delete,
        // 2026-09-20): `PaneSplitCoordinator` is gone (see `SplittablePane.swift`) — an old
        // snapshot that still carries split counts decodes fine (the field stays `Codable`,
        // decode-only) and its counts are simply never acted on, same as `paneKindOverrides`.
    }

    private func applyPaneVisibilityPlan(_ plan: PaneVisibilityPlan) {
        guard plan.isValid else { return }
        // ON before OFF, so the #1696 "never hide the last visible pane"
        // refusal cannot fire mid-apply on a plan that is valid overall.
        if plan.showLibraryPane { setLibraryPaneVisible(true) }
        if plan.showPreviewPane { setCanvasPaneVisible(true) }
        if plan.showReaderPane { setReadingPaneVisible(true) }
        if !plan.showLibraryPane { setLibraryPaneVisible(false) }
        if !plan.showPreviewPane { setCanvasPaneVisible(false) }
        if !plan.showReaderPane { setReadingPaneVisible(false) }
        setChatPaneVisible(plan.showChatPane)
        showSidebar = plan.showSidebar
        updateColumnVisibility()
        showInspectorSidebar = plan.showInspector
    }

    // MARK: Focused-window commands (menu bar)

    /// Published via `focusedSceneValue` so the View menu's workspace section
    /// acts on the focused window (same mechanism as InspectorButton).
    var windowLayoutCommands: WindowLayoutCommands {
        // Typed locals: the type-checker could not diagnose these inline (a closure
        // returning a closure inside a long initialiser).
        let libraryLeafID: UUID? = focusedLibraryLeafID
        let libraryLayout: String? = libraryLeafID.flatMap { activePaneList.config(for: $0)?.libraryLayout }
        var setLibraryLayout: (@MainActor (String) -> Void)?
        if let id = libraryLeafID {
            setLibraryLayout = { (raw: String) in
                activePaneList = activePaneList.changingLeafLibraryLayout(id, to: raw)
                paneListDidChange()
            }
        }
        return WindowLayoutCommands(
            saveWorkspace: {
                chromeUX.workspaceNameDraft = ""
                chromeUX.showSaveWorkspacePrompt = true
            },
            applyWorkspace: { applyLayoutSnapshot($0.layout) },
            applyWorkspaceLayout: { applyWorkspaceLayout($0) },
            // Split/New Tab (#4685): given a menu-bar home here alongside the toolbar's, both
            // routing through the same `PaneList` verbs — `splitFocusedLeaf` on THIS window.
            splitFocusedLeaf: { splitFocusedLeaf($0) },
            newTab: {
                WindowOpener.open(libraryId: windowState.libraryId, asTab: true, using: openWindow)
            },
            canSplitFocusedLeaf: canSplitFocusedLeaf,
            // #4968: cheaply available (already computed for the toolbar's own use) — lets a
            // Split row say WHAT it splits ("Split Library Right") in both menus alike, instead
            // of a bare "Split Right".
            focusedPaneKindForSplit: focusedPaneKindForSplit,
            // #4968: the toolbar's own `isActive` check, now reachable from either menu so the
            // active-workspace checkmark stops being a toolbar-only feature.
            isWorkspaceActive: { workspace in
                isActive(workspace, panes: currentPaneVisibilityPlan)
            },
            // Slice E (#4965): the focused Library leaf's own explicit layout, if any — same
            // shape as `focusedPaneKindForSplit` above, cheaply available from the model already
            // in hand.
            focusedLibraryLayout: libraryLayout,
            focusedLibraryLeafID: libraryLeafID,
            // `nil` when no Library leaf is focused: the View menu then writes the
            // window-wide setting exactly as before.
            setFocusedLibraryLayout: setLibraryLayout
        )
    }
}

extension ContentView {
    /// Pane ▸ Items ▸ List (owner 2026-11-28): after the kind switch, the chosen view -- Items' layout saved on this
    /// pane, Source's mode on the window, any other kind's asked of the pane, as their own choosers set them.
    func showPaneView(_ view: String, of kind: PaneSpec.Kind, in id: UUID) {
        if kind == .library {
            activePaneList = activePaneList.changingLeafLibraryLayout(id, to: view)
            paneListDidChange()
        } else if kind == .preview, let mode = PreviewWorkMode(rawValue: view) {
            windowState.previewMode = mode
        } else {
            // The Reader, Segments, Activity, Chat: the pane takes it through its own chooser (`PaneViewRequest`).
            windowState.paneViewRequests.byLeaf[id] = view
        }
    }

    /// Split Right ▸ Reader ▸ Lines (owner 2026-11-28): the view asked for goes to the pane the split just added.
    func showSplitView(of kind: PaneKind?, before: [UUID]) {
        guard let asked = windowState.paneViewRequests.split else { return }
        windowState.paneViewRequests.split = nil
        guard let kind, let added = PaneViewRequest.newLeaf(before: before, after: activePaneList.leafIDs(of: kind))
        else { return }
        showPaneView(asked.view, of: asked.kind, in: added)
    }
}
