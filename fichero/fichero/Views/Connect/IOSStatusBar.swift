#if os(iOS) || os(visionOS)
import SwiftUI

/// The one container for a plain sentence and its small buttons at the top of whatever column is showing: the
/// connection recovery bar and the project problem bar both use it.
struct IOSStatusBar<Buttons: View>: View {
    let sentence: String
    @ViewBuilder let buttons: () -> Buttons

    var body: some View {
        VStack(spacing: 8) {
            Text(sentence)
                .font(.subheadline)
                .multilineTextAlignment(.center)
                .frame(maxWidth: .infinity)
            HStack(spacing: 12) { buttons() }
                .buttonStyle(.bordered)
                .controlSize(.small)
        }
        .padding(.vertical, 8)
        .padding(.horizontal, 16)
        .frame(maxWidth: .infinity)
        .background(.bar)
    }
}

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
#endif
