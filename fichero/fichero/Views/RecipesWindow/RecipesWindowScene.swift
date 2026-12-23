#if os(macOS)
import SwiftUI

/// The Recipes window's scene (`recipes-window.window.opens-on-the-row`): one `Window`, so there is one copy per app.
/// Its commands are removed as the Models scene's are (#4331): a further scene mounting the File menu caused the launch
/// overflow of 2026-12-06. The main scene's Window menu lists it.
struct RecipesWindowScene: Scene {
    let appState: AppState
    let libraryManager: LibraryManager
    let observer: WorkflowExecutionObserver

    var body: some Scene {
        Window(RecipesWindowModel.windowTitle, id: RecipesWindowModel.windowID) {
            RecipesWindow()
                .environment(appState)
                .environment(libraryManager)
                .environment(observer)
        }
        .defaultSize(width: 1100, height: 620)
        .commandsRemoved()
    }
}

#Preview("The Window menu's Recipes button") {
    RecipesWindowMenuButton()
}
#endif
