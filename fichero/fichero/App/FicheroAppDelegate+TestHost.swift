#if canImport(AppKit)
import AppKit

/// #8510: the unit-test host opens no window at launch. Every test-host SIGSEGV on the iMac gate ran out of the main thread's
/// 8 MB stack on one path: AppKit's launch open-untitled, SwiftUI's `showInitialWindows`, `makeKeyAndOrderFront` of the main
/// window, then six nested `scenesDidChange`/`graphDidChange` levels evaluating the Debug build's scene and ContentView
/// bodies. A unit test builds the views it checks itself; the host has no use for the window. A person's launch opens it.
extension FicheroAppDelegate {
    nonisolated static func opensWindowAtLaunch(underTests: Bool) -> Bool { !underTests }

    func applicationShouldOpenUntitledFile(_ sender: NSApplication) -> Bool {
        Self.opensWindowAtLaunch(underTests: isRunningXCTests())
    }
}
#endif
