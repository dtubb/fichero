import Foundation

/// Why a paired guest has no project to show, in one sentence, and the buttons that fix it
/// (`ios.project.problem-is-shown`, #6754). Choose Project… and Reconnect are always offered; Pair Again… only when
/// the Mac no longer knows the device or the sentence tells the person to pair again.
struct GuestLibraryProblem: Equatable {
    enum Action: Equatable {
        case chooseProject, reconnect, pairAgain

        var title: String {
            switch self {
            case .chooseProject: "Choose Project…"
            case .reconnect: "Reconnect"
            case .pairAgain: "Pair Again…"
            }
        }
    }

    let sentence: String
    let actions: [Action]

    /// The Mac serves no project to this device.
    static let noneServed = GuestLibraryProblem(
        sentence: GuestLibraryChoice.noneServedWords, actions: [.chooseProject, .reconnect])

    /// The Mac refused the project this device sent.
    static let refused = GuestLibraryProblem(
        sentence: GuestLibraryChoice.refusedWords, actions: [.chooseProject, .reconnect, .pairAgain])

    /// The Mac could not be asked which projects it serves.
    static func asking(failedWith error: Error) -> GuestLibraryProblem {
        let notSignedIn = GuestLibraryChoice.isNotSignedIn(error)
        return GuestLibraryProblem(
            sentence: GuestLibraryChoice.problemWords(for: error),
            actions: notSignedIn ? [.chooseProject, .reconnect, .pairAgain] : [.chooseProject, .reconnect])
    }
}
