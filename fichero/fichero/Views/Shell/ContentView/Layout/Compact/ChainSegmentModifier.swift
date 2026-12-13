import SwiftUI

/// One segment of ContentView's window chain as its own graph node: SwiftUI evaluates `body` on a fresh frame, so the
/// nested getters of the whole modifier stack no longer run inside one another on the main thread's stack (#7750).
/// Not generic over a builder closure: a closure's output type would contain this modifier's own `Content` type.
struct ChainSegmentModifier: ViewModifier {
    /// The segments of ContentView's window chain, innermost first.
    enum Kind: CaseIterable {
        case sidebar, decorated, requestBuses, busScope, mainContent
    }

    let host: ContentView
    let kind: Kind

    @ViewBuilder
    func body(content: Content) -> some View {
        switch kind {
        // The sidebar is a column of its own: it ignores the empty content it is mounted on.
        case .sidebar: host.sidebarColumnBody
        case .decorated: host.decorated(content)
        case .requestBuses: host.withRequestBuses(content)
        case .busScope: host.withBusScopeAndHandlers(content)
        case .mainContent: host.withMainContentModifiers(content)
        }
    }
}
