import SwiftUI

/// The pane's own full-screen button (#7103, `panes.focus.any-pane-fills-the-screen`): it puts THIS pane alone in the
/// window's full screen, and leaves Focus when this pane is the one in Focus. The same toggle as the pane menu's
/// Focus on Pane and View › Focus on Pane (⌃⌘R). Nothing where the pane is not a leaf of a window's pane list.
struct PaneFocusButton: View {
    /// True inside the head's "…" overflow menu, where the entry shows its title beside the icon.
    var titled = false
    @Environment(\.paneLeafId) private var leafId
    @Environment(WindowState.self) private var windowState: WindowState?

    var body: some View {
        if let leafId, let windowState {
            let title = PaneMenuEntries.focusTitle(leaf: leafId, focused: windowState.focusedPaneLeaf)
            Button {
                windowState.focusedPaneLeaf = PaneMenuEntries.focusToggled(leaf: leafId, focused: windowState.focusedPaneLeaf)
            } label: {
                if titled {
                    Label(title, systemImage: "viewfinder")
                } else {
                    Image(systemName: "viewfinder")
                }
            }
            .paneBarButtonStyle()
            .help("\(title) (⌃⌘R)")
            .accessibilityLabel(title)
            .accessibilityIdentifier("paneHeadFocus")
        }
    }
}

#Preview("Pane Focus button, in the row and titled") {
    VStack(alignment: .leading) {
        PaneFocusButton()
        PaneFocusButton(titled: true)
    }
    .environment(\.paneLeafId, UUID())
    .environment(WindowState(libraryId: UUID()))
    .padding()
}
