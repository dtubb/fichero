#if os(macOS)
import SwiftUI

/// The Models and Providers window's scene (`models.window.is-activitys-shape`, #6588): one `Window`, so there is one copy.
/// Its commands are removed (#4331); the main scene's Window
/// menu opens it, and only three scenes replace `.newItem`.
struct ModelsWindowScene: Scene {
    let appState: AppState
    let libraryManager: LibraryManager
    let observer: WorkflowExecutionObserver

    var body: some Scene {
        Window("Models & Providers", id: ModelsWindowModel.windowID) {
            ModelsWindow()
                .environment(appState)
                .environment(libraryManager)
                .environment(observer)
        }
        .defaultSize(width: 1100, height: 620)
        // NOT a fourth `.newItem` replacement. Four scenes each mounting FileMenuCommands (eight @FocusedValue reads) made
        // SwiftUI rebuild the File > New items on every scene-phase change, which re-fires scenesDidChange: a 9,132-level
        // stack overflow at launch in the test host (iMac, 2026-12-06). The main scene lists this window in the Window menu.
        .commandsRemoved()
    }
}
#endif
