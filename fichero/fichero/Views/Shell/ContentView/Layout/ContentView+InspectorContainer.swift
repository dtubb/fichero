import SwiftUI

// MARK: - ContentView Inspector Container Extension
// Agent: ViewBuilderAgent
// Responsibility: Detail-column toolbar content and the docked/pushed inspector
// container routing. Split out of ContentView+RootLayout.swift to keep each
// file under the file_length limit.

extension ContentView {
    /// Detail-column toolbar content split out to keep the `NavigationSplitView`
    /// detail closure small enough for the Swift type-checker.
    /// Internal (not private): referenced from `detailColumn` in
    /// ContentView+RootLayout.swift — `private` is file-scoped.
    @ToolbarContentBuilder
    var detailToolbarContent: some WindowToolbarContent {
        // Back/Forward, and the Sidebar/Chat pair while the sidebar is hidden: the Mac draws these from the split
        // view's own toolbar, which an iPad's bars ignore (#6563).
        #if os(iOS)
        leadingToolbarContent
        #endif
        contentPaneToolbarContent
        // Compact inspector toggle in the content section. .automatic on the
        // detail column view lands in the content-column toolbar section
        // (#2309). macOS has nothing left in this zone since the View menu was
        // removed (#4374), so the property is compiled out there and this call
        // is guarded to match — an empty toolbar builder does not type-check.
        #if !os(macOS)
        trailingToolbarContent
        #endif
        // Centred context label. .principal on the detail column centres
        // within the content section — visually near window centre at
        // typical sidebar widths (#2309).
        principalToolbarContent
        // THE search item (#5024: ONE item; the native field carries its options in its magnifier menu; see
        // ContentView+ToolbarSearch.swift). It rides the CONTENT column's trailing end, just left of the Inspector
        // toggle, because that section is as wide as the window leaves it: in the Inspector column's section it
        // was dropped whenever the Inspector was closed or narrow (owner 2026-12-03). iOS draws it in the
        // content's bar (#6563).
        #if os(macOS)
        ToolbarItem(id: ContentToolbarID.search, placement: .primaryAction) {
            toolbarSearchItem
        }
        #endif
    }

    /// Internal (not private): referenced from `mainContentView` in
    /// ContentView+RootLayout.swift — `private` is file-scoped.
    @ViewBuilder
    var inspectorContainerView: some View {
        if usesDockedInspector {
            #if os(visionOS)
            detailView
                // Inspector toggle in the INSPECTOR SECTION (far right).
                // Attaching to the inspector panel content (rather than the
                // detail column) places the button in the trailing inspector
                // section of the unified toolbar instead of the content
                // section. NavigationSplitView does not auto-remove column
                // toolbar contributions when a column is hidden, so the
                // toggle remains visible even when the inspector is closed
                // — same mechanism as the sidebar-section buttons (#2309).
                .toolbar {
                    if showInspectorToggle {
                        ToolbarItem(id: ContentToolbarID.inspectorToggle, placement: .primaryAction) {
                            inspectorToggleButton
                        }
                    }
                }
            #else
            nativeToolbarSearch(detailView)
                // Inspector toggle in the INSPECTOR SECTION (far right).
                // Attaching to the inspector panel content (rather than the
                // detail column) places the button in the trailing inspector
                // section of the unified NSToolbar instead of the content
                // section. NavigationSplitView does not auto-remove column
                // toolbar contributions when a column is hidden, so the
                // toggle remains visible even when the inspector is closed
                // — same mechanism as the sidebar-section buttons (#2309).
                #if os(macOS)
                .toolbar(id: ContentToolbarID.customizableToolbar) { inspectorColumnToolbarContent }
                #else
                .toolbar { inspectorColumnToolbarContent }
                #endif
            #endif
        } else {
            // Compact width (iPhone): the adaptive presenter routes the
            // inspector into the collapsed navigation stack, so it pushes from
            // the right and participates in back-swipe / back-button history.
            // This branch supplies ONLY the inspector content; the presenter
            // owns the stack-vs-docked choice outside this builder.
            detailView
        }
    }

    /// The docked inspector column's toolbar items.
    @ToolbarContentBuilder
    private var inspectorColumnToolbarContent: some WindowToolbarContent {
        // The Mac's place for it; iOS draws it in the content's bar (#6561, `InspectorToggleHome`).
        if showInspectorToggle && inspectorToggleHome == .inspectorColumn {
            ToolbarItem(id: ContentToolbarID.inspectorToggle, placement: .primaryAction) {
                inspectorToggleButton
            }
        }
    }
}

extension View {
    /// The docked inspector column's width bounds, applied as the LAST modifier on the content handed to `.inspector`
    /// (`ContentView+RootLayout`), outside every environment and geometry wrapper: SwiftUI reads the bounds from the
    /// inspector content's own root, so under wrappers they were ignored and the column could not be dragged
    /// (`source.shell.inspector-column-resizable`, #6009).
    @ViewBuilder
    func inspectorColumnBounds() -> some View {
        #if os(visionOS)
        self
        #else
        inspectorColumnWidth(
            min: CGFloat(ContentView.inspectorMinWidth),
            ideal: CGFloat(ContentView.defaultInspectorWidth),
            max: CGFloat(ContentView.inspectorMaxWidth)
        )
        #endif
    }
}
