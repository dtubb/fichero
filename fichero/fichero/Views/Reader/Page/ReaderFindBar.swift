import SwiftUI

/// The Reader's find bar (`panes.chrome.one-filter-pattern`): the match count and arrows while there is a query, then
/// Metadata · Filter on the right, as every bar.
struct ReaderFindBar: View {
    let searchState: ReaderSearchState

    /// What the field's text does to the find: clearing it ends the find (no stale count), as the old clear button did.
    static func type(_ text: String, into state: ReaderSearchState) {
        if text.isEmpty { state.dismiss() } else { state.query = text }
    }

    var body: some View {
        // Metadata · Filter on the right, as every bar (`panes.chrome.one-filter-pattern`, owner 2026-11-27); the match
        // count and the previous/next arrows sit before them while there is a query.
        Spacer(minLength: 0)
        if !searchState.query.isEmpty {
            Text(searchState.statusText)
                .font(.caption)
                .foregroundStyle(.secondary)
                .monospacedDigit()
            Button {
                searchState.previous()
            } label: {
                Image(systemName: ToolbarSymbols.findPrevious)
                    .readerIconTarget()
            }
            .buttonStyle(.plain)
            .disabled(searchState.matchCount == 0)
            .help("Previous match")
            .accessibilityLabel("Previous match")
            Button {
                searchState.next()
            } label: {
                Image(systemName: ToolbarSymbols.findNext)
                    .readerIconTarget()
            }
            .buttonStyle(.plain)
            .disabled(searchState.matchCount == 0)
            .help("Next match")
            .accessibilityLabel("Next match")
        }
        // The font is Pane Options ▸ Font in the pane menu (owner 2026-11-28), not here.
        PaneMetadataButton { Text("Nothing to choose yet") }
        PaneFilterField(
            text: Binding(
                get: { searchState.query },
                set: { Self.type($0, into: searchState) }
            ),
            prompt: "Find in document",
            accessibilityID: "readerFindField"
        )
        .frame(minWidth: 90, maxWidth: 200)
        .onSubmit { searchState.next() }
    }
}

#Preview("Reader find bar") {
    let state = ReaderSearchState()
    state.query = "letter"
    state.recordMatches(3)
    return HStack { ReaderFindBar(searchState: state) }
        .frame(width: 520)
        .padding()
}
