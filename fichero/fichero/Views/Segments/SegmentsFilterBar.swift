import SwiftUI

/// The bar at the bottom of the Segments pane (`source.editor.segments-list-has-a-filter-bar`, Step 1.29, #6476): the
/// shared Filter field, its menu the facets (Kind, Reading, Flagged, Low Confidence, Language, Script, Direction), and "N of M".
/// Esc in the field clears the whole filter. The rule itself is `SegmentsFilter`; this bar only sets its values.
struct SegmentsFilterBar: View {
    @Binding var filter: SegmentsFilter
    let options: SegmentsFilter.Options
    /// How many rows match, and how many the page holds at the levels listed; nil while no filter is on.
    let count: (matched: Int, total: Int)?
    /// What a row shows (Show in Rows, Other Readings), the bar's Metadata (#6741); nil: nothing to choose yet.
    var metadata: AnyView?
    /// The whole Metadata control, where the host has its own (the Reader's what-to-show button, with its help and
    /// its disabled state); nil: the default button over `metadata` (#8334: one Metadata per bar, not two).
    var metadataButton: AnyView?

    var body: some View {
        // The bar every pane has (`panes.chrome.one-filter-pattern`, owner 2026-11-27): the count, then Metadata · Filter on
        // the right, the facets in the Filter's menu. The pane draws its own line above.
        PaneFilterBar(showsSeparator: false) {
            Spacer(minLength: 0)
            if let count {
                Text(SegmentsFilter.countLine(matched: count.matched, of: count.total))
                    .font(.caption)
                    .monospacedDigit()
                    .foregroundStyle(.secondary)
                    .accessibilityIdentifier("segments.filter.count")
            }
            metadataButton ?? AnyView(PaneMetadataButton {
                if let metadata { metadata } else { Text("Nothing to choose yet") }
            })
            // The app's one filter field (#7102): the facets are its menu, as every pane's filter toggles are.
            PaneFilterField(text: $filter.query, accessibilityID: "segments.filter.field") { facetMenu }
                .frame(minWidth: 90, maxWidth: 200)
                #if os(macOS)
                .onExitCommand { filter = SegmentsFilter() }
                #endif
                .help("Filter by words or kind; the menu filters by kind, reading, language, script or direction")
        }
    }

    /// The Filter's menu: Kind, Reading, Flagged, Low Confidence, Language, Script, Direction.
    @ViewBuilder
    private var facetMenu: some View {
        Section("Kind") {
            ForEach(options.kinds, id: \.self) { kind in
                Toggle(kind.capitalized, isOn: member(kind, of: \.kinds))
            }
        }
        Section("Reading") {
            Picker("Reading", selection: $filter.reading) {
                Text("Any").tag(SegmentsFilter.Reading?.none)
                ForEach(SegmentsFilter.Reading.allCases) { reading in
                    Text(reading.title).tag(Optional(reading))
                }
            }
            .pickerStyle(.inline)
            .labelsHidden()
            Toggle("Flagged", isOn: $filter.flaggedOnly)
            Toggle("Low Confidence", isOn: $filter.doubtfulOnly)
        }
        valueSection("Language", options.languages, \.languages)
        valueSection("Script", options.scripts, \.scripts)
        valueSection("Direction", options.directions, \.directions)
        Divider()
        Button("Clear Filter") { filter = SegmentsFilter() }
            .disabled(!filter.isActive)
            .help(ToolbarFollowsContent.clearFilterReason(isActive: filter.isActive) ?? "Show every segment again")
    }

    @ViewBuilder
    private func valueSection(
        _ title: String, _ values: [String], _ path: WritableKeyPath<SegmentsFilter, Set<String>>
    ) -> some View {
        if !values.isEmpty {
            Section(title) {
                ForEach(values, id: \.self) { value in
                    Toggle(value, isOn: member(value, of: path))
                }
            }
        }
    }

    /// A toggle for one value of a set facet.
    private func member(_ value: String, of path: WritableKeyPath<SegmentsFilter, Set<String>>) -> Binding<Bool> {
        Binding(
            get: { filter[keyPath: path].contains(value) },
            set: { isOn in
                if isOn { filter[keyPath: path].insert(value) } else { filter[keyPath: path].remove(value) }
            }
        )
    }
}

#Preview("Segments filter bar: on, 3 of 12") {
    @Previewable @State var filter = SegmentsFilter(query: "capilla")
    return SegmentsFilterBar(
        filter: $filter,
        options: .init(kinds: ["line", "region", "word"], languages: ["es", "la"], scripts: ["Latn"], directions: ["ltr"]),
        count: (3, 12)
    )
    .frame(width: 320)
}
