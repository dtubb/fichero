import SwiftUI

/// A view the pane menu asks a pane to show (owner 2026-11-28: Pane ▸ Reader ▸ Lines, Split Right ▸ Segments ▸ Grid),
/// posted on the window by pane leaf and taken once by that pane, which shows it through its own chooser.
enum PaneViewRequest {
    /// The view asked for `leaf`, removed so it is shown once; nil when none was asked, or no leaf.
    static func take(_ pending: inout [UUID: String], for leaf: UUID?) -> String? {
        guard let leaf else { return nil }
        return pending.removeValue(forKey: leaf)
    }

    /// The pane a split added: the one leaf of its kind that was not there before.
    static func newLeaf(before: [UUID], after: [UUID]) -> UUID? {
        after.first { !before.contains($0) }
    }
}

extension View {
    /// Show the view the pane menu asked this pane for, when it appears or the request arrives.
    func takesRequestedPaneView(_ show: @escaping (String) -> Void) -> some View {
        modifier(TakesRequestedPaneView(show: show))
    }
}

private struct TakesRequestedPaneView: ViewModifier {
    @Environment(\.paneLeafId) private var leaf
    @Environment(WindowState.self) private var windowState: WindowState?
    let show: (String) -> Void

    func body(content: Content) -> some View {
        content.onChange(of: leaf.flatMap { windowState?.paneViewRequests.byLeaf[$0] }, initial: true) { _, asked in
            guard asked != nil, let windowState, let view = PaneViewRequest.take(&windowState.paneViewRequests.byLeaf, for: leaf)
            else { return }
            show(view)
        }
    }
}
