#if os(iOS) || os(visionOS)
import SwiftUI

/// A Reconnect button that is disabled while its retry runs.
struct ReconnectButton<Label: View>: View {
    let onRetry: @MainActor () async -> Void
    @ViewBuilder let label: () -> Label

    @State private var reconnecting = false

    var body: some View {
        Button {
            reconnecting = true
            Task {
                await onRetry()
                reconnecting = false
            }
        } label: { label() }
        .disabled(reconnecting)
    }
}

#Preview {
    ReconnectButton(onRetry: {}, label: { Text("Reconnect") })
        .padding()
}
#endif
