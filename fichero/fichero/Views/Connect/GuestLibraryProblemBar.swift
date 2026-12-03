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

    var body: some View {
        IOSStatusBar(sentence: problem.sentence) {
            ForEach(problem.actions, id: \.title) { action in
                switch action {
                case .reconnect: ReconnectButton(onRetry: onReconnect) { Text(action.title) }
                case .chooseProject: Button(action.title) { onChooseProject() }
                case .pairAgain: Button(action.title) { onPairAgain() }
                }
            }
        }
        .accessibilityIdentifier("library.problem.bar")
    }
}

#Preview {
    GuestLibraryProblemBar(problem: .refused, onChooseProject: {}, onReconnect: {}, onPairAgain: {})
        .padding()
}
#endif
