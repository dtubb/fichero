import SwiftUI

// MARK: - ContentView Sidebar/Center Layout Extension
// Agent: ViewBuilderAgent
// Responsibility: Sidebar content and center-content layout routing, split out of
// ContentView+ViewBuilders.swift to keep each file under the file_length limit.

extension ContentView {
    // internal (not private): PaneSpec.swift derives the library pane's
    // fixed width from it — `private` in Swift is FILE-scoped.
    var clampedWidescreenContentPaneWidth: CGFloat {
        CGFloat(min(max(widescreenContentPaneWidth, ContentView.contentListMinWidth), 900))
    }

    var effectiveCenterIdealWidth: Double {
        // .inspector() is now a sibling of NavigationSplitView, not nested inside the detail
        // column. The split view gets whatever width the inspector leaves, so the content
        // ideal is the same whether the inspector is shown or hidden.
        max(contentWidth, 600)
    }

    // NOTE: panes draw NO focus ring (ruling 2026-08-31). The fading accent
    // border appeared and vanished inconsistently and often framed the wrong
    // edge, so `FadingFocusBorder` and its `paneFocusIndicator(for:)` helper
    // were deleted outright. Focus TRACKING stays: `focusedPane` /
    // `paneFocusHint` still feed `\.focusedPaneKind`, which ⌘A routing and the
    // focused-command menus depend on. Do not re-add a drawn border here.

    // MARK: - Sidebar

    /// The sidebar column, mounted through a modifier node so its VStack and modifier chain evaluate on their own
    /// frame, not inside `navigationSplitColumn`'s (#7750). The modifier ignores the empty content it is given.
    var sidebarContent: some View {
        EmptyView().modifier(SidebarColumnModifier(host: self))
    }

    @ViewBuilder
    fileprivate var sidebarColumnBody: some View {
        // The chat stands alone when the far-left sidebar button hid the tree (`SidebarColumnState`).
        let chatAlone = windowState.sidebarTreeHidden && showChatPane && appState.isBackendRunning
        VStack(spacing: 0) {
            if !chatAlone {
                sidebarTree
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
            }
            // Chat lives BELOW the folder tree (spec panes.chat.below-sidebar):
            // the assistant chat is no longer a centre pane. Gated on the SAME
            // `showChatPane` the sparkles toolbar toggle drives; the divider
            // remembers its height per window. It mounts the SAME `ChatView` the
            // centre pane used (`chatSurface`), so conversation history — which
            // lives in the backend via ChatService/ConversationService, not view
            // @State — is unchanged. Those services (plus WorkspaceStore) are
            // re-injected FROM THE WINDOW'S LIBRARY REFERENCE across this column
            // boundary — the #4513 rule: a missing @Environment object is a hard
            // crash, and re-deriving from `library` (like the inspector boundary
            // does) avoids adding an unconditional @Environment read to
            // ContentView that would trap when no chat is shown.
            // Not while the server is unreachable: a chat composer that cannot send is just clutter (#5396 item 5).
            if showChatPane,
               appState.isBackendRunning,
               let library = libraryManager.getLibrary(id: windowState.libraryId) {
                if !chatAlone {
                    ResizableDivider(
                        width: $sidebarChatHeight,
                        minWidth: 140,
                        maxWidth: 700,
                        edge: .trailing,
                        axis: .vertical
                    )
                }
                chatSurface
                    .frame(height: chatAlone ? nil : CGFloat(sidebarChatHeight))
                    .frame(maxWidth: .infinity, maxHeight: chatAlone ? .infinity : nil)
                    // #4513: a missing @Environment object is a HARD crash, and
                    // ChatView's subtree reads EIGHT services non-optionally
                    // (APIClient, ChatService, ConversationService, DocumentStore,
                    // LibraryManager, ResearchService, ResearchStore,
                    // WorkspaceStore). Re-inject the FULL library list (the ONE
                    // mandated boundary helper — 7 of the 8) rather than a
                    // hand-picked subset that would trap on the next one, plus
                    // LibraryManager (the app singleton libraryServiceEnvironment
                    // does not carry). Same seam the inspector boundary uses.
                    .libraryServiceEnvironment(library)
                    .environment(LibraryManager.shared)
                    // Claim pane focus on click — the SAME gesture-only seam the
                    // centre chat/reading/preview panes use (they set
                    // `focusedPane`/`paneFocusHint` via a tap, never a
                    // `.focused(equals:)` two-way binding, which would fight the
                    // chat composer's own TextField focus). `PaneFocus.chat`
                    // already exists.
                    .simultaneousGesture(
                        TapGesture().onEnded { focusedPane = .chat; paneFocusHint = .chat }
                    )
            }
        }
        // Track the column's live rendered width so each mode's @AppStorage
        // ideal is updated when the user drags the divider. The GeometryReader
        // fires on every layout pass — guard with a min-delta to avoid writing
        // on every pixel during animation.
        .background(
            GeometryReader { geo in
                Color.clear
                    .onChange(of: geo.size.width) { _, newWidth in
                        guard newWidth > 0, abs(newWidth - sidebarWidth) > 2 else { return }
                        // Views audit B3: no geometry write-back while a
                        // divider drag is invalidating layout every frame.
                        guard !dividerDragInFlight else { return }
                        sidebarWidth = newWidth
                    }
            }
        )
        // min: 180 lets the sidebar collapse tight enough that the mode
        // icons dominate the column with minimal wasted space (#615).
        // Was 250 — felt bloated on small screens.
        //
        .navigationSplitViewColumnWidth(
            min: ContentView.sidebarMinWidth,
            ideal: sidebarWidth,
            max: 600
        )
        .focusedSceneValue(\.sidebarMode, sidebarModeBinding)
        // #4970 kept the SYSTEM sidebar toggle because a hand-placed item shared a toolbar
        // section with Back/Forward. On the Mac that is reversed on purpose (Daniel, 2026-11-11):
        // the Sidebar/Chat pair is a toolbar item of this column, beside the window controls, and the
        // system toggle is removed from this same column view, where Apple's docs apply the modifier.
        // The iPad does the same (#6563): the pair replaces the system toggle wherever the pair is drawn, and a compact
        // iPhone, which has no pair, keeps the system's own (`SidebarPairHome`).
        .toolbar(removing: sidebarPairHome == nil ? nil : .sidebarToggle)
        #if os(macOS)
        .toolbar(id: ContentToolbarID.customizableToolbar) { sidebarToolbarContent }
        #else
        .toolbar { sidebarToolbarContent }
        #endif
        // NOTE: \.showInspector is published from the detail column in
        // ContentView.navigationSplitColumn (always present), NOT here — the
        // sidebar leaves the hierarchy when collapsed, which disabled ⌘⌥I
        // and the View-menu toggle while the sidebar was hidden (#1513).
        .focusedSceneValue(\.navigateToParentAction, FocusedLibraryAction(isEnabled: true, run: navigateToParent))
    }

    /// The folder-tree sidebar itself. Extracted from `sidebarContent` so a chat
    /// region can sit BELOW it (spec panes.chat.below-sidebar). Carries the
    /// tree's OWN environment, focus and click-to-focus seams; the column-width
    /// + width-tracking modifiers stay on the enclosing column in
    /// `sidebarContent`, which is the view NavigationSplitView hosts as the
    /// sidebar column.
    @ViewBuilder
    private var sidebarTree: some View {
        SidebarView(
            sidebarMode: sidebarMode,
            setSidebarMode: { sidebarMode = $0 },
            viewMode: $viewMode,
            selectionState: sidebarSelectionState,
            libraryManager: LibraryManager.shared,
            itemRegistry: itemRegistry,
            apiClient: apiClient,
            windowPersistenceId: sidebarWindowPersistenceId,
            onOpenChatWithCurrentScope: {
                openChatWithCurrentScope()
            },
            onRunSavedSearch: { search in
                runSavedSearch(search)
            },
            onRequestNextPaneFocus: {
                cyclePaneFocus(reverse: false)
            }
        )
        .environment(savedSearchService)
        .environment(conversationService)
        .environment(ErrorService.shared)
        .environment(performanceService)
        // macOS inactive-selection (Daniel, 2026-09-06): a selected sidebar row
        // keeps its accent name+icon only while the sidebar is the focused
        // pane, and goes grey when focus is in the library — the mirror of the
        // library's own `isPaneFocused` tint. `paneFocusHint` is the durable
        // half of the pair, exactly as `ContentView+Navigation` reads it for
        // the center pane.
        .environment(\.sidebarPaneActive, focusedPane == .sidebar || paneFocusHint == .sidebar)
        // #4301: never let sidebar content paint outside its column. During
        // collapse the column animates below the content's laid-out width; the
        // List clips itself but the bottom toolbar strip does not, and its
        // overflow was left painted over the content column after collapse.
        .clipped()
        // Make the sidebar focusable so arrow keys navigate the List.
        // (Removing this broke arrow-key navigation — see #560.)
        .focusable()
        .focused($focusedPane, equals: .sidebar)
        .focusEffectDisabled()
        // Claim pane focus on ANY click in the sidebar, the exact mirror of the
        // library's `focusedPane = .content; paneFocusHint = .content` tap seams
        // (centerContentRouting / PaneSpec). Daniel, 2026-09-06: after #581ff147e
        // greyed the sidebar's selection while the library held focus, going BACK
        // to the sidebar left the LIBRARY's selection still accent-tinted — the
        // reverse transition never fired. Root cause: the `.focused` binding above
        // sticks for keyboard/Tab entry but a mouse CLICK on a List row does not
        // move @FocusState, so `focusedPane` stayed `.content` and the library's
        // `isPaneFocused` (focusedPane == .content || paneFocusHint == .content)
        // never dropped. The library forces the flip with an explicit tap gesture;
        // the sidebar had no equivalent. `.simultaneousGesture` composes with the
        // List's own selection click (and the per-row/section fallbacks) without
        // consuming it — the same way it does on the center pane.
        .simultaneousGesture(TapGesture().onEnded { focusedPane = .sidebar; paneFocusHint = .sidebar })
    }

    // MARK: - Center Content (with Layout Modes)

    // The library/search view-mode icon rail (`horizontalModeStrip`) that used
    // to sit at the top of the content column was removed (#2032): presentation
    // controls live in the View menu (ViewMenuCommands.LibraryLayoutSection,
    // ⌘1–4), not in a floating in-content icon bar. The mode-switch state is
    // unchanged — the View menu still drives `viewSettings.libraryLayout`.
    @ViewBuilder
    var contentWithOptionalModeRail: some View {
        // Was the publish point for the View menu's 3D "Space" (.realitykit)
        // button via @FocusedValue; that button and its FocusedValues were
        // retired with the Mind Palace renderer. Now a plain passthrough — the
        // toolbar picker drives viewDisplayMode directly.
        contentView
    }

    @ViewBuilder
    var centerContent: some View {
        // The location breadcrumb lives ONLY in the window toolbar's principal
        // lozenge — the pane-level clickable strip (#1928) was one of FOUR
        // in-window copies of the same path and is retired (#4102 dedupe).
        centerContentRouting
    }

    @ViewBuilder
    private var centerContentRouting: some View {
        // COMPACT (iPhone/iOS) — Overcast-style forward navigation (#2551).
        // The library/search LIST is the root of a NavigationStack; tapping a
        // leaf document PUSHES the reader (the SAME EditorView the regular
        // content pane shows in its preview slot) with a Back button to return.
        // `usesCompactReaderFlow` is compile-time `false` on macOS and only ever
        // true at compact width; the regular path below is the ONE renderer.
        if usesCompactReaderFlow {
            compactLibraryReaderStack
        } else {
            // An APPLIED workspace is the window's source of truth (spec §"v2 workspace design"):
            // render the stored pane list directly. There is no second renderer — `activePaneList`
            // is non-optional, so this is THE centre (spec panes.one-renderer, #4683). The
            // pre-workspace visibility-Bool path (adaptiveWidescreenPanePlan -> PaneList.forLayout
            // -> paneComposition) was deleted with it: it had been unreachable since the workspace
            // seed landed, and an unreachable second renderer is where drift hides.
            //
            // NO `.animation(value:)` here (crash fix 2026-09-16): animating a whole
            // pane-composition swap ran the transition inside an NSAnimationContext layout pass, and
            // resolving a pane-head menu item's SF Symbol through CUICatalog mid-animation crashed
            // (-[NSCache objectForKey:] in CUICatalog, the ⌘⌥4 Compare crash the CD reported).
            // Switching workspaces is an instant composition change, not an animated one.
            // Focus shows one pane of the stored list, which it never changes (`panes.focus.esc-restores-exactly`).
            paneListRow(windowState.focusedPaneLeaf.map { activePaneList.focusing($0) } ?? activePaneList)
        }
    }
}

private struct SidebarColumnModifier: ViewModifier {
    let host: ContentView
    func body(content: Content) -> some View { host.sidebarColumnBody }
}
