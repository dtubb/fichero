import SwiftUI

/// The Segments pane (#4942): the page's segments as a list beside the Preview. The list, its
/// reorder verbs (drag, ⌥⌘↑ ⌥⌘↓ ⌥⌘⇞ ⌥⌘⇟, ⌘Z) and its selection (the focused Source view's, so the
/// boxes light and the Inspector follows) are the Order list's own -- `ReadingOrderList`, one
/// implementation. The pane adds a head with its kind switcher and a path, and rows that open to
/// their children.
struct SegmentsPaneView: View {
    /// The page the window has selected; nil shows how to get one.
    let document: Document?

    @Environment(SegmentService.self) private var segmentService: SegmentService?
    @Environment(WindowState.self) private var windowState: WindowState?
    @Environment(ReadingOrderService.self) private var readingOrderService: ReadingOrderService?
    /// ONE order store for the list, the strip and the grid, so all three show the same order.
    @State private var orders: ReadingOrderStore?
    /// The order menu, which the head's Pane Options ▸ Order ▸ holds (#6741) and the list's picker serves.
    @State private var orderMenu = ReadingOrderPickerModel()
    /// The picture views' selected segment (the list keeps its own, as the Order list does).
    @State private var picked: String?
    @State private var lens: SegmentsPane.Lens = .list
    /// The segment whose children are listed; nil lists the page's top level.
    @State private var parentId: String?
    /// A gathered row asked to open: its segment is selected once its page is the one shown.
    @State private var pendingSelect: (documentId: String, segmentId: String)?
    /// How many matches on this page wait for review; the head offers them when there are any (#5165).
    @State private var proposedMatches = 0
    /// The bar under the list (`source.editor.segments-list-has-a-filter-bar`, #6476); cleared with the page.
    @State private var filter = SegmentsFilter()
    /// Which facts a row shows after its words, per window ("Show in Rows", #6482); every one by default.
    @SceneStorage("segments.rowFacts") private var rowFactsRaw = "all"
    /// The page's readers and their words, from its one compare answer (#6492); nil until it arrives.
    @State private var otherReadings: SegmentOtherReadings?
    /// The readers whose words show under each row, by label, per window ("Other Readings", #6492); none by default.
    @SceneStorage("segments.otherReaders") private var otherReadersRaw = ""
    /// The list's zoom, per window (#8410): a pinch, ⌘+ ⌘− ⌘0 and the View menu move it; the rows' text scales with it.
    @SceneStorage("segments.listZoom") private var listZoom = 1.0

    /// What the filter leaves, nil while it is off: the same rows in every lens.
    private var filtered: SegmentsFilter.Result? {
        guard filter.isActive else { return nil }
        var flagged: Set<String> = []
        if let document, let segmentService,
           let flags = FlaggedLineStore.shared(for: segmentService).flagsByDocument[document.id] {
            flagged = Set(flags.keys)
        }
        return filter.apply(to: segments, flagged: flagged)
    }

    /// The page's segments the pane lists: the working pass's only (`SegmentStore.workingSegments`, #5467).
    private var segments: [Segment] {
        guard let document, let segmentService else { return [] }
        return SegmentStore.shared(for: segmentService).workingSegments(documentId: document.id)
    }

    /// The page's shown pass, the working pass as the engine names it or the one picked (#6670): the list follows it
    /// live (#5465).
    private var workingPassId: String? {
        guard let document, let segmentService else { return nil }
        return SegmentStore.shared(for: segmentService).shownPass(documentId: document.id)?.id
    }

    var body: some View {
        VStack(spacing: 0) {
            // Pane ▸ Segments ▸ Grid, Split ▸ Segments ▸ … (owner 2026-11-28): the view asked of this pane.
            head.takesRequestedPaneView { raw in lens = SegmentsPane.Lens(rawValue: raw) ?? lens }
            Divider()
            if let gather = windowState?.segmentsGather {
                SegmentsGatheredList(gather: gather, open: open)
            } else if let document, lens != .list {
                SegmentsPictureGrid(
                    // With no named order, the pictures come as written, as the list does (#5204); the filter keeps
                    // the same rows the list keeps.
                    segmentIds: SegmentsPane.shownOrAsWritten(orders?.shown.map(\.segmentId), segments, under: parentId)
                        .filter { filtered?.shown.contains($0) ?? true },
                    segments: Dictionary(segments.map { ($0.id, $0) }, uniquingKeysWith: { first, _ in first }),
                    isStrip: lens == .strip, selected: picked,
                    pick: { id in pick(id, on: document.id) },
                    open: { parentId = $0 },
                    opens: { SegmentsPane.hasChildren($0, in: segments) },
                    tones: RegionColours.tones(of: segments)
                )
            } else {
                listHalf
                    .segmentsListZoom($listZoom)
            }
            if document != nil, windowState?.segmentsGather == nil {
                Divider()
                let result = filtered
                SegmentsFilterBar(
                    filter: $filter, options: SegmentsFilter.options(in: segments),
                    count: result.map { ($0.matched.count, segments.count) }, metadata: rowChoices
                )
            }
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .task(id: "\(document?.id ?? "")/\(parentId ?? "")/\(workingPassId ?? "")") { await showLevel() }
        .task(id: document?.id) {
            parentId = nil
            filter = SegmentsFilter()
            guard let document, let segmentService else { return }
            let store = SegmentStore.shared(for: segmentService)
            await store.load(documentId: document.id)
            proposedMatches = (try? await segmentService.proposedMatches(documentId: document.id).count) ?? 0
            // The teacher-line check's flags (#5446), for the strip and grid as well as the list.
            await FlaggedLineStore.shared(for: segmentService).load(documentId: document.id)
            // The page's other readings (#6492): one compare answer per page, for the menu and the rows.
            otherReadings = nil
            let compare = CompareReadersStore(client: segmentService.client, pageId: document.id, platform: .mac)
            await compare.load()
            if !Task.isCancelled, let answer = compare.answer { otherReadings = SegmentOtherReadings(answer: answer) }
            // A gathered row's page has arrived: select its segment in the focused Source view.
            if let pending = pendingSelect, pending.documentId == document.id,
               let selection = windowState?.sharedRegionSelection {
                InspectorPath.select(segmentIds: [pending.segmentId], into: selection, documentId: document.id, store: store)
                pendingSelect = nil
            }
        }
    }

    /// The list, by `SegmentsPane.listState` -- never a spinner with nothing coming.
    @ViewBuilder
    private var listHalf: some View {
        switch SegmentsPane.listState(
            hasDocument: document != nil, hasOrders: orders != nil, hasOrderService: readingOrderService != nil
        ) {
        case .list:
            if let document, let orders {
                if let row = SegmentsPane.pageRow(name: document.name, segments: segments, parentId: parentId) {
                    SegmentsPageRow(row: row, selected: pageIsSelected(document.id)) { selectPage() }
                    Divider()
                }
                // Only once the ONE store exists: the list keeps the store it is first given, so handing
                // it nil would make it build a second one the strip and grid would not see.
                ReadingOrderList(
                    documentId: document.id, parentSegmentId: parentId, store: orders,
                    onOpen: { parentId = $0 }, opens: { SegmentsPane.hasChildren($0, in: segments) },
                    rowLabel: { id, index in
                        let found = segments.first { $0.id == id }
                        return SegmentsPane.rowLabel(
                            SegmentsPane.showing(otherReadings?.shown(id), on: found),
                            at: SegmentsPane.numberingPlace(of: found, at: index, among: segments),
                            direction: segmentService.flatMap {
                                SegmentStore.shared(for: $0).direction(of: id, documentId: document.id)
                            }
                        )
                    },
                    // Lines under their region's row with its swatch, words disclosed under their line (#5426).
                    nests: true,
                    filter: filtered,
                    rowAccessory: rowFacts,
                    rowFooter: SegmentsOtherReadingsMenu.lines(otherReadings, raw: otherReadersRaw),
                    orderMenu: orderMenu
                )
            }
        case .loading:
            ProgressView().frame(maxWidth: .infinity, maxHeight: .infinity)
        case .unavailable:
            ContentUnavailableView(
                "Segments Unavailable", systemImage: "exclamationmark.triangle",
                description: Text("This window cannot read the page's order, so its segments cannot be listed.")
            )
        case .noPage:
            ContentUnavailableView(
                "No Page", systemImage: "list.bullet.rectangle",
                description: Text("Select a page to list its segments.")
            )
        }
    }

    /// The level shown, in the page's order: loaded here so the strip and grid have it too.
    private func showLevel() async {
        guard let document else { return }
        if orders == nil, let readingOrderService { orders = ReadingOrderStore(transport: readingOrderService) }
        // The page's passes first (a no-op once read), so the orders are read once, under its working pass.
        if let segmentService { await SegmentStore.shared(for: segmentService).load(documentId: document.id) }
        try? await orders?.loadFollowing(documentId: document.id, workingPassId: workingPassId)
        await orders?.show(childrenOf: parentId)
    }

    /// The page row is lit while nothing on the page is selected: the Inspector is showing the page.
    private func pageIsSelected(_ documentId: String) -> Bool {
        guard let selection = windowState?.sharedRegionSelection, let segmentService else { return true }
        return InspectorPath.selectedSegmentIds(
            selection: selection, documentId: documentId, store: SegmentStore.shared(for: segmentService)
        ).isEmpty
    }

    /// The page row clicked: nothing on the page stays selected, so the Inspector shows the page (#6415).
    private func selectPage() {
        picked = nil
        windowState?.sharedRegionSelection.clear()
    }

    /// A picture picked: the focused Source view's selection, as a list row's is (#5155).
    private func pick(_ segmentId: String, on documentId: String) {
        picked = segmentId
        guard let selection = windowState?.sharedRegionSelection, let segmentService else { return }
        InspectorPath.select(
            segmentIds: [segmentId], into: selection, documentId: documentId, store: SegmentStore.shared(for: segmentService)
        )
    }

    /// Open a gathered row: reveal its page in the Library (the same seam a click uses, so the Preview
    /// follows) and select the segment when the page arrives.
    private func open(_ row: SegmentsGathered.Row) {
        guard let documentId = row.documentId else { return }
        if let segmentId = row.segmentId { pendingSelect = (documentId, segmentId) }
        NotificationCenter.default.post(name: .sidebarRevealDocument, object: nil, userInfo: ["documentId": documentId])
    }

    /// How many lines on the page the teacher-line check flagged and nobody has confirmed (#5446).
    private var flaggedOnPage: Int {
        guard let document, let segmentService else { return 0 }
        return FlaggedLineStore.shared(for: segmentService).flaggedCount(documentId: document.id)
    }

    /// Pane Options ▸ Order ▸ (`panes.head.one-menu-button`, #6741): the Layout Order pane's order picker.
    private var orderOptions: AnyView? {
        guard let document, let orders else { return nil }
        return AnyView(ReadingOrderMenuContent(documentId: document.id, store: orders, model: orderMenu))
    }

    private var head: some View {
        AnyView(headRow.environment(\.paneOrderOptions, orderOptions))
    }

    private var headRow: some View {
        if let gather = windowState?.segmentsGather {
            return AnyView(PaneHead(
                crumbs: [
                    PaneCrumb(id: "page", title: document?.name ?? "Page", icon: "doc"),
                    PaneCrumb(id: "gather", title: gather.title, icon: "square.stack")
                ],
                onCrumb: { crumb in if crumb.id == "page" { windowState?.segmentsGather = nil } },
                selector: { kindSelector },
                controls: { EmptyView() },
                tools: { EmptyView() }
            ))
        }
        return AnyView(pageHead)
    }

    private var kindSelector: some View { Self.headSelector(lens: $lens) }

    /// The head's view chooser: the pane's views only. What a row shows is the bottom bar's Metadata (#6741).
    static func headSelector(lens: Binding<SegmentsPane.Lens>) -> PaneKindSelector<SegmentsPane.Lens> {
        PaneKindSelector(
            kindTitle: PaneSpec.Kind.segments.title, kindIcon: PaneSpec.Kind.segments.icon,
            currentKind: .segments, lenses: SegmentsPane.Lens.allCases,
            lensTitle: { (lens: SegmentsPane.Lens) in lens.title },
            lensIcon: { (lens: SegmentsPane.Lens) in lens.icon },
            lens: lens
        )
    }

    /// The bottom bar's Metadata (`panes.chrome.one-filter-pattern`): which facts a row shows (#6482), saved per
    /// window, and the other readers' readings under each line. They were in the head's view menu (#6741).
    private var rowChoices: AnyView {
        AnyView(Group { showInRowsMenu; SegmentsOtherReadingsMenu(readings: otherReadings, raw: $otherReadersRaw) })
    }

    private var showInRowsMenu: some View {
        Menu("Show in Rows") {
            ForEach(SegmentRowFacts.Shown.allCases) { fact in
                Toggle(fact.title, isOn: Binding(
                    get: { SegmentRowFacts.Shown.decode(rowFactsRaw).contains(fact) },
                    set: { isOn in
                        var shown = SegmentRowFacts.Shown.decode(rowFactsRaw)
                        if isOn { shown.insert(fact) } else { shown.remove(fact) }
                        rowFactsRaw = SegmentRowFacts.Shown.encode(shown)
                    }
                ))
            }
        }
    }

    /// The row facts, made once per list from the page's segments (`SegmentRowFacts.all`), not per row.
    private var rowFacts: ((String) -> AnyView)? {
        let shown = SegmentRowFacts.Shown.decode(rowFactsRaw)
        guard !shown.isEmpty else { return nil }
        let all = SegmentRowFacts.all(in: segments)
        let byId = Dictionary(segments.map { ($0.id, $0) }, uniquingKeysWith: { first, _ in first })
        return { id in
            guard let facts = all[id] else { return AnyView(EmptyView()) }
            return AnyView(SegmentRowFactsView(facts: facts, shown: shown, source: { from in
                byId[from].map { "its \($0.kind)" } ?? "a parent segment"
            }))
        }
    }

    private var pageHead: some View {
        let steps = SegmentsPane.path(pageTitle: document?.name ?? "Segments", to: parentId, in: segments)
        return PaneHead(
            crumbs: steps.map { PaneCrumb(id: $0.id, title: $0.title, icon: $0.segmentId == nil ? "doc" : "rectangle.dashed") },
            onCrumb: { crumb in
                parentId = steps.first { $0.id == crumb.id }?.segmentId
            },
            selector: { kindSelector },
            // The flag and match counts sit in the head itself (#6482): a ⋯ row holding only them opened an
            // empty bar whenever both were zero, and the ⋯ never said what it held. Absent at zero.
            controls: {
                if flaggedOnPage > 0 {
                    Label("\(flaggedOnPage) Flagged", systemImage: "flag.fill")
                        .font(.caption)
                        .foregroundStyle(.orange)
                        .help("Lines the teacher-line check flagged on this page; select one to see why and confirm it")
                }
                if proposedMatches > 0, let document {
                    Button { windowState?.segmentsGather = .matches(documentId: document.id) } label: {
                        Label("\(proposedMatches) Proposed Matches", systemImage: "arrow.triangle.merge")
                    }
                    .help("Review the matches proposed on this page: accept or reject each")
                }
            },
            tools: { EmptyView() },
            // No island when both counts are zero (owner 2026-11-28: an empty island in the head).
            showsControls: flaggedOnPage > 0 || (proposedMatches > 0 && document != nil)
        )
    }
}

#if DEBUG
/// With no page selected the pane says how to get one; the rows of a real page are the Order list's,
/// previewed in `ReadingOrderList.swift` over a fixture transport.
#Preview("Segments pane — no page selected") {
    SegmentsPaneView(document: nil)
        .frame(width: 320, height: 360)
}
#endif
