#if os(macOS)
import SwiftUI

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
