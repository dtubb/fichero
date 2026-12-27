import Foundation

@MainActor
final class WorkflowRunCompletion {
    private var continuation: CheckedContinuation<Void, Never>?
    /// Readable from the run body so the stream-end reconciliation can skip
    /// the network round-trip when a terminal frame already settled the run
    /// (#4457) — `onStreamEnd` fires on EVERY stream end, healthy or not.
    private(set) var isFinished = false

    /// Status read back from the PERSISTED run record when the stream died
    /// without a terminal frame (#4457). Carried here rather than in a captured
    /// local `var`, because this object is a reference the callbacks already
    /// hold — mutating a captured variable from the stream-end callback would
    /// be a concurrent mutation.
    ///
    /// It exists because `computeFinalStatus` reads the OBSERVER, and on a dead
    /// stream the observer never saw a terminal event: it would report the run
    /// `.completed` on the "no error seen" branch, claiming a success that
    /// never happened. When set, this is the authoritative answer.
    private(set) var reconciledStatus: WorkflowStatus?

    func finish(reconciled: WorkflowStatus? = nil) {
        guard !isFinished else { return }
        if let reconciled { reconciledStatus = reconciled }
        isFinished = true
        continuation?.resume()
        continuation = nil
    }

    func wait() async {
        guard !isFinished else { return }
        await withCheckedContinuation { continuation in
            self.continuation = continuation
        }
    }
}
