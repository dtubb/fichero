import SwiftUI

// MARK: - ContentView root parts
// ContentView's window chain (sidebar, split column, decorations, request buses) was one nest of computed
// `some View` getters; unoptimised in Debug the whole chain ran on one stack and sat at the 8 MB main-thread
// limit (#7750). Each part below is its own View with its own `body`, so SwiftUI evaluates it on a fresh frame.

/// The depth of the chain, outermost first: `mainContentView` mounts the buses part, which mounts the decorated
/// part, which mounts the split column part, which mounts the sidebar part. Pinned by a test.
enum ContentViewRootParts {
    static let chain = ["requestBuses", "decorated", "splitColumn", "sidebar"]
}

struct ContentViewSidebarPart: View {
    let host: ContentView
    var body: some View { host.sidebarContent }
}

struct ContentViewSplitColumnPart: View {
    let host: ContentView
    var body: some View { host.navigationSplitColumn }
}

struct ContentViewDecoratedPart: View {
    let host: ContentView
    var body: some View { host.decoratedNavigationSplitColumn }
}

struct ContentViewRequestBusesPart: View {
    let host: ContentView
    var body: some View { host.requestBusesAndAppleScript }
}
