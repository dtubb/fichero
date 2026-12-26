import SwiftUI

/// The inspector column's content, its own view node so its body runs on a fresh frame instead of inside
/// `mainContentView`'s (#8515).
struct ContentViewColumnInspector: View {
    let host: ContentView

    @ViewBuilder
    var body: some View {
        let libraryManager = host.libraryManager
        let windowState = host.windowState
        // `.inspector` hosts this content OUTSIDE the tab tree, so the
        // library environment does NOT inherit (live crash loop,
        // 2026-08-08: a restored detailDocument mounted
        // DocumentInspector at launch → fatal 'No Observable object of
        // type ArtifactService'). Re-inject the FULL list across the
        // boundary — one shared helper, not a hand-picked subset that
        // crashes on the next service (see LibraryServiceEnvironment).
        if let library = libraryManager.getLibrary(id: windowState.libraryId) {
            host.inspectorContainerView
                .columnBottomEdge(isCompact: host.horizontalSizeClass == .compact)
                .libraryServiceEnvironment(library)
                // The window/app-level objects don't cross the
                // .inspector boundary either — re-inject everything
                // this ContentView holds (second crash of the night
                // was a service missing from a hand-picked list; the
                // rule is ALL of them).
                .modifier(host.windowEnvironment)
                // The per-window REQUEST BUSES don't cross the
                // .inspector boundary either (same non-inheritance as
                // the services above). They are injected once on the
                // NavigationSplitView subtree in
                // `requestBusesAndAppleScript`, so the reader/library
                // side reaches them — but the Document Knowledge
                // inspector lives in THIS inspector content, and read
                // them as nil. That made every entity/claim clickthrough
                // in the inspector a SILENT no-op: `openEntity`'s scoped
                // mention search (host.entitySearchState) and `openClaim`'s
                // trace-to-source cursor (host.claimSourceNavigationState)
                // posted into nothing, so a page/source clicked from an
                // entity never took the reader anywhere — the #4666/#4672
                // class ("the cursor never reaching the surface"), which
                // left the just-landed row-action fixes inert here. The
                // buses are the SAME per-window instances the root
                // subscribes to via `.onChange(of: …requestID)`, so a
                // click here now drives the identical navigation the
                // reader/library clicks do. Re-inject the FULL set, not a
                // subset (the rule the services above already follow).
                .environment(host.entitySearchState)
                .environment(host.claimSourceNavigationState)
                .environment(host.readerPageActivationState)
                .environment(host.activeSurfaceState)
                // Where the Inspector sits, for the screenshot verb (#5453).
                .recordsPaneFrame(UIPane.inspector.frameKey, in: windowState)
                // Last, so the column's bounds are read from the content's root (#6009).
                .inspectorColumnBounds()
        } else {
            // NO bare mount, ever (Daniel's table-open crash,
            // 2026-08-09 morning): at launch the restored selection
            // can mount the inspector BEFORE
            // libraryManager.getLibrary resolves, and an uninjected
            // panel dies on its first service read. The pane waits
            // out the beat instead; the library resolving re-renders
            // this closure and the real panel mounts injected.
            PaneEmptyStateView(
                reason: "Opening project…",
                systemImage: "clock"
            )
            .inspectorColumnBounds()
        }
    }
}

#Preview("Inspector column") {
    ContentViewColumnInspector(host: ContentView())
}
