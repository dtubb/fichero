import SwiftUI

/// A row's name in the Order list. A slow click on it -- a click on the name of the row that is already the one
/// selected, not part of a double-click -- begins the rename in place (`source.editor.rename-in-place`, #7111;
/// `OrderRename.slowClick`). The tap is a simultaneous gesture, so the List still sees the mouse-down and selects the
/// row (a `.onTapGesture` or `.draggable` here took it, #6476).
struct OrderRowNameLabel: View {
    let label: String
    let help: String
    /// Whether this row is the one selected row.
    let isOnlySelected: Bool
    let begin: () -> Void
    @Environment(\.segmentsListZoom) private var zoom

    /// Since when the row has been the one selected, and the last click on its name.
    @State private var selectedSince: Date?
    @State private var lastClick: Date?
    /// The rename waiting out the double-click interval: a second click cancels it.
    @State private var pending: Task<Void, Never>?

    private var doubleClick: TimeInterval {
        #if os(macOS)
        NSEvent.doubleClickInterval
        #else
        0.5
        #endif
    }

    var body: some View {
        Text(label)
            .font(BundledFonts.shared.font(size: SegmentsListZoom.bodySize(zoom: zoom)))
            .lineLimit(2)
            .help(help)
            .simultaneousGesture(TapGesture().onEnded { clicked() })
            .onChange(of: isOnlySelected, initial: true) { _, only in
                selectedSince = only ? Date() : nil
                if !only { pending?.cancel() }
            }
    }

    private func clicked() {
        let now = Date(), wait = doubleClick
        pending?.cancel()
        pending = nil
        if OrderRename.slowClick(selectedSince: selectedSince, lastClick: lastClick, now: now, doubleClick: wait) {
            pending = Task {
                try? await Task.sleep(for: .seconds(wait))
                if !Task.isCancelled { begin() }
            }
        }
        lastClick = now
    }
}

#Preview("Row name") {
    OrderRowNameLabel(label: "Line 1", help: "Click again to rename", isOnlySelected: false, begin: {})
        .padding()
}
