@testable import Fichero
import Foundation
import Testing

/// `run.fail.activity-says-the-kind` (#6354): a failed row says the failure's words, then its fix; a row with none says its reason.
@Suite("Activity row failure words")
struct ActivityRowFailureWordsTests {
    private func job(failure: ActivityJob.Failure?, reason: String? = nil) -> ActivityJob {
        var job = ActivityJob(id: "a", taskType: "workflow", name: "Read", state: .failed, reason: reason)
        job.failure = failure
        return job
    }

    private let noCredit = ActivityJob.Failure(kind: "no-credit", words: "OpenRouter has no credit left. Really.", fix: "Add credit.",
                                               actions: ["retry"])

    @Test("words then fix; the reason when there is no failure; nothing when neither")
    func line() {
        #expect(job(failure: noCredit, reason: "old").failureLine == "OpenRouter has no credit left. Really.\n\nAdd credit.")
        #expect(job(failure: nil, reason: "Kraken not installed").failureLine == "Kraken not installed")
        #expect(job(failure: nil).failureLine == nil)
    }

    @Test("the popover's error line is the failure's first sentence, its tooltip the words and fix")
    func popover() throws {
        let item = try #require(ActivityPopoverSummary(jobs: [job(failure: noCredit)], paused: false).recentErrors.first)
        #expect(item.detail == "OpenRouter has no credit left.")
        #expect(item.fullText == "OpenRouter has no credit left. Really.\n\nAdd credit.")
    }
}
