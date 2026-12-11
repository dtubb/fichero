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

/// App › Log Out (#2021/#2022). The session state is read here, in a View, and not in the `.commands` body: a read in the
/// body rebuilds every menu of the app, the Window menu included, whenever the phase changes.
struct LogOutMenuButton: View {
    let appState: AppState

    var body: some View {
        if appState.sessionStore.phase == .authenticated {
            Button(appState.sessionStore.currentUser.map { "Log Out \($0.username)…" } ?? "Log Out…") {
                Task { await appState.sessionStore.logout() }
            }
        }
    }
}
#endif
