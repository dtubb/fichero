import Foundation

/// Typing a reading autosaves, the Mac way: no Save button. The words are committed a moment after the last
/// keystroke (`delay`), and at once when focus leaves the field or Return is pressed; Escape cancels the
/// pending commit. One per field, used by the Reader's line row, its popover and the Inspector's editor.
@MainActor
final class ReadingAutosave {
    static let delay: Duration = .seconds(2)

    private var pending: Task<Void, Never>?

    /// A keystroke: run `commit` after `delay` unless another keystroke, `cancel` or `committed` comes first.
    func typed(after delay: Duration = ReadingAutosave.delay, commit: @escaping @MainActor () async -> Void) {
        pending?.cancel()
        pending = Task {
            try? await Task.sleep(for: delay)
            guard !Task.isCancelled else { return }
            pending = nil
            await commit()
        }
    }

    /// Whether a commit is waiting for its delay.
    var isPending: Bool { pending != nil }

    /// Drop the waiting commit: Escape, or the caller commits now.
    func cancel() {
        pending?.cancel()
        pending = nil
    }
}
