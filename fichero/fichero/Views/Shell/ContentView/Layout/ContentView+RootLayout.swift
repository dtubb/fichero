import SwiftUI
// `UTType` for the content-pane drop's `.item` root type — a split file
// inherits symbols, not imports (#4353).
import UniformTypeIdentifiers

// MARK: - ContentView Root Layout Extension
// Agent: ViewBuilderAgent
// Responsibility: The top-level main-content composition (NavigationSplitView +
// inspector + immersive reading overlay) that `body` mounts. Split out of
// ContentView.swift to keep it under the file_length limit; `body` itself and
// all @State/@Environment stored properties stay in ContentView.swift.

extension ContentView {
    /// Main app content (when backend is connected)
    /// Internal (not private): referenced from `body` in ContentView.swift —
    /// `private` is file-scoped.
    @ViewBuilder
    var mainContentView: some View {
        let inspectorIsPresented = Binding(
            get: { effectiveShowInspectorSidebar },
            set: { showInspectorSidebar = $0 }
        )
        // Inspector is a NATIVE SwiftUI `.inspector()` column attached to the
        // NavigationSplitView, so it persists across all view modes (#1199) AND
        // the unified window toolbar/title spans it correctly — trailing toolbar
        // items sit above the inspector instead of the toolbar overrunning it
        // (#2033). It replaced the former window-level HStack sibling, which
        // macOS painted the toolbar across (the bug the user hit).
        //
        // The split-view column itself carries a very long chained-modifier
        // list (toolbar + ~16 .onChange/.onReceive handlers). To keep any single
        // `some View` expression inside the Swift type-checker's complexity
        // budget, that chain is broken across THREE intermediate properties:
        // `navigationSplitColumn` (NavigationSplitView + first modifiers),
        // `decoratedNavigationSplitColumn` (selection/visibility handlers), and
        // `requestBusesAndAppleScript` (request buses + AppleScript receivers).
        // The third split was forced by iOS, whose type-checker budget is
        // tighter than macOS's: two segments compiled on Mac and timed out the
        // iOS archive.
        navigationSplitColumn
            .modifier(ChainSegmentModifier(host: self, kind: .decorated))
            .modifier(ChainSegmentModifier(host: self, kind: .requestBuses))
            .modifier(ChainSegmentModifier(host: self, kind: .busScope))
            .modifier(ChainSegmentModifier(host: self, kind: .mainContent))
            .adaptiveInspector(placement: inspectorPlacement, isPresented: inspectorIsPresented) {
                ContentViewInspectorColumn(host: self)
            }
            // Measure the real container width before the outer min-width
            // clamp, otherwise the reader only ever sees the framed width.
            .background(windowWidthReader)
            .frame(
                minWidth: CGFloat(shellWindowMinWidth),
                maxWidth: .infinity,
                maxHeight: .infinity
            )
            // The legacy compact inspector popover was removed (#2812): it fired
            // on the same compact selection that already pushes the reader, so
            // selection presented the reader AND a popover at once. At compact
            // the adaptive inspector routes to `.navigationPush`
            // (InspectorPresenter), opened by the explicit Info button — one
            // presentation, not two.

        // Distraction-free full-window reading (#2520). Top-level overlay so it
        // covers sidebar, inspector, and toolbar; ⌃⌘R enters, Esc exits.
        //
        // Menu audit 2026-09-17: this was ⌃⌘F, which IS the real macOS system
        // "Enter Full Screen" chord (not a coincidental look-alike) — AppKit's
        // own Enter Full Screen menu item claims ⌃⌘F globally, so this command's
        // key equivalent silently raced the system's. Rebound to ⌃⌘R (free —
        // see MenuShortcutUniquenessTests' denylist).
        //
        // Still `.opacity(0)` with no menu-bar item: `enterImmersiveReading()`
        // flips ContentView's own `@State isImmersiveReading`, which is
        // view-local, not `@FocusedValue`-published. Giving this a real Read/
        // View menu entry needs a `.focusedSceneValue` publish from
        // ContentView.swift, outside this file's edit scope for this pass —
        // left as a follow-up rather than adding a dead menu item.
        .overlay { immersiveReadingOverlay }
        // Focus is the window's real full screen (`panes.focus-mode`, owner 2026-11-13): in on entering, back out on leaving
        // only if focus took it there.
        .onChange(of: isImmersiveReading) { _, focused in focusModeChanged(focused) }
        .onChange(of: windowState.focusedPaneLeaf) { old, new in
            if (old == nil) != (new == nil) { paneFocusChanged(new != nil) }
        }
        // View › Focus on Pane (⌃⌘R) acts on this window (`panes.focus.any-pane-fills-the-screen`); on a Preview showing a
        // page it is the page reader, as the chord always was.
        .focusedSceneValue(\.focusOnPane, FocusedLibraryAction(
            isEnabled: focusOnPaneStep != .nothing,
            target: focusOnPaneStep == .leave ? "leave" : "enter",
            run: { focusOnPane() }
        ))
        .background {
            if windowState.focusedPaneLeaf != nil {
                Button("Leave Focus") { windowState.focusedPaneLeaf = nil }
                    .keyboardShortcut(.cancelAction)
                    .opacity(0)
            }
        }
    }

    /// What ⌃⌘R would do now.
    private var focusOnPaneStep: FocusMode.Step {
        FocusMode.step(
            focusedNow: windowState.focusedPaneLeaf, focusedKind: (focusedPane ?? paneFocusHint)?.paneKind,
            // A page the reader can show (an image or a page), as its siblings are filtered: a folder is not one.
            focusedLeaf: focusedLeafID,
            hasPage: immersiveReadingDocument.map { $0.fileType == .image || $0.docType == .page } ?? false
        )
    }

    /// ⌃⌘R, View › Focus on Pane: one chord, `FocusMode.step` decides.
    func focusOnPane() {
        switch focusOnPaneStep {
        case .leave: windowState.focusedPaneLeaf = nil
        case .readPage: enterImmersiveReading()
        case .focus(let id): windowState.focusedPaneLeaf = id
        case .nothing: break
        }
    }

    /// A pane's Focus entered or left: the window's full screen as the reader's Focus does it, and the sidebar hidden
    /// and put back as it was. The Inspector follows `effectiveShowInspectorSidebar`.
    private func paneFocusChanged(_ focused: Bool) {
        if focused {
            windowState.columnsBeforeFocus = columnVisibility
            columnVisibility = .detailOnly
        } else if let before = windowState.columnsBeforeFocus {
            columnVisibility = before
            windowState.columnsBeforeFocus = nil
        }
        focusModeChanged(focused)
    }

    private var immersiveReadingDocument: Document? {
        pageFocusDocument ?? detailDocument
    }

    /// What the immersive reader pages THROUGH: the visible list, filtered to
    /// what it can show. `selectedDocuments` is already "results while
    /// searching, browsed children otherwise" — reusing it means the reader
    /// and the grid cannot disagree about which list the user is in.
    private var immersiveReadingSiblings: [Document] {
        selectedDocuments.filter { $0.fileType == .image || $0.docType == .page }
    }

    @ViewBuilder
    private var immersiveReadingOverlay: some View {
        if isImmersiveReading, let doc = immersiveReadingDocument {
            ImmersiveReaderView(
                document: doc,
                isPresented: $isImmersiveReading,
                // The reader's stream follows the LIST (Daniel, 2026-09-03),
                // and while a search is up the list is the results — the same
                // rule `selectedDocuments` already applies to the library
                // grid. Paging from a hit walked into the browsed folder's
                // children instead of the next result, because this read
                // `currentDocuments` unconditionally.
                siblings: immersiveReadingSiblings,
                onNavigate: { detailDocument = $0 }
            )
            .transition(.opacity)
        }
    }

    private func focusModeChanged(_ focused: Bool) {
        #if os(macOS)
        guard let window = windowState.hostWindow else { return }  // this view's window, not whichever is key
        let isFullScreen = window.styleMask.contains(.fullScreen)
        if focused {
            focusEnteredFullScreen = FocusMode.entersFullScreen(windowIsFullScreen: isFullScreen)
            if focusEnteredFullScreen { window.toggleFullScreen(nil) }
        } else {
            if FocusMode.leavesFullScreen(focusEnteredIt: focusEnteredFullScreen, windowIsFullScreen: isFullScreen) {
                window.toggleFullScreen(nil)
            }
            focusEnteredFullScreen = false
        }
        #endif
    }

    /// ⌃⌘R reads the current page; the Preview head's full-screen button (#6560) names the page the Preview shows, which
    /// becomes the detail document so the reader opens on it and pages on from there.
    func enterImmersiveReading(showing shown: Document? = nil) {
        if let shown, shown.id != immersiveReadingDocument?.id { detailDocument = shown }
        guard immersiveReadingDocument != nil else { return }
        isImmersiveReading = true
    }

    @ViewBuilder
    private var windowWidthReader: some View {
        GeometryReader { geo in
            Color.clear
                .onAppear {
                    handleWindowWidthChange(geo.size.width)
                }
                .onChange(of: geo.size.width) { _, newWidth in
                    handleWindowWidthChange(newWidth)
                }
        }
    }

    /// The NavigationSplitView detail column (centerContent + its modifiers).
    /// Extracted from `navigationSplitColumn` so neither `some View` expression
    /// exceeds the Swift type-checker's complexity budget (#"unable to type-check
    /// this expression in reasonable time").
    @ViewBuilder
    private var detailColumn: some View {
        let showsPage = sourceShowsPage
        // iOS's search field belongs to this column, whose bar draws its item (#6563).
        iOSToolbarSearchable(detailShellColumn)
            // The capability bar spans the CONTENT and not the sidebar or
            // inspector, because it acts on the content selection (2026-08-28).
            // One tiny property, per this file's type-checker budget.
            .safeAreaInset(edge: .top, spacing: 0) { workflowBarInset }
            // The annotation bar sits ABOVE the workflow bar (applied after,
            // so it lands outermost — directly under the toolbar). Daniel,
            // 2026-08-30: Preview.app's markup bar, window-scoped.
            .safeAreaInset(edge: .top, spacing: 0) { annotationBarInset(sourceShowsPage: showsPage) }
            .onChange(of: showsPage, initial: true) { _, shown in markupPageShown = shown }
            // No recipe-run strip along the bottom (owner 2026-11-13): a run is Activity's, not the main window's.
            #if os(macOS)
            .toolbar(id: ContentToolbarID.customizableToolbar) { detailToolbarContent }
            #else
            .toolbar { detailToolbarContent }
            #endif
            // The content-pane external drop (#4184), scoped to `detailColumn`
            // specifically — never the sidebar. Scope was the ONLY reason
            // #4184's `.onDrop` was reverted: it had been applied to the whole
            // `NavigationSplitView`, so nobody could rule out its stealing
            // hit-testing from nested sidebar rows. Here the sidebar is not
            // inside the modified view at all, so that argument does not apply.
            //
            // This replaces the #4458 `ContentDropTargetView` AppKit bridge,
            // which could not work: `NSItemProvider` does not conform to
            // `NSPasteboardReading`, so its
            // `readObjects(forClasses: [NSItemProvider.self])` never returned
            // providers — and its load-bearing `hitTest -> nil` override is
            // exactly how AppKit's drag-destination search fails to find a
            // view, since that search walks `hitTest` too. Both defects are
            // provable from the API contract; neither needed a live drag.
            //
            // `.item` is UTType's root, so this accepts the content-UTI drags
            // (Mail, Safari, in-progress downloads) that a `.fileURL`-only
            // destination silently discarded. A folder cell's own
            // `.dropDestination` sits inside this view and keeps first claim —
            // SwiftUI resolves drops innermost-first, the same way the sidebar
            // rows' nested handlers already work.
            // `isTargeted:` is required to select the closure overload —
            // without it Swift matches `.onDrop(of:delegate:)` and rejects the
            // trailing closure. It now carries the window's `isDropTargeted`,
            // which used to hang off the split-view-wide target `6a11a9fc2`
            // added and this change removes (#4458): the flag means "the
            // CONTENT PANE is a live drop target", and it was reporting true
            // for a hover anywhere in the window, sidebar rows included.
            .onDrop(of: [.item], isTargeted: $isDropTargeted) { providers in
                handleContentPaneExternalDrop(providers)
                return true
            }
            // The detail column carries only a MODEST hard floor — the
            // always-present library-list spine width — NOT the full
            // per-layout `paneAwareDetailMinWidth`. The full content
            // reservation lives on the window-min frame in `mainContentView`
            // (sidebar + detail). Pinning the FULL detail min here made
            // NavigationSplitView sacrifice the SIDEBAR (whose column min
            // yields first under pressure) whenever the window narrowed below
            // sidebar+detail — the sidebar collapsed/disappeared. With a small
            // floor the sidebar always keeps its `.navigationSplitViewColumnWidth`
            // min and the CONTENT shrinks/scrolls instead (frame ① bug-fix).
            .frame(minWidth: CGFloat(ContentView.contentListMinWidth), maxWidth: .infinity)
            // Publish the per-window inspector binding from the detail
            // column (always present) rather than the sidebar, which leaves
            // the hierarchy when collapsed and made ⌘⌥I no-op (#1513/#1451).
            .focusedSceneValue(\.showInspector, $showInspectorSidebar)
            .focusedSceneValue(\.showWorkflowBar, $showWorkflowBar)
            .focusedSceneValue(\.showWorkflowBarLabels, $showWorkflowBarLabels)
            // Workspace verbs for the View menu (Daniel, 2026-08-29) —
            // constant-equal, so no per-frame focused-value churn.
            .focusedSceneValue(\.windowLayoutCommands, windowLayoutCommands)
            // WHICH pane has focus, for commands that must act on the surface
            // the user is looking at rather than on whichever surface happens
            // to publish an action (⌘A, #4376 widened 2026-08-23). The hint is
            // the durable half of the pair: `focusedPane` is @FocusState and
            // goes nil on any write no `.focused` modifier claims.
            .focusedSceneValue(\.focusedPaneKind, focusedPane ?? paneFocusHint)
            // Publish the reading-surface pane toggles so the View menu can
            // mirror the toolbar buttons for each pane (#1215).
            // Route every pane toggle through the invariant (#1696) so the View
            // menu can't hide the last visible pane. Storage stays @SceneStorage.
            .focusedSceneValue(\.showDocumentGrid, paneBinding(.grid))
            .focusedSceneValue(\.showDocumentCanvas, paneBinding(.canvas))
            .focusedSceneValue(\.showReadingPane, paneBinding(.reading))
            // Back/Forward menu items (#3581); per-window scope matches the toolbar buttons. ⌘Z no longer falls
            // back to navigating (#5658: it takes back the window's own steps), so no undo key is published here.
            .focusedSceneValue(
                \.navigateBackAction,
                FocusedLibraryAction(isEnabled: navigationHistory.canGoBack, run: navigateBack)
            )
            .focusedSceneValue(
                \.navigateForwardAction,
                FocusedLibraryAction(isEnabled: navigationHistory.canGoForward, run: navigateForward)
            )
            .focusedSceneValue(\.rotateImagesLeft, rotateImagesAction(degrees: 90))
            .focusedSceneValue(\.rotateImagesRight, rotateImagesAction(degrees: -90))
            .focusedSceneValue(\.groupSelectedItems, groupItemsAction)
            .focusedSceneValue(\.ungroupSelectedItem, ungroupItemAction)
            // The Project menu: this window's project and Find the Documents' scope (ruled 2026-10-10).
            .focusedSceneValue(\.projectMenu, projectMenuTarget)
            // Fine-tune… on a trained model opens the start sheet over this window (#5440).
            .trainingStartSheet(store: libraryManager.getLibrary(id: windowState.libraryId)?.trainedModelsStore)
    }

    /// NavigationSplitView + the FIRST half of its modifier chain.
    /// Split out of `mainContentView` so no single `some View` expression
    /// exceeds the Swift type-checker's complexity budget (#"unable to
    /// type-check this expression in reasonable time").
    @ViewBuilder
    private var navigationSplitColumn: some View {
        NavigationSplitView(
            columnVisibility: $columnVisibility,
            preferredCompactColumn: $preferredCompactColumn
        ) {
            // Each column runs to the iPad's bottom edge (`BottomSafeAreaPolicy`).
            sidebarContent
                .columnBottomEdge(isCompact: horizontalSizeClass == .compact)
        } detail: {
            detailColumn
                .columnBottomEdge(isCompact: horizontalSizeClass == .compact)
        }
        // Force DISJOINT, side-by-side columns (#3069): the default `.automatic`
        // style can fall back to an OVERLAID sidebar on macOS that draws on top
        // of the content/library list and clips its leading edge. `.balanced`
        // keeps the sidebar as a real column beside the content, fully visible.
        .navigationSplitViewStyle(.balanced)
        // The sidebar toggle is the system one on iOS. On the Mac the far-left
        // pair replaces it (see `sidebarContent`).
        .navigationTitle(toolbarTitle)
        // No proxy icon here (removed 2026-10-11): a modifier that is present for a document and absent without one
        // changes the whole split view's identity when the window's project or item changes, so SwiftUI tore down
        // and reinserted every toolbar item in one update and NSToolbar threw (Set Up a New Project crashed). Any
        // proxy icon must keep this container's identity the same whatever the item (no if/else modifier here).
        // The breadcrumb subtitle is a desktop window-title affordance; on a
        // compact iPhone nav bar it reads as duplicate path text, so drop it
        // there and let the single inline title stand (#2814).
        .modifier(NavigationSubtitleCompat(
            subtitle: horizontalSizeClass == .compact ? "" : breadcrumbSubtitle
        ))
        // The search field moved into the library's mini toolbar (#4407).
        // `.searchable` attaches to a NAVIGATION CONTAINER, and this one was on
        // the whole `NavigationSplitView` — so `.searchScopes` drew the
        // Ask/Keyword selector as a bar spanning the library, the preview and
        // the reader together. A control whose placement claimed window scope
        // while it filtered one list. See `LibraryView+MiniToolbar`.
        // Clearing the field (or its ⓧ) exits transient-search presentation
        // and restores the browsed folder's contents (#4106/S2).
        .onChange(of: toolbarSearchText) { _, newText in
            if newText.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty,
                activeSearchQuery != nil {
                clearTransientSearch()
            }
        }
        // RE-clicking the current sidebar folder exits search (Daniel,
        // 2026-09-02): the sidebar can't reach the transient-search state,
        // so it posts and this window answers.
        .onReceive(
            NotificationCenter.default.publisher(for: .sidebarReselectedCurrent)
        ) { _ in
            if activeSearchQuery != nil { clearTransientSearch() }
        }
        .onAppear {
            handleOnAppear()
            syncFocusedDocumentSelection(detailDocument)
            // #4850: consume a pending Open in New Window focus hand-off,
            // if this window was just opened for one — see KGFocusState's
            // "Cross-window handoff" extension.
            kgFocusState.consumePendingHandoff()
        }
        // The store's roots, the shown folder's documents, and change-stream splices for page
        // children (which land in childrenCache / collections, not currentDocuments, #4318), each
        // refresh the focused snapshots. Watched by a child view so a folder load does not
        // re-evaluate this whole window (#4228, `DocumentStoreChangeObserver`).
        .background(DocumentStoreChangeObserver(
            store: documentStore,
            onCollectionsChange: { old, new in handleCollectionsChange(old: old, new: new) },
            onCurrentDocumentsChange: { handleCurrentDocumentsChange($0) },
            onRevisionChange: { handleDocumentRevisionChange() }
        ))
        // Inspector visibility is per-window (@SceneStorage). It is NOT mirrored
        // into the app-wide ViewSettings any more — doing so flipped the
        // inspector in every open window at once (#1451). The View menu reaches
        // this window's state through FocusedValues.showInspector instead.
        .onChange(of: showInspectorSidebar) { _, _ in
            updateColumnVisibility()
        }
        // The Mac's window toolbar draws items attached to the split view itself; an iPad's bars do not, so on iOS the
        // same leading items are in the content column's bar instead (`detailToolbarContent`, #6563).
        #if !os(iOS)
        .toolbar(id: ContentToolbarID.customizableToolbar) { mainToolbarContent }
        #endif
        .onChange(of: viewSettings.previewMode) { _, newPreviewMode in
            handlePreviewModeChange(newPreviewMode)
        }
        .onChange(of: viewSettings.libraryLayout) { _, newLibraryLayout in
            handleLibraryLayoutChange(newLibraryLayout)
        }
        .onChange(of: viewMode) { oldMode, newMode in
            handleViewModeChange(old: oldMode, new: newMode)
        }
    }

    /// A sidebar choice at compact (iPhone) width shows the content column (`m2p.ios.sidebar-to-library`, #5964).
    private func revealContentOnCompact() {
        let column = Self.preferredCompactColumnAfterSidebarChoice(
            horizontalSizeClass: horizontalSizeClass, current: preferredCompactColumn)
        if column != preferredCompactColumn { preferredCompactColumn = column }
    }

    /// `navigationSplitColumn` + the SECOND half of the modifier chain.
    /// See `navigationSplitColumn` for why the chain is split.
    @ViewBuilder
    func decorated(_ column: some View) -> some View {
        column
            // The sidebar's selection, watched by a child view so a click does not re-evaluate this
            // whole window to draw its highlight (#4228, `SidebarSelectionObserver`). Multi-selection
            // scoping (2026-08-09) first, so a shrink-to-one still lets the navigate path run after
            // the scope check declines it; a breadcrumb opening the node already selected (#5633)
            // runs the same pane handler a click does; a project row chosen again (already selected)
            // changes no selection, but the person still means to go in.
            .background(SidebarSelectionObserver(
                selection: sidebarSelectionState,
                onDestinationsChange: { handleSidebarMultiSelectionChange($0) },
                onReopen: { handleSidebarSelectionChange(sidebarSelectionState.selectedItemId) },
                onSelectedItemIdChange: { newFolderId in
                    selectedSidebarItemId = newFolderId
                    handleSidebarSelectionChange(newFolderId)
                    revealContentOnCompact()
                },
                onReveal: { revealContentOnCompact() }
            ))
            .onChange(of: sidebarMode) { _, _ in
                handleSidebarModeChange()
            }
            .onChange(of: showSidebar) { _, _ in
                updateColumnVisibility()
            }
            .onChange(of: columnVisibility) { _, newVisibility in
                handleColumnVisibilityChange(newVisibility)
            }
            .onChange(of: browserSelection) { _, newSelection in
                handleBrowserSelectionChange(newSelection)
            }
            .onChange(of: detailDocument) { oldDoc, newDoc in
                syncFocusedDocumentSelection(newDoc)
                handleDetailDocumentChange(from: oldDoc, to: newDoc)
            }
            // The page in view goes first in the engine's queue (#6442): the Preview's page and its neighbours.
            .modifier(PageInViewReporter(
                service: libraryManager.openLibraries
                    .first { $0.id == libraryManager.currentLibraryId }?.activityService,
                items: PageInView.items(shown: previewDocument?.id, in: documentStore.currentDocuments.map(\.id))
            ))
            // #4518: the ONE teardown for "this window now shows a different
            // library" — closing a library falls back to Global, and nothing
            // else clears the per-document snapshots, so Preview/Reader/
            // Inspector kept rendering "empty for THIS document" states for a
            // document belonging to nothing.
            .onChange(of: windowState.libraryId) { _, _ in
                handleLibraryChange()
            }
            #if canImport(AppKit)
            .onReceive(NotificationCenter.default.publisher(for: NSApplication.willTerminateNotification)) { _ in
                handleWillTerminate()
            }
            #else
            // iOS/iPadOS have no willTerminate — the system can suspend then kill
            // a backgrounded app with no further callback. Backgrounding is the
            // last reliable save point, so mirror the macOS terminate path (#3016).
            // @SceneStorage nav/selection persist automatically; this covers the
            // editing-workflow autosave that handleWillTerminate() performs.
            .onChange(of: scenePhase) { _, newPhase in
                if newPhase == .background {
                    handleWillTerminate()
                }
            }
            #endif
    }

    /// The THIRD segment of the chain, split for the same reason as the second:
    /// iOS's type-checker budget is tighter than macOS's, and the combined
    /// chain compiled on macOS while timing out the iOS archive with
    /// "unable to type-check this expression in reasonable time". Each split is
    /// a compile-time bound, not a stylistic one — do not recombine them.
    @ViewBuilder
    func withRequestBuses(_ column: some View) -> some View {
        // Each segment is its own `ChainSegmentModifier`, so the generic
        // type does not compose across segments and no getter carries the whole chain on one stack (#7750; this
        // replaces the 2026-08-11 AnyView stopgap for #4331).
        column
            .onChange(of: entitySearchState.requestID) { _, _ in
                handleEntitySearchRequested()
            }
            .onChange(of: claimSourceNavigationState.requestID) { _, _ in
                handleOpenClaimSource()
            }
            // #4834: a knowledge-surface reveal belongs to ONE entity/claim
            // focus — when the focus itself changes (a different statement
            // row, a different claim card), the OLD reveal is stale and
            // must not outlive it. Corrected 2026-09-19 (maintainer test
            // A1): SwiftUI's `onChange` fires only on an ACTUAL value
            // change, so this is deterministic, not a race — the reveal's
            // OWN `focusClaim` call, whenever it changes (or, before #4834's
            // fix, unconditionally cleared) the focused entity, reliably
            // fired this handler and cleared the `sourceRevealDocument` the
            // SAME reveal was about to set. `ContentView
            // .shouldClearSourceReveal` (see its doc comment) is the one
            // pure rule both this and the claim handler below now call, so
            // a reveal in flight never clears its own result.
            .onChange(of: kgFocusState.focusedEntityId) { _, _ in
                if ContentView.shouldClearSourceReveal(
                    newClaimId: kgFocusState.focusedClaimId,
                    revealingClaimId: revealingClaimId,
                    entityChanged: true
                ) {
                    sourceRevealDocument = nil
                }
            }
            // Same rule, the claim side: see `ContentView
            // .shouldClearSourceReveal`'s doc comment.
            .onChange(of: kgFocusState.focusedClaimId) { _, newValue in
                if ContentView.shouldClearSourceReveal(
                    newClaimId: newValue,
                    revealingClaimId: revealingClaimId,
                    entityChanged: false
                ) {
                    sourceRevealDocument = nil
                }
            }
            // #4373: a reader page click routes through the SAME selection path
            // a sidebar click uses, so the sidebar, preview and inspector all
            // update as observers rather than through a parallel navigation.
            .onChange(of: readerPageActivationState.requestID) { _, _ in
                handleReaderPageActivated()
            }
    }

    /// The request buses' environment scope and the UI-verb and graph handlers: the second part of the buses
    /// segment, split so each function stays small.
    @ViewBuilder
    func withBusScopeAndHandlers(_ column: some View) -> some View {
        column
            // Scope both request buses to this window's subtree (#3437).
            .environment(entitySearchState)
            .environment(claimSourceNavigationState)
            .environment(readerPageActivationState)
            .environment(activeSurfaceState)
            // A UI verb (AppleScript, App Intent; #5453) asked THIS window for what a click does.
            .onChange(of: windowState.uiVerbRequest) { _, request in
                if let request { applyUIVerb(request.action) }
            }
            .onChange(of: kgFocusState.sourceDocumentId) { _, _ in
                handleKGFocusChanged()
            }
            .onChange(of: kgFocusState.sourcePageLabel) { _, _ in
                handleKGFocusChanged()
            }
            // "Show in Graph" from the inspector shows the Reader's Graph lens, focused on the
            // entity (requestGraphReveal set the focus). With no reading pane it opens the
            // library-wide Entities table.
            .onChange(of: kgFocusState.graphRevealRequestToken) { _, _ in
                switch GraphRevealTarget.target(readingLeaves: activePaneList.leafIDs(of: .reading)) {
                case .readerGraph(let leaf):
                    windowState.paneViewRequests.byLeaf[leaf] = ReaderLens.graph.rawValue
                case .entitiesTable:
                    sidebarMode = .library
                    sidebarSelectionState.selectedItemId = "entities-browser"
                }
            }
            .onChange(of: viewDisplayMode) { _, newMode in
                handleViewDisplayModeChange(newMode)
            }
            .onChange(of: workflowStore.changeToken) { _, _ in
                workflowReloadTask?.cancel()
                workflowReloadTask = Task {
                    try? await Task.sleep(for: .milliseconds(300))
                    guard !Task.isCancelled else { return }
                    await workflowStore.loadWorkflows()
                }
            }
    }

    /// `MainContentModifiers`: the last segment of the chain.
    @ViewBuilder
    func withMainContentModifiers(_ column: some View) -> some View {
        column
            .modifier(
                MainContentModifiers(
                    documentStore: documentStore,
                    workflowStore: workflowStore,
                    conversationService: conversationService,
                    savedSearchService: savedSearchService,
                    appState: appState,
                    sidebarMode: sidebarModeBinding,
                    viewMode: $viewMode,
                    browserSelection: $browserSelection,
                    detailDocument: $detailDocument,
                    pageFocusDocument: $pageFocusDocument,
                    columnVisibility: $columnVisibility,
                    editingWorkflow: $editingWorkflow,
                    currentLayoutMode: $currentLayoutMode,
                    isImporting: $isImporting,
                    importProgress: $importProgress,
                    importError: $importError,
                    activeWorkflowItem: activeWorkflowItem,
                    onAutoSaveWorkflow: { workflowId, workflow in
                        Task { @MainActor in
                            await autoSaveWorkflow(workflowId: workflowId, workflow: workflow)
                        }
                    },
                    lastSyncedWorkflowBox: lastSyncedWorkflowBox,
                    handleDocumentChange: handleDocumentChange,
                    isSidebarMultiSelect: { sidebarSelectionState.selectedDestinations.count > 1 }
                )
            )
    }
}

// MARK: - Platform compat

/// `.navigationSubtitle` is unavailable in visionOS. This applies it on the
/// platforms that support it (macOS/iOS) and is a no-op on visionOS, so the
/// window-title breadcrumb (#2425) compiles for every target.
private struct NavigationSubtitleCompat: ViewModifier {
    let subtitle: String
    func body(content: Content) -> some View {
        #if os(visionOS)
        content
        #else
        content.navigationSubtitle(subtitle)
        #endif
    }
}

/// Adds a native `.searchable` field + inline title at compact width (iPhone),
/// where the Mac-style principal breadcrumb + fixed-width search field are
/// dropped (#2814). A no-op elsewhere, so macOS/iPad-regular keep the principal
/// search field.
/// Native toolbar search for every width/platform (#3037), replacing the
/// hand-rolled fixed-220 principal-zone TextField. `.automatic` placement lets
/// the system site it: macOS + iPad-regular put it in the toolbar; iPhone/compact
/// gets the nav-bar search bar for free. Only the compact inline-title tweak is
/// platform-gated.
/// The search field's mode (#4117): plain-language "Ask" (LLM compiles the
/// retrieval) vs literal "Keyword". A native search scope, not extra chrome.
enum SearchFieldMode: String, CaseIterable, Hashable {
    case ask
    case keyword
}

extension String {
    /// The persisted raw search mode, for a KEY-PATH binding (#5228) -- see `asSidebarMode`.
    var asSearchFieldMode: SearchFieldMode {
        get { SearchFieldMode(rawValue: self) ?? .ask }
        set { self = newValue.rawValue }
    }
}

// `ToolbarSearchableModifier` is DELETED (#4407). It applied `.searchable` +
// `.searchScopes` to the whole `NavigationSplitView`, which is why the
// Ask/Keyword selector rendered as a bar across the library, the preview and
// the reader. The search field now lives in the library's own mini toolbar —
// see `LibraryView+MiniToolbar`. Left as a comment rather than deleted
// silently: this is where the next person will look for the window search.


/// The inspector column's content, its own view node so its body runs on a fresh frame instead of inside
/// `mainContentView`'s (#8515).
struct ContentViewInspectorColumn: View {
    let host: ContentView

    @ViewBuilder
    var body: some View {
        let libraryManager = host.libraryManager
        let windowState = host.windowState
        // `.inspector` hosts this content OUTSIDE the tab tree, so the
        // library environment does NOT inherit (live crash loop,
        // 2026-08-08: a restored detailDocument mounted
        // DocumentInspector at launch → fatal 'No Observable object of
        // type ArtifactService'). Re-inject the FULL list across the
        // boundary — one shared helper, not a hand-picked subset that
        // crashes on the next service (see LibraryServiceEnvironment).
        if let library = libraryManager.getLibrary(id: windowState.libraryId) {
            host.inspectorContainerView
                .columnBottomEdge(isCompact: host.horizontalSizeClass == .compact)
                .libraryServiceEnvironment(library)
                // The window/app-level objects don't cross the
                // .inspector boundary either — re-inject everything
                // this ContentView holds (second crash of the night
                // was a service missing from a hand-picked list; the
                // rule is ALL of them).
                .modifier(host.windowEnvironment)
                // The per-window REQUEST BUSES don't cross the
                // .inspector boundary either (same non-inheritance as
                // the services above). They are injected once on the
                // NavigationSplitView subtree in
                // `requestBusesAndAppleScript`, so the reader/library
                // side reaches them — but the Document Knowledge
                // inspector lives in THIS inspector content, and read
                // them as nil. That made every entity/claim clickthrough
                // in the inspector a SILENT no-op: `openEntity`'s scoped
                // mention search (host.entitySearchState) and `openClaim`'s
                // trace-to-source cursor (host.claimSourceNavigationState)
                // posted into nothing, so a page/source clicked from an
                // entity never took the reader anywhere — the #4666/#4672
                // class ("the cursor never reaching the surface"), which
                // left the just-landed row-action fixes inert here. The
                // buses are the SAME per-window instances the root
                // subscribes to via `.onChange(of: …requestID)`, so a
                // click here now drives the identical navigation the
                // reader/library clicks do. Re-inject the FULL set, not a
                // subset (the rule the services above already follow).
                .environment(host.entitySearchState)
                .environment(host.claimSourceNavigationState)
                .environment(host.readerPageActivationState)
                .environment(host.activeSurfaceState)
                // Where the Inspector sits, for the screenshot verb (#5453).
                .recordsPaneFrame(UIPane.inspector.frameKey, in: windowState)
                // Last, so the column's bounds are read from the content's root (#6009).
                .inspectorColumnBounds()
        } else {
            // NO bare mount, ever (Daniel's table-open crash,
            // 2026-08-09 morning): at launch the restored selection
            // can mount the inspector BEFORE
            // libraryManager.getLibrary resolves, and an uninjected
            // panel dies on its first service read. The pane waits
            // out the beat instead; the library resolving re-renders
            // this closure and the real panel mounts injected.
            PaneEmptyStateView(
                reason: "Opening project…",
                systemImage: "clock"
            )
            .inspectorColumnBounds()
        }

    }
}

#Preview("Inspector column") {
    ContentViewInspectorColumn(host: ContentView())
}
