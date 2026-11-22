#if os(iOS) || os(visionOS)
import SwiftUI

/// Why the paired Mac gives this device no project, in one sentence, with the buttons that fix it, at the top of
/// whichever column is showing (`ios.project.problem-is-shown`, #6754). The buttons are the problem's own
/// (`GuestLibraryProblem`).
struct GuestLibraryProblemBar: View {
    let problem: GuestLibraryProblem
    let onChooseProject: @MainActor () -> Void
    let onReconnect: @MainActor () async -> Void
    let onPairAgain: @MainActor () -> Void

    @State private var reconnecting = false

    var body: some View {
        VStack(spacing: 8) {
            Text(problem.sentence)
                .font(.subheadline)
                .multilineTextAlignment(.center)
                .frame(maxWidth: .infinity)
            HStack(spacing: 12) {
                ForEach(problem.actions, id: \.title) { action in
                    Button(action.title) { run(action) }
                        .disabled(action == .reconnect && reconnecting)
                }
            }
            .buttonStyle(.bordered)
            .controlSize(.small)
        }
        .padding(.vertical, 8)
        .padding(.horizontal, 16)
        .frame(maxWidth: .infinity)
        .background(.bar)
        .accessibilityIdentifier("library.problem.bar")
    }

    private func run(_ action: GuestLibraryProblem.Action) {
        switch action {
        case .chooseProject: onChooseProject()
        case .pairAgain: onPairAgain()
        case .reconnect:
            reconnecting = true
            Task {
                await onReconnect()
                reconnecting = false
            }
        }
    }
}

#Preview {
    GuestLibraryProblemBar(problem: .refused, onChooseProject: {}, onReconnect: {}, onPairAgain: {})
        .padding()
}
#endif
