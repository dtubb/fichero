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

#Preview {
    IOSStatusBar(sentence: "Not connected to Studio Mac.") {
        Button("Reconnect") {}
        Button("Change Server…") {}
    }
}
#endif
