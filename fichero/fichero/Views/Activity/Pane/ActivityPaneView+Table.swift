import SwiftUI

/// What one Activity pane remembers across a relaunch (`activity.pane.one-outline-table`, `.default-columns`,
/// `.history-kept-and-filterable`): its grouping, its filter, the rows left open and its columns; kept per pane key in one
/// app preference.
struct ActivityPanePrefs: Codable, Equatable {
    var grouping: ActivityPane.Grouping = .run
    var filter = ""
    var expanded: Set<String> = []
    /// The Runs tab's columns (the columns a pane had before the tabs, kept).
    var columns = TableColumnCustomization<ActivityMonitorRow>()
    /// The tab, and the other tabs' columns as a person set them (`activity.window.toolbar-tabs`, #6588).
    var tab: ActivityPane.Tab = .runs
    var tabColumns: [String: TableColumnCustomization<ActivityMonitorRow>] = [:]
    /// Each sidebar item's centre view, Table, Graph or Visual (`activity.window.centre-views`), by the item's raw
    /// value.
    var centreViews: [String: ActivityCentreView] = [:]

    init() {}

    /// Every key optional: prefs a pane stored before a key existed still load, never reset.
    init(from decoder: Decoder) throws {
        let container = try decoder.container(keyedBy: CodingKeys.self)
        grouping = try container.decodeIfPresent(ActivityPane.Grouping.self, forKey: .grouping) ?? .run
        filter = try container.decodeIfPresent(String.self, forKey: .filter) ?? ""
        expanded = try container.decodeIfPresent(Set<String>.self, forKey: .expanded) ?? []
        columns = try container.decodeIfPresent(TableColumnCustomization<ActivityMonitorRow>.self, forKey: .columns) ?? .init()
        tab = try container.decodeIfPresent(ActivityPane.Tab.self, forKey: .tab) ?? ActivityPane.Tab.of(grouping)
        tabColumns = try container.decodeIfPresent([String: TableColumnCustomization<ActivityMonitorRow>].self,
                                                   forKey: .tabColumns) ?? [:]
        centreViews = try container.decodeIfPresent([String: ActivityCentreView].self, forKey: .centreViews) ?? [:]
    }

    /// The item's centre view as chosen, if the item offers it, else Table.
    func centreView(for tab: ActivityPane.Tab) -> ActivityCentreView {
        centreViews[tab.rawValue].flatMap { ActivityCentreView.offered(for: tab).contains($0) ? $0 : nil } ?? .table
    }

    /// The tab's columns: the Runs tab's own, another tab's as set, else that tab's defaults.
    func columns(for tab: ActivityPane.Tab) -> TableColumnCustomization<ActivityMonitorRow> {
        if tab == .runs { return columns }
        if let set = tabColumns[tab.rawValue] { return set }
        var defaults = TableColumnCustomization<ActivityMonitorRow>()
        for column in ActivityPane.Column.allCases where column != .name {
            defaults[visibility: column.rawValue] = tab.columns.contains(column) ? .visible : .hidden
        }
        return defaults
    }

    mutating func setColumns(_ value: TableColumnCustomization<ActivityMonitorRow>, for tab: ActivityPane.Tab) {
        if tab == .runs { columns = value } else { tabColumns[tab.rawValue] = value }
    }

    static func load(_ data: Data, key: String) -> ActivityPanePrefs {
        (try? JSONDecoder().decode([String: ActivityPanePrefs].self, from: data))?[key] ?? ActivityPanePrefs()
    }

    static func store(_ data: Data, key: String, change: (inout ActivityPanePrefs) -> Void) -> Data {
        var all = (try? JSONDecoder().decode([String: ActivityPanePrefs].self, from: data)) ?? [:]
        let before = all[key] ?? ActivityPanePrefs()
        var prefs = before
        change(&prefs)
        // The table hands its columns back unchanged while it lays out and while one is dragged (#7184): writing them
        // again woke every view on the preference and quit the app mid-move. Unchanged prefs are the same bytes.
        guard prefs != before else { return data }
        all[key] = prefs
        return (try? JSONEncoder().encode(all)) ?? data
    }
}

extension ActivityPane.Grouping: Codable {}

/// The pane's selected row, for the Inspector: its details' selection and the versions of its steps.
struct ActivityPaneSelection: Equatable {
    let selection: ActivitySelection
    var versions: [ActivityPane.StepVersions] = []
}

extension ActivityPaneView {
    // MARK: - The table

    func table(_ shown: [ActivityMonitorRow]) -> some View {
        let empty = ActivityPane.emptyColumns(in: shown)
        return Table(of: ActivityMonitorRow.self, selection: $selection, sortOrder: $sortOrder, columnCustomization: Binding(
            get: { Self.hiding(empty, in: prefs.columns(for: prefs.tab)) },
            set: { value in
                // The columns hidden for being empty keep the visibility the person set.
                update { $0.setColumns(Self.hiding(empty, in: value, restoring: $0.columns(for: $0.tab)), for: $0.tab) }
            }
        )) {
            // Two builders: one of fourteen columns was past the type checker's time.
            leadingColumns
            otherColumns
        } rows: {
            ForEach(shown) { row in
                if let children = row.children, !children.isEmpty {
                    DisclosureTableRow(row, isExpanded: expanded(row.id)) {
                        ForEach(children) { child in
                            // A multi-page file opens to its pages: the one further level (`activity.pane.one-outline-table`).
                            if let pages = child.children, !pages.isEmpty {
                                DisclosureTableRow(child, isExpanded: expanded(child.id)) {
                                    ForEach(pages) { TableRow($0) }
                                }
                            } else {
                                TableRow(child)
                            }
                        }
                    }
                } else {
                    TableRow(row)
                }
            }
        }
        .contextMenu(forSelectionType: ActivityMonitorRow.ID.self) { ids in
            contextMenu(rows(ids))
        } primaryAction: { ids in
            // A double-click DISCLOSES the row and selects it (decision 8); its details are already in the Inspector.
            for id in ids where (find(id, in: shown)?.children ?? []).isEmpty == false { toggle(id) }
            selection = ids
        }
        #if os(macOS)
        .onDeleteCommand { requestDelete(rows(selection)) }
        #endif
        // The menu bar acts on THIS pane only while its table has the focus: two Activity panes in a window, or the
        // Activity window beside a main window, never take each other's verbs (a scene value: the last pane drawn won).
        .focusedValue(\.activityRun, selectedRunTarget(in: shown))
        .focusedValue(\.activityVerbs, verbTarget(in: shown))
        .focusedValue(\.activityView, viewTarget)
        .accessibilityIdentifier("activity.table")
    }

    /// `customization` with the empty columns off (a column empty for every row is hidden, #7330); `restoring` gives back the
    /// visibility those columns had there.
    static func hiding(_ empty: Set<ActivityPane.Column>, in customization: TableColumnCustomization<ActivityMonitorRow>,
                       restoring kept: TableColumnCustomization<ActivityMonitorRow>? = nil)
        -> TableColumnCustomization<ActivityMonitorRow> {
        var out = customization
        for column in empty { out[visibility: column.rawValue] = kept.map { $0[visibility: column.rawValue] } ?? .hidden }
        return out
    }

    typealias PaneColumns = TableColumnBuilder<ActivityMonitorRow, KeyPathComparator<ActivityMonitorRow>>

    /// The Runs tab's columns, on by default.
    @PaneColumns
    var leadingColumns: some TableColumnContent<ActivityMonitorRow, KeyPathComparator<ActivityMonitorRow>> {
            TableColumn("") { row in sourceCell(row) }
                .width(22).customizationID(ActivityPane.Column.source.rawValue)
            TableColumn(ActivityPane.Column.name.title(in: prefs.tab), value: \.name) { row in nameCell(row) }
                .width(min: 160, ideal: 260).customizationID(ActivityPane.Column.name.rawValue)
                // Never hidden: a run row reads its tree when its Name cell is first drawn.
                .disabledCustomizationBehavior(.visibility)
            TableColumn(ActivityPane.Column.state.title(in: prefs.tab), value: \.stateRankKey) { row in stateCell(row) }
                .width(min: ActivityPane.Column.stateMinWidth, ideal: 170).customizationID(ActivityPane.Column.state.rawValue)
            TableColumn(ActivityPane.Column.trail.title(in: prefs.tab)) { row in textCell(ActivityPane.progressLine(row)) }
                .width(min: ActivityPane.Column.trailMinWidth, ideal: 240).customizationID(ActivityPane.Column.trail.rawValue)
            TableColumn(ActivityPane.Column.time.title(in: prefs.tab), value: \.secondsKey) { row in textCell(ActivityPane.timeLine(row)) }
                .width(min: 50, ideal: 80).customizationID(ActivityPane.Column.time.rawValue)
            TableColumn(ActivityPane.Column.cost.title(in: prefs.tab), value: \.costKey) { row in textCell(ActivityPane.costLine(row)) }
                .width(min: 50, ideal: 110).customizationID(ActivityPane.Column.cost.rawValue)
    }

    /// The columns off on the Runs tab: the header menu's, and the Cost and Where tabs' (decision 23).
    @PaneColumns
    var otherColumns: some TableColumnContent<ActivityMonitorRow, KeyPathComparator<ActivityMonitorRow>> {
            TableColumn(ActivityPane.Column.model.title(in: prefs.tab), value: \.modelKey) { row in textCell(row.model ?? "") }
                .width(min: 70, ideal: 120).customizationID(ActivityPane.Column.model.rawValue).defaultVisibility(.hidden)
            TableColumn(ActivityPane.Column.startedBy.title(in: prefs.tab)) { row in textCell(ActivityPane.startedByLine(row)) }
                .width(min: 80, ideal: 110).customizationID(ActivityPane.Column.startedBy.rawValue).defaultVisibility(.hidden)
            TableColumn(ActivityPane.Column.started.title(in: prefs.tab), value: \.startedKey) { row in
                textCell(row.started.map { $0.formatted(date: .abbreviated, time: .shortened) } ?? "")
            }
            .width(min: 110, ideal: 140).customizationID(ActivityPane.Column.started.rawValue).defaultVisibility(.hidden)
            TableColumn(ActivityPane.Column.kind.title(in: prefs.tab)) { row in kindCell(row) }
                .width(min: 50, ideal: 50).customizationID(ActivityPane.Column.kind.rawValue).defaultVisibility(.hidden)
            // The Cost and Where tabs' columns (decision 23); off on the Runs tab.
            TableColumn(ActivityPane.Column.tokens.title(in: prefs.tab)) { row in textCell(row.tokens > 0 ? row.tokens.formatted() : "") }
                .width(min: 60, ideal: 80).customizationID(ActivityPane.Column.tokens.rawValue).defaultVisibility(.hidden)
            TableColumn(ActivityPane.Column.toFinish.title(in: prefs.tab)) { row in textCell(ActivityPane.toFinishLine(row)) }
                .width(min: 70, ideal: 90).customizationID(ActivityPane.Column.toFinish.rawValue).defaultVisibility(.hidden)
            TableColumn(ActivityPane.Column.runsOn.title(in: prefs.tab)) { row in textCell(ActivityPane.whereLine(row)) }
                .width(min: 70, ideal: 90).customizationID(ActivityPane.Column.runsOn.rawValue).defaultVisibility(.hidden)
            TableColumn(ActivityPane.Column.lane.title(in: prefs.tab)) { row in textCell(row.lane.map { $0.capitalized } ?? "") }
                .width(min: 50, ideal: 70).customizationID(ActivityPane.Column.lane.rawValue).defaultVisibility(.hidden)
    }

    /// The disclosure of one row, remembered per row and per pane.
    private func expanded(_ id: String) -> Binding<Bool> {
        Binding(get: { prefs.expanded.contains(id) }, set: { open in
            update { if open { $0.expanded.insert(id) } else { $0.expanded.remove(id) } }
        })
    }

    private func toggle(_ id: String) {
        update { prefs in if prefs.expanded.remove(id) == nil { prefs.expanded.insert(id) } }
    }

    // MARK: - Cells

    private func sourceCell(_ row: ActivityMonitorRow) -> some View {
        Group {
            if row.kind == .run || row.kind == .job {
                Image(systemName: row.source.symbol).foregroundStyle(.secondary)
                    .help(row.source.word).accessibilityLabel(row.source.word)
            }
        }
    }

    private func kindCell(_ row: ActivityMonitorRow) -> some View {
        Group {
            if let kind = row.kindGlyph {
                Image(systemName: kind.symbol).foregroundStyle(.secondary).help(kind.word).accessibilityLabel(kind.word)
            }
        }
    }

    private func nameCell(_ row: ActivityMonitorRow) -> some View {
        HStack(spacing: 4) {
            Text(row.displayName(showsProject: showsProject && row.projectName != nil))
                .lineLimit(1).truncationMode(.middle)
            if row.counts {
                Image(systemName: "star.fill").font(.caption2).foregroundStyle(.secondary)
                    .help("Its results count").accessibilityLabel("counts")
            }
        }
        .opacity(row.isArchived ? 0.5 : 1)
        .task(id: row.id) { await rowAppeared(row) }
        .accessibilityIdentifier("activity.row.\(row.jobId ?? row.id)")
    }

    /// ONE glyph for the state, its word in the tooltip and for VoiceOver; a failed or held row adds its line of at most
    /// eight words; the row's one button (the primary fix, else the state's verb) at the end.
    private func stateCell(_ row: ActivityMonitorRow) -> some View {
        let glyph = ActivityPane.glyph(row)
        let line = ActivityPane.stateLine(row)
        return ActivityHoverTrackingView { hovered in HStack(spacing: 6) {
            Group {
                if let symbol = glyph.symbol {
                    Image(systemName: symbol).foregroundStyle(glyph.tint)
                } else {
                    ProgressView().controlSize(.small)
                }
            }
            .help(row.reason.map { "\(glyph.word): \($0)" } ?? glyph.word)
            .accessibilityLabel(glyph.word)
            // The page in view goes next (`activity.foreground.one-glyph-not-words`, #6442): one glyph, the words only
            // in its tooltip and for VoiceOver.
            if ActivityPane.isNextForThePageInView(row) {
                Image(systemName: "eye.fill").foregroundStyle(.secondary)
                    .help(ActivityPane.inViewWord).accessibilityLabel(ActivityPane.inViewWord)
            }
            if !line.isEmpty {
                // The words give way to the buttons and cut with the full line in the tooltip (#7330).
                Text(line).font(.caption).foregroundStyle(glyph.isFailure ? AnyShapeStyle(.red) : AnyShapeStyle(.secondary))
                    .lineLimit(1).truncationMode(.tail).layoutPriority(-1).help(line)
            }
            Spacer(minLength: 0)
            // The row's own Play/Pause and Stop on the selected or hovered row (decision 31), small, as Xcode's.
            if selection.contains(row.id) || hovered {
                ForEach(row.rowControls) { verb in
                    Button { perform(verb, on: [row]) } label: { Label(verb.title, systemImage: verb.symbol) }
                        .labelStyle(.iconOnly).buttonStyle(.borderless).controlSize(.small)
                        .help("\(verb.title) \(row.name)")
                        .accessibilityLabel("\(verb.title) \(row.name)")
                        .accessibilityIdentifier("activity.row.\(row.jobId ?? row.id).control.\(verb.rawValue)")
                }
            }
            // The row's button shows on the selected or hovered row, so it never draws over the Steps beside it (#7330).
            if let button = row.paneButton, selection.contains(row.id) || hovered {
                // Its WORD, never an icon alone (`activity.pane.fix-button-has-words`, #6599).
                Button(button.title) { press(button, on: row) }
                    .controlSize(.small)
                    .buttonStyle(.bordered)
                    .fixedSize()
                    .help("\(button.title) \(row.name)")
                    .accessibilityLabel("\(button.title) \(row.name)")
                    .accessibilityIdentifier("activity.row.\(row.jobId ?? row.id).\(button.title.lowercased())")
            }
        }
        // The cell never draws past its column.
        .frame(maxWidth: .infinity, alignment: .leading).clipped() }
    }

    private func textCell(_ text: String) -> some View {
        Text(text).font(.callout).foregroundStyle(.secondary).monospacedDigit().lineLimit(1)
    }

    // MARK: - The context menu: the one verb list, by the Mail rule

    @ViewBuilder
    private func contextMenu(_ rows: [ActivityMonitorRow]) -> some View {
        ForEach(ActivityPaneVerb.allCases) { verb in
            Button(role: verb == .delete ? .destructive : nil) { perform(verb, on: rows) } label: {
                Label(verb.title, systemImage: verb.symbol)
            }
            .disabled(!verb.isEnabled(for: rows))
        }
        // Open item (#7704, recipes-window.way-in.activity): a row carries no saved-workflow id, so Show in Recipes opens the row's project
        // recipe; it opens the step once the activity tree names the workflow a step ran.
        if let libraryId = rows.first?.libraryId, rows.count == 1 {
            Divider()
            Button("Show in Recipes") {
                RecipesWindowRequest.shared.show(RecipesWindowModel.recipeRow(libraryId: libraryId))
                openWindow(id: RecipesWindowModel.windowID)
            }
        }
        // No Read Again beside Retry: Retry runs a failed run again over its unread pages (`activity.pane.verbs-one-word-each`).
    }

    // MARK: - Selection

    /// The rows of `ids` in `shown` (the list being drawn), or in the list built afresh for an event.
    func rows(_ ids: Set<ActivityMonitorRow.ID>, in shown: [ActivityMonitorRow]? = nil) -> [ActivityMonitorRow] {
        let shown = shown ?? shownRows
        return ids.compactMap { find($0, in: shown) }
    }

    func find(_ id: ActivityMonitorRow.ID, in shown: [ActivityMonitorRow]? = nil) -> ActivityMonitorRow? {
        ActivityPane.row(id, in: shown ?? shownRows)
    }

    /// The one selected row's details and its steps' versions; nil with none or several selected.
    var selectedPick: ActivityPaneSelection? { ActivityPane.pick(selection, shown: shownRows, all: allRows) }
}
