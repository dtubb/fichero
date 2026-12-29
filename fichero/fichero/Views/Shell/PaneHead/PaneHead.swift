import SwiftUI

// MARK: - The pane head (R1/R3/R5/R7, 2026-08-23)

/// Every pane's head: what it is, where you are, and what you can do to it.
///
/// R1 puts this at the TOP of every pane (the Xcode model) and retires the
/// per-pane bottom bars. R7 says it floats: Tahoe/golden-gate capsules OVER the
/// content, like the 3D canvas's control pill — no opaque grey bar, content
/// scrolls under.
///
/// **Grammar, left → right:**
/// ```
/// [ icon name ▾ ]     [ breadcrumb ]        [view controls · tools]
///  the pane menu        where you are         what you can do
/// ```
/// The pane menu is at the far left (#7103): the pane's icon, its name and a chevron; the kind choice, the views
/// (View As ▸), split, focus, pin and close are in it. The breadcrumb takes the flexible middle and truncates from the
/// LEADING edge, because a deep path's tail ("… › Inbox › 1933") is the part
/// that identifies it; the head of the path is the part you can infer.
///
/// **R5: tools do not crowd the head.** Anything beyond the view controls
/// arrives as a second floating row, disclosed by the `⋯` toggle — the
/// Preview.app model. The head grows DOWNWARD, so nothing reflows sideways when
/// it opens.
///
struct PaneHead<Selector: View, Controls: View, Tools: View>: View {
    /// The path to what this pane is showing — "Marshall Diaries v4 › Inbox ›
    /// 1933", NEVER the pane's type name (R1: the title line IS the
    /// breadcrumb).
    let crumbs: [PaneCrumb]
    var onClose: (() -> Void)?
    /// Pin state, when this pane supports pinning to its current view. The
    /// pin menu renders automatically whenever a binding is supplied.
    var isPinned: Binding<Bool>?
    /// Crumb click navigates WITHIN this pane (ruling 2026-08-23). `nil`
    /// renders the crumbs as plain text.
    var onCrumb: ((PaneCrumb) -> Void)?
    /// The Xcode jump-bar grammar (Daniel, 2026-08-23): every segment —
    /// including the CURRENT one — is a menu of that node's children, so you
    /// can dive down as well as climb up. Sync so the menu can render; feed
    /// it from a cache.
    var crumbChildren: ((PaneCrumb) -> [PaneCrumb])?
    /// Drag payload for a crumb (Daniel, 2026-08-24: "each should be drag
    /// and droppable") — the SAME LibraryItemDrag a library row exports, so
    /// a crumb drops anywhere a row does. nil disables dragging.
    var crumbDragPayload: ((PaneCrumb) -> LibraryItemDrag?)?
    /// The menu a crumb opens on right-click (#8404): the crumb's own item, its verbs from the shared registry. nil
    /// leaves a crumb without a menu.
    var crumbMenu: ((PaneCrumb) -> AnyView?)?
    /// What the LEAF crumb — the pane's proxy icon — drags, when the pane
    /// wants something other than the library item (Daniel, 2026-09-01:
    /// "dragging the reader's proxy icon should drag the reader TEXT as
    /// Markdown, not the image"). An `NSItemProvider` rather than a
    /// `Transferable`, because the payload differs by pane and `.draggable`
    /// would force one concrete type on every head. nil keeps the leaf on the
    /// shared `crumbDragPayload`.
    var leafDragItemProvider: (() -> NSItemProvider)?
    /// Test-only probe (nil in the app), like the region band's `onBandFrame`: the frame of each part of the
    /// controls capsule that is in the row -- the pane's own controls (`PaneHeadMetrics.controlsIdentifier`)
    /// and the "…" overflow menu (`PaneHeadMetrics.overflowIdentifier`). The test host's in-process
    /// accessibility tree is empty, so this is how PaneHeadCollapsesTests sees which rung was chosen.
    var onPartFrame: ((String, CGRect) -> Void)?
    /// The pane's kind and views (`PaneKindSelector`): it draws the pane menu button at the head's far left.
    @ViewBuilder var selector: () -> Selector
    /// The few controls that always apply to this pane kind.
    @ViewBuilder var controls: () -> Controls
    /// The disclosed second row. An empty `Tools` hides the `⋯` toggle, so a
    /// pane with nothing extra shows no affordance for it.
    @ViewBuilder var tools: () -> Tools
    /// The disclosure toggle's glyph. Defaults to the `⋯` every pane has used;
    /// Preview passes a pencil (Daniel, 2026-08-29: the head's pencil slides
    /// the markup row out under the head — Preview.app's markup bar). Same
    /// slide-out mechanism either way, only the affordance renames.
    var toolsIcon: String = "ellipsis"
    /// Help/accessibility wording for the disclosure toggle when it is more
    /// specific than "tools" (e.g. "markup").
    var toolsHelp: String = "tools row"
    /// Whether this pane may be split into a second pane of the same kind
    /// (#4705 increment 2, `PaneSurface.allowsSplit`). `true` for every pane
    /// except a Preview showing a workflow canvas — two `WorkflowEditor`s
    /// bound to one `editingWorkflow` would race their autosave tasks.
    /// Reusing `PaneChromeMenu`'s existing "nothing renders without split
    /// actions" behaviour: passing `nil` instead of the real actions hides
    /// the "+" entirely rather than adding a second disabled-state path.
    var canSplit: Bool = true
    /// Other roots to switch to, listed above the path in the crumb menu (#5218: every other open library).
    var switchableRoots: [PaneCrumb] = []
    /// Whether the head shows its Focus (full-screen) button (#7103). False where the pane's own controls already
    /// hold one: the Source head on a page, whose button opens the page reader.
    var showsFocusButton = true
    /// Whether the pane's controls have anything to show now: a head whose controls show only when there is something
    /// (the Segments counts) passes false when there is nothing, so no empty island is drawn (owner 2026-11-28).
    var showsControls = true

    @State private var showsTools = false
    /// Split actions arrive from the pane's own environment, so EVERY
    /// splittable pane gets the "+" menu automatically (Daniel, 2026-08-23:
    /// "close on left for all automatically, split and pin on the right
    /// automatically") — adopters wire nothing.
    @Environment(\.splitAxisActions) private var splitAxisActions
    /// When an APPLIED workspace owns this pane (spec panes.close.this-pane-only), the X removes
    /// THIS leaf from the window's `PaneList` — `removingLeaf(id)` collapses a singleton split to
    /// its survivor and removes a top-level pane in one operation, so it takes priority over both
    /// the split-collapse and the legacy whole-pane `onClose`. nil outside the applied path, where
    /// the existing behaviour stands. Set per-leaf by `ContentView.paneNodeView`.
    @Environment(\.paneCloseAction) private var paneCloseAction
    /// The window's ONLY pane collapses its close affordance — there is nothing to close (the
    /// ≥1-pane invariant), so a lone pane wears the least chrome (CD 2026-09-16).
    @Environment(\.isSolePane) private var isSolePane
    /// The Focus button needs both (`PaneFocusButton`); read here only to know whether the head has it.
    @Environment(\.paneLeafId) private var paneLeafId
    @Environment(WindowState.self) private var windowState: WindowState?

    private var hasFocusButton: Bool { showsFocusButton && paneLeafId != nil && windowState != nil }

    /// Whether the head shows its close ✕: an active in-slot split can always collapse by one; a
    /// pane that is not the sole pane can be removed; the sole pane shows no ✕.
    private var showsClose: Bool {
        if isInSplit { return true }
        if isSolePane { return false }
        return paneCloseAction != nil || onClose != nil
    }

    /// `panes.chrome.breadcrumb-only-when-pinned` (#5437): on macOS the window toolbar already shows the
    /// path, so an unpinned pane's crumb repeats it and is hidden; a pinned pane keeps it, where it says
    /// what the pane is held on. iOS has no window toolbar path, so the crumb stays.
    private var showsBreadcrumb: Bool {
        #if os(macOS)
        return isPinned?.wrappedValue ?? false
        #else
        return true
        #endif
    }

    var body: some View {
        BodyCount.tick("PaneHead")
        return VStack(alignment: .leading, spacing: PaneHeadMetrics.rowSpacing) {
            HStack(spacing: PaneHeadMetrics.capsuleSpacing) {
                identityCapsule
                if showsBreadcrumb { breadcrumbCapsule }
                Spacer(minLength: PaneHeadMetrics.capsuleSpacing)
                controlsCapsule
            }
            .controlSize(.small)
            // The same list as the + (`panes.chrome.one-pane-menu`): right-click anywhere on the head row.
            .contextMenu {
                PaneMenuEntries(
                    viewAs: viewAsMenu,
                    currentViewTitle: (selector() as? PaneViewChooser)?.currentViewTitle,
                    splitActions: menuContext.splitActions,
                    isPinned: menuContext.isPinned,
                    closeTitle: menuContext.closeTitle,
                    onClose: menuContext.onClose
                )
            }
            if showsTools {
                // A second ROW below the header (Daniel, 2026-08-30: the
                // markup bar comes in under the head, never replacing it —
                // the old constant-height clamp squeezed both rows into one
                // bar's worth of space). Fixed row height so the head still
                // has exactly two possible sizes, toggled rarely — not the
                // per-click moving inset the 2026-08-23 stall came from.
                // Explicit HStack: the row's builder emits bare buttons, and
                // a TupleView without a stack renders VERTICALLY — the other
                // half of Daniel's 2026-08-30 report.
                capsule { HStack(spacing: 6) { tools() } }
                    .frame(height: PaneHeadMetrics.toolsRowHeight, alignment: .leading)
            }
        }
        .padding(.top, PaneHeadMetrics.rowTopInset)
        .padding(.leading, PaneHeadMetrics.inset)
        // The tools sit at the head's far right with only the standard inset (owner 2026-11-28).
        .padding(.trailing, PaneHeadMetrics.inset)
        // TWO-STATE height (2026-08-23 stall rule, amended 2026-08-30): the
        // head mounts as a top safe-area inset, so its height must never
        // move with CONTENT — but the tools toggle is a deliberate, rare
        // state change, and its row needs real space below the header.
        .frame(maxWidth: .infinity,
               minHeight: headHeight, maxHeight: headHeight,
               alignment: .topLeading)
    }

    private var headHeight: CGFloat {
        showsTools
            ? PaneHeadMetrics.barHeight + PaneHeadMetrics.rowSpacing
                + PaneHeadMetrics.toolsRowHeight
            : PaneHeadMetrics.barHeight
    }

    /// Close ONE thing at a time (CD 2026-09-16: "split, then close one, it closes both"). An ACTIVE in-slot
    /// split collapses by one FIRST, even on the applied path, because `paneCloseAction` (remove the whole
    /// leaf) would otherwise drop both split halves at once. Only a pane that is NOT split removes its leaf;
    /// else the legacy whole-pane hide. Shared by the head's X and the pane menu's Close entry.
    private func closePane() {
        if let actions = splitAxisActions, isInSplit {
            actions.onCollapseSplit()
        } else if let paneCloseAction {
            paneCloseAction.run()
        } else {
            onClose?()
        }
    }

    /// True while this pane sits inside an active split — X then collapses
    /// THAT split (one at a time), never the whole pane kind (Daniel,
    /// 2026-08-23: "left X should close that split, not all of that type").
    private var isInSplit: Bool {
        splitAxisActions.map { $0.hasVertical || $0.hasHorizontal } ?? false
    }

    /// The pane menu's rows that are this head's: split, pin and close, for the button and the right-click.
    private var menuContext: PaneMenuContext {
        PaneMenuContext(
            splitActions: canSplit ? splitAxisActions : nil,
            isPinned: isPinned,
            closeTitle: showsClose ? (isInSplit ? "Close This Split" : "Close Pane") : nil,
            onClose: showsClose ? { closePane() } : nil
        )
    }

    /// The head's far left (#7103): the pane menu button, drawn by the selector with this head's rows; a head with
    /// no selector (a workflow canvas) still gets the menu, by its kind's icon alone.
    private var identityCapsule: some View {
        capsule {
            if Selector.self == EmptyView.self {
                PaneChromeMenu(
                    splitActions: menuContext.splitActions, isPinned: menuContext.isPinned,
                    closeTitle: menuContext.closeTitle, onClose: menuContext.onClose
                )
            } else {
                selector().environment(\.paneMenuContext, menuContext)
            }
            // ↑ in every pane with somewhere to go up to (owner 2026-11-28); the Source head's own selector group
            // already holds its ↑ beside its page arrows.
            if !(selector() is PreviewHeadSelectorGroup),
               let parent = PaneHeadUp.parent(of: crumbs, canNavigate: onCrumb != nil), let onCrumb {
                upButton(to: parent, onCrumb)
            }
        }
        .reportsFrame(PaneHeadMetrics.menuIslandIdentifier, to: onPartFrame)
    }

    private func upButton(to parent: PaneCrumb, _ onCrumb: @escaping (PaneCrumb) -> Void) -> some View {
        Button { onCrumb(parent) } label: {
            Image(systemName: "arrow.turn.left.up").font(.callout)
        }
        .paneBarButtonStyle()
        .controlSize(.small)
        .help("Up to \(parent.title)")
        .accessibilityLabel("Up to \(parent.title)")
        .accessibilityIdentifier("paneHeadUp")
    }

    /// The pane menu's View As ▸: the head's own view chooser's list, when it has one (`panes.head.one-menu-button`).
    private var viewAsMenu: AnyView? { (selector() as? PaneViewChooser)?.viewAsMenu }

    /// Adaptive (ruling 2026-08-23): the full chain when the pane is wide
    /// enough, ONLY the leaf when it isn't — never a mid-string ellipsis.
    /// Right-click always shows the FULL path (so the collapsed form loses
    /// nothing); segments navigate on click and list their children as a
    /// menu, Xcode jump-bar style. `.layoutPriority` keeps the crumb from
    /// being squeezed to nothing by the fixed capsules on either side.
    @ViewBuilder
    private var breadcrumbCapsule: some View {
        if !crumbs.isEmpty {
            capsule {
                ViewThatFits(in: .horizontal) {
                    // Degradation ladder (Daniel, 2026-08-23): ancestors to
                    // ICONS → middle ancestors to an ellipsis → leaf name →
                    // leaf icon alone. The pane menu never yields its space.
                    // AnyView per rung is LOAD-BEARING (the #4331 rule): five
                    // menu-bearing candidates composed one generic type deep
                    // enough to stall on metadata instantiation.
                    AnyView(fullCrumbRow)
                    AnyView(iconOnlyCrumbRow)
                    AnyView(ellipsisCrumbRow)
                    AnyView(crumbSegment(crumbs[crumbs.count - 1], isLeaf: true))
                    AnyView(truncatedLeaf)
                    AnyView(leafIconOnly)
                }
                .accessibilityLabel(crumbs.map(\.title).joined(separator: ", "))
            }
            .contextMenu {
                // The whole ancestry, top-down — reachable even when the
                // capsule has collapsed to the leaf. DEFERRED to open: menu
                // content is otherwise evaluated on every render, per head
                // (the librarySortMenu 1250ms stall class).
                SidebarDeferredMenuContent {
                    contextMenuRows
                }
            }
            .layoutPriority(1)
        }
    }

    @ViewBuilder
    private var contextMenuRows: some View {
        if !switchableRoots.isEmpty {
            ForEach(switchableRoots) { root in
                Button { onCrumb?(root) } label: { Label(root.title, systemImage: root.icon) }
                    .disabled(onCrumb == nil)
            }
            Divider()
        }
        ForEach(crumbs) { crumb in
                    Button {
                        onCrumb?(crumb)
                    } label: {
                        Label(crumb.title, systemImage: crumb.icon)
                    }
                    .disabled(onCrumb == nil || !crumb.isNavigable)
        }
    }

    private var fullCrumbRow: some View {
        HStack(spacing: 4) {
            ForEach(Array(crumbs.enumerated()), id: \.element.id) { index, crumb in
                if index > 0 {
                    Text("›").font(.callout).foregroundStyle(.secondary)
                }
                crumbSegment(crumb, isLeaf: index == crumbs.count - 1)
            }
        }
    }

    /// Ancestors as coloured icons only, the leaf keeping its name — the
    /// degradation rung between the full chain and leaf-only.
    private var iconOnlyCrumbRow: some View {
        HStack(spacing: 3) {
            ForEach(Array(crumbs.enumerated()), id: \.element.id) { index, crumb in
                if index > 0 {
                    Text("›").font(.caption).foregroundStyle(.secondary)
                }
                if index == crumbs.count - 1 {
                    crumbSegment(crumb, isLeaf: true)
                } else if let onCrumb, crumb.isNavigable {
                    Button { onCrumb(crumb) } label: {
                        Image(systemName: crumb.icon).foregroundStyle(crumb.tint)
                    }
                    .paneBarButtonStyle()
                    .help(crumb.title)
                    .accessibilityLabel(crumb.title)
                } else {
                    Image(systemName: crumb.icon)
                        .foregroundStyle(crumb.tint)
                        .help(crumb.title)
                        .accessibilityLabel(crumb.title)
                }
            }
        }
    }

    /// Root icon › … › leaf name: the rung between icons-only and leaf-only.
    @ViewBuilder
    private var ellipsisCrumbRow: some View {
        if crumbs.count > 2, let first = crumbs.first {
            HStack(spacing: 3) {
                Image(systemName: first.icon)
                    .foregroundStyle(first.tint)
                    .help(first.title)
                Text("›").font(.caption).foregroundStyle(.secondary)
                Text("…").font(.caption).foregroundStyle(.secondary)
                Text("›").font(.caption).foregroundStyle(.secondary)
                crumbSegment(crumbs[crumbs.count - 1], isLeaf: true)
            }
        }
    }

    /// Name-with-ellipsis floor (Daniel, 2026-08-23: "don't just do the
    /// icon" while there is room): the leaf's icon + its name truncated to a
    /// fixed cap, so a long folder name shortens before it vanishes.
    @ViewBuilder
    private var truncatedLeaf: some View {
        if let leaf = crumbs.last {
            HStack(spacing: 4) {
                Image(systemName: leaf.icon).foregroundStyle(leaf.tint)
                Text(leaf.title)
                    .font(.callout)
                    .lineLimit(1)
                    .truncationMode(.middle)
                    .frame(maxWidth: 140)
            }
            .help(leaf.title)
        }
    }

    /// The last rung: the leaf's coloured icon alone (its name survives in
    /// hover help and the right-click full-path menu).
    @ViewBuilder
    private var leafIconOnly: some View {
        if let leaf = crumbs.last {
            Image(systemName: leaf.icon)
                .foregroundStyle(leaf.tint)
                .help(leaf.title)
                .accessibilityLabel(leaf.title)
        }
    }

    /// One crumb. With navigation wired: a menu of the node's children
    /// (click = go there), whose primary click navigates to the node itself —
    /// the Xcode jump bar. Without children: a plain navigate button. Without
    /// wiring: text.
    /// One crumb with its right-click menu (#8404), when the host supplies one.
    private func crumbSegment(_ crumb: PaneCrumb, isLeaf: Bool) -> some View {
        draggableCrumbSegment(crumb, isLeaf: isLeaf)
            .contextMenu { if let menu = crumbMenu?(crumb) { menu } }
    }

    @ViewBuilder
    private func draggableCrumbSegment(_ crumb: PaneCrumb, isLeaf: Bool) -> some View {
        // The leaf is the PROXY ICON: when the pane supplies its own payload
        // it wins, because what the pane is showing is not always the file it
        // came from. Ancestors keep the library payload either way.
        if isLeaf, let provider = leafDragItemProvider {
            crumbSegmentCore(crumb, isLeaf: isLeaf)
                .onDrag(provider)
        } else if let payload = crumbDragPayload?(crumb) {
            crumbSegmentCore(crumb, isLeaf: isLeaf)
                .draggable(payload)
        } else {
            crumbSegmentCore(crumb, isLeaf: isLeaf)
        }
    }
}

// MARK: - Crumbs and controls

extension PaneHead {
    @ViewBuilder
    private func crumbSegmentCore(_ crumb: PaneCrumb, isLeaf: Bool) -> some View {
        // Icon carries the row's sidebar colour; only the TEXT dims on
        // ancestors — the coloured glyph is what makes the node recognisable.
        let label = HStack(spacing: 4) {
            Image(systemName: crumb.icon)
                .foregroundStyle(crumb.tint)
            Text(crumb.title)
                .lineLimit(1)
                .truncationMode(.middle)  // Finder's rule, as the leaf crumb already does (2026-09-28)
                .foregroundStyle(isLeaf ? AnyShapeStyle(.primary) : AnyShapeStyle(.secondary))
        }
            .font(.callout)
            .lineLimit(1)
        if let onCrumb, crumb.isNavigable {
            let children = crumbChildren?(crumb) ?? []
            if children.isEmpty {
                Button { onCrumb(crumb) } label: { label }
                    .paneBarButtonStyle()
                    .help("Go to \(crumb.title)")
            } else {
                Menu {
                    // Deferred: children rows build when the menu opens,
                    // not on every head render.
                    SidebarDeferredMenuContent {
                        ForEach(children) { child in
                            Button {
                                onCrumb(child)
                            } label: {
                                Label(child.title, systemImage: child.icon)
                            }
                        }
                    }
                } label: {
                    label
                } primaryAction: {
                    onCrumb(crumb)
                }
                // .button + .plain, NOT .borderlessButton (Daniel, 2026-08-24
                // "should have colorized icons"): the popup-button chrome
                // TEMPLATES the label, flattening every crumb tint to
                // monochrome — the plain button renders the SwiftUI label
                // as-is, colours intact.
                .menuStyle(.button)
                .buttonStyle(.plain)
                .menuIndicator(.hidden)
                .fixedSize()
                .help("Go to \(crumb.title) — hold for its contents")
            }
        } else {
            label
        }
    }

    /// The controls at the right, collapsing like a macOS toolbar when the pane is narrow (#5213): the pane's own
    /// controls (the Source pane's zoom) in an island, the shared chrome (the Focus button, the tools row's toggle)
    /// in another; when they do not fit, one "…" overflow menu holds them. The pane menu (the identity capsule, far
    /// left) never folds, and the crumbs degrade on their own ladder, so the head's narrowest form is that
    /// essential set -- it never holds the window wider than it. A head with no controls and no chrome has nothing
    /// at the right. AnyView per rung is load-bearing (the #4331 rule, as the crumb ladder).
    @ViewBuilder
    private var controlsCapsule: some View {
        if hasControls || hasChrome {
            ViewThatFits(in: .horizontal) {
                AnyView(HStack(spacing: PaneHeadMetrics.capsuleSpacing) {
                    toolsIsland
                    if hasChrome { capsule { HStack(spacing: 6) { chromeControls(inMenu: false) } } }
                })
                AnyView(capsule { overflowMenu { controls(); chromeControls(inMenu: true) } })
            }
        }
    }

    private var hasControls: Bool { Controls.self != EmptyView.self && showsControls }

    private var hasChrome: Bool { hasFocusButton || Tools.self != EmptyView.self }

    /// The pane's own controls in their island; none when the pane has no controls.
    @ViewBuilder
    private var toolsIsland: some View {
        if hasControls {
            capsule { inRowControls }
                .reportsFrame(PaneHeadMetrics.controlsIdentifier, to: onPartFrame)
        }
    }

    /// The pane's own controls sitting in the row (not folded); their island's frame is reported to the test probe.
    private var inRowControls: some View {
        HStack(spacing: 6) { controls() }
    }

    /// Shared chrome, automatic: the pane's Focus (full-screen) button and the tools row's toggle. (The pane menu
    /// is the identity capsule, far left, #7103.)
    @ViewBuilder
    private func chromeControls(inMenu: Bool) -> some View {
        if hasFocusButton { PaneFocusButton(titled: inMenu) }
        if Tools.self != EmptyView.self {
            if hasFocusButton, !inMenu { Divider().frame(height: PaneHeadMetrics.dividerHeight) }
            Button {
                withAnimation(.snappy(duration: 0.16)) { showsTools.toggle() }
            } label: {
                Image(systemName: toolsIcon)
            }
            .paneBarButtonStyle()
            // Reads as toggled while its row is out (the pencil case
            // must show it is armed — Daniel, 2026-08-29).
            .foregroundStyle(showsTools ? AnyShapeStyle(Color.accentColor) : AnyShapeStyle(.primary))
            .accessibilityLabel(showsTools ? "Hide \(toolsHelp)" : "Show \(toolsHelp)")
            .help(showsTools ? "Hide the \(toolsHelp)" : "Show the \(toolsHelp)")
        }
    }

    /// The "…" that holds what no longer fits.
    private func overflowMenu<Content: View>(@ViewBuilder _ content: () -> Content) -> some View {
        Menu { content() } label: { Image(systemName: "ellipsis.circle") }
            .menuStyle(.button)
            .buttonStyle(.plain)
            .menuIndicator(.hidden)
            .fixedSize()
            .help("More controls")
            .accessibilityLabel("More controls")
            .accessibilityIdentifier(PaneHeadMetrics.overflowIdentifier)
            .reportsFrame(PaneHeadMetrics.overflowIdentifier, to: onPartFrame)
    }

    /// ONE capsule treatment, so every zone reads as the same material floating
    /// over the content rather than three different chrome ideas. Native Tahoe
    /// glass (S1, 2026-08-23): `.glassEffect` like every other floating bar
    /// (BottomActionBar, MiniToolbar) — the opaque `.regularMaterial` + stroke
    /// read as "too large, not translucent, not standard".
    private func capsule<Content: View>(@ViewBuilder _ content: () -> Content) -> some View {
        content()
            .padding(.horizontal, PaneHeadMetrics.capsulePadding)
            // One height for every capsule, whatever its buttons (owner 2026-11-28: some sat a little taller, and all
            // should be a bit shorter).
            .frame(height: PaneHeadMetrics.capsuleHeight)
            .glassEffect(.regular, in: Capsule())
    }
}

/// Shared metrics — one place, so the capsules cannot drift apart.
enum PaneHeadMetrics {
    static let inset: CGFloat = 8
    /// The head's ONE height — constant so the safe-area inset never moves
    /// (a moving inset re-lays out the whole lazy list beneath it).
    static let barHeight: CGFloat = 40
    /// The slide-out tools row's own height (markup bar, region verbs) —
    /// fixed, so the head has exactly two possible sizes.
    static let toolsRowHeight: CGFloat = 34
    static let rowSpacing: CGFloat = 6
    static let capsuleSpacing: CGFloat = 8
    static let capsulePadding: CGFloat = 8
    /// Every head capsule's one height (the menu, the navigation, the tools), small controls inside it.
    static let capsuleHeight: CGFloat = 22
    /// Space above the head's row, so its buttons do not sit on the pane's top edge (owner 2026-11-28).
    static let rowTopInset: CGFloat = 6
    static let dividerHeight: CGFloat = 14
    /// The overflow "…" menu's accessibility identifier (#5213).
    static let overflowIdentifier = "PaneHeadOverflow"
    /// The pane's own controls while they sit in the row (the test probe's key, #5213).
    static let controlsIdentifier = "PaneHeadControls"
    /// The pane menu's island, at the head's far left (the test probe's key, #6741, #7103).
    static let menuIslandIdentifier = "PaneHeadMenuIsland"
}

extension View {
    /// Report this view's global frame to the test probe, and only when there is one: measuring for nobody is a
    /// geometry action SwiftUI sees cycle between duplicate values at launch (#6478).
    @ViewBuilder
    func reportsFrame(_ part: String, to report: ((String, CGRect) -> Void)?) -> some View {
        if let report {
            onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { report(part, $0) }
        } else {
            self
        }
    }
}

/// ↑ in a pane head: the parent of what the pane shows, from its path (owner 2026-11-28: every pane, not only Source).
enum PaneHeadUp {
    /// The crumb above the leaf, when the head can navigate and that crumb can be shown; nil at the top.
    static func parent(of crumbs: [PaneCrumb], canNavigate: Bool) -> PaneCrumb? {
        guard canNavigate, crumbs.count >= 2 else { return nil }
        let parent = crumbs[crumbs.count - 2]
        // The always-there project's root is never a destination (`OpeningSelection.destination`): selecting it
        // routes straight back to Sources, so ↑ to it did nothing. At its top there is nowhere to go up to.
        guard parent.isNavigable, parent.libraryId != LibraryManager.globalLibraryId else { return nil }
        return parent
    }
}
