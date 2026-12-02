#if os(iOS) || os(visionOS)
import SwiftUI

/// One plain line and two buttons at the top of whatever column is showing, while the connection is not working
/// (`m2p.ios.connect-failure-offers-recovery`): Reconnect (the one retry entry point) and Change Server…
/// (the Connect to a Mac sheet, which pairs with another Mac and reconnects). The only other place was a toolbar
/// item of the content column.
struct IOSConnectionRecoveryBar: View {
    @Environment(AppState.self) private var appState
    let onRetry: @MainActor () async -> Void

    @State private var choosingServer = false

    private var title: String {
        ConnectionPresentation.status(
            phase: appState.engine.phase,
            ownership: ConnectionPresentation.EngineOwnership.current(),
            accessError: appState.backendAccessError,
            authBroken: appState.authBroken,
            conflict: appState.engine.conflict
        ).title
    }

    var body: some View {
        IOSStatusBar(sentence: title) {
            ReconnectButton(onRetry: onRetry) { Label("Reconnect", systemImage: "arrow.clockwise") }
                .accessibilityIdentifier("connection.recovery.reconnect")
            Button {
                choosingServer = true
            } label: {
                Label("Change Server…", systemImage: "server.rack")
            }
            .accessibilityIdentifier("connection.recovery.change-server")
        }
        .sheet(isPresented: $choosingServer) {
            ChangeServerSheet { await onRetry() }
        }
    }
}

#Preview {
    IOSConnectionRecoveryBar(onRetry: {})
        .environment(AppState())
        .padding()
}
#endif
