#if os(macOS)
import SwiftUI

/// Window › Models & Providers (`models.window.is-activitys-shape`, #6588): a button in the singleton-windows section
/// beside Activity's automatic item. A small View so it owns its `openWindow` inside the app's `.commands`.
struct ModelsWindowMenuButton: View {
    @Environment(\.openWindow) private var openWindow

    var body: some View {
        Button(ModelsWindowModel.windowTitle) { openWindow(id: ModelsWindowModel.windowID) }
            .keyboardShortcut(ModelsWindowModel.menuShortcutKey, modifiers: ModelsWindowModel.menuShortcutModifiers)
    }
}
#endif
