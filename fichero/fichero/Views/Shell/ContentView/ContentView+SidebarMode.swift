import SwiftUI

extension ContentView {
    /// The single decoded read/write surface for `sidebarMode` — both get
    /// and set funnel through `sidebarModeRaw`, so there is exactly ONE
    /// place a write actually happens (`sidebarModeBinding` below reuses
    /// this same setter rather than writing `sidebarModeRaw` a second way).
    var sidebarMode: SidebarMode {
        get { SidebarMode.restored(from: sidebarModeRaw) }
        nonmutating set { sidebarModeRaw = newValue.rawValue }
    }

    /// The `$sidebarMode` projection a computed property cannot synthesize.
    /// The three call sites that used to write THIS property's own
    /// `$sidebarMode` (`ContentView+SidebarLayout.swift` ×2,
    /// `ContentView+RootLayout.swift`) now use this instead — same two-way
    /// binding, built by hand, routed through the same setter above. (Two
    /// other `$sidebarMode` sites elsewhere — `ContentViewModifiers.swift`'s
    /// `MainContentModifiers.body` and `SidebarView.swift`'s `#Preview` —
    /// project a DIFFERENT, same-named `@Binding`/`@State` local to those
    /// scopes, not this property; they are untouched.)
    var sidebarModeBinding: Binding<SidebarMode> {
        // A key-path binding, the same one every render (#5228): a `Binding(get:set:)` here re-ran
        // the whole sidebar every time this view's body did -- ~94 times in one launch.
        $sidebarModeRaw.asSidebarMode
    }
}
