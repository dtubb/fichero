#if canImport(AppKit)
import AppKit
import XCTest

@testable import Fichero

@MainActor
final class FicheroAppDelegateTests: XCTestCase {
    func testApplicationSupportsSecureRestorableState() {
        let delegate = FicheroAppDelegate()

        XCTAssertTrue(delegate.applicationSupportsSecureRestorableState(NSApplication.shared))
    }

    func testApplicationWillTerminateStopsBackendService() {
        let delegate = FicheroAppDelegate()
        delegate.controller.backendService.status = .running

        delegate.applicationWillTerminate(Notification(name: NSApplication.willTerminateNotification))

        XCTAssertEqual(delegate.controller.backendService.status, .stopped)
    }

    /// The engine connect moved to `applicationWillFinishLaunching` so it runs while the first
    /// window lays out (#5228). Its test-host guard had to move with it: a test host that dials
    /// the live engine fights the developer's ⌘R instance over the socket (#3902).
    func testWillFinishLaunchingNeverStartsTheEngineInTheTestHost() async {
        let delegate = FicheroAppDelegate()

        delegate.applicationWillFinishLaunching(Notification(name: NSApplication.willFinishLaunchingNotification))
        delegate.applicationDidFinishLaunching(Notification(name: NSApplication.didFinishLaunchingNotification))
        await Task.yield()

        XCTAssertEqual(delegate.controller.backendService.startAttemptsPassedGuard, 0)
    }

    /// #8510: the test host crashed with SIGSEGV before XCTest connected, on the iMac gate, since 2026-12-20. Every crash report
    /// (15, Fichero-*.ips on the gate's runner) ran out of the main thread's 8 MB stack in the same place: AppKit's launch
    /// open-untitled → SwiftUI `showInitialWindows` → `makeKeyAndOrderFront` of the main window → six nested
    /// `scenesDidChange`/`graphDidChange` levels evaluating the Debug build's scene and ContentView bodies. The unit-test host
    /// needs no window, so it opens none at launch; a person's launch still opens the main window.
    func testTheTestHostOpensNoWindowAtLaunch() {
        let shown = NSApplication.shared.windows.filter { $0.isVisible && ($0.identifier?.rawValue.hasPrefix("main") ?? false) }
        XCTAssertEqual(shown.map { $0.identifier?.rawValue ?? "" }, [], "the test host launched with its main window open (#8510)")
        XCTAssertFalse(FicheroAppDelegate().applicationShouldOpenUntitledFile(NSApplication.shared))
    }

    func testAPersonsLaunchStillOpensTheMainWindow() {
        XCTAssertTrue(FicheroAppDelegate.opensWindowAtLaunch(underTests: false))
        XCTAssertFalse(FicheroAppDelegate.opensWindowAtLaunch(underTests: true))
        XCTAssertFalse(FicheroApp.mainWindowOpensAtLaunch, "this is the test host: its main window scene stays shut")
    }
}
#endif
